#!/usr/bin/env bash
# Exercise public deploy entry points with a fresh state directory and recorded AWS requests.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export PATH="$tmp:$PATH" ALLOW_AWS_DEPLOY=1 AWS_REGION=eu-west-1
export BRIDGE_AWS_EC2_STATE_DIR="$tmp/ec2" BRIDGE_AWS_STATE_DIR="$tmp/fargate" CRYSTAL_LATTICE_AWS_EC2_STATE_DIR="$tmp/combined" CLOUD_ORCHESTRATOR_AWS_STATE_DIR="$tmp/orchestrator"
export AWS_TRACE="$tmp/trace" BRIDGE_TOKEN_SECRET='private-signing-fixture' COOKIE='private-cookie-fixture'
export CLOUD_ORCHESTRATOR_CONTROL_TOKEN='private-control-fixture'
cat > "$tmp/aws" <<'AWS'
#!/usr/bin/env bash
set -eu
printf '%s\n' "$*" >> "$AWS_TRACE"
if [[ $* == *'s3 cp '*authentik-source.tar.gz* ]]; then
  for source in "$@"; do
    [[ $source == *.tar.gz && -f $source ]] || continue
    members=$(tar -tzf "$source")
    for required in deploy/authentik/user_settings.py deploy/authentik/blueprints/crystal-lattice-login.yaml deploy/authentik/branding/wordmark-light.svg deploy/authentik/branding/wordmark-dark.svg deploy/authentik/branding/icon.svg; do
      grep -Fxq "$required" <<< "$members" || { echo "Missing identity runtime asset: $required" >&2; exit 1; }
    done
    if grep -Eq '(^|/)(authentik-data|runtime.env|\.env)(/|$)' <<< "$members"; then
      echo 'Private state appeared in identity source bundle' >&2; exit 1
    fi
  done
fi
case "$*" in
  *describe-instance-type-offerings*) echo "${FIXTURE_OFFERING:-eu-west-1b}" ;;
  *describe-stacks*HostAvailabilityZone*)
    if [[ -n ${FIXTURE_EXISTING_ZONE:-} ]]; then echo "$FIXTURE_EXISTING_ZONE"; exit 0; fi
    echo 'An error occurred (ValidationError) when calling the DescribeStacks operation: Stack with id fixture does not exist' >&2
    exit 254 ;;
  *get-caller-identity*) echo 123456789012 ;;
  *describe-managed-prefix-lists*) echo pl-123 ;;
  *get-managed-prefix-list-entries*) echo '["54.239.128.0/18"]' ;;
  *describe-images*imageDigest*) echo sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ;;
  *batch-get-builds*) echo SUCCEEDED ;;
  *start-build*) echo test-build ;;
  *get-command-invocation*) echo Success ;;
  *'describe-stacks'*AuthentikUrl*) echo https://auth.test.invalid ;;
  *'describe-stacks'*OidcIssuer*) echo https://auth.test.invalid/application/o/crystal-bridge/ ;;
  *'describe-stacks'*AdminPasswordSecretArn*) echo arn:aws:secretsmanager:eu-west-1:123456789012:secret:admin-fixture ;;
  *'get-secret-value'*) echo private-admin-fixture ;;
  *'describe-stacks'*BridgeWebSocketUrl*) echo wss://test.invalid/ws/websocket ;;
  *'describe-stacks'*HttpUrl*) echo https://test.invalid/health ;;
  *describe-stacks*) echo test-value ;;
  *list-stacks*) ;;
  *'s3 cp '*|*'cloudformation '*|*'ecr '*|*'ssm send-command'*|*'s3api '*) ;;
  *) echo 'Unexpected AWS command' >&2; exit 1 ;;
esac
AWS
cat > "$tmp/curl" <<'CURL'
#!/usr/bin/env bash
if [[ $* == *openid-configuration ]]; then
  if [[ -n ${AUTH_FIXTURE_NOT_READY_FILE:-} && ! -f $AUTH_FIXTURE_NOT_READY_FILE ]]; then
    touch "$AUTH_FIXTURE_NOT_READY_FILE"
    exit 22
  fi
  base="${AUTH_FIXTURE_SCHEME:-https}://auth.test.invalid"
  printf '{"issuer":"%s/application/o/crystal-bridge/","authorization_endpoint":"%s/application/o/authorize/","token_endpoint":"%s/application/o/token/","jwks_uri":"%s/application/o/crystal-bridge/jwks/","device_authorization_endpoint":"%s/application/o/device/"}' "$base" "$base" "$base" "$base" "$base"
elif [[ $* == *default-authentication-flow/ ]]; then
  printf 'api: { base: "%s://auth.test.invalid/" }' "${AUTH_FIXTURE_LOGIN_SCHEME:-https}"
