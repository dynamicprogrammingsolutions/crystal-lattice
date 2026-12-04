#!/usr/bin/env bash
# Exercise the actual archiver on a clean-room checkout with private local files.
set -euo pipefail
script="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/image-context.sh"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cd "$tmp"; git init -q; mkdir -p bridge-elixir/{config,lib,deploy}
cd bridge-elixir; touch Dockerfile docker-entrypoint.sh mix.exs mix.lock config/config.exs lib/bridge.ex
cp "$script" deploy/image-context.sh
mkdir -p deploy/.state; echo secret > deploy/.state/stack.env
git add .; git -c user.name=Test -c user.email=test@invalid commit -qm fixture
echo uncommitted > lib/private.ex; echo private > .env
./deploy/image-context.sh > "$tmp/bundle.tgz"
files="$(tar -tzf "$tmp/bundle.tgz" | sed '/\/$/d' | sort)"
expected="$(printf '%s\n' Dockerfile docker-entrypoint.sh mix.exs mix.lock config/config.exs lib/bridge.ex | sort)"
[[ "$files" == "$expected" ]] || { echo 'Unexpected image archive members' >&2; exit 1; }
echo 'Image context contains only committed image inputs.'
