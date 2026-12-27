#!/usr/bin/env bash

# The publisher, answered without AWS: a made-up release directory, a made-up
# aws, and what the scripts must say. Nothing here reaches the network.
#
#   deploy/aws-manage-downloads/tests/offline.sh

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUBLISHER="$(cd "$HERE/.." && pwd)"
ROOT="$(cd "$PUBLISHER/../.." && pwd)"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/bin" "$work/release" "$work/home"
export HOME="$work/home"
export AWS_REGION="us-east-1"
export AWS_PAGER=""

# The made-up aws: the outputs of a stack that "exists", objects that exist
# when a file says so (with the bytes a test put under $FAKE_STORE), and a
# log of what would have been sent.
cat >"$work/bin/aws" <<'AWS'
#!/usr/bin/env bash
set -uo pipefail
args=("$@")
command=""
for arg in "${args[@]}"; do
  case "$arg" in
    describe-stacks|head-object|cp|create-invalidation) command="$arg" ;;
  esac
done
case "$command" in
  describe-stacks)
    key=""
    for arg in "${args[@]}"; do
      case "$arg" in
        *OutputKey==*) key="$(printf '%s' "$arg" | sed -n "s/.*OutputKey=='\([^']*\)'.*/\1/p")" ;;
      esac
    done
    stack=""
    for ((i = 0; i < ${#args[@]}; i++)); do
      [ "${args[$i]}" = "--stack-name" ] && stack="${args[$((i + 1))]}"
    done
    echo "$stack" >>"$FAKE_LOG"
    value="$(grep "^$key=" "$FAKE_OUTPUTS" 2>/dev/null | head -1 | cut -d= -f2-)"
    [ -n "$value" ] && printf '%s\n' "$value" || printf 'None\n'
    ;;
  head-object)
    object=""
    for ((i = 0; i < ${#args[@]}; i++)); do
      [ "${args[$i]}" = "--key" ] && object="${args[$((i + 1))]}"
    done
    if grep -qxF "$object" "$FAKE_EXISTING" 2>/dev/null; then
      # The size of the stored bytes, when a test put them there.
      case " ${args[*]} " in
        *" --query ContentLength "*)
          [ -f "$FAKE_STORE/$object" ] && printf '%s\n' "$(wc -c <"$FAKE_STORE/$object" | tr -d '[:space:]')"
          ;;
      esac
      exit 0
    fi
    echo "An error occurred (404) when calling the HeadObject operation: Not Found" >&2
    exit 254
    ;;
  cp)
    destination="${args[*]}"
    for arg in "${args[@]}"; do case "$arg" in s3://*) destination="$arg" ;; esac; done
    if [ "${args[$((${#args[@]} - 1))]}" = "-" ]; then
      # A read of a stored object: its bytes, and a line of its own.
      echo "fetch ${destination#s3://fake-bucket/}" >>"$FAKE_LOG"
      cat "$FAKE_STORE/${destination#s3://fake-bucket/}" 2>/dev/null
      exit 0
    fi
    echo "cp ${destination#s3://fake-bucket/}" >>"$FAKE_LOG"
    # A copy inside the bucket says where it comes from.
    source=""
    for arg in "${args[@]}"; do case "$arg" in s3://*) [ "$arg" != "$destination" ] && source="$arg" ;; esac; done
    if [ -n "$source" ]; then
      echo "copy ${source#s3://fake-bucket/} -> ${destination#s3://fake-bucket/}" >>"$FAKE_LOG"
    fi
    exit 0
    ;;
  create-invalidation)
    echo "invalidation $*" >>"$FAKE_LOG"
    ;;
  *)
    echo "the made-up aws does not know: $*" >&2
    exit 1
    ;;
esac
AWS
chmod +x "$work/bin/aws"
export PATH="$work/bin:$PATH"
export FAKE_LOG="$work/aws.log"
export FAKE_EXISTING="$work/existing"
export FAKE_OUTPUTS="$work/outputs"
export FAKE_STORE="$work/store"
mkdir -p "$FAKE_STORE"
: >"$FAKE_LOG"
: >"$FAKE_EXISTING"
cat >"$FAKE_OUTPUTS" <<EOF
DownloadsBucket=fake-bucket
DownloadsCloudFrontDistributionId=EDIST
DownloadsPrefix=crystal-lattice-cli
DownloadsBaseUrl=https://download.example/crystal-lattice-cli
ManageDownloadsPrefix=crystal-lattice-manage
ManageDownloadsBaseUrl=https://download.example/crystal-lattice-manage
EOF

# A release directory with the shape build.py leaves: five targets, two forms
# each, one small file per form, with true digests; and the tool's installers.
python3 - "$work/release" <<'PY'
import hashlib, json, struct, sys
from pathlib import Path

root = Path(sys.argv[1])
version = "0.2.5"


def pe_stub(signed):
    """A Windows program's headers, with or without a certificate table."""
    header = bytearray(64)
    header[0:2] = b"MZ"
    struct.pack_into("<I", header, 0x3C, 64)
    coff = struct.pack("<HHIIIHH", 0x8664, 0, 0, 0, 0, 0, 0xE0)
    optional = struct.pack("<H", 0x20B) + bytes(110)
    directories = bytearray(16 * 8)
    struct.pack_into("<II", directories, 32, 0, 16 if signed else 0)
    return bytes(header) + b"PE\0\0" + coff + optional + bytes(directories)


def manifest(target, form, artifacts):
    folder = root / version / target / form
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for name, kind, content in artifacts:
        (folder / name).write_bytes(content)
        entries.append({
            "file": name, "kind": kind, "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        })
    document = {
        "product": "Crystal Lattice Manage", "version": version, "target": target,
        "form": form, "builtAt": "2026-12-23T00:00:00+0000", "builtOn": "a made-up machine",
        "artifacts": entries,
        "cliArchives": [{"file": "crystal-lattice-python-runtime-v0.2.5.tar.gz", "target": target,
                         "version": "0.2.5", "sha256": "0" * 64}] if form == "app-with-cli" else [],
    }
    (folder / "manifest.json").write_text(json.dumps(document), encoding="utf-8")


FILES = {
    "macos": ("disk-image", "Crystal Lattice Manage_0.2.5_universal.dmg"),
    "windows-arm64": ("installer", "Crystal Lattice Manage_0.2.5_arm64-setup.exe"),
    "windows-amd64": ("installer", "Crystal Lattice Manage_0.2.5_x64-setup.exe"),
    "linux-arm64": ("package", "Crystal Lattice Manage_0.2.5_arm64.deb"),
    "linux-amd64": ("package", "Crystal Lattice Manage_0.2.5_amd64.deb"),
}
for target, (kind, name) in FILES.items():
    content = pe_stub(False) if kind == "installer" else b"made up: " + target.encode()
    manifest(target, "app", [(name, kind, content)])
    manifest(target, "app-with-cli", [(name.replace("0.2.5", "0.2.5_with-cli"), kind, content)])
for arch in ("arm64", "amd64"):
    manifest(f"windows-{arch}", "cli", [(f"Crystal Lattice CLI_0.2.5_{arch}-setup.exe", "installer", pe_stub(True))])
print("the release directory is made")
PY

passed=0
failed=0
expect() {
  # expect LABEL STATUS PATTERN command…   (PATTERN "-" asks for no text)
  local label="$1" status="$2" pattern="$3" output got
  shift 3
  output="$("$@" 2>&1)"
  got=$?
  if [ "$got" -eq "$status" ] && { [ "$pattern" = "-" ] || printf '%s' "$output" | grep -q -- "$pattern"; }; then
    passed=$((passed + 1))
  else
    failed=$((failed + 1))
    echo "FAIL: $label (exit $got, wanted $status; wanted the text: $pattern)"
    printf '%s\n' "$output" | head -12 | sed 's/^/      /'
  fi
}

publisher="$PUBLISHER/publish-assets.sh"
planner="$PUBLISHER/plan_release.py"
release="$work/release/0.2.5"

echo "== the planner"
expect "unsigned is refused" 1 "Not signed" \
  python3 "$planner" --release-dir "$release" --version 0.2.5 --kind manage --staging "$work/s1"
expect "unsigned is allowed when said so" 0 '"name": "crystal-lattice-manage-v0.2.5-windows-x64-setup.exe"' \
  python3 "$planner" --release-dir "$release" --version 0.2.5 --kind manage --staging "$work/s2" --allow-unsigned
python3 "$planner" --release-dir "$release" --version 0.2.5 --kind manage --staging "$work/s3" --allow-unsigned \
  --base-url "https://download.example/crystal-lattice-manage" --source-commit abc123 >/dev/null
python3 - "$work/s3" <<'PY' && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the staged files"; }
import json, sys
from pathlib import Path
staging = Path(sys.argv[1])
names = sorted(p.name for p in staging.iterdir())
assert "latest.json" in names and "latest.txt" in names, names
assert "crystal-lattice-manage-v0.2.5-macos-universal-with-cli.dmg" in names, names
assert "crystal-lattice-manage-v0.2.5-linux-x64.deb" in names, names
assert "crystal-lattice-manage-v0.2.5-metadata.json" in names, names
index = json.loads((staging / "latest.json").read_text())
assert index["version"] == "0.2.5" and index["tag"] == "crystal-lattice-manage-v0.2.5", index["tag"]
assert index["cli_version"] == "0.2.5" and index["source_commit"] == "abc123"
assert index["files"][0]["url"].startswith("https://download.example/crystal-lattice-manage/"), index["files"][0]
assert index["unsigned"], "the index says what is not signed"
assert (staging / "latest.txt").read_text() == "crystal-lattice-manage-v0.2.5\n"
sidecar = (staging / "crystal-lattice-manage-v0.2.5-linux-x64.deb.sha256").read_text()
assert sidecar.endswith("  crystal-lattice-manage-v0.2.5-linux-x64.deb\n") and len(sidecar.split()[0]) == 64
PY
# Altered files, each in a copy of its own, so that the release stays whole.
for case in longer rewritten; do
  mkdir -p "$work/$case"
  cp -R "$release" "$work/$case/"
done
exe="windows-arm64/app/Crystal Lattice Manage_0.2.5_arm64-setup.exe"
expect "a longer file is refused" 1 "has 329 bytes, its manifest says 328" \
  bash -c "printf x >>'$work/longer/0.2.5/$exe'; python3 '$planner' --release-dir '$work/longer/0.2.5' --version 0.2.5 --kind manage --staging '$work/s4' --allow-unsigned"
cat >"$work/rewrite.py" <<'PY'
"""Rewrites one byte of a file, so that its size stays and its digest goes; then runs the planner."""
import subprocess, sys
from pathlib import Path

path = Path(sys.argv[1])
content = bytearray(path.read_bytes())
content[70] ^= 0xFF
path.write_bytes(content)
result = subprocess.run([sys.executable, *sys.argv[2:]], capture_output=True, text=True)
print(result.stderr.strip())
sys.exit(result.returncode)
PY
expect "a rewritten file is refused by its digest" 1 "does not match the digest in its manifest" \
  python3 "$work/rewrite.py" "$work/rewritten/0.2.5/$exe" "$planner" --release-dir "$work/rewritten/0.2.5" \
    --version 0.2.5 --kind manage --staging "$work/s4b" --allow-unsigned
mkdir -p "$work/copy"
cp -R "$release" "$work/copy/0.2.5"
rm -rf "$work/copy/0.2.5/linux-arm64/app-with-cli"
expect "a target with one form is refused" 1 "only: the application is published with and without the tool" \
  python3 "$planner" --release-dir "$work/copy/0.2.5" --version 0.2.5 --kind manage --staging "$work/s5" --allow-unsigned
expect "a missing required target is refused" 1 "No release of 0.2.5 for: macos-amd64" \
  python3 "$planner" --release-dir "$release" --version 0.2.5 --kind manage --staging "$work/s6" --allow-unsigned --require-targets macos-amd64
expect "another version in a manifest is refused" 1 "was built as version" \
  python3 "$planner" --release-dir "$release" --version 0.2.6 --kind manage --staging "$work/s7" --allow-unsigned
expect "the tool's installers are named for Windows" 0 '"name": "crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe"' \
  python3 "$planner" --release-dir "$release" --version 0.2.5 --kind cli --staging "$work/s8"
expect "the tool's installers carry no index" 3 "-" \
  bash -c "grep -q latest '$work/s8/plan.json' && exit 0 || exit 3"
[ -f "$work/s8/crystal-lattice-cli-v0.2.5-windows-installers.json" ] && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the installers' metadata"; }

echo "== the publisher"
expect "the deploy switch is required" 2 "ALLOW_AWS_DEPLOY" \
  bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod
expect "a dry run sends nothing and prints the commands" 0 "DRY RUN: aws --region us-east-1 s3 cp" \
  bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod --dry-run
: >"$FAKE_LOG"
dry="$(bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod --dry-run)"
grep -q "^crystal-lattice-cli-downloads-prod$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the profile's stack is read"; }
[ "$(printf '%s' "$dry" | grep -n "crystal-lattice-manage/latest.txt" | head -1 | cut -d: -f1)" -gt \
   "$(printf '%s' "$dry" | grep -n "s3 cp .*windows-x64-setup.exe" | head -1 | cut -d: -f1)" ] \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the indexes come after the files"; }
printf '%s' "$dry" | grep -q "invalidation .*crystal-lattice-manage/latest.json" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the invalidation names the index"; }
: >"$FAKE_LOG"
expect "a publication uploads every file, the indexes last" 0 "Published manage 0.2.5" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod --source-commit abc123
last_file="$(grep -n "^cp crystal-lattice-manage/.*\.sha256$" "$FAKE_LOG" | tail -1 | cut -d: -f1)"
first_index="$(grep -n "^cp crystal-lattice-manage/latest\." "$FAKE_LOG" | head -1 | cut -d: -f1)"
[ -n "$last_file" ] && [ -n "$first_index" ] && [ "$first_index" -gt "$last_file" ] \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: an index went up before a file"; }
grep -q "^crystal-lattice-cli-downloads-prod$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the prod profile names its stack"; }
printf 'crystal-lattice-manage/crystal-lattice-manage-v0.2.5-linux-x64.deb\n' >"$FAKE_EXISTING"
expect "a published version is never overwritten" 1 "Refusing to overwrite a published object" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod
# A publication that stopped halfway can be repeated: what is published with
# the same bytes is left as it is, and the rest is sent.
name="crystal-lattice-manage/crystal-lattice-manage-v0.2.5-linux-x64.deb"
mkdir -p "$FAKE_STORE/crystal-lattice-manage"
cp "$work/s3/crystal-lattice-manage-v0.2.5-linux-x64.deb" "$FAKE_STORE/$name"
: >"$FAKE_LOG"
expect "a file published with the same bytes does not stop a repeated publication" 0 "Published manage 0.2.5" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod
grep -q "^fetch $name$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the published bytes were not compared"; }
grep -q "^cp $name$" "$FAKE_LOG" && { failed=$((failed + 1)); echo "FAIL: a file published with the same bytes was sent again"; } || passed=$((passed + 1))
grep -q "^cp crystal-lattice-manage/crystal-lattice-manage-v0.2.5-windows-x64-setup.exe$" "$FAKE_LOG" \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: a file that was not published was not sent"; }
grep -q "^cp crystal-lattice-manage/latest.json$" "$FAKE_LOG" \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the indexes were not sent"; }
# The metadata keeps the time of the version's first publication, so a
# repeated publication finds its own bytes there and leaves them.
python3 "$planner" --release-dir "$release" --version 0.2.5 --kind manage --staging "$work/s9" \
  --allow-unsigned --base-url "https://download.example/crystal-lattice-manage" --source-commit abc123 \
  --published-at "2026-12-27T13:35:52+00:00" >/dev/null
