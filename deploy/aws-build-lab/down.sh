#!/usr/bin/env bash
#
# Delete the machines of the lab: one system, or both with --all. An image
# bake.sh made stays (it is kept on purpose); `--with-images` deletes those
# too.
#
#   ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/down.sh --system linux

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_aws_deploy_enabled

systems=""
if [ -n "$SYSTEM" ]; then
  systems="$SYSTEM"
elif [ "$ALL_SYSTEMS" -eq 1 ]; then
  systems="linux windows"
else
  die "Give --system linux, --system windows, or --all."
fi

for candidate in $systems; do
  SYSTEM="$candidate"
  if ! stack_exists; then
    echo "$SYSTEM machine: none"
    continue
  fi
  aws_out cloudformation delete-stack --stack-name "$(stack_of)"
  aws_out cloudformation wait stack-delete-complete --stack-name "$(stack_of)"
  rm -f "$STATE_DIR/$(stack_of)."*
  echo "Deleted the $SYSTEM machine ($(stack_of))."
done

[ "$WITH_IMAGES" -eq 1 ] || exit 0
for candidate in linux windows; do
  images="$(
    aws_out ec2 describe-images --owners self \
      --filters "Name=name,Values=crystal-lattice-build-$candidate-*" \
      --query 'Images[].ImageId' --output text
  )"
  for image in $images; do
    aws_out ec2 deregister-image --image-id "$image"
    echo "Deleted the image $image."
  done
  aws_out ssm delete-parameter --name "$BAKED_IMAGE_PARAMETER/$candidate/ami" 2>/dev/null || true
done
