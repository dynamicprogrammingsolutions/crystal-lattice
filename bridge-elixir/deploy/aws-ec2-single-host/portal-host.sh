#!/usr/bin/env bash
# Run by portal.py through SSM. Only references are passed in the command.
set -euo pipefail
umask 077
cd /opt/crystal-authentik/deploy/authentik
exec 9>.portal-deploy.lock
flock -n 9
[[ -s .env && -s compose.bridge-image.yml && $REVISION =~ ^[0-9a-f]{40}$ ]]
release=".portal-releases/$REVISION"
mkdir -p .portal-releases
if [[ ! -d $release ]]; then
  stage=$(mktemp -d .portal-releases/stage.XXXXXXXX)
  aws s3 cp "$PROFILE" - --region "$REGION" | tar -xzf - -C "$stage"
  [[ -s $stage/portal/compose.yml && -s $stage/portal/blueprints/portal.yaml ]]
  # Keep the filter with the portal release even on older base installations.
  if [[ -f $stage/user_settings.py ]]; then
    mv "$stage/user_settings.py" "$stage/portal/social/crystal_logging.py"
    sed -i 's|\./user_settings.py:|./portal/social/crystal_logging.py:|g' "$stage/portal/compose.yml"
  fi
  chmod -R a+rX "$stage/portal"
  mv "$stage" "$release"
