#!/usr/bin/env bash
#
# Open a forward to a machine's SSH port in the foreground and print how to
# use it, for a shell on the machine by hand:
#
#   deploy/aws-build-lab/forward.sh --system linux
#   ssh -p <port> -o UserKnownHostsFile=<file> ubuntu@localhost

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_system
stack_exists || die "There is no $SYSTEM machine: up.sh --system $SYSTEM creates one."
[ -n "$BUILD_USER" ] || BUILD_USER="$(default_user)"
[ -n "$LOCAL_PORT" ] || LOCAL_PORT="$(free_port)"

instance="$(instance_id)"
mkdir -p "$STATE_DIR"
if [ ! -s "$(state_path host.key)" ] || [ "$REFRESH_KEY" -eq 1 ]; then
  fetch_host_key "$instance" > "$(state_path host.key)"
fi
known_hosts="$(known_hosts_for "$LOCAL_PORT")"

cat <<EOF

Forwarding localhost:$LOCAL_PORT to the SSH port of $instance, until this is stopped.
The machine's key is in $known_hosts.

  ssh -p $LOCAL_PORT -o UserKnownHostsFile="$known_hosts" $BUILD_USER@localhost

EOF

start_forward "$instance" "$LOCAL_PORT"
