#!/usr/bin/env bash

# Publishes a verified release of Crystal Lattice Manage, or the Windows
# installers of the command-line tool, to the shared download domain.
#
# The release is what build.py left in build/release/<version>/; every file
# is checked against its manifest by plan_release.py before anything is sent.
# A file that is already published under the same name is never overwritten:
# a version is immutable on the download domain.
#
# Publishing from the machine that built (this script) and publishing from
# GitHub Actions (the role deploy/aws-cli-downloads/github-oidc-role.yaml)
# write the same files to the same place; see README.md.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# shellcheck source=deploy/aws-cli-downloads/lib/common.sh
source "$REPO_ROOT/deploy/aws-cli-downloads/lib/common.sh"

RELEASE_DIR=""
VERSION=""
KIND="manage"
SOURCE_COMMIT=""
ALLOW_UNSIGNED=0
DRY_RUN=0
REQUIRE_TARGETS=""
BUCKET=""
PREFIX=""
BASE_URL=""
DISTRIBUTION_ID=""

usage() {
  cat <<'USAGE'
Publish a verified release of Crystal Lattice Manage, or the Windows
installers of the command-line tool, to the shared download domain.

Usage:
  ALLOW_AWS_DEPLOY=1 deploy/aws-manage-downloads/publish-assets.sh [options]

Options:
  --release-dir DIR           build/release/<version>, as build.py left it.
  --version VERSION           The version, for example 0.2.5.
  --kind manage|cli           manage: the application's forms app and
                              app-with-cli. cli: the tool's Windows installers
                              (the form cli). Default: manage.
  --source-commit SHA         The commit the release was built from; written
                              into the metadata.
  --profile test|prod         Names the stack whose bucket, distribution and
                              prefixes are used. Default: test.
  --bucket BUCKET             Instead of the profile's.
  --prefix PREFIX             Instead of the profile's.
  --base-url URL              Instead of the profile's.
  --distribution-id ID        Instead of the profile's.
  --region REGION             AWS region. Default: AWS_REGION or us-east-1.
  --require-targets A,B       Fail unless each of these targets is there.
  --allow-unsigned            Publish a release that is not signed; the
                              metadata says so.
  --dry-run                   Verify, stage and print the commands; send nothing.
  --help, -h                  Show this help.
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --release-dir) RELEASE_DIR="$2"; shift 2 ;;
    --version) VERSION="$2"; shift 2 ;;
    --kind) KIND="$2"; shift 2 ;;
    --source-commit) SOURCE_COMMIT="$2"; shift 2 ;;
    --profile) PROFILE="$2"; shift 2 ;;
    --bucket) BUCKET="$2"; shift 2 ;;
    --prefix) PREFIX="$2"; shift 2 ;;
    --base-url) BASE_URL="$2"; shift 2 ;;
    --distribution-id) DISTRIBUTION_ID="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --require-targets) REQUIRE_TARGETS="$2"; shift 2 ;;
    --allow-unsigned) ALLOW_UNSIGNED=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[ -n "$RELEASE_DIR" ] || { echo "--release-dir is required" >&2; exit 2; }
[ -n "$VERSION" ] || { echo "--version is required" >&2; exit 2; }
case "$KIND" in
  manage|cli) ;;
  *) echo "--kind is manage or cli, not $KIND" >&2; exit 2 ;;
esac
if [ "$DRY_RUN" -eq 0 ]; then
  require_aws_deploy_enabled
fi

apply_profile_defaults
RELEASE_DIR="$(cd "$RELEASE_DIR" && pwd)"

# What the profile's stack names, where it is not given.
stack_value() {
  local key="$1" fallback="$2" value
  value="$(stack_output "$key")"
  [ -n "$value" ] && [ "$value" != "None" ] || value="$fallback"
  printf '%s\n' "$value"
}
if [ -z "$BUCKET" ]; then
  BUCKET="$(stack_value DownloadsBucket "")"
  [ -n "$BUCKET" ] || { echo "The stack $STACK_NAME does not exist or names no bucket; run deploy/aws-cli-downloads/up.sh --profile $PROFILE first, or give --bucket." >&2; exit 1; }
fi
if [ -z "$DISTRIBUTION_ID" ]; then
  DISTRIBUTION_ID="$(stack_value DownloadsCloudFrontDistributionId "")"
  [ -n "$DISTRIBUTION_ID" ] || { echo "The stack $STACK_NAME names no distribution; give --distribution-id." >&2; exit 1; }
fi
if [ -z "$PREFIX" ]; then
  if [ "$KIND" = "manage" ]; then
    PREFIX="$(stack_value ManageDownloadsPrefix "$MANAGE_DOWNLOAD_PREFIX")"
  else
    PREFIX="$(stack_value DownloadsPrefix "$DOWNLOAD_PREFIX")"
  fi
