#!/usr/bin/env bash

set -euo pipefail

CLI_DOWNLOADS_DIR="${CLI_DOWNLOADS_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
REPO_ROOT="${REPO_ROOT:-$(cd "$CLI_DOWNLOADS_DIR/../.." && pwd)}"
TEMPLATE_FILE="$CLI_DOWNLOADS_DIR/downloads.yaml"

PROFILE="test"
REGION="${AWS_REGION:-us-east-1}"
STACK_NAME=""
HOSTED_ZONE_NAME=""
HOSTED_ZONE_ID=""
DOWNLOAD_DOMAIN=""
BUCKET_NAME_PREFIX=""
DOWNLOAD_PREFIX="crystal-lattice-cli"
DESKTOP_DOWNLOAD_PREFIX="crystal-lattice-desktop"
MANAGE_DOWNLOAD_PREFIX="crystal-lattice-manage"
JSON_OUTPUT=0

LOG_STEP_TOTAL=0
LOG_STEP_INDEX=0

# Set the total number of steps before the first log_step call so progress
# headers can show [n/total].
log_set_step_total() {
  LOG_STEP_TOTAL="$1"
}

# Print a numbered progress header for one phase of a script run.
log_step() {
  LOG_STEP_INDEX=$((LOG_STEP_INDEX + 1))
  if [ "$LOG_STEP_TOTAL" -gt 0 ]; then
    printf '[%d/%d] %s\n' "$LOG_STEP_INDEX" "$LOG_STEP_TOTAL" "$1"
  else
    printf '[%d] %s\n' "$LOG_STEP_INDEX" "$1"
  fi
}

# Print an indented detail line under the most recent log_step header.
log_detail() {
  printf '      %s\n' "$1"
}

usage_common() {
  cat <<'USAGE'
Common options:
  --profile test|prod
  --stack-name NAME
  --region REGION
  --hosted-zone-name NAME
  --hosted-zone-id ID
  --download-domain DOMAIN
  --bucket-name-prefix PREFIX
  --prefix PREFIX
  --desktop-prefix PREFIX
  --json

Defaults:
  test stack:          crystal-lattice-cli-downloads-test
  test hosted zone:    dynamicprogrammingsolutions.com
  test domain:         download.crystallattice.dev.dynamicprogrammingsolutions.com
  test bucket prefix:  crystal-lattice-cli-downloads-test

  prod stack:          crystal-lattice-cli-downloads-prod
  prod hosted zone:    crystallattice.dev
  prod domain:         download.crystallattice.dev
  prod bucket prefix:  crystal-lattice-cli-downloads-prod

  region:              us-east-1
  prefix:              crystal-lattice-cli
  desktop prefix:      crystal-lattice-desktop
USAGE
}

parse_common_args() {
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --profile) PROFILE="$2"; shift 2 ;;
      --stack-name) STACK_NAME="$2"; shift 2 ;;
      --region) REGION="$2"; shift 2 ;;
      --hosted-zone-name) HOSTED_ZONE_NAME="$2"; shift 2 ;;
      --hosted-zone-id) HOSTED_ZONE_ID="$2"; shift 2 ;;
      --download-domain) DOWNLOAD_DOMAIN="$2"; shift 2 ;;
      --bucket-name-prefix) BUCKET_NAME_PREFIX="$2"; shift 2 ;;
      --prefix) DOWNLOAD_PREFIX="$2"; shift 2 ;;
      --desktop-prefix) DESKTOP_DOWNLOAD_PREFIX="$2"; shift 2 ;;
      --manage-prefix) MANAGE_DOWNLOAD_PREFIX="$2"; shift 2 ;;
      --json) JSON_OUTPUT=1; shift ;;
      --help|-h) usage_common; exit 0 ;;
      *) echo "Unknown option: $1" >&2; usage_common >&2; exit 2 ;;
    esac
  done
  apply_profile_defaults
}

