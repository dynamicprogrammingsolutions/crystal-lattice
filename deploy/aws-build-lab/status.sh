#!/usr/bin/env bash
#
# What machines of the lab exist, and what they cost: for each system, or
# for both when --system is not given.
#
#   deploy/aws-build-lab/status.sh [--system linux] [--json]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"

systems="linux windows"
[ -n "$SYSTEM" ] && systems="$SYSTEM"
found=0
for candidate in $systems; do
  SYSTEM="$candidate"
  if ! stack_exists; then
    [ "$JSON_OUTPUT" -eq 0 ] && echo "$SYSTEM machine: none"
    continue
  fi
  found=1
  instance="$(instance_id)"
  if [ "$JSON_OUTPUT" -eq 1 ]; then
    machine_description | python3 -c 'import json, sys; print(json.dumps({"description": sys.stdin.read().strip()}))'
  else
    machine_description
    echo "  terminates itself ${SELF_SHUTDOWN_MINUTES} minutes after it started; down.sh --system $SYSTEM deletes it now."
  fi
done
[ "$found" -eq 1 ] || { [ "$JSON_OUTPUT" -eq 1 ] && printf '{"machines": []}\n'; exit 0; }
