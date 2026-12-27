#!/usr/bin/env bash
set -euo pipefail
single_deploy_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$single_deploy_dir/../aws-ec2/lib/common.sh"
STATE_DIR="${BRIDGE_SINGLE_HOST_STATE_DIR:-$single_deploy_dir/.state}"
STACK_NAME=crystal-lattice-single-host
INSTANCE_TYPE="${BRIDGE_SINGLE_HOST_INSTANCE_TYPE:-t3.small}"
action="${1:---help}"
shift || true
case "$action" in
  build|up|status|admin-password|admin-token|down) ;;
  --help|-h)
    echo 'Usage: deploy.sh build|up|status|admin-password|admin-token|down [common AWS options]'
    echo 'One EC2 host runs Authentik, PostgreSQL and the bridge. Default: t3.small.'
    echo 'Choose a unique --stack-name; --instance-type selects the x86_64 instance size.'
    echo 'build/up/down require ALLOW_AWS_DEPLOY=1. down deletes all identity data.'
    usage_common
    exit 0 ;;
  *) echo "Unknown action: $action" >&2; exit 2 ;;
esac
parse_common_args "$@"
load_state
parse_common_args "$@"
assert_supported_profile
single_stack="${STACK_NAME}-single-host"
case "$action" in
  build)
    export BRIDGE_AWS_EC2_STATE_DIR="$STATE_DIR" BRIDGE_AWS_EC2_INSTANCE_TYPE="$INSTANCE_TYPE"
    exec "$single_deploy_dir/../aws-ec2/build.sh" --stack-name "$STACK_NAME" "$@" ;;
  up)
    require_aws_deploy_enabled
    host_zone=$(identity_host_zone "$single_stack" "$INSTANCE_TYPE")
    ensure_artifacts_available
    single_source_key="${STACK_NAME}/authentik-source.tar.gz"
    single_bundle=$(mktemp -t single-host-source.XXXXXX.tar.gz)
    trap 'rm -f "$single_bundle"' EXIT
    single_root=$(git -C "$BRIDGE_DIR" rev-parse --show-toplevel)
    single_prefix=$(git -C "$BRIDGE_DIR" rev-parse --show-prefix)
    git -C "$single_root" archive --format=tar.gz "HEAD:${single_prefix%/}" -- \
      Dockerfile docker-entrypoint.sh mix.exs mix.lock config lib \
      deploy/authentik/compose.yml deploy/authentik/user_settings.py deploy/authentik/.env.example \
      deploy/authentik/blueprints deploy/authentik/branding > "$single_bundle"
    aws_out s3 cp "$single_bundle" "s3://${SOURCE_BUCKET}/${single_source_key}" >/dev/null
    # Pin a freshly built tag to its actual digest so an update changes the SSM association.
    single_tag="${BRIDGE_IMAGE_URI##*:}"
    single_digest=$(aws_out ecr describe-images --repository-name "$BRIDGE_ECR_REPOSITORY" \
      --image-ids "imageTag=$single_tag" --query 'imageDetails[0].imageDigest' --output text)
    [[ $single_digest == sha256:* ]] || { echo 'Missing image digest' >&2; exit 1; }
    single_image="${BRIDGE_IMAGE_URI%:*}@${single_digest}"
    deploy_stack "$single_stack" "$single_deploy_dir/host.yaml" \
      HostAvailabilityZone="$host_zone" \
      SourceBucket="$SOURCE_BUCKET" SourceKey="$single_source_key" \
      OriginPrefixListId="$(bridge_origin_prefix)" InstanceType="$INSTANCE_TYPE" \
      BridgeImageUri="$single_image" BridgeRepository="$BRIDGE_ECR_REPOSITORY" \
      PairingMode="${BRIDGE_PAIRING_MODE:-disabled}"
    single_auth_url=$(stack_output "$single_stack" AuthentikUrl)
    export BRIDGE_AUTH_MODE=oidc BRIDGE_PAIRING_MODE="${BRIDGE_PAIRING_MODE:-disabled}"
    export BRIDGE_OIDC_ISSUER="$(stack_output "$single_stack" OidcIssuer)"
    export BRIDGE_OIDC_CLIENT_ID=crystal-bridge-public BRIDGE_OIDC_AUDIENCE=crystal-bridge-public
    BRIDGE_HTTP_URL=$(stack_output "$single_stack" BridgeHttpUrl)
    BRIDGE_WEBSOCKET_URL=$(stack_output "$single_stack" BridgeWebSocketUrl)
    BRIDGE_INSTANCE_ID=$(stack_output "$single_stack" InstanceId)
    wait_http_health "$single_auth_url/-/health/live/"
    wait_http_health "$BRIDGE_HTTP_URL"
    # Worker blueprints can finish after the web process becomes healthy.
    wait_http_health "$BRIDGE_OIDC_ISSUER.well-known/openid-configuration"
    wait_http_health "$single_auth_url/if/flow/default-authentication-flow/"
    curl -fsS "$BRIDGE_OIDC_ISSUER.well-known/openid-configuration" | \
      python3 "$single_deploy_dir/../authentik/aws/proxy_config.py" discovery "$BRIDGE_OIDC_ISSUER"
    curl -fsS "$single_auth_url/if/flow/default-authentication-flow/" | \
      python3 "$single_deploy_dir/../authentik/aws/proxy_config.py" login "$single_auth_url"
    bridge_access_parameters
    verify_bridge_access "$BRIDGE_HTTP_URL"
    save_state
    if [[ $JSON_OUTPUT == 1 ]]; then
      printf '{"authentikUrl":"%s","oidcIssuer":"%s","bridgeWebSocketUrl":"%s","instanceId":"%s"}\n' \
        "$single_auth_url" "$BRIDGE_OIDC_ISSUER" "$BRIDGE_WEBSOCKET_URL" "$BRIDGE_INSTANCE_ID"
    else
      printf 'AuthentikUrl=%s\nOidcIssuer=%s\nBridgeWebSocketUrl=%s\nBridgeHttpUrl=%s\nInstanceId=%s\n' \
        "$single_auth_url" "$BRIDGE_OIDC_ISSUER" "$BRIDGE_WEBSOCKET_URL" "$BRIDGE_HTTP_URL" "$BRIDGE_INSTANCE_ID"
    fi ;;
  status)
    aws_out cloudformation describe-stacks --stack-name "$single_stack" \
      --query 'Stacks[0].{Status:StackStatus,Outputs:Outputs}' --output json ;;
  admin-password|admin-token)
    single_key=AdminPasswordSecretArn
    [[ $action != admin-token ]] || single_key=AdminApiTokenSecretArn
    single_secret=$(stack_output "$single_stack" "$single_key")
    echo 'Revealing the requested administrator credential. Keep it private.' >&2
    aws_out secretsmanager get-secret-value --secret-id "$single_secret" --query SecretString --output text ;;
  down)
    require_aws_deploy_enabled
    delete_stack_if_exists "$single_stack"
    rm -f "$(state_file)" ;;
esac