apply_profile_defaults() {
  case "$PROFILE" in
    prod)
      STACK_NAME="${STACK_NAME:-crystal-lattice-cli-downloads-prod}"
      HOSTED_ZONE_NAME="${HOSTED_ZONE_NAME:-crystallattice.dev}"
      DOWNLOAD_DOMAIN="${DOWNLOAD_DOMAIN:-download.crystallattice.dev}"
      BUCKET_NAME_PREFIX="${BUCKET_NAME_PREFIX:-crystal-lattice-cli-downloads-prod}"
      ;;
    test)
      STACK_NAME="${STACK_NAME:-crystal-lattice-cli-downloads-test}"
      HOSTED_ZONE_NAME="${HOSTED_ZONE_NAME:-dynamicprogrammingsolutions.com}"
      DOWNLOAD_DOMAIN="${DOWNLOAD_DOMAIN:-download.crystallattice.dev.dynamicprogrammingsolutions.com}"
      BUCKET_NAME_PREFIX="${BUCKET_NAME_PREFIX:-crystal-lattice-cli-downloads-test}"
      ;;
    *)
      echo "Unsupported profile: $PROFILE" >&2
      exit 2
      ;;
  esac
}

require_aws_deploy_enabled() {
  if [ "${ALLOW_AWS_DEPLOY:-}" != "1" ]; then
    echo "Set ALLOW_AWS_DEPLOY=1 to create, update, sync, or delete AWS resources." >&2
    exit 2
  fi
}

aws_out() {
  aws --region "$REGION" "$@"
}

find_hosted_zone_id() {
  if [ -n "$HOSTED_ZONE_ID" ]; then
    HOSTED_ZONE_ID="${HOSTED_ZONE_ID#/hostedzone/}"
    return
  fi

  local zone_name="$HOSTED_ZONE_NAME"
  case "$zone_name" in
    *.) ;;
    *) zone_name="${zone_name}." ;;
  esac

  HOSTED_ZONE_ID="$(
    aws_out route53 list-hosted-zones-by-name \
      --dns-name "$zone_name" \
      --query "HostedZones[?Name=='${zone_name}' && Config.PrivateZone==\`false\`].Id | [0]" \
      --output text
  )"
  HOSTED_ZONE_ID="${HOSTED_ZONE_ID#/hostedzone/}"

  if [ -z "$HOSTED_ZONE_ID" ] || [ "$HOSTED_ZONE_ID" = "None" ]; then
    echo "Could not find public Route 53 hosted zone for $HOSTED_ZONE_NAME" >&2
    exit 1
  fi
}

stack_exists() {
  aws_out cloudformation describe-stacks --stack-name "$STACK_NAME" >/dev/null 2>&1
}

stack_output() {
  local key="$1"
  aws_out cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query "Stacks[0].Outputs[?OutputKey=='$key'].OutputValue | [0]" \
    --output text
}

downloads_base_url() {
  stack_output DownloadsBaseUrl
}

# The release the commit declares, in the spelling of files and names
# (X.Y.Z-N): the version and build of [tool.crystal-lattice], spelled by the
# application's release module. [project] version carries Python's spelling
# (X.Y.Z.postN), which names no file.
read_project_version() {
  python - "$CLI_DOWNLOADS_DIR/../../application/python/scripts" \
    "$REPO_ROOT/application/python/pyproject.toml" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from release_base import file_version, stored_version
print(file_version(stored_version(Path(sys.argv[2]).read_text(encoding="utf-8"))))
PY
}

normalize_version_tag() {
  case "$1" in
    crystal-lattice-cli-v*) printf '%s\n' "$1" ;;
    v*) printf 'crystal-lattice-cli-%s\n' "$1" ;;
    *) printf 'crystal-lattice-cli-v%s\n' "$1" ;;
  esac
}

archive_names_for_version() {
  local version="$1"
  cat <<EOF
crystal-lattice-python-runtime-v${version}-darwin-amd64.tar.gz
crystal-lattice-python-runtime-v${version}-darwin-arm64.tar.gz
crystal-lattice-python-runtime-v${version}-linux-amd64.tar.gz
crystal-lattice-python-runtime-v${version}-linux-arm64.tar.gz
crystal-lattice-python-runtime-v${version}-windows-amd64.zip
crystal-lattice-python-runtime-v${version}-windows-arm64.zip
EOF
}

# The Windows installers of a version (setup.exe: the archive and
# install.ps1 as one program), built with its archives on the Windows hosts
# that built them, from 0.2.8.
installer_names_for_version() {
  local version="$1"
  cat <<EOF
crystal-lattice-cli-v${version}-windows-arm64-setup.exe
crystal-lattice-cli-v${version}-windows-x64-setup.exe
EOF
}

