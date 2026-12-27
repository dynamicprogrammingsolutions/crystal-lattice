#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
STATIC_SITES_DIR="$SCRIPT_DIR"
# shellcheck source=deploy/aws-static-sites/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

WEB_APP_DIST_DIR="$REPO_ROOT/web/crystal-lattice-web/dist"

usage() {
  cat <<'USAGE'
Sync the built web application to its AWS static hosting bucket.

Usage:
  ALLOW_AWS_DEPLOY=1 deploy/aws-static-sites/sync-app.sh [common options]

The build output must already exist:
  web/crystal-lattice-web/dist

Build it with `npm run web:build`, with VITE_BRIDGE_URL naming the bridge the
published application connects through. The landing and documentation sites
have their own command, sync.sh, and are not touched here.
USAGE
  usage_common
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --help|-h) usage; exit 0 ;;
    *) break ;;
  esac
done

parse_common_args "$@"
require_aws_deploy_enabled

if ! stack_exists; then
  echo "CloudFormation stack does not exist: $STACK_NAME" >&2
  exit 1
fi
if [ ! -d "$WEB_APP_DIST_DIR" ]; then
  echo "Missing web application build output: $WEB_APP_DIST_DIR" >&2
  echo "Run: npm run web:build" >&2
  exit 1
fi

app_bucket="$(stack_output AppBucket)"
app_distribution="$(stack_output AppCloudFrontDistributionId)"
if [ -z "$app_bucket" ] || [ "$app_bucket" = "None" ] || \
   [ -z "$app_distribution" ] || [ "$app_distribution" = "None" ]; then
  echo "The stack has no web application site yet. Update it first with up.sh." >&2
  exit 1
fi

aws_out s3 sync "$WEB_APP_DIST_DIR/" "s3://${app_bucket}/" --delete

# A sync guesses each type from the machine's own table. The application is
# one page with scripts, styles, and fonts, and a browser is told each one.
set_type() {
  local extension="$1" content_type="$2"
  find "$WEB_APP_DIST_DIR" -type f -name "*.${extension}" -print0 |
    while IFS= read -r -d '' file; do
      aws_out s3 cp "$file" "s3://${app_bucket}/${file#"$WEB_APP_DIST_DIR"/}" \
        --content-type "$content_type" \
        --metadata-directive REPLACE >/dev/null
    done
}
set_type html "text/html; charset=utf-8"
set_type js "text/javascript; charset=utf-8"
set_type css "text/css; charset=utf-8"
set_type json "application/json"
set_type svg "image/svg+xml"
set_type woff2 "font/woff2"
set_type woff "font/woff"
set_type wasm "application/wasm"

aws_out cloudfront create-invalidation \
  --distribution-id "$app_distribution" \
  --paths "/*" >/dev/null

print_stack_outputs
