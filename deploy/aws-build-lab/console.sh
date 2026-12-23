#!/usr/bin/env bash
#
# Give the Windows machine a signed-in desktop, by automatic sign-in at boot,
# and restart it. A workspace service is a task of its user, and Task
# Scheduler runs a user's task only while that user is signed in: on a
# machine where nobody signs in, `service install` ends with "no process is
# running". The application and the packages need no desktop (their checks
# pass without one); the Windows service lifecycle tests do.
#
#   ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/console.sh --system windows
#
# The password of the Administrator is made here, goes to the machine through
# SSM, and is kept nowhere; bake.sh switches the sign-in off before it keeps
# an image.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_system
require_aws_deploy_enabled
[ "$SYSTEM" = windows ] || die "Only the Windows machine signs in by itself: Linux needs no desktop."
stack_exists || die "There is no $SYSTEM machine: up.sh --system $SYSTEM creates one."
[ -n "$BUILD_USER" ] || BUILD_USER="$(default_user)"
[ "$BUILD_USER" = Administrator ] || die "Automatic sign-in is set up for Administrator, the machine's own account (--user)."

instance="$(instance_id)"
password="$(python3 -c 'import secrets, string; print("Cl!" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(24)) + "9a")')"
script="$(sed "s/@@PASSWORD@@/$password/" "$LAB_DIR/bootstrap/console.ps1")"
echo "== setting automatic sign-in for Administrator on $instance"
command_id="$(send_ssm_command "$SYSTEM" "$script" "$instance")"
wait_ssm_command "$command_id" "$instance" 300 >/dev/null

echo "== restarting the machine, so that the sign-in happens"
aws_out ec2 reboot-instances --instance-ids "$instance"
sleep 45
wait_for_ssm_instance "$instance" "$SYSTEM"

# A sign-in takes a moment after the machine answers again.
deadline=$((SECONDS + 600))
while [ "$SECONDS" -lt "$deadline" ]; do
  command_id="$(send_ssm_command "$SYSTEM" 'query user 2>$null' "$instance")"
  wait_ssm_command "$command_id" "$instance" 120 >/dev/null || true
  if ssm_output "$command_id" "$instance" | grep -qE '^>?console .*Active'; then
    echo "== the desktop is signed in"
    exit 0
  fi
  sleep 10
done
die "Nobody is signed in on the console of $instance ten minutes after its restart (see forward.sh, then: query user)."
