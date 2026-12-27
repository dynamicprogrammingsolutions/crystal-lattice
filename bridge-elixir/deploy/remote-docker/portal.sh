#!/usr/bin/env bash
# Apply the committed portal profile to an existing, privately configured project.
set -euo pipefail
mode=${1:-up}
[[ $mode == identity || $mode == up ]] || { echo 'Usage: portal.sh identity|up' >&2; exit 2; }
: "${BRIDGE_REMOTE:?}" "${BRIDGE_REMOTE_DIR:?}" "${BRIDGE_REMOTE_ENV_FILE:?}" "${BRIDGE_COMPOSE_PROJECT:?}"
: "${BRIDGE_ADMIN_URL:?}" "${BRIDGE_ADMIN_IMAGE:?}" "${BRIDGE_PUBLIC_URL:?}"
[[ $BRIDGE_REMOTE_DIR == /* && $BRIDGE_REMOTE_DIR != / && $BRIDGE_REMOTE_ENV_FILE == /* ]]
[[ $BRIDGE_ADMIN_URL == https://* && $BRIDGE_PUBLIC_URL == https://* ]]
[[ -z ${BRIDGE_COMPOSE_OVERRIDE:-} || $BRIDGE_COMPOSE_OVERRIDE == /* ]]
if [[ ${BRIDGE_ADMIN_URL%/} == "${BRIDGE_PUBLIC_URL%/}" ]]; then
  curl -fsS --max-time 30 "${BRIDGE_PUBLIC_URL%/}/bridge/v1/capabilities" | python3 -c 'import json,sys; assert json.load(sys.stdin).get("relay_policy")=="data-only", "Enable BRIDGE_SHARED_ORIGIN on the running bridge first"'
fi
root=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)
revision=$(git -C "$root" rev-parse --verify "${BRIDGE_ADMIN_REVISION:-HEAD}^{commit}")
args=()
if [[ -n ${SSH_OPTS:-} ]]; then read -r -a args <<<"$SSH_OPTS"; fi
# The remote shell reads the profile archive from stdin. Credentials stay on the host.
printf -v settings 'set -- %q %q %q %q %q %q %q\n' "$mode" "$BRIDGE_REMOTE_DIR" "$BRIDGE_REMOTE_ENV_FILE" \
  "$BRIDGE_COMPOSE_PROJECT" "${BRIDGE_COMPOSE_OVERRIDE:-}" "$BRIDGE_ADMIN_IMAGE" "$revision"
remote=$(cat <<'REMOTE'
set -euo pipefail
umask 077
mode=$1
source_dir=$(realpath "$2")
private=$(realpath "$3")
project=$4
override=$5
export BRIDGE_ADMIN_IMAGE=$6
release=$7
cd "$source_dir"
[[ -s .bridge-sync-source && $(cat .bridge-sync-source) == "$project" && -s $private ]]
[[ $private != "$source_dir/"* && $source_dir != / && $source_dir != "$HOME" ]]
base=deploy/authentik
store=$(dirname "$private")/portal-releases
mkdir -p "$store"
exec 9>"$store/deploy.lock"
flock -n 9
stage=$(mktemp -d "$store/stage.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
tar xf - -C "$stage"
[[ -s $stage/portal/compose.yml && -s $stage/portal/blueprints/portal.yaml ]]
# Keep all profile inputs at the same revision, outside the bridge sync tree.
if [[ -f $stage/portal/social/user_settings.py ]]; then
  cp "$stage/social.yml" "$stage/enable_social.py" "$stage/portal/social/"
  cp "$stage/blueprints/social-sources.yaml.example" "$stage/portal/social/sources.yaml"
fi
if [[ -f $stage/user_settings.py ]]; then
  mv "$stage/user_settings.py" "$stage/portal/social/crystal_logging.py"
fi
chmod -R a+rX "$stage/portal"
if [[ ! -d $store/$release ]]; then mv "$stage/portal" "$store/$release"; fi
# Compose resolves bind paths relative to its first file. Use the private
# release directory directly, keeping the bridge sync tree unchanged.
export PORTAL_RELEASE="$store/$release"
sed -e 's|\./user_settings.py:|./portal/social/crystal_logging.py:|g' \
    -e 's|\./portal/|${PORTAL_RELEASE}/|g' "$PORTAL_RELEASE/compose.yml" >"$stage/compose.yml"
compose=(docker compose -p "$project" --env-file "$private" -f "$base/compose.yml")
if [[ -n $override ]]; then
  [[ -s $override && $(realpath "$override") != "$source_dir/"* ]]
  compose+=(-f "$override")
fi
compose+=(-f "$store/$release.override.yml")
mv "$stage/compose.yml" "$store/$release.override.yml"
# The optional sibling file is private to the remote host. The Compose overlay
# maps provider values only to the issuer processes and never to the portal.
social=$(dirname "$private")/bridge-social.env
if [[ -e $social ]]; then
  [[ -f $social && ! -L $social && $(stat -c '%a' "$social") == 600 && -s $PORTAL_RELEASE/social/sources.yaml ]] || {
    echo 'Check private social settings and compatible portal release.' >&2; exit 1;
  }
  sed 's|\./blueprints/social-sources.yaml.example|${PORTAL_RELEASE}/social/sources.yaml|g' \
    "$PORTAL_RELEASE/social/social.yml" >"$stage/social.yml"
  # Keep the effective overlay beside the portal overlay so the same project
  # can be reopened after staging cleanup. It contains references only.
  mv "$stage/social.yml" "$store/$release.social.yml"
  compose+=(--env-file "$social" -f "$store/$release.social.yml")
fi
"${compose[@]}" config --quiet
docker image inspect "$BRIDGE_ADMIN_IMAGE" >/dev/null
if [[ $mode == identity ]]; then
  # Only apply after the operator has backed up the existing issuer.
  "${compose[@]}" up -d --wait --wait-timeout 480 --no-deps --no-build authentik-server authentik-worker
  # First boot may race the provider's default flows. Retry only failed
  # bridge definitions before applying dependent portal policies.
  "${compose[@]}" exec -T authentik-worker ak shell 2>&1 <<'PY' | grep -Fx BRIDGE_BASE_READY >/dev/null || { echo 'Check base bridge blueprints' >&2; exit 1; }
from time import monotonic, sleep
from authentik.blueprints.models import BlueprintInstance
from authentik.blueprints.v1.tasks import apply_blueprint
for path in ('custom/crystal-bridge.yaml', 'custom/crystal-lattice-login.yaml'):
    deadline = monotonic() + 180
    retry_at = 0
    while monotonic() < deadline:
        row = BlueprintInstance.objects.filter(path=path, enabled=True).first()
        if row and row.status == 'successful':
            break
        if row and row.status == 'error' and monotonic() >= retry_at:
            apply_blueprint.send_with_options(args=(row.pk,), rel_obj=row)
            retry_at = monotonic() + 15
        sleep(3)
    else:
        raise SystemExit(1)
print('BRIDGE_BASE_READY')
PY
  for file in portal enrollment operations; do
    "${compose[@]}" exec -T authentik-worker ak apply_blueprint "/blueprints/bridge-admin/$file.yaml" >/dev/null 2>&1 || { echo "Check $file blueprint" >&2; exit 1; }
  done
  if [[ -e $social ]]; then
    "${compose[@]}" exec -T authentik-worker ak apply_blueprint /blueprints/bridge-social/sources.yaml >/dev/null 2>&1 || { echo 'Check managed providers' >&2; exit 1; }
    "${compose[@]}" exec -T authentik-server ak shell <"$PORTAL_RELEASE/social/enable_social.py" 2>&1 | grep -Fx CRYSTAL_SOCIAL_SOURCES_READY || { echo 'Check provider selection' >&2; exit 1; }
  fi
  printf '%s\n' "$release" >"$store/current"
else
  [[ -s $store/current ]] && diff -qr "$store/$(cat "$store/current")" "$PORTAL_RELEASE" >/dev/null || { echo 'Apply the matching identity profile first.' >&2; exit 1; }
  "${compose[@]}" up -d --wait --no-deps --no-build bridge-admin
fi
REMOTE
)
# Include the destination before expanding the array. Bash 3.2 with nounset
# rejects an empty options array when the operator uses the SSH defaults.
args+=("$BRIDGE_REMOTE" "$settings$remote")
profile="$revision:bridge-elixir/deploy/authentik"
files=(portal social.yml enable_social.py blueprints/social-sources.yaml.example)
# Earlier releases predate the separate credential filter.
if git -C "$root" cat-file -e "$profile/user_settings.py" 2>/dev/null; then
  files+=(user_settings.py)
fi
git -C "$root" archive "$profile" -- "${files[@]}" | ssh "${args[@]}"
curl -fsS --max-time 30 "${BRIDGE_PUBLIC_URL%/}/health" >/dev/null
if [[ $mode == up ]]; then
  curl -fsS --max-time 30 "${BRIDGE_ADMIN_URL%/}/api/public" | python3 -c 'import json,sys; assert json.load(sys.stdin)["bridge"] == sys.argv[1]' "${BRIDGE_PUBLIC_URL%/}"
fi
