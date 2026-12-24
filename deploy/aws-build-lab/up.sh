#!/usr/bin/env bash
#
# Create a build machine of one system on EC2, with its tools installed, and
# read its host key: after this, `run.sh --system <system> -- <command>`
# runs a command here that reaches the machine over SSH.
#
#   ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/up.sh --system linux

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/aws-build-lab/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

parse_common_args "$@"
require_system
require_aws_deploy_enabled
[ -f "$SSH_PUBLIC_KEY" ] || die "The public key was not found: $SSH_PUBLIC_KEY"
case "$(cat "$SSH_PUBLIC_KEY")" in *"'"*) die "The public key has a quote in it; the bootstrap cannot carry it." ;; esac
[ -n "$INSTANCE_TYPE" ] || INSTANCE_TYPE="$(default_instance_type)"
[ -n "$BUILD_USER" ] || BUILD_USER="$(default_user)"

if stack_exists; then
  die "The stack $(stack_of) exists. See status.sh, install on it with bootstrap.sh, or delete it with down.sh."
fi

price="$(price_per_hour)"
price_text="about $price USD an hour"
[ -n "$price" ] || price_text="price not available now"
echo "== a $SYSTEM machine in $REGION: $INSTANCE_TYPE, $price_text, ${SELF_SHUTDOWN_MINUTES} minutes at most."

resolve_default_vpc_and_subnet
resolve_ami
if [ "$AMI_WAS_BAKED" -eq 1 ]; then
  echo "   image $AMI, baked by bake.sh: the tools are in it."
else
  echo "   image $AMI: the tools are installed after it starts (several minutes)."
fi

aws_out cloudformation validate-template --template-body "file://$LAB_DIR/$SYSTEM.yaml" >/dev/null
aws_out cloudformation deploy \
  --stack-name "$(stack_of)" \
  --template-file "$LAB_DIR/$SYSTEM.yaml" \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    NamePrefix="$(stack_of)" \
    VpcId="$VPC_ID" \
    SubnetId="$SUBNET_ID" \
    AmiId="$AMI" \
    InstanceType="$INSTANCE_TYPE" \
  --tags \
    Project=crystal-lattice \
    Component=build-lab \
    Purpose="${CRYSTAL_LATTICE_AWS_PURPOSE:-build-and-check}" \
    StackName="$(stack_of)"

instance="$(instance_id)"
wait_for_ssm_instance "$instance" "$SYSTEM"

install_tools "$instance"
ready_message "$instance"
