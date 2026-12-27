#!/usr/bin/env bash
#
# Keep a machine that has its tools as an image, so that the next `up.sh`
# starts from it in minutes instead of installing again; the image's id is
# noted in an SSM parameter. The machine should be idle.
#
#   ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/bake.sh --system linux
#
# An image costs the storage of its disk while it exists: about a hundred
# gigabytes. Only the newest one of a system is kept by this command.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_system
require_aws_deploy_enabled
stack_exists || die "There is no $SYSTEM machine to bake."
[ -n "$INSTANCE_TYPE" ] || INSTANCE_TYPE="$(default_instance_type)"

instance="$(instance_id)"
state="$(aws_out ec2 describe-instances --instance-ids "$instance" --query 'Reservations[0].Instances[0].State.Name' --output text)"
[ "$state" = running ] || die "The $SYSTEM machine is $state, not running."

wait_for_image() {
  # An image of a disk of a hundred gigabytes takes longer than the CLI's
  # own waiter allows; poll for up to forty minutes.
  local image="$1" deadline=$((SECONDS + 2400)) state
  while [ "$SECONDS" -lt "$deadline" ]; do
    state="$(aws_out ec2 describe-images --image-ids "$image" --query 'Images[0].State' --output text)"
    case "$state" in
      available) return 0 ;;
      failed) die "The image $image failed." ;;
    esac
    sleep 20
  done
  die "The image $image was not ready in forty minutes (it is $state)."
}

if [ "$SYSTEM" = windows ] && [ -z "$AMI" ]; then
  # The image must not carry a password: console.sh's sign-in goes off first.
  echo "== switching the automatic sign-in off on the machine"
  command_id="$(send_ssm_command "$SYSTEM" "$(cat "$LAB_DIR/bootstrap/no-console.ps1")" "$instance")"
  wait_ssm_command "$command_id" "$instance" 300 >/dev/null
fi

if [ -n "$AMI" ]; then
  image="$AMI"
  echo "== noting the image $image, which exists"
else
  name="crystal-lattice-build-$SYSTEM-$(date -u +%Y%m%d-%H%M%S)"
  echo "== making the image $name from $instance"
  # A Windows image is made after a restart: the sign-in that was switched
  # off has to be on disk, and no session open, when the disk is read. (A
  # snapshot without a restart once kept both: the change was still only in
  # the running system's registry.)
  without_reboot="--no-reboot"
  [ "$SYSTEM" = windows ] && without_reboot=""
  image="$(aws_out ec2 create-image --instance-id "$instance" --name "$name" $without_reboot \
    --description "Crystal Lattice build machine ($SYSTEM) with its tools" \
    --tag-specifications "ResourceType=image,Tags=[{Key=Project,Value=crystal-lattice},{Key=Component,Value=build-lab},{Key=Name,Value=$name}]" \
    --query ImageId --output text)"
  echo "   $image; waiting until it is available (ten minutes or more; the machine restarts first on Windows)"
  wait_for_image "$image"
fi
aws_out ssm put-parameter \
  --name "$BAKED_IMAGE_PARAMETER/$SYSTEM/ami" \
  --type String \
  --value "$image" \
  --overwrite >/dev/null
echo "   noted as $BAKED_IMAGE_PARAMETER/$SYSTEM/ami"

older="$(
  aws_out ec2 describe-images --owners self \
    --filters "Name=name,Values=crystal-lattice-build-$SYSTEM-*" \
    --query 'sort_by(Images,&CreationDate)[:-1].[ImageId,Name]' --output text
)"
while read -r older_id older_name; do
  [ -n "$older_id" ] || continue
  aws_out ec2 deregister-image --image-id "$older_id"
  echo "   deleted the older image $older_name"
done <<<"$older"

if [ "$JSON_OUTPUT" -eq 1 ]; then
  printf '{"system":"%s","image":"%s","name":"%s"}\n' "$SYSTEM" "$image" "$name"
else
  echo "== done: the next up.sh --system $SYSTEM starts from $image"
fi
