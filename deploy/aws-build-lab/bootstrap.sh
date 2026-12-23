#!/usr/bin/env bash
#
# Install the build tools on a machine that exists and read its host key:
# the step of up.sh that comes after the machine is up, on its own, for a
# first installation that failed (the machine stays until it terminates
# itself).
#
#   ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/bootstrap.sh --system linux

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_system
require_aws_deploy_enabled
[ -f "$SSH_PUBLIC_KEY" ] || die "The public key was not found: $SSH_PUBLIC_KEY"
case "$(cat "$SSH_PUBLIC_KEY")" in *"'"*) die "The public key has a quote in it; the bootstrap cannot carry it." ;; esac
[ -n "$BUILD_USER" ] || BUILD_USER="$(default_user)"
stack_exists || die "There is no $SYSTEM machine: up.sh --system $SYSTEM creates one."

instance="$(instance_id)"
install_tools "$instance"
ready_message "$instance"
