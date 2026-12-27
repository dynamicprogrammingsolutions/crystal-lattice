#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python_bin="${PYTHON:-$script_dir/../../.venv/bin/python}"
if [ -z "${PYTHON:-}" ] && [ ! -x "$python_bin" ]; then
  python_bin=python3
fi
export AWS_PAGER='' AWS_CLI_AUTO_PROMPT=off
exec "$python_bin" "$script_dir/deploy.py" "$@"
