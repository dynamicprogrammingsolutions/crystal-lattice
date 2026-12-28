#!/usr/bin/env bash
#
# Publish the document the website reads when it is built: the release pages
# of a product, so that the website names what the download domain serves
# without a commit to the repository.
#
#   ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/publish-website-release.sh \
#     --bucket BUCKET --distribution-id DISTRIBUTION \
#     --base-url https://download.crystallattice.dev/crystal-lattice-cli \
#     landing_page/src/content/releases/cli.yaml
#
# The document is written under the base URL's prefix as website-release.yaml,
# where the website's build fetches it (landing_page/scripts/fetch-releases.mjs).
# The last line of the output is "changed" or "same".
#
# Common options:
#   --profile prod|test   Whose stack names the bucket (default: prod)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

require_aws_deploy_enabled

bucket=""
distribution_id=""
base_url=""
file=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --bucket) bucket="$2"; shift 2 ;;
    --distribution-id) distribution_id="$2"; shift 2 ;;
    --base-url) base_url="$2"; shift 2 ;;
    -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "Unknown option: $1" >&2; exit 2 ;;
    *) file="$1"; shift ;;
  esac
done
if [ -z "$bucket" ] || [ -z "$base_url" ] || [ -z "$file" ]; then
  echo "Usage: publish-website-release.sh --bucket B --distribution-id D --base-url URL FILE" >&2
  exit 2
fi
[ -f "$file" ] || { echo "No such file: $file" >&2; exit 2; }

log_set_step_total 1
log_step "Publishing the website's release document"
publish_website_release "$bucket" "$distribution_id" "$base_url" "$file"