# What the publication of a version puts on the domain: the archives and
# the installers. `latest.txt` names the archives only, so making a version
# current again reads the archives only.
release_names_for_version() {
  archive_names_for_version "$1"
  installer_names_for_version "$1"
}

content_type_for_path() {
  case "$1" in
    *.dmg) printf '%s\n' "application/x-apple-diskimage" ;;
    *.exe) printf '%s\n' "application/vnd.microsoft.portable-executable" ;;
    *.deb) printf '%s\n' "application/vnd.debian.binary-package" ;;
    *.AppImage) printf '%s\n' "application/octet-stream" ;;
    *.json) printf '%s\n' "application/json; charset=utf-8" ;;
    *.sha256) printf '%s\n' "text/plain; charset=utf-8" ;;
    *.zip) printf '%s\n' "application/zip" ;;
    *.tar.gz) printf '%s\n' "application/gzip" ;;
    *.sh) printf '%s\n' "text/x-shellscript; charset=utf-8" ;;
    *.ps1) printf '%s\n' "text/plain; charset=utf-8" ;;
    *.txt) printf '%s\n' "text/plain; charset=utf-8" ;;
    *.yaml) printf '%s\n' "text/yaml; charset=utf-8" ;;
    *) printf '%s\n' "application/octet-stream" ;;
  esac
}

cache_control_for_path() {
  case "$1" in
    *.zip|*.tar.gz|*.dmg|*.exe|*.deb|*.AppImage|*.sha256|*.json) printf '%s\n' "public, max-age=31536000, immutable" ;;
    install.sh|install.ps1|latest.txt|latest.json|website-release.yaml) printf '%s\n' "public, max-age=60" ;;
    *) printf '%s\n' "public, max-age=300" ;;
  esac
}

# Publish the document the website reads when it is built, under the prefix
# of "base_url" as website-release.yaml. Unlike a released file it is
# overwritten by every release, so it has no immutability rule; its cache
# lifetime is a minute, and the cache is invalidated anyway. The last line
# says whether the domain served these bytes before ("same") or not
# ("changed"): a caller that starts the website's deployment starts it only
# when something changed.
publish_website_release() {
  local bucket="$1" distribution_id="$2" base_url="$3" file="$4"
  local without_scheme="${base_url#*://}"
  local prefix="${without_scheme#*/}"
  [ "$prefix" != "$without_scheme" ] || prefix=""
  local key="website-release.yaml"
  [ -z "$prefix" ] || key="${prefix%/}/website-release.yaml"
  local before="" after
  before="$(curl -fsSL --max-time 30 "$base_url/website-release.yaml" 2>/dev/null \
    | shasum -a 256 | cut -d' ' -f1 || true)"
  after="$(shasum -a 256 "$file" | cut -d' ' -f1)"
  aws_out s3 cp "$file" "s3://$bucket/$key" \
    --content-type "$(content_type_for_path "$file")" \
    --cache-control "$(cache_control_for_path "$file")" >/dev/null
  invalidate_download_paths "$distribution_id" "/$key"
  log_detail "published: $base_url/website-release.yaml"
  if [ -n "$before" ] && [ "$before" = "$after" ]; then
    printf 'same\n'
  else
    printf 'changed\n'
  fi
}

invalidate_download_paths() {
  local distribution_id="$1"
  shift
  [ -n "$distribution_id" ] && [ "$distribution_id" != "None" ] || return 0
  [ "$#" -gt 0 ] || return 0
  aws_out cloudfront create-invalidation \
    --distribution-id "$distribution_id" \
    --paths "$@" >/dev/null
}