metadata="crystal-lattice-manage/crystal-lattice-manage-v0.2.5-metadata.json"
cp "$work/s9/crystal-lattice-manage-v0.2.5-metadata.json" "$FAKE_STORE/$metadata"
printf '%s\n' "$metadata" >>"$FAKE_EXISTING"
: >"$FAKE_LOG"
again="$(env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod --source-commit abc123 2>&1)"
[ $? -eq 0 ] && printf '%s' "$again" | grep -q "Published manage 0.2.5" && passed=$((passed + 1)) \
  || { failed=$((failed + 1)); echo "FAIL: a repeated publication keeps the time of the first"; printf '%s\n' "$again" | head -8 | sed 's/^/      /'; }
grep -q "^fetch $metadata$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the published metadata was not compared"; }
grep -q "^cp $metadata$" "$FAKE_LOG" && { failed=$((failed + 1)); echo "FAIL: the metadata was sent again"; } || passed=$((passed + 1))
printf '%s\n' "$again" | grep -q "^Published already with the same bytes: crystal-lattice-manage-v0.2.5-metadata.json$" \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the metadata was not recognized as its own"; }
printf '%s\n' "$metadata" >"$FAKE_EXISTING"
printf 'other bytes than the release holds\n' >"$FAKE_STORE/$name"
expect "a file published with other bytes is refused" 1 "published with other bytes" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod
: >"$FAKE_EXISTING"; rm -rf "$FAKE_STORE"
# "Current" is a switch of its own.
printf 'crystal-lattice-manage/latest.json\ncrystal-lattice-manage/latest.txt\n' >"$FAKE_EXISTING"; : >"$FAKE_LOG"
expect "the indexes of an earlier release do not block the next one" 0 "Published manage 0.2.5" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod
grep -q "^cp crystal-lattice-manage/latest.json$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the indexes were not published"; }
: >"$FAKE_EXISTING"; : >"$FAKE_LOG"
expect "a publication can leave the current release alone" 0 "was not moved" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind manage --allow-unsigned --profile prod --keep-current
grep -q "latest" "$FAKE_LOG" && { failed=$((failed + 1)); echo "FAIL: --keep-current touched an index"; } || passed=$((passed + 1))
[ "$(grep -c "^cp crystal-lattice-manage/crystal-lattice-manage-v0.2.5-windows-x64-setup.exe$" "$FAKE_LOG")" -eq 1 ] \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: --keep-current left out a file"; }
printf 'crystal-lattice-manage/crystal-lattice-manage-v0.2.5-metadata.json\n' >"$FAKE_EXISTING"; : >"$FAKE_LOG"
expect "a published version is made current without a release directory" 0 "names 0.2.5" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --kind manage --current-only --version 0.2.5 --profile prod
grep -q "^copy crystal-lattice-manage/crystal-lattice-manage-v0.2.5-metadata.json -> crystal-lattice-manage/latest.json$" "$FAKE_LOG" \
  && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: latest.json is not the version's metadata"; }
