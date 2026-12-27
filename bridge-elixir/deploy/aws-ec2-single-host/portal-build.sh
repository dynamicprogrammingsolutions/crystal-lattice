#!/usr/bin/env bash
# Build the independent portal image off-host using the existing CodeBuild template.
set -euo pipefail
dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$dir/../aws-ec2/lib/common.sh"
export STATE_DIR="${BRIDGE_SINGLE_HOST_STATE_DIR:-$dir/.state}"
STACK_NAME=crystal-lattice-single-host
parse_common_args "$@"
require_aws_deploy_enabled
load_state
parse_common_args "$@"
assert_supported_profile
ensure_artifacts_available
root=$(git -C "$BRIDGE_DIR" rev-parse --show-toplevel)
revision=$(git -C "$root" rev-parse --verify "${BRIDGE_ADMIN_REVISION:-HEAD}^{commit}")
if ! git -C "$root" diff --quiet HEAD -- bridge-admin/backend bridge-admin/frontend bridge-admin/Dockerfile bridge-elixir/deploy/authentik/portal bridge-elixir/deploy/authentik/user_settings.py; then
  echo 'Commit portal application and profile changes before deployment.' >&2
  exit 2
fi
bundle=$(mktemp -t portal-source.XXXXXX)
trap 'rm -f "$bundle"' EXIT
key="$STACK_NAME/portal/$revision"
git -C "$root" archive --format=tar.gz "$revision:bridge-admin" -- Dockerfile .dockerignore \
  backend/config backend/lib backend/mix.exs backend/mix.lock frontend/index.html frontend/src \
  frontend/package.json frontend/package-lock.json frontend/tsconfig.json frontend/vite.config.ts > "$bundle"
aws_out s3 cp "$bundle" "s3://$SOURCE_BUCKET/$key/image.tar.gz" >/dev/null
profile="$revision:bridge-elixir/deploy/authentik"
files=(portal)
if git -C "$root" cat-file -e "$profile/user_settings.py" 2>/dev/null; then
  files+=(user_settings.py)
fi
git -C "$root" archive --format=tar.gz "$profile" -- "${files[@]}" > "$bundle"
aws_out s3 cp "$bundle" "s3://$SOURCE_BUCKET/$key/profile.tar.gz" >/dev/null
builder="$STACK_NAME-portal-builder"
deploy_stack "$builder" "$dir/../aws-ec2/builder.yaml" StackName="$STACK_NAME-portal" \
  SourceBucket="$SOURCE_BUCKET" SourceBundleKey="$key/image.tar.gz" \
  BridgeRepository="$BRIDGE_ECR_REPOSITORY" ImageTag="portal-$revision" DockerPlatform=linux/amd64
project=$(stack_output "$builder" BuildProjectName)
build=$(aws_out codebuild start-build --project-name "$project" --query build.id --output text)
for ((i=0;i<240;i++)); do
  status=$(aws_out codebuild batch-get-builds --ids "$build" --query 'builds[0].buildStatus' --output text)
  case "$status" in
    SUCCEEDED) printf 'PortalRevision=%s\n' "$revision"; exit 0 ;;
    IN_PROGRESS) sleep 15 ;;
    *) echo "Portal CodeBuild $build ended with $status" >&2; exit 1 ;;
  esac
done
echo 'Timed out waiting for portal build' >&2
exit 1
