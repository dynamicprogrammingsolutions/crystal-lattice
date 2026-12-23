#!/usr/bin/env bash
#
# Run a command here with a machine of the lab reached over SSH: the command
# gets the machine's address, port, account, and host key in the variables
# the build and package-check commands read, and the forward is open for as
# long as the command runs.
#
#   deploy/aws-build-lab/run.sh --system linux -- \
#     python3 desktop/crystal-lattice-manage/scripts/build.py build \
#     --target linux-amd64 --form app

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_system
if [ "${#REST[@]}" -eq 0 ]; then
  die "Give the command after --: run.sh --system $SYSTEM -- <command>"
fi
stack_exists || die "There is no $SYSTEM machine: up.sh --system $SYSTEM creates one."
[ -n "$BUILD_USER" ] || BUILD_USER="$(default_user)"
[ -n "$LOCAL_PORT" ] || LOCAL_PORT="$(free_port)"

instance="$(instance_id)"
known_hosts="$(known_hosts_for "$LOCAL_PORT")"
system_upper="$(uppercase)"

start_forward_in_background "$instance" "$LOCAL_PORT"
forward_pid=$!
stop_forward() {
  # Only the forward this script started: its process group.
  kill -- "-$forward_pid" 2>/dev/null || true
  wait "$forward_pid" 2>/dev/null || true
}
trap stop_forward EXIT

echo "== forwarding localhost:$LOCAL_PORT to $instance (ssm), as $BUILD_USER" >&2
wait_for_port "$LOCAL_PORT"

export "CRYSTAL_LATTICE_${system_upper}_BUILD_HOST=localhost"
export "CRYSTAL_LATTICE_${system_upper}_BUILD_USER=$BUILD_USER"
export "CRYSTAL_LATTICE_${system_upper}_BUILD_PORT=$LOCAL_PORT"
export "CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS=$known_hosts"

status=0
"${REST[@]}" || status=$?
exit "$status"
