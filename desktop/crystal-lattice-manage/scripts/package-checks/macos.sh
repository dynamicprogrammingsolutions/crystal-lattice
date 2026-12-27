#!/bin/sh
# The package check of Crystal Lattice Manage on macOS.
#
# Run by scripts/package-check.py on a Mac with the artifacts beside it, in a
# home of its own, so that the user's own settings are never touched:
#
#   1. the disk image mounts (without Finder) and holds the application;
#   2. an application with the tool carries the released archive, byte for byte;
#   3. copied into Applications, the application starts and is still running
#      ten seconds later (a window shows for that time);
#   4. deleting the application keeps the user's settings.
#
# One line per assertion: `ok` or `FAILED`. The exit code is the number of
# failures, cut off at 100.

set -u
directory="$1"
failures=0
product="Crystal Lattice Manage"
identifier="dev.crystallattice.manage"

ok() { echo "ok       $1"; }
bad() { echo "FAILED   $1${2:+ : $2}"; failures=$((failures + 1)); }

digest_of() { shasum -a 256 "$1" 2>/dev/null | cut -d' ' -f1; }

mount="$(mktemp -d)"
home="$(mktemp -d)"
application="$home/Applications/$product.app"

# The disk image is the one the manifest names, never an older file of the
# same product that happens to be in the directory.
named="$(python3 -c 'import json, sys
names = [a["file"] for a in json.load(open(sys.argv[1]))["artifacts"] if a["file"].endswith(".dmg")]
print(names[0] if names else "")' "$directory/manifest.json")"
dmg=""
[ -n "$named" ] && dmg="$directory/$named"
if [ -n "$dmg" ]; then
    if hdiutil attach "$dmg" -nobrowse -readonly -mountpoint "$mount" >/dev/null 2>&1; then
        ok "the disk image mounts"
    else
        bad "the disk image mounts"
    fi
    source="$mount/$product.app"
else
    bad "a disk image is in the directory"
    source="$directory/$product.app"
fi

if [ -d "$source" ]; then ok "the image holds the application"; else bad "the image holds the application" "$source"; fi

python3 -c 'import json,sys; [print(a["file"], a["sha256"]) for a in json.load(open(sys.argv[1]))["cliArchives"]]' "$directory/manifest.json" > /tmp/clm-pinned
while read -r file wanted; do
    got="$(digest_of "$source/Contents/Resources/cli/$file")"
    if [ -n "$got" ] && [ "$got" = "$wanted" ]; then ok "the application carries $file, identical to the release"; else bad "the application carries $file, identical to the release" "read: ${got:-nothing}"; fi
done < /tmp/clm-pinned

if [ -d "$source" ]; then
    mkdir -p "$home/Applications"
    if ditto "$source" "$application"; then ok "the application is copied into Applications (of a temporary home)"; else bad "the application is copied"; fi
fi
[ -n "$dmg" ] && hdiutil detach "$mount" >/dev/null 2>&1

# 3. It starts and stays running.
if [ -x "$application/Contents/MacOS/crystal-lattice-manage" ]; then
    HOME="$home" "$application/Contents/MacOS/crystal-lattice-manage" >/tmp/clm-check.log 2>&1 &
    process=$!
    sleep 10
    if kill -0 "$process" 2>/dev/null; then
        ok "the application is running ten seconds after it started"
    else
        bad "the application is running ten seconds after it started" "$(tail -n 4 /tmp/clm-check.log | tr '\n' ' ')"
    fi
    if [ -d "$home/Library/Application Support/$identifier" ]; then ok "the application made its data directory"; else bad "the application made its data directory"; fi
    kill "$process" 2>/dev/null
    wait "$process" 2>/dev/null
    sleep 1

    # 4. Deleting the application keeps the settings.
    settings="$home/Library/Application Support/$identifier/settings.json"
    mkdir -p "$(dirname "$settings")"
    printf '%s' '{"firstRunDone": true}' >"$settings"
    rm -rf "$application"
    if grep -q firstRunDone "$settings" 2>/dev/null; then ok "the user's settings are kept when the application is deleted"; else bad "the user's settings are kept"; fi
else
    bad "the application is in place to start"
fi

rm -rf "$home" "$mount"
echo "$failures failure(s)"
[ "$failures" -gt 100 ] && failures=100
exit "$failures"