grep -q "^cp crystal-lattice-manage/latest.txt$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: latest.txt was not written"; }
[ "$(grep -c "^cp " "$FAKE_LOG")" -eq 2 ] && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: --current-only sent a file (the two indexes are the only uploads)"; }
grep -q "invalidation .*crystal-lattice-manage/latest.json" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the indexes were not invalidated"; }
printf 'crystal-lattice-manage/latest.json\n' >"$FAKE_EXISTING"
expect "nothing published cannot be made current" 1 "Nothing is published for 0.2.5" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --kind manage --current-only --version 0.2.5 --profile prod
expect "--current-only is the application's" 2 "for --kind manage" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --kind cli --current-only --version 0.2.5 --profile prod
expect "the two switches are opposites" 2 "opposites" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --keep-current --current-only --profile prod

: >"$FAKE_EXISTING"; : >"$FAKE_LOG"
expect "the tool's installers go to the tool's prefix" 0 "crystal-lattice-cli/crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe" \
  env ALLOW_AWS_DEPLOY=1 bash "$publisher" --release-dir "$release" --version 0.2.5 --kind cli --profile test --source-commit abc123
grep -q "^cp crystal-lattice-cli/crystal-lattice-cli-v0.2.5-windows-x64-setup.exe$" "$FAKE_LOG" && passed=$((passed + 1)) || { failed=$((failed + 1)); echo "FAIL: the x64 installer"; }
grep -q "latest" "$FAKE_LOG" && { failed=$((failed + 1)); echo "FAIL: the tool's own latest.txt was touched"; } || passed=$((passed + 1))

echo
echo "$passed passed, $failed failed"
[ "$failed" -eq 0 ]
