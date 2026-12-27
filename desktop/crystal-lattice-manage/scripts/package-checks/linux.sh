#!/bin/sh
# The package check of Crystal Lattice Manage on Linux.
#
# Run by scripts/package-check.py as root in a container of the build image
# (`scripts/linux.Dockerfile`), with the artifacts mounted at the argument, or
# as root through sudo on a Linux machine reached over SSH, with the
# artifacts sent in a folder named by the argument.
# It uses the real packages:
#
#   1. the Debian package installs, and the package manager lists it;
#   2. an application with the tool carries the released archive, byte for byte;
#   3. the installed application starts under a virtual display and is still
#      running twelve seconds later, in a home of its own;
#   4. removing the package keeps the user's settings;
#   5. the AppImage starts the same way.
#
# One line per assertion: `ok` or `FAILED`. The exit code is the number of
# failures, cut off at 100.

set -u
directory="$1"
failures=0
binary="/usr/bin/crystal-lattice-manage"
package="crystal-lattice-manage"
resources="/usr/lib/Crystal Lattice Manage"

ok() { echo "ok       $1"; }
bad() { echo "FAILED   $1${2:+ : $2}"; failures=$((failures + 1)); }

digest_of() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }

# A WebKitGTK application in a container: no sandbox, no DMA-BUF, a session
# bus of its own, and a virtual display.
export WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1
export WEBKIT_DISABLE_DMABUF_RENDERER=1
export WEBKIT_DISABLE_COMPOSITING_MODE=1

starts_and_stops() {
    step="$1"
    shift
    # Its home is told through a variable: this function's output is read.
    CHECK_HOME="$(mktemp -d)"
    # Its own session, so that everything it started can be stopped together.
    setsid dbus-run-session -- xvfb-run -a env HOME="$CHECK_HOME" "$@" >/tmp/clm-check.log 2>&1 &
    runner=$!
    sleep 12
    if kill -0 "$runner" 2>/dev/null; then
        ok "[$step] the application is running twelve seconds after it started"
    else
        bad "[$step] the application is running twelve seconds after it started" "$(tail -n 4 /tmp/clm-check.log | tr '\n' ' ')"
    fi
    if [ -d "$CHECK_HOME/.local/share/dev.crystallattice.manage" ]; then
        ok "[$step] the application made its data directory"
    else
        bad "[$step] the application made its data directory" "$(tail -n 4 /tmp/clm-check.log | tr '\n' ' ')"
    fi
    kill -- "-$runner" 2>/dev/null
    kill "$runner" 2>/dev/null
    sleep 2
}

# The file of a kind is the one the manifest names, never an older file of
# the same package that happens to be in the directory.
artifact_of() {
    python3 -c 'import json, sys
names = [a["file"] for a in json.load(open(sys.argv[1]))["artifacts"] if a["file"].endswith(sys.argv[2])]
print(names[0] if names else "")' "$directory/manifest.json" "$1"
}

# 1. The Debian package.
deb=""
named="$(artifact_of .deb)"
[ -n "$named" ] && deb="$directory/$named"
if [ -n "$deb" ]; then
    dpkg -i "$deb" >/tmp/clm-dpkg.log 2>&1
    code=$?
    if [ "$code" -ne 0 ]; then
        apt-get install -y -f >>/tmp/clm-dpkg.log 2>&1
        dpkg -i "$deb" >>/tmp/clm-dpkg.log 2>&1
        code=$?
    fi
    if [ "$code" -eq 0 ]; then ok "the Debian package installed"; else bad "the Debian package installed" "$(tail -n 3 /tmp/clm-dpkg.log | tr '\n' ' ')"; fi
    if dpkg -s "$package" 2>/dev/null | grep -q "Status: install ok installed"; then ok "the package manager lists it"; else bad "the package manager lists it"; fi
    if [ -x "$binary" ]; then ok "the application is installed at $binary"; else bad "the application is installed at $binary"; fi
else
    bad "a Debian package is in the directory"
fi

# 2. The archive the application carries is the released one.
python3 -c 'import json,sys; [print(a["file"], a["sha256"]) for a in json.load(open(sys.argv[1]))["cliArchives"]]' "$directory/manifest.json" > /tmp/clm-pinned
while read -r file wanted; do
    got="$(digest_of "$resources/cli/$file")"
    if [ -n "$got" ] && [ "$got" = "$wanted" ]; then ok "the application carries $file, identical to the release"; else bad "the application carries $file, identical to the release" "read: ${got:-nothing}"; fi
done < /tmp/clm-pinned

# 3. It starts and stays running; 4. removal keeps the settings.
if [ -x "$binary" ]; then
    starts_and_stops "the Debian package" "$binary"
    home="$CHECK_HOME"
    settings="$home/.local/share/dev.crystallattice.manage/settings.json"
    mkdir -p "$(dirname "$settings")"
    printf '%s' '{"firstRunDone": true}' >"$settings"
    dpkg -r "$package" >/tmp/clm-dpkg.log 2>&1
    if [ ! -e "$binary" ]; then ok "the package is removed"; else bad "the package is removed"; fi
    if grep -q firstRunDone "$settings" 2>/dev/null; then ok "the user's settings are kept after removal"; else bad "the user's settings are kept after removal"; fi
    rm -rf "$home"
fi

# 5. The AppImage.
appimage=""
named="$(artifact_of .AppImage)"
[ -n "$named" ] && appimage="$directory/$named"
if [ -n "$appimage" ]; then
    # The package directory may be read-only; the AppImage needs to be executable.
    cp "$appimage" /tmp/clm-check.AppImage && chmod +x /tmp/clm-check.AppImage
    # A container has no FUSE, which an AppImage mounts itself with on a
    # desktop; here its runtime extracts itself instead.
    starts_and_stops "the AppImage" env APPIMAGE_EXTRACT_AND_RUN=1 /tmp/clm-check.AppImage
    rm -rf "$CHECK_HOME" /tmp/clm-check.AppImage
    rm -rf "$home"
else
    bad "an AppImage is in the directory"
fi

echo "$failures failure(s)"
[ "$failures" -gt 100 ] && failures=100
exit "$failures"