print_stack_outputs() {
  local bucket prefix base_url desktop_prefix desktop_base_url manage_prefix manage_base_url distribution cloudfront certificate hosted_zone domain
  bucket="$(stack_output DownloadsBucket)"
  prefix="$(stack_output DownloadsPrefix)"
  base_url="$(stack_output DownloadsBaseUrl)"
  desktop_prefix="$(stack_output DesktopDownloadsPrefix)"
  desktop_base_url="$(stack_output DesktopDownloadsBaseUrl)"
  manage_prefix="$(stack_output ManageDownloadsPrefix)"
  manage_base_url="$(stack_output ManageDownloadsBaseUrl)"
  # A stack that was not updated yet does not have the application's outputs.
  manage_prefix="${manage_prefix:-}"; [ "$manage_prefix" != "None" ] || manage_prefix=""
  manage_base_url="${manage_base_url:-}"; [ "$manage_base_url" != "None" ] || manage_base_url=""
  distribution="$(stack_output DownloadsCloudFrontDistributionId)"
  cloudfront="$(stack_output DownloadsCloudFrontDomainName)"
  certificate="$(stack_output CertificateArn)"
  hosted_zone="$(stack_output HostedZoneId)"
  domain="$(stack_output DownloadDomainName)"
  build_store_bucket="$(stack_output BuildStoreBucket)"
  # A stack that was not updated yet does not have the store.
  build_store_bucket="${build_store_bucket:-}"; [ "$build_store_bucket" != "None" ] || build_store_bucket=""

  if [ "$JSON_OUTPUT" -eq 1 ]; then
    printf '{"AWS_REGION":"%s","DOWNLOADS_BUCKET":"%s","DOWNLOADS_PREFIX":"%s","DOWNLOADS_BASE_URL":"%s","DESKTOP_DOWNLOADS_PREFIX":"%s","DESKTOP_DOWNLOADS_BASE_URL":"%s","MANAGE_DOWNLOADS_PREFIX":"%s","MANAGE_DOWNLOADS_BASE_URL":"%s","DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID":"%s","DOWNLOADS_CLOUDFRONT_DOMAIN":"%s","DOWNLOAD_DOMAIN":"%s","CERTIFICATE_ARN":"%s","HOSTED_ZONE_ID":"%s","BUILD_STORE_BUCKET":"%s"}\n' \
      "$REGION" "$bucket" "$prefix" "$base_url" "$desktop_prefix" "$desktop_base_url" "$manage_prefix" "$manage_base_url" "$distribution" "$cloudfront" "$domain" "$certificate" "$hosted_zone" "$build_store_bucket"
  else
    echo "AWS_REGION=$REGION"
    echo "DOWNLOADS_BUCKET=$bucket"
    echo "DOWNLOADS_PREFIX=$prefix"
    echo "DOWNLOADS_BASE_URL=$base_url"
    echo "DESKTOP_DOWNLOADS_PREFIX=$desktop_prefix"
    echo "DESKTOP_DOWNLOADS_BASE_URL=$desktop_base_url"
    echo "MANAGE_DOWNLOADS_PREFIX=$manage_prefix"
    echo "MANAGE_DOWNLOADS_BASE_URL=$manage_base_url"
    echo "DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID=$distribution"
    echo "DOWNLOADS_CLOUDFRONT_DOMAIN=$cloudfront"
    echo "DOWNLOAD_DOMAIN=$domain"
    echo "CERTIFICATE_ARN=$certificate"
    echo "HOSTED_ZONE_ID=$hosted_zone"
    echo "BUILD_STORE_BUCKET=$build_store_bucket"
  fi
}

# A version is immutable on the download domain: a file that is published
# under its name is never replaced. A publication that stopped halfway is
# repeated by comparing what is published with what would be sent.

digest_of() {
  shasum -a 256 "$1" | cut -d' ' -f1
}

# published_with_the_same_bytes <bucket> <key> <file>: whether the object at
# <key> holds exactly the bytes of <file>. The size is compared first; the
# digest only when the sizes agree, so that a repeated publication reads each
# object it already published once, at most.
published_with_the_same_bytes() {
  local bucket="$1" key="$2" file="$3" size published_size published_digest
  size="$(wc -c <"$file" | tr -d '[:space:]')"
  published_size="$(aws --region "$REGION" s3api head-object --bucket "$bucket" \
    --key "$key" --query ContentLength --output text 2>/dev/null | tr -d '[:space:]')" || return 1
  [ -n "$published_size" ] && [ "$published_size" = "$size" ] || return 1
  published_digest="$(aws --region "$REGION" s3 cp "s3://${bucket}/${key}" - 2>/dev/null \
    | shasum -a 256 | cut -d' ' -f1)"
  [ -n "$published_digest" ] && [ "$published_digest" = "$(digest_of "$file")" ]
}

refuse_other_bytes() {
  # refuse_other_bytes <key>: the publication stops here.
  echo "Refusing to overwrite a published object: $1" >&2
  echo "It is published with other bytes; a version is immutable on the download domain; publish under another version." >&2
  exit 1
}