elif [[ $* == *authentication ]]; then
  printf '{"authentication":{"mode":"%s","issuer":"%s","client_id":"%s","audience":"%s"},"pairing":{"mode":"%s"}}' "$EXPECT_MODE" "${BRIDGE_OIDC_ISSUER:-}" "${BRIDGE_OIDC_CLIENT_ID:-}" "${BRIDGE_OIDC_AUDIENCE:-}" "$EXPECT_PAIRING"
fi
CURL
chmod +x "$tmp/aws" "$tmp/curl"
export EXPECT_MODE=oidc EXPECT_PAIRING=disabled BRIDGE_AUTH_MODE=oidc BRIDGE_PAIRING_MODE=disabled BRIDGE_OIDC_ISSUER=https://auth.example.invalid/application/o/bridge/ BRIDGE_OIDC_CLIENT_ID=bridge BRIDGE_OIDC_AUDIENCE=bridge
for path in bridge-elixir/deploy/aws-ec2 deploy/aws-ec2; do
  "$root/$path/tests/smoke_secure.sh" >"$tmp/result" 2>&1 || { cat "$tmp/result" >&2; exit 1; }
  ! grep -q 'private-.*-fixture' "$tmp/result" || exit 1
  grep -q 'cloudformation deploy .*BridgeAuthMode=oidc BridgePairingMode=disabled' "$AWS_TRACE"
  grep -q 'codebuild start-build' "$AWS_TRACE"
  grep -q 'cloudformation delete-stack' "$AWS_TRACE"
  : >"$AWS_TRACE"