fi
if [ -z "$BASE_URL" ]; then
  if [ "$KIND" = "manage" ]; then
    BASE_URL="$(stack_value ManageDownloadsBaseUrl "https://$DOWNLOAD_DOMAIN/$PREFIX")"
  else
    BASE_URL="$(stack_value DownloadsBaseUrl "https://$DOWNLOAD_DOMAIN/$PREFIX")"
  fi
fi
if [ -z "$REQUIRE_TARGETS" ]; then
  if [ "$KIND" = "manage" ]; then
    REQUIRE_TARGETS="macos,windows-arm64,windows-amd64,linux-arm64,linux-amd64"
  else
    REQUIRE_TARGETS="windows-arm64,windows-amd64"
  fi
fi

staging="$(mktemp -d)"
trap 'rm -rf "$staging"' EXIT
plan="$staging/plan.json"

planner_options=(
  --release-dir "$RELEASE_DIR"
  --version "$VERSION"
  --kind "$KIND"
  --staging "$staging/publish"
  --base-url "$BASE_URL"
  --require-targets "$REQUIRE_TARGETS"
)
[ -n "$SOURCE_COMMIT" ] && planner_options+=(--source-commit "$SOURCE_COMMIT")
[ "$ALLOW_UNSIGNED" -eq 1 ] && planner_options+=(--allow-unsigned)

log_set_step_total 4
log_step "Verifying the release against its manifests"
python3 "$SCRIPT_DIR/plan_release.py" "${planner_options[@]}" >"$plan"

python3 - "$plan" <<'PY'
import json, sys
plan = json.load(open(sys.argv[1], encoding="utf-8"))
for entry in plan["files"]:
    if entry.get("sha256"):
        print(f"      {entry['name']}  ({entry['bytes']:,} bytes, {entry['sha256'][:12]})")
for entry in plan["indexes"]:
    print(f"      {entry['name']}  (index)")
if plan["unsigned"]:
    print("      not signed: " + "; ".join(plan["unsigned"]))
PY

# The plan's entries as "name<TAB>source": the files, the indexes, or all.
plan_entries() {
  python3 - "$plan" "$1" <<'PY'
import json, sys
plan = json.load(open(sys.argv[1], encoding="utf-8"))
groups = {"files": [plan["files"]], "indexes": [plan["indexes"]],
          "all": [plan["files"], plan["indexes"]]}[sys.argv[2]]
for group in groups:
    for entry in group:
        print(f"{entry['name']}\t{entry['source']}")
PY
}

run_or_print() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'DRY RUN:'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

log_step "Checking that nothing of this version is published yet"
names=()
while IFS=$'\t' read -r name source; do
  names+=("$name")
done < <(plan_entries all)
if [ "$DRY_RUN" -eq 0 ]; then
  for name in "${names[@]}"; do
    error_file="$(mktemp)"
    if aws --region "$REGION" s3api head-object \
      --bucket "$BUCKET" --key "${PREFIX}/${name}" >/dev/null 2>"$error_file"; then
      rm -f "$error_file"
      echo "Refusing to overwrite a published object: ${PREFIX}/${name}" >&2
      echo "A version is immutable on the download domain; publish under another version." >&2
      exit 1
    elif ! grep -Eq '(404|Not Found)' "$error_file"; then
      cat "$error_file" >&2
      rm -f "$error_file"
      exit 1
    fi
    rm -f "$error_file"
  done
fi

log_step "Uploading the files, the indexes last"
upload() {
  local source="$1" name="$2"
  run_or_print aws --region "$REGION" s3 cp "$source" \
    "s3://${BUCKET}/${PREFIX}/${name}" \
    --content-type "$(content_type_for_path "$name")" \
    --cache-control "$(cache_control_for_path "$name")" \
    --only-show-errors
}
while IFS=$'\t' read -r name source; do
  upload "$source" "$name"
done < <(plan_entries files)
while IFS=$'\t' read -r name source; do
  upload "$source" "$name"
done < <(plan_entries indexes)

log_step "Invalidating the download domain's cache"
paths=()
for name in "${names[@]}"; do
  paths+=("/${PREFIX}/${name}")
done
if [ "$DRY_RUN" -eq 1 ]; then
  run_or_print aws --region "$REGION" cloudfront create-invalidation \
    --distribution-id "$DISTRIBUTION_ID" --paths "${paths[@]}"
else
  invalidate_download_paths "$DISTRIBUTION_ID" "${paths[@]}"
fi

echo
if [ "$DRY_RUN" -eq 1 ]; then
  echo "Dry run: nothing was sent. The files would be at $BASE_URL/"
else
  echo "Published ${KIND} ${VERSION}:"
  if [ "$KIND" = "manage" ]; then
    echo "  index:  $BASE_URL/latest.json"
  fi
  plan_entries files | cut -f1 | while read -r name; do
    echo "  $BASE_URL/$name"
  done
  echo "Check it from outside with deploy/aws-manage-downloads/smoke.sh --profile $PROFILE --version $VERSION --kind $KIND"
fi
