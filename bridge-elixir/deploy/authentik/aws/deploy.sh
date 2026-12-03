#!/usr/bin/env bash
set -euo pipefail

auth_deploy_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$auth_deploy_dir/../../aws-ec2/lib/common.sh"
INSTANCE_TYPE=t3.medium

usage() {
  cat <<'HELP'
Usage: deploy.sh up|status|admin-password|admin-token|down [common AWS options]

Deploy the committed Authentik Compose identity services on a separate EC2
host with generated HTTPS, secrets and persistent local database storage.
Use --stack-name NAME and --region REGION consistently.

up/down require ALLOW_AWS_DEPLOY=1. down deletes all users and data on this
dedicated host; take a backup first if retaining them is necessary.
admin-password/admin-token explicitly reveal a private administrator credential.
HELP
}

action="${1:---help}"
shift || true
case "$action" in
  up|down|status|admin-password|admin-token) ;;
  --help|-h) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac
parse_common_args "$@"
auth_stack="${STACK_NAME}-authentik"

case "$action" in
  up)
    require_aws_deploy_enabled
    auth_prefix=$(bridge_origin_prefix)
    auth_proxy_cidrs=$(
      aws_out ec2 get-managed-prefix-list-entries --prefix-list-id "$auth_prefix" \
        --query 'Entries[].Cidr' --output json |
        python3 "$auth_deploy_dir/proxy_config.py" cidrs
    )
    ensure_source_bucket
    auth_source_key="${SOURCE_BUNDLE_KEY:-${STACK_NAME}/authentik-source.tar.gz}"
    auth_bundle=$(mktemp -t authentik-source.XXXXXX.tar.gz)
    trap 'rm -f "$auth_bundle"' EXIT
    auth_root=$(git -C "$BRIDGE_DIR" rev-parse --show-toplevel)
    auth_prefix_path=$(git -C "$BRIDGE_DIR" rev-parse --show-prefix)
    git -C "$auth_root" archive --format=tar.gz \
      "HEAD:${auth_prefix_path%/}" -- \
      Dockerfile docker-entrypoint.sh mix.exs mix.lock config lib \
      deploy/authentik/compose.yml deploy/authentik/.env.example \
      deploy/authentik/blueprints/crystal-bridge.yaml > "$auth_bundle"
    aws_out s3 cp "$auth_bundle" "s3://${SOURCE_BUCKET}/${auth_source_key}" >/dev/null
    deploy_stack "$auth_stack" "$auth_deploy_dir/host.yaml" \
      SourceBucket="$SOURCE_BUCKET" SourceKey="$auth_source_key" \
      OriginPrefixListId="$auth_prefix" TrustedProxyCidrs="$auth_proxy_cidrs" \
      InstanceType="$INSTANCE_TYPE"
    auth_url=$(stack_output "$auth_stack" AuthentikUrl)
    auth_issuer=$(stack_output "$auth_stack" OidcIssuer)
    wait_http_health "$auth_url/-/health/live/"
    wait_http_health "$auth_issuer.well-known/openid-configuration"
    curl --fail --silent --show-error "$auth_issuer.well-known/openid-configuration" |
      python3 "$auth_deploy_dir/proxy_config.py" discovery "$auth_issuer"
    curl --fail --silent --show-error "$auth_url/if/flow/default-authentication-flow/" |
      python3 "$auth_deploy_dir/proxy_config.py" login "$auth_url"
    printf 'AuthentikUrl=%s\nOidcIssuer=%s\nClientId=crystal-bridge-public\nSourceBucket=%s\nSourceKey=%s\n' \
      "$auth_url" "$auth_issuer" "$SOURCE_BUCKET" "$auth_source_key"
    ;;
  status)
    aws_out cloudformation describe-stacks --stack-name "$auth_stack" \
      --query 'Stacks[0].{Status:StackStatus,Outputs:Outputs}' --output json
    ;;
  admin-password|admin-token)
    auth_secret_key=AdminPasswordSecretArn
    [[ "$action" != admin-token ]] || auth_secret_key=AdminApiTokenSecretArn
    auth_secret_arn=$(stack_output "$auth_stack" "$auth_secret_key")
    echo "Revealing the requested administrator credential. Keep it private." >&2
    aws_out secretsmanager get-secret-value --secret-id "$auth_secret_arn" \
      --query SecretString --output text
    ;;
  down)
    require_aws_deploy_enabled
    delete_stack_if_exists "$auth_stack"
    ;;
esac