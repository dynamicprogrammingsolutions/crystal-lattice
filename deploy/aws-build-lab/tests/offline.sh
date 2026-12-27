#!/usr/bin/env bash
#
# What can be checked without an AWS account: the syntax of every script,
# the options, and what each command would ask AWS for, with
# tests/fake-aws.sh in place of the CLI. The exit code is the number of
# failures.
#
#   deploy/aws-build-lab/tests/offline.sh

set -euo pipefail

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d "${TMPDIR:-/tmp}/crystal-lattice-build-lab-test.XXXXXX")"
trap 'rm -rf "$work"' EXIT
mkdir "$work/bin" "$work/state"
cp "$LAB_DIR/tests/fake-aws.sh" "$work/bin/aws"
export PATH="$work/bin:$PATH"
export FAKE_LOG="$work/aws.log"
export FAKE_PORT_READY="$work/port"
export CRYSTAL_LATTICE_BUILD_LAB_STATE_DIR="$work/state"
unset ALLOW_AWS_DEPLOY AWS_PROFILE AWS_REGION CRYSTAL_LATTICE_BUILD_LAB_REGION
unset CRYSTAL_LATTICE_BUILD_LAB_LINUX_INSTANCE_TYPE CRYSTAL_LATTICE_BUILD_LAB_WINDOWS_INSTANCE_TYPE

failures=0
ok() { echo "ok       $1"; }
bad() {
  echo "FAILED   $1${2:+ : $2}"
  failures=$((failures + 1))
}
contains() {
  # contains FILE TEXT WHAT
  if grep -qF -- "$2" "$1"; then ok "$3"; else bad "$3" "$(head -c 400 "$1" | tr '\n' ' ')"; fi
}
lacks() {
  if grep -qF -- "$2" "$1"; then bad "$3" "$(head -c 400 "$1" | tr '\n' ' ')"; else ok "$3"; fi
}
run() {
  "$@" > "$work/output" 2>&1 || true
}
exit_code_of() {
  "$@" > "$work/output" 2>&1 && echo 0 || echo $?
}
printf 'ssh-ed25519 AAAATESTTHEKEY the-one-that-starts-the-machine\n' > "$work/key.pub"

