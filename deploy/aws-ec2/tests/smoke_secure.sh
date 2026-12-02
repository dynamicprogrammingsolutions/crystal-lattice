#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=deploy/aws-ec2/lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

STACK_NAME="${AWS_STACK_NAME:-crystal-lattice-combined-secure-test-$(date +%s)}"
REGION="${AWS_REGION:-us-east-1}"

if [ "${ALLOW_AWS_DEPLOY:-}" != "1" ]; then
  echo "Set ALLOW_AWS_DEPLOY=1 to run AWS smoke tests." >&2
  exit 2
fi

cleanup() {
  ALLOW_AWS_DEPLOY=1 "$SCRIPT_DIR/down.sh" --profile secure --stack-name "$STACK_NAME" --region "$REGION" || true
}
# Use a new stack prefix for a smoke run with automatic teardown.
for suffix in origin edge builder; do
  stacks=$(aws_out cloudformation list-stacks --query "StackSummaries[?StackName=='${STACK_NAME}-${suffix}' && StackStatus!='DELETE_COMPLETE'].StackName" --output text)
  [[ -z "$stacks" ]] || { echo "Stack already exists: $stacks" >&2; exit 2; }
done
trap cleanup EXIT
ALLOW_AWS_DEPLOY=1 "$SCRIPT_DIR/build.sh" --profile secure --stack-name "$STACK_NAME" --region "$REGION" >&2

output="$(ALLOW_AWS_DEPLOY=1 "$SCRIPT_DIR/up.sh" --profile secure --stack-name "$STACK_NAME" --region "$REGION" --json)"
bridge_http_url="$(python3 -c 'import json,sys; print(json.loads(sys.stdin.read())["bridgeHttpUrl"])' <<<"$output")"
orchestrator_url="$(python3 -c 'import json,sys; print(json.loads(sys.stdin.read())["cloudOrchestratorUrl"])' <<<"$output")"
wait_http_health "$bridge_http_url"
wait_http_health "${orchestrator_url%/}/health"