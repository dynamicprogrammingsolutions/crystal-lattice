#!/bin/sh
# One-time setup of a Debian or Ubuntu machine for building the management
# application. Run it as the user that builds there (root in a container):
#
#     sh desktop/crystal-lattice-manage/scripts/setup-linux-build-machine.sh
#
# It installs, without prompts:
#
#   the packages of `linux-packages.txt`, the list the Linux image is built
#   from (the system parts through sudo),
#   Node.js, with the version in the package's `.node-version`, under /opt,
#   without a package manager,
#   Rust, with the toolchain of `src-tauri/rust-toolchain.toml`, for this
#   user.
#
# Those two files are what every environment builds with; the script reads
# them and keeps no version of its own. The Linux image runs on Ubuntu 22.04,
# the oldest system the packages are meant to run on, so the packages built
# here run on it and on newer ones.
#
# It changes no PATH: `scripts/build.py` sets the PATH of its own session.
#
#     --dry-run     say what would be installed, and install nothing

set -eu

here="$(cd "$(dirname "$0")" && pwd)"
package="$(cd "$here/.." && pwd)"
sudo=""
if [ "$(id -u)" != 0 ]; then sudo="sudo"; fi

node_version="$(cat "$package/.node-version")"
toolchain="$(sed -n 's/^channel = "\(.*\)"/\1/p' "$package/src-tauri/rust-toolchain.toml")"
[ -n "$toolchain" ] || { echo "src-tauri/rust-toolchain.toml names no channel" >&2; exit 1; }
command -v dpkg >/dev/null 2>&1 || { echo "this is not a Debian or Ubuntu machine: dpkg was not found" >&2; exit 1; }
case "$(dpkg --print-architecture)" in
    amd64) node_arch=x64 ;;
    arm64) node_arch=arm64 ;;
    *) echo "this machine's architecture is not one the application is built for" >&2; exit 1 ;;
esac
node_url="https://nodejs.org/dist/v$node_version/node-v$node_version-linux-$node_arch.tar.xz"

if [ "${1:-}" = "--dry-run" ]; then
    echo "packages: $(grep -v '^#' "$here/linux-packages.txt" | tr '\n' ' ' | tr -s ' ')"
    echo "Node.js $node_version from $node_url, to /opt"
    echo "Rust $toolchain for $HOME, from https://sh.rustup.rs"
    exit 0
fi
if [ -n "${1:-}" ]; then
    echo "usage: $0 [--dry-run]" >&2
    exit 2
fi

downloaded="$(mktemp -d)"
trap 'rm -rf "$downloaded"' EXIT

echo "== packages"
export DEBIAN_FRONTEND=noninteractive
$sudo apt-get update
# Each line of the list that is not a comment is one package name.
grep -v '^#' "$here/linux-packages.txt" | $sudo xargs apt-get install -y --no-install-recommends

echo "== Node.js $node_version"
if [ ! -d "/opt/node-v$node_version-linux-$node_arch" ]; then
    curl -fsSL -o "$downloaded/node.tar.xz" "$node_url"
    $sudo mkdir -p /opt
    $sudo tar -xJ -f "$downloaded/node.tar.xz" -C /opt
fi
$sudo ln -sfn "/opt/node-v$node_version-linux-$node_arch" /opt/node

echo "== Rust $toolchain"
if [ ! -x "$HOME/.cargo/bin/cargo" ]; then
    curl -fsSL -o "$downloaded/rustup-init.sh" https://sh.rustup.rs
    sh "$downloaded/rustup-init.sh" -y --profile minimal --default-toolchain "$toolchain"
fi
"$HOME/.cargo/bin/rustc" --version
/opt/node/bin/node --version
echo "== done"
