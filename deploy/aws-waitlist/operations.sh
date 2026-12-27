#!/usr/bin/env bash
set -euo pipefail
umask 077

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -n "${PYTHON:-}" ]; then
  candidates=("$PYTHON")
else
  candidates=("$script_dir/../../.venv/bin/python" "$script_dir/.venv/bin/python" python3)
fi

for python_bin in "${candidates[@]}"; do
  if "$python_bin" -c 'import sys, boto3; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    exec "$python_bin" "$script_dir/operations.py" "$@"
  fi
done
echo 'Select Python 3.10+ with boto3 using PYTHON. See deploy/aws-waitlist/README.md.' >&2
exit 2