#!/usr/bin/env bash
# Stream the committed bridge image inputs, never the operator's deployment tree.
set -euo pipefail
bridge_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
root="$(git -C "$bridge_dir" rev-parse --show-toplevel)"
prefix="$(git -C "$bridge_dir" rev-parse --show-prefix)"
git -C "$root" archive --format=tar.gz "HEAD:${prefix%/}" -- \
  Dockerfile docker-entrypoint.sh mix.exs mix.lock config lib
