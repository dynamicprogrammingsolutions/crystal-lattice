#!/usr/bin/env bash
# Exercise the CodeBuild Python steps against the exact tracked source bundle.
# Requires Python 3.11, venv and package-index access. No AWS credentials needed.
set -euo pipefail
# shellcheck source=cloud-orchestrator/deploy/aws-ec2/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib/common.sh"
workspace=$(mktemp -d)
trap 'rm -rf "$workspace"' EXIT
export TMPDIR="$workspace"
unset PYTHONPATH VIRTUAL_ENV
ensure_source_bucket() { :; }
aws_out() {
  [[ $1 == s3 && $2 == cp ]] || return 1
  tar -xzf "$3" -C "$workspace"
}
upload_source_bundle
cd "$workspace"
# Run the buildspec commands verbatim in a disposable workspace. A clean
# parent interpreter prevents the contributor's editable install hiding bugs.
"${PYTHON:-python3}" -m venv clean
export PATH="$workspace/clean/bin:$PATH"
commands=$(sed -n 's|^ *- cd /workspace && ||p' "$SCRIPT_DIR/builder.yaml")
[[ "$commands" == *scripts/prepare_cloud_runtime_build_context.py* ]]
bash -eu -c "$commands"
test -s build/cloud-runtime/Dockerfile
test -s build/cloud-runtime/cloud-runtime-plugin-bundle/manifest.json
