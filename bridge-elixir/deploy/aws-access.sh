#!/usr/bin/env bash
# Shared by the standalone, combined and Fargate bridge deployments.
bridge_access_parameters() {
  BRIDGE_AUTH_MODE=${BRIDGE_AUTH_MODE-${saved_auth_mode:-local_open}}
  BRIDGE_PAIRING_MODE=${BRIDGE_PAIRING_MODE-${saved_pairing_mode:-required}}
  BRIDGE_SERVER_TOKEN_SECRET_ARN=${BRIDGE_SERVER_TOKEN_SECRET_ARN-${saved_token_arn:-}}
  BRIDGE_OIDC_ISSUER=${BRIDGE_OIDC_ISSUER-${saved_issuer:-}}
  BRIDGE_OIDC_CLIENT_ID=${BRIDGE_OIDC_CLIENT_ID-${saved_client:-}}
  BRIDGE_OIDC_AUDIENCE=${BRIDGE_OIDC_AUDIENCE-${saved_audience:-}}
  if [[ -n ${BRIDGE_SERVER_TOKEN:-} ]]; then
    echo 'Supply BRIDGE_SERVER_TOKEN_SECRET_ARN instead of a raw server token.' >&2; return 2
  fi
  case "$PROFILE:$BRIDGE_AUTH_MODE:$BRIDGE_PAIRING_MODE" in
    *:local_open:required) ;;
    secure:static_server_token:required)
      [[ $BRIDGE_SERVER_TOKEN_SECRET_ARN =~ ^arn:[a-z0-9-]+:secretsmanager:$REGION:[0-9]{12}:secret:[A-Za-z0-9/_+=.@-]+$ ]] || {
        echo 'Supply a Secrets Manager secret ARN in the stack region.' >&2; return 2; } ;;
    secure:oidc:required|secure:oidc:disabled)
      [[ $BRIDGE_OIDC_ISSUER =~ ^https://[a-zA-Z0-9.-]+(:[0-9]+)?(/[a-zA-Z0-9._~/-]*)?$ && -n $BRIDGE_OIDC_CLIENT_ID && -n $BRIDGE_OIDC_AUDIENCE ]] || {
        echo 'OIDC requires an HTTPS issuer, public client ID and audience.' >&2; return 2; } ;;
    *) echo 'Unsupported combination of transport, authentication and pairing modes.' >&2; return 2 ;;
  esac
  bridge_access_args=("BridgeAuthMode=$BRIDGE_AUTH_MODE" "BridgePairingMode=$BRIDGE_PAIRING_MODE"
    "BridgeServerTokenSecretArn=$BRIDGE_SERVER_TOKEN_SECRET_ARN" "BridgeOidcIssuer=$BRIDGE_OIDC_ISSUER"
    "BridgeOidcClientId=$BRIDGE_OIDC_CLIENT_ID" "BridgeOidcAudience=$BRIDGE_OIDC_AUDIENCE")
}

save_bridge_access() {
  [[ -n ${BRIDGE_AUTH_MODE:-} ]] || return 0
  printf 'saved_auth_mode=%q\nsaved_pairing_mode=%q\nsaved_token_arn=%q\nsaved_issuer=%q\nsaved_client=%q\nsaved_audience=%q\n' \
    "$BRIDGE_AUTH_MODE" "$BRIDGE_PAIRING_MODE" "$BRIDGE_SERVER_TOKEN_SECRET_ARN" "$BRIDGE_OIDC_ISSUER" "$BRIDGE_OIDC_CLIENT_ID" "$BRIDGE_OIDC_AUDIENCE"
}

bridge_origin_prefix() {
  local prefix
  prefix=$(aws_out ec2 describe-managed-prefix-lists --filters Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing --query 'PrefixLists[0].PrefixListId' --output text) || return 1
  [[ $prefix == pl-* ]] || { echo 'CloudFront origin prefix list unavailable.' >&2; return 1; }
  echo "$prefix"
}

verify_bridge_access() {
  local base=${1%/health}
  curl --fail --silent --show-error "${base%/}/bridge/v1/authentication" |
    python3 -c 'import json, sys
actual = json.load(sys.stdin)
mode, pairing, issuer, client, audience = sys.argv[1:]
auth = actual["authentication"]
if auth["mode"] != mode or actual["pairing"]["mode"] != pairing:
    sys.exit("Deployed bridge access policy differs from the requested policy")
if mode == "oidc" and (auth.get("issuer"), auth.get("client_id"), auth.get("audience")) != (issuer, client, audience):
    sys.exit("Deployed OIDC profile differs from the requested profile")' \
    "$BRIDGE_AUTH_MODE" "$BRIDGE_PAIRING_MODE" "$BRIDGE_OIDC_ISSUER" "$BRIDGE_OIDC_CLIENT_ID" "$BRIDGE_OIDC_AUDIENCE"
}
