#!/usr/bin/env bash

# Checks a published release from outside, the way a visitor's browser gets
# it: the index or the metadata file, then every file it names, by size and
# by digest. Nothing here needs AWS credentials.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# shellcheck source=deploy/aws-cli-downloads/lib/common.sh
source "$REPO_ROOT/deploy/aws-cli-downloads/lib/common.sh"

KIND="manage"
VERSION=""
BASE_URL=""
METADATA=""
QUICK=0

usage() {
  cat <<'USAGE'
Check a published release of Crystal Lattice Manage, or of the tool's Windows
installers, from the download domain.

Usage:
  deploy/aws-manage-downloads/smoke.sh [options]

Options:
  --base-url URL         The published prefix, for example
                         https://download.crystallattice.dev/crystal-lattice-manage
  --profile test|prod    Names the base URL instead of --base-url.
  --kind manage|cli      manage reads latest.json (default); cli reads
                         crystal-lattice-cli-v<version>-windows-installers.json.
  --version VERSION      The version the index must name.
  --metadata NAME        Read this file instead of the index.
  --quick                Sizes only; skip downloading the files.
  --help, -h             Show this help.
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --base-url) BASE_URL="$2"; shift 2 ;;
    --profile) PROFILE="$2"; shift 2 ;;
    --kind) KIND="$2"; shift 2 ;;
    --version) VERSION="$2"; shift 2 ;;
    --metadata) METADATA="$2"; shift 2 ;;
    --quick) QUICK=1; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

apply_profile_defaults
if [ -z "$BASE_URL" ]; then
  if [ "$KIND" = "manage" ]; then
    BASE_URL="${MANAGE_DOWNLOADS_BASE_URL:-https://$DOWNLOAD_DOMAIN/$MANAGE_DOWNLOAD_PREFIX}"
  else
    BASE_URL="${DOWNLOADS_BASE_URL:-https://$DOWNLOAD_DOMAIN/$DOWNLOAD_PREFIX}"
  fi
fi
BASE_URL="${BASE_URL%/}"

[ -n "$METADATA" ] || METADATA="latest.json"
if [ "$KIND" = "cli" ]; then
  [ -n "$METADATA" ] && [ "$METADATA" != "latest.json" ] || {
    [ -n "$VERSION" ] || { echo "--version is required for the tool's installers" >&2; exit 2; }
    METADATA="crystal-lattice-cli-v${VERSION}-windows-installers.json"
  }
fi

log_set_step_total 3
log_step "Reading $METADATA"
# The document goes to a file: the Python programs below are fed through
# their standard input.
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
document="$work/document.json"
curl -fsSL --max-time 60 "$BASE_URL/$METADATA" -o "$document"
python3 -c 'import json, sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$document"

check() {
  local label="$1"
  shift
  if "$@"; then
    return 0
  fi
  echo "FAIL: $label" >&2
  return 1
}

log_step "Checking what the index says"
VERSION="$VERSION" KIND="$KIND" python3 - "$document" <<'PY'
import json, os, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
version = os.environ["VERSION"]
if version and document.get("version") != version:
    sys.exit(f"The index names version {document.get('version')}, not {version}")
if not document.get("files"):
    sys.exit("The index names no files")
for entry in document["files"]:
    print(f"      {entry['name']}  ({entry['bytes']:,} bytes)")
PY

log_step "Checking every file by size$( [ "$QUICK" -eq 1 ] && printf ' only' )"
QUICK="$QUICK" python3 - "$document" "$BASE_URL" <<'PY'
import hashlib, json, os, subprocess, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
base_url = sys.argv[2]
quick = os.environ["QUICK"] == "1"
failures = 0
for entry in document["files"]:
    name = entry["name"]
    url = f"{base_url}/{name}"
    if quick:
        head = subprocess.run(
            ["curl", "-fsSI", "--max-time", "60", url], capture_output=True, text=True
        )
        sizes = [line.split(":", 1)[1].strip() for line in head.stdout.splitlines()
                 if line.lower().startswith("content-length")]
        if head.returncode != 0 or not sizes or int(sizes[0]) != entry["bytes"]:
            print(f"FAIL: {name}: size {sizes[:1] or 'unknown'}, the index says {entry['bytes']}")
            failures += 1
        else:
            print(f"      {name}: {entry['bytes']:,} bytes")
        continue
    digest = hashlib.sha256()
    with subprocess.Popen(["curl", "-fsSL", "--max-time", "1800", url], stdout=subprocess.PIPE) as download:
        for block in iter(lambda: download.stdout.read(1024 * 1024), b""):
            digest.update(block)
        download.stdout.close()
        if download.wait() != 0:
            print(f"FAIL: {name}: could not be downloaded")
            failures += 1
            continue
    if digest.hexdigest() != entry["sha256"]:
        print(f"FAIL: {name}: digest {digest.hexdigest()[:12]}, the index says {entry['sha256'][:12]}")
        failures += 1
    else:
        print(f"      {name}: {entry['bytes']:,} bytes, digest matches")
    sidecar = subprocess.run(["curl", "-fsSL", "--max-time", "60", f"{url}.sha256"],
                             capture_output=True, text=True)
    if sidecar.returncode != 0 or not sidecar.stdout.startswith(entry["sha256"]):
        print(f"FAIL: {name}.sha256 does not carry the file's digest")
        failures += 1
sys.exit(1 if failures else 0)
PY

echo
echo "The release answers as its index says: $BASE_URL/$METADATA"