done
fargate="$root/bridge-elixir/deploy/aws-fargate"
export BRIDGE_IMAGE_URI=fixture:current BRIDGE_DOCKER_PLATFORM=linux/amd64 BRIDGE_FARGATE_CPU_ARCHITECTURE=X86_64
if "$fargate/up.sh" --profile public-task >/dev/null 2>&1; then exit 1; fi
[[ ! -s $AWS_TRACE ]]
export BRIDGE_AUTH_MODE=static_server_token BRIDGE_PAIRING_MODE=required EXPECT_MODE=static_server_token EXPECT_PAIRING=required
if "$fargate/start.sh" --profile secure >/dev/null 2>&1; then exit 1; fi
[[ ! -s $AWS_TRACE ]]
export BRIDGE_SERVER_TOKEN_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:123456789012:secret:fixture-123456
"$fargate/up.sh" --profile secure --json >"$tmp/result"
unset BRIDGE_AUTH_MODE BRIDGE_PAIRING_MODE BRIDGE_SERVER_TOKEN_SECRET_ARN
"$fargate/start.sh" --profile secure --json >>"$tmp/result"
[[ $(grep -c 'cloudformation deploy .*BridgeAuthMode=static_server_token BridgePairingMode=required BridgeServerTokenSecretArn=arn:' "$AWS_TRACE") == 2 ]]
! grep -q 'private-.*-fixture' "$tmp/result" || exit 1
: >"$AWS_TRACE"
auth="$root/bridge-elixir/deploy/authentik/aws/deploy.sh"
if ALLOW_AWS_DEPLOY=0 RUN_AWS_BRIDGE_TESTS=0 "$auth" up --stack-name auth-fixture >/dev/null 2>&1; then exit 1; fi
[[ ! -s $AWS_TRACE ]]
"$auth" up --stack-name auth-fixture >"$tmp/result"
grep -q 'cloudformation deploy --stack-name auth-fixture-authentik' "$AWS_TRACE"
grep -q 'SourceKey=auth-fixture/authentik-source.tar.gz' "$AWS_TRACE"
grep -q 'OriginPrefixListId=pl-123' "$AWS_TRACE"
grep -q 'describe-instance-type-offerings .*instance-type,Values=t3.medium' "$AWS_TRACE"
grep -q 'deploy --stack-name auth-fixture-authentik .*HostAvailabilityZone=eu-west-1b' "$AWS_TRACE"
if FIXTURE_OFFERING=None "$auth" up --stack-name no-capacity >/dev/null 2>&1; then exit 1; fi
! grep -q 'deploy --stack-name no-capacity' "$AWS_TRACE" || exit 1
FIXTURE_EXISTING_ZONE=None "$auth" up --stack-name legacy >"$tmp/result"
grep -q 'deploy --stack-name legacy-authentik .*HostAvailabilityZone= ' "$AWS_TRACE"
FIXTURE_EXISTING_ZONE=eu-west-1c "$auth" up --stack-name current >"$tmp/result"
grep -q 'deploy --stack-name current-authentik .*HostAvailabilityZone=eu-west-1c' "$AWS_TRACE"
! grep -q 'private-.*-fixture' "$tmp/result" || exit 1
if AUTH_FIXTURE_SCHEME=http "$auth" up --stack-name auth-fixture >"$tmp/not-ready" 2>&1; then exit 1; fi
! grep -q '^AuthentikUrl=' "$tmp/not-ready"
if AUTH_FIXTURE_LOGIN_SCHEME=http "$auth" up --stack-name auth-fixture >"$tmp/not-ready" 2>&1; then exit 1; fi
! grep -q '^AuthentikUrl=' "$tmp/not-ready"
"$auth" admin-password --stack-name auth-fixture >"$tmp/explicit-secret" 2>/dev/null
grep -q '^private-admin-fixture$' "$tmp/explicit-secret"
"$auth" down --stack-name auth-fixture
grep -q 'cloudformation delete-stack --stack-name auth-fixture-authentik' "$AWS_TRACE"
: >"$AWS_TRACE"
single="$root/bridge-elixir/deploy/aws-ec2-single-host/deploy.sh"
export BRIDGE_SINGLE_HOST_STATE_DIR="$tmp/single-host" EXPECT_MODE=oidc EXPECT_PAIRING=disabled
if ALLOW_AWS_DEPLOY=0 RUN_AWS_BRIDGE_TESTS=0 "$single" up --stack-name single-fixture >/dev/null 2>&1; then exit 1; fi
[[ ! -s $AWS_TRACE ]]
"$single" build --stack-name single-fixture >"$tmp/result"
AUTH_FIXTURE_NOT_READY_FILE="$tmp/issuer-not-ready" "$single" up --stack-name single-fixture --json >>"$tmp/result"
grep -q 'cloudformation deploy --stack-name single-fixture-single-host .*InstanceType=t3.small' "$AWS_TRACE"
grep -q 'deploy --stack-name single-fixture-single-host .*HostAvailabilityZone=eu-west-1b' "$AWS_TRACE"
grep -q 'describe-instance-type-offerings .*instance-type,Values=t3.small' "$AWS_TRACE"
grep -q 'BridgeImageUri=.*@sha256:' "$AWS_TRACE"
"$single" up --stack-name single-fixture --instance-type t3.medium --json >>"$tmp/result"
grep -q 'cloudformation deploy --stack-name single-fixture-single-host .*InstanceType=t3.medium' "$AWS_TRACE"
! grep -q 'private-.*-fixture' "$tmp/result" || exit 1
"$single" down --stack-name single-fixture
grep -q 'cloudformation delete-stack --stack-name single-fixture-single-host' "$AWS_TRACE"
echo 'EC2/combined, Fargate policy/restart and Authentik host lifecycle/secret-output contracts passed.'
python3 - "$root" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
for folder in ('deploy/aws-ec2', 'bridge-elixir/deploy/aws-ec2', 'bridge-elixir/deploy/aws-fargate'):
    origin = (root / folder / 'secure-origin.yaml').read_text()
    edge = (root / folder / 'secure-edge.yaml').read_text().split('  OrchestratorDistribution:')[0]
    for name in ('BRIDGE_AUTH_MODE', 'BRIDGE_PAIRING_MODE', 'BRIDGE_SERVER_TOKEN', 'BRIDGE_OIDC_ISSUER', 'BRIDGE_OIDC_CLIENT_ID', 'BRIDGE_OIDC_AUDIENCE'):
        assert name in origin, (folder, name)
    assert 'SourcePrefixListId: !Ref BridgeOriginPrefixListId' in origin
    assert 'CachePolicyId: 4135ea2d-6df8-44a3-9df3-4b5a84be39ad' in edge
    assert 'OriginRequestPolicyId: 216adef6-5c7f-47e4-b989-5492eafa07d3' in edge
    assert 'ViewerProtocolPolicy: https-only' in edge
    assert 'Cookie:\n    Type: String\n    NoEcho: true' in origin
    assert 'BridgeTokenSecret:\n    Type: String\n    NoEcho: true' in origin
    assert 'Secret' not in origin.split('\nOutputs:')[1]
    assert '${BridgeTokenSecret}' not in origin and '${Cookie}' not in origin
PY

# A stop/start keeps StackName but creates a new VPC. The ECS discovery
# query must follow that origin, even when the previous name is still cached.
python3 - "$root/bridge-elixir/deploy/aws-fargate/secure-origin.yaml" <<'PY'
import re
import sys
from pathlib import Path

template = Path(sys.argv[1]).read_text()
namespace = template.split('  PrivateDnsNamespace:\n')[1].split('  DiscoveryService:\n')[0]
dns = template.split('- Name: BRIDGE_CLUSTER_DNS_NAME\n')[1].split('\n')[0]
name = re.search(r"Name: !Sub '([^']+)'", namespace)[1]
query = re.search(r"Value: !Sub '([^']+)'", dns)[1]
assert '${Vpc}' in name, 'Cloud Map name must change with a replacement VPC'
assert query == 'bridge.' + name, 'ECS cluster lookup must match the private namespace'
PY