# 1. Every script parses, with the bash of this machine and with bash 3.2.
for script in "$LAB_DIR"/*.sh "$LAB_DIR/lib/common.sh" "$LAB_DIR/bootstrap/linux.sh" "$LAB_DIR/tests/"*.sh; do
  /bin/bash -n "$script" || bad "the syntax of ${script#"$LAB_DIR/"}"
done
ok "the syntax of every script"

# 2. Nothing is created without the explicit switch.
code="$(exit_code_of "$LAB_DIR/up.sh" --system linux)"
[ "$code" = 2 ] && ok "up.sh refuses without ALLOW_AWS_DEPLOY" || bad "up.sh refuses without ALLOW_AWS_DEPLOY" "exit $code"
[ ! -e "$FAKE_LOG" ] && ok "and calls nothing" || bad "and calls nothing"
code="$(exit_code_of "$LAB_DIR/down.sh" --all)"
[ "$code" = 2 ] && ok "down.sh refuses without ALLOW_AWS_DEPLOY" || bad "down.sh refuses without ALLOW_AWS_DEPLOY" "exit $code"

# 3. A system must be one of the two.
code="$(exit_code_of env ALLOW_AWS_DEPLOY=1 "$LAB_DIR/up.sh" --system macos)"
[ "$code" = 1 ] && contains "$work/output" "Not a system of the lab: macos" "up.sh names a system it does not know"

# 4. up.sh: the Linux machine.
code="$(exit_code_of env ALLOW_AWS_DEPLOY=1 "$LAB_DIR/up.sh" --system linux --ssh-public-key "$work/key.pub")"
[ "$code" = 0 ] && ok "up.sh --system linux runs to the end" || bad "up.sh --system linux runs to the end" "$(tail -n 5 "$work/output" | tr '\n' ' ')"
contains "$work/output" "0.1664 USD an hour" "up.sh says what an hour costs before it creates anything"
contains "$work/output" "180 minutes at most" "up.sh says when the machine ends itself"
contains "$FAKE_LOG" "--region us-west-2 cloudformation deploy --stack-name crystal-lattice-build-linux" "the Linux machine is its own stack in Oregon"
contains "$FAKE_LOG" "NamePrefix=crystal-lattice-build-linux VpcId=vpc-fake SubnetId=subnet-fake AmiId=ami-public InstanceType=t3a.xlarge" "the smallest viable type, the default VPC, Ubuntu's current image"
if python3 - "$FAKE_LOG.parameters" "$work/key.pub" <<'PY'
import json, pathlib, sys
command = json.loads(open(sys.argv[1]).readline())["commands"][0]
key = pathlib.Path(sys.argv[2]).read_text().strip()
assert key in command, "the public key"
assert "setup-linux-build-machine.sh" in command and "runuser -u" in command
assert "linux-packages.txt" in command, "the package list the setup script reads"
assert "@@" not in command, "a placeholder was left"
PY
then ok "the bootstrap carries the key and the setup script, filled"; else bad "the bootstrap carries the key and the setup script, filled"; fi
contains "$work/state/crystal-lattice-build-linux.host.key" "ssh-ed25519 AAAAFAKEKEY" "the host key read through SSM is kept"
python3 - "$FAKE_LOG.parameters" <<'PY' || bad "the package list travels decoded"
import base64, json, re, sys
command = json.loads(open(sys.argv[1]).readline())["commands"][0]
match = re.search(r"printf '%s' '([A-Za-z0-9+/=]+)' \| base64 -d > \"\$tools/scripts/linux-packages.txt\"", command)
assert match, "the command that writes the package list"
listed = base64.b64decode(match.group(1)).decode()
assert "libwebkit2gtk-4.1-dev" in listed and listed.count("\n") > 10
PY
ok "the package list travels decoded"
contains "$FAKE_LOG" "ssm send-command --instance-ids i-fake --document-name AWS-RunShellScript" "the Linux machine is told through a shell command"

# 5. up.sh: the Windows machine.
: > "$FAKE_LOG"
: > "$FAKE_LOG.parameters"
code="$(exit_code_of env ALLOW_AWS_DEPLOY=1 "$LAB_DIR/up.sh" --system windows --ssh-public-key "$work/key.pub")"
[ "$code" = 0 ] && ok "up.sh --system windows runs to the end" || bad "up.sh --system windows runs to the end" "$(tail -n 5 "$work/output" | tr '\n' ' ')"
contains "$FAKE_LOG" "NamePrefix=crystal-lattice-build-windows VpcId=vpc-fake SubnetId=subnet-fake AmiId=ami-windows InstanceType=t3a.xlarge" "the Windows machine: Windows Server 2022, the same type"
contains "$FAKE_LOG" "--document-name AWS-RunPowerShellScript" "the Windows machine is told through PowerShell"
contains "$FAKE_LOG.parameters" "setup-windows-build-vm.ps1" "its bootstrap runs the setup script"
contains "$FAKE_LOG.parameters" "Add-WindowsCapability" "its bootstrap installs the OpenSSH server"
contains "$FAKE_LOG.parameters" "CRYSTAL_LATTICE_BUILD_TOOLS" "the tools go where every account finds them"
lacks "$FAKE_LOG.parameters" "@@" "no placeholder is left in the Windows bootstrap"

# 6. Local settings: the type and the region.
: > "$FAKE_LOG"
run env ALLOW_AWS_DEPLOY=1 CRYSTAL_LATTICE_BUILD_LAB_LINUX_INSTANCE_TYPE=t3.large CRYSTAL_LATTICE_BUILD_LAB_REGION=eu-west-1 \
  "$LAB_DIR/up.sh" --system linux --stack-name lab-region --ssh-public-key "$work/key.pub"
contains "$FAKE_LOG" "--region eu-west-1 cloudformation deploy" "the region is a local setting"
contains "$FAKE_LOG" "InstanceType=t3.large" "the instance type is a local setting"
: > "$FAKE_LOG"
run env ALLOW_AWS_DEPLOY=1 "$LAB_DIR/up.sh" --system linux --stack-name lab-type --instance-type m7i.xlarge --ssh-public-key "$work/key.pub"
contains "$FAKE_LOG" "InstanceType=m7i.xlarge" "the instance type is an option too"

# 7. run.sh: a command reaches the machine through the forward.
: > "$FAKE_LOG"
code="$(
  exit_code_of env FAKE_STACK_STATE=present "$LAB_DIR/run.sh" --system linux -- sh -c '
    printf "%s %s %s\n" "$CRYSTAL_LATTICE_LINUX_BUILD_USER" "$CRYSTAL_LATTICE_LINUX_BUILD_HOST" "$CRYSTAL_LATTICE_LINUX_BUILD_PORT"
    cat "$CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS"'
)"
[ "$code" = 0 ] && ok "run.sh runs the command" || bad "run.sh runs the command" "$(tail -n 5 "$work/output" | tr '\n' ' ')"
port="$(head -n 1 "$work/port")"
contains "$work/output" "ubuntu localhost $port" "the command gets the account, the address, and the port"
contains "$work/output" "[localhost]:$port ssh-ed25519 AAAAFAKEKEY" "and the machine's host key for that port"
contains "$FAKE_LOG" "ssm start-session --target i-fake --document-name AWS-StartPortForwardingSessionToRemoteHost" "the forward goes through SSM"
contains "$FAKE_LOG" '{"host":["localhost"],"portNumber":["22"],"localPortNumber":' "the Linux forward goes to the machine's localhost"
if nc -z 127.0.0.1 "$port" >/dev/null 2>&1; then bad "the forward is closed when the command ends"; else ok "the forward is closed when the command ends"; fi
code="$(exit_code_of env FAKE_STACK_STATE=present "$LAB_DIR/run.sh" --system windows --user builder --local-port 2264 -- sh -c 'printf "%s\n" "$CRYSTAL_LATTICE_WINDOWS_BUILD_USER"')"
[ "$code" = 0 ] && contains "$work/output" "builder" "the account and the port are options" || bad "the account and the port are options" "$(tail -n 3 "$work/output" | tr '\n' ' ')"
contains "$FAKE_LOG" '{"host":["10.0.0.5"],"portNumber":["22"],"localPortNumber":["2264"]}' "the Windows forward goes to the machine's own address: its agent refuses localhost"
if nc -z 127.0.0.1 2264 >/dev/null 2>&1; then bad "that forward is closed too"; else ok "that forward is closed too"; fi
run "$LAB_DIR/run.sh" --system linux --stack-name lab-none -- true
contains "$work/output" "There is no linux machine" "run.sh says when there is no machine"

# 7b. bootstrap.sh: the installation step again, on a machine that exists.
: > "$FAKE_LOG"
: > "$FAKE_LOG.parameters"
run env ALLOW_AWS_DEPLOY=1 "$LAB_DIR/bootstrap.sh" --system linux
[ -s "$work/state/crystal-lattice-build-linux.host.key" ] && ok "bootstrap.sh installs on the existing machine and reads its key" || bad "bootstrap.sh installs on the existing machine and reads its key" "$(tail -n 3 "$work/output" | tr '\n' ' ')"
contains "$FAKE_LOG" "ssm send-command --instance-ids i-fake --document-name AWS-RunShellScript" "bootstrap.sh sends the installation"
code="$(exit_code_of "$LAB_DIR/bootstrap.sh" --system linux)"
[ "$code" = 2 ] && ok "bootstrap.sh refuses without ALLOW_AWS_DEPLOY" || bad "bootstrap.sh refuses without ALLOW_AWS_DEPLOY" "exit $code"

# 8. status.sh.
run env FAKE_STACK_STATE=present "$LAB_DIR/status.sh" --system linux
contains "$work/output" "linux machine i-fake: running, t3a.xlarge, 0 hours since it started, 0.1664 USD an hour" "status.sh says what runs and what it costs"
run "$LAB_DIR/status.sh" --all --stack-name lab-none
contains "$work/output" "linux machine: none" "status.sh says when nothing runs"

# 9. bake.sh notes the image; down.sh deletes.
: > "$FAKE_LOG"
run env ALLOW_AWS_DEPLOY=1 FAKE_STACK_STATE=present "$LAB_DIR/bake.sh" --system linux
contains "$FAKE_LOG" "ec2 create-image --instance-id i-fake" "bake.sh makes an image of the machine"
contains "$FAKE_LOG" "ssm put-parameter --name /crystal-lattice/build-lab/linux/ami" "and notes it where up.sh looks"
: > "$FAKE_LOG"
run env ALLOW_AWS_DEPLOY=1 FAKE_STACK_STATE=present "$LAB_DIR/down.sh" --all
contains "$FAKE_LOG" "cloudformation delete-stack --stack-name crystal-lattice-build-linux" "down.sh --all deletes the Linux machine"
contains "$FAKE_LOG" "cloudformation delete-stack --stack-name crystal-lattice-build-windows" "and the Windows machine"
[ ! -e "$work/state/crystal-lattice-build-linux.host.key" ] && ok "and what it kept of them" || bad "and what it kept of them"

echo "$failures failure(s)"
exit "$failures"