fi
# Reject a privately managed portal directory rather than replacing it.
if [[ -e portal || -L portal ]]; then
  [[ -L portal && $(readlink portal) == .portal-releases/*/portal ]] || exit 2
fi
if [[ $MODE == identity ]]; then
  # Keep a service-only update from recycling the issuer on an identical profile.
  # Bind mounts follow the release symlink at container creation. Force a
  # remount when its contents changed, even if the Compose path stayed fixed.
  remount=()
  if [[ -L portal ]] && ! diff -qr portal/ "$release/portal/" >/dev/null; then
    remount=(--force-recreate)
  fi
  aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${IMAGE%%/*}" >/dev/null
  docker pull "$IMAGE" >/dev/null
  # Keep a private recovery point before changing managed issuer configuration.
  backup=$(mktemp -d .portal-releases/backup.XXXXXXXX)
  cp .env compose.yml compose.bridge-image.yml "$backup/"
  if [[ -L portal ]]; then readlink portal >"$backup/release"; cp .portal.env "$backup/"; fi
  docker compose -f compose.yml exec -T postgresql pg_dump -Fc -U authentik authentik >"$backup/database.dump"
  test -s "$backup/database.dump"
  echo "Backup $backup"
  ln -s "$release/portal" "$backup/next"
  mv -Tf "$backup/next" portal
fi
[[ $(readlink portal) == "$release/portal" ]]
# Feed secrets to Compose via a root-only file. JSON string syntax protects
# quotes and backslashes; double dollar signs prevent Compose interpolation.
python3 - <<'PY'
import json,os,subprocess,pathlib

def secret(key):
    value=subprocess.check_output(['aws','--region',os.environ['REGION'],'secretsmanager','get-secret-value','--secret-id',os.environ[key],'--query','SecretString','--output','text'])
    return json.loads(value)
portal=secret('PORTAL_SECRET')
mail=secret('MAIL_SECRET')
values={k:os.environ[k] for k in ('AUTHENTIK_URL','BRIDGE_PUBLIC_URL','BRIDGE_ADMIN_URL','BRIDGE_ADMIN_OPEN_REGISTRATION')}
values['BRIDGE_ADMIN_IMAGE']=os.environ['IMAGE']
for k in ('SECRET','CLIENT_SECRET','ACTION_KEY','API_TOKEN'):
    key='BRIDGE_ADMIN_'+k
    if key in portal: values[key]=portal[key]
for k in ('HOST','PORT','USERNAME','PASSWORD','USE_TLS','USE_SSL','FROM','TIMEOUT'):
    key='AUTHENTIK_EMAIL__'+k
    if key in mail: values[key]=mail[key]
path=pathlib.Path('.portal.env.next')
path.write_text(''.join(k+'='+json.dumps(v.replace('$','$$'),ensure_ascii=False)+'\n' for k,v in values.items()))
path.chmod(0o600)
path.replace('.portal.env')
PY
compose=(docker compose --env-file .env --env-file .portal.env -f compose.yml -f compose.bridge-image.yml -f portal/compose.yml)
"${compose[@]}" config --quiet
if [[ $MODE == identity ]]; then
  domain=${BRIDGE_ADMIN_URL#https://}
  issuer=${AUTHENTIK_URL#https://}
  [[ $domain =~ ^[a-z0-9]+\.cloudfront\.net$ && $issuer =~ ^[a-z0-9]+\.cloudfront\.net$ && $domain != "$issuer" ]]
  edge=/etc/nginx/conf.d/crystal-portal.conf
  if [[ -f $edge ]]; then cp "$edge" "$backup/edge.conf"; fi
  if [[ $BRIDGE_ADMIN_URL == "$BRIDGE_PUBLIC_URL" ]]; then
    # Persist across bridge-only updates. Do not mount the identity override
    # on the bridge or reconcile the database when changing transport policy.
    grep -q 'BRIDGE_SHARED_ORIGIN:' compose.yml || { echo 'Update the base bridge deployment before sharing its address.' >&2; exit 1; }
    if ! grep -qx 'BRIDGE_SHARED_ORIGIN=true' .env; then
      sed -i '/^BRIDGE_SHARED_ORIGIN=/d' .env
      printf '\nBRIDGE_SHARED_ORIGIN=true\n' >>.env
      docker compose --env-file .env -f compose.yml -f compose.bridge-image.yml up -d --wait --no-deps --no-build bridge
    fi
    curl -fsS --retry 8 --retry-connrefused http://127.0.0.1:4001/bridge/v1/capabilities | python3 -c 'import json,sys; assert json.load(sys.stdin).get("relay_policy")=="data-only"'
    cat >"$edge.next" <<NGINX
map \$http_upgrade \$bridge_connection_upgrade { default upgrade; '' close; }
server {
    listen 4000;
    server_name $domain;
    access_log off;
    error_log /dev/null;
    client_max_body_size 0;
    set \$bridge_origin 127.0.0.1:4001;
    set \$portal_origin 127.0.0.1:4100;
NGINX
    cat >>"$edge.next" <<'LOCATIONS'
# PORTAL_LOCATIONS
}
LOCATIONS
    cat >>"$edge.next" <<NGINX
server {
    listen 9000;
    server_name $issuer;
    access_log off;
    error_log /dev/null;
    location = / { return 302 https://$domain/; }
    location / {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Host $issuer;
        proxy_set_header X-Forwarded-Host $issuer;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For \$remote_addr;
        proxy_set_header Forwarded "";
        proxy_set_header SSL-Client-Cert "";
        proxy_set_header X-Forwarded-TLS-Client-Cert "";
        proxy_set_header X-Forwarded-Client-Cert "";
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection \$auth_connection;
    }
}
NGINX
  else
    cat >"$edge.next" <<NGINX
server {
    listen 9000;
    server_name $domain;
    access_log off;
    error_log /dev/null;
    location / {
        proxy_pass http://127.0.0.1:4100;
        proxy_http_version 1.1;
        proxy_set_header Host $domain;
        proxy_set_header X-Forwarded-Host $domain;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For \$remote_addr;
        proxy_set_header Forwarded "";
        proxy_next_upstream off;
    }
}
NGINX
  fi
  mv "$edge.next" "$edge"
  if ! nginx -t || ! systemctl reload nginx; then
    if [[ -f $backup/edge.conf ]]; then cp "$backup/edge.conf" "$edge"; else mv "$edge" "$backup/rejected.conf"; fi
    exit 1
  fi
  "${compose[@]}" up -d --wait --wait-timeout 480 --no-deps --no-build "${remount[@]}" authentik-server authentik-worker
  # Apply embedded expressions even when the YAML's !File path is unchanged.
  for file in portal enrollment operations; do
    "${compose[@]}" exec -T authentik-worker ak apply_blueprint "/blueprints/bridge-admin/$file.yaml" >/dev/null 2>&1 || { echo "Check $file blueprint" >&2; exit 1; }
  done
else
  "${compose[@]}" up -d --wait --wait-timeout 180 --no-build --no-deps bridge-admin
fi
