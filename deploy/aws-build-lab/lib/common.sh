#!/usr/bin/env bash
#
# Shared by the commands of the build lab (up, down, status, forward, run,
# bake): the options, the AWS calls, and what is kept between runs.
#
# The lab keeps nothing but the host keys of its machines, under .state/
# (ignored by git): a machine is found through its stack.

set -euo pipefail

LAB_DIR="${LAB_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)}"
REPO_ROOT="${REPO_ROOT:-$(cd "$LAB_DIR/../.." && pwd)}"
PACKAGE="$REPO_ROOT/desktop/crystal-lattice-manage"
#: The host keys of the machines, between runs; ignored by git.
STATE_DIR="${CRYSTAL_LATTICE_BUILD_LAB_STATE_DIR:-$LAB_DIR/.state}"

DEFAULT_REGION="us-west-2"
DEFAULT_INSTANCE_TYPE="t3a.xlarge"
DEFAULT_STACK_NAME="crystal-lattice-build"
#: Where bake.sh notes the image of each system: <prefix>/<system>/ami.
BAKED_IMAGE_PARAMETER="/crystal-lattice/build-lab"
SELF_SHUTDOWN_MINUTES=180

STACK_NAME="$DEFAULT_STACK_NAME"
SYSTEM=""
REGION="${CRYSTAL_LATTICE_BUILD_LAB_REGION:-${AWS_REGION:-$DEFAULT_REGION}}"
PROFILE="${AWS_PROFILE:-}"
VPC_ID=""
SUBNET_ID=""
INSTANCE_TYPE=""
AMI=""
AMI_WAS_BAKED=0
SSH_PUBLIC_KEY="${CRYSTAL_LATTICE_BUILD_LAB_SSH_PUBLIC_KEY:-$HOME/.ssh/id_ed25519.pub}"
BUILD_USER=""
LOCAL_PORT=""
SKIP_SETUP=0
FRESH=0
REFRESH_KEY=0
ALL_SYSTEMS=0
WITH_IMAGES=0
JSON_OUTPUT=0
REST=()

die() {
  echo "$*" >&2
  exit 1
}

uppercase() {
  # In capitals: what was given, else the system.
  printf '%s' "${1:-$SYSTEM}" | tr '[:lower:]' '[:upper:]'
}

stack_of() {
  printf '%s-%s\n' "$STACK_NAME" "$SYSTEM"
}

state_path() {
  printf '%s/%s.%s\n' "$STATE_DIR" "$(stack_of)" "$1"
}

require_system() {
  case "$SYSTEM" in
    linux|windows) ;;
    "") die "Give --system linux or --system windows." ;;
    *) die "Not a system of the lab: $SYSTEM" ;;
  esac
}

usage_common() {
  cat <<'USAGE'
Common options:
  --system linux|windows      the machine; every command needs it
  --stack-name NAME           prefix of each system's stack (default: crystal-lattice-build)
  --region REGION             default: us-west-2 (Oregon), or CRYSTAL_LATTICE_BUILD_LAB_REGION
  --profile NAME              the AWS CLI profile (default: the CLI's own default)
  --vpc-id VPC_ID             default: the default VPC
  --subnet-id SUBNET_ID       default: a default subnet of the VPC
  --instance-type TYPE        default: t3a.xlarge, or CRYSTAL_LATTICE_BUILD_LAB_<SYSTEM>_INSTANCE_TYPE
  --ami ID                    default: the image bake.sh noted, else the system's current public one
  --user NAME                 the account that builds (default: ubuntu, Administrator)
  --ssh-public-key PATH       the key the machine accepts (default: ~/.ssh/id_ed25519.pub)
  --local-port PORT           the local port of a forward (default: a free one)
  --skip-setup                up.sh installs nothing (for an image that has the tools)
  --fresh                     up.sh installs even when a baked image exists
  --refresh-key               forward.sh reads the machine's host key again
  --all                       down.sh and status.sh take both systems
  --with-images               down.sh deletes the images bake.sh made too
  --json

The price of an instance is about $0.17 an hour for Linux and $0.25 for
Windows at the default type; `up.sh` reads the current price before it
creates anything. A machine terminates itself three hours after it starts,
whatever became of the one that started it.
USAGE
}

parse_common_args() {
  REST=()
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --) shift; REST=("$@"); break ;;
      --system) SYSTEM="$2"; shift 2 ;;
      --stack-name) STACK_NAME="$2"; shift 2 ;;
      --region) REGION="$2"; shift 2 ;;
      --profile) PROFILE="$2"; shift 2 ;;
      --vpc-id) VPC_ID="$2"; shift 2 ;;
      --subnet-id) SUBNET_ID="$2"; shift 2 ;;
      --instance-type) INSTANCE_TYPE="$2"; shift 2 ;;
      --ami) AMI="$2"; shift 2 ;;
      --user) BUILD_USER="$2"; shift 2 ;;
      --ssh-public-key) SSH_PUBLIC_KEY="$2"; shift 2 ;;
      --local-port) LOCAL_PORT="$2"; shift 2 ;;
      --skip-setup) SKIP_SETUP=1; shift ;;
      --fresh) FRESH=1; shift ;;
      --refresh-key) REFRESH_KEY=1; shift ;;
      --all) ALL_SYSTEMS=1; shift ;;
      --with-images) WITH_IMAGES=1; shift ;;
      --json) JSON_OUTPUT=1; shift ;;
      --help|-h) usage_common; exit 0 ;;
      *) die "Unknown option: $1 (see --help)" ;;
    esac
  done
}

require_aws_deploy_enabled() {
  if [ "${ALLOW_AWS_DEPLOY:-}" != "1" ]; then
    echo "Set ALLOW_AWS_DEPLOY=1 to create, change, or delete AWS resources." >&2
    exit 2
  fi
}

aws_cli() {
  # `aws` with the region given, and the profile only when one was named.
  local region="$1"
  shift
  if [ -n "$PROFILE" ]; then
    aws --profile "$PROFILE" --region "$region" "$@"
  else
    aws --region "$region" "$@"
  fi
}

aws_out() {
  aws_cli "$REGION" "$@"
}

stack_exists() {
  aws_out cloudformation describe-stacks --stack-name "$(stack_of)" >/dev/null 2>&1
}

stack_output() {
  local key="$1"
  aws_out cloudformation describe-stacks \
    --stack-name "$(stack_of)" \
    --query "Stacks[0].Outputs[?OutputKey=='$key'].OutputValue | [0]" \
    --output text
}

instance_id() {
  stack_output InstanceId
}

default_instance_type() {
  local name="CRYSTAL_LATTICE_BUILD_LAB_$(uppercase)_INSTANCE_TYPE"
  printf '%s\n' "${!name:-$DEFAULT_INSTANCE_TYPE}"
}

default_user() {
  case "$SYSTEM" in
    linux) printf 'ubuntu\n' ;;
    windows) printf 'Administrator\n' ;;
  esac
}

resolve_default_vpc_and_subnet() {
  if [ -z "$VPC_ID" ]; then
    VPC_ID="$(
      aws_out ec2 describe-vpcs \
        --filters Name=is-default,Values=true \
        --query 'Vpcs[0].VpcId' \
        --output text
    )"
    if [ -z "$VPC_ID" ] || [ "$VPC_ID" = "None" ]; then
      die "Could not find the default VPC. Pass --vpc-id and --subnet-id."
    fi
  fi
  if [ -z "$SUBNET_ID" ]; then
    SUBNET_ID="$(
      aws_out ec2 describe-subnets \
        --filters "Name=vpc-id,Values=$VPC_ID" Name=default-for-az,Values=true \
        --query 'Subnets[0].SubnetId' \
        --output text
    )"
    if [ -z "$SUBNET_ID" ] || [ "$SUBNET_ID" = "None" ]; then
      die "Could not find a default subnet in $VPC_ID. Pass --subnet-id."
    fi
  fi
}

baked_ami() {
  # The image bake.sh noted for this system, when it still exists.
  local ami
  ami="$(
    aws_out ssm get-parameter --name "$BAKED_IMAGE_PARAMETER/$SYSTEM/ami" \
      --query Parameter.Value --output text 2>/dev/null || true
  )"
  if [ -z "$ami" ] || [ "$ami" = "None" ]; then
    return 1
  fi
  aws_out ec2 describe-images --image-ids "$ami" \
    --filters Name=state,Values=available \
    --query 'Images[0].ImageId' --output text 2>/dev/null | grep -q '^ami-' || return 1
  printf '%s\n' "$ami"
}

resolve_ami() {
  if [ -n "$AMI" ]; then
    return
  fi
  if [ "$FRESH" -eq 0 ] && AMI="$(baked_ami)"; then
    AMI_WAS_BAKED=1
    return
  fi
  case "$SYSTEM" in
    linux)
      # Ubuntu 22.04 for x64, the newest one Canonical publishes: the system
      # of the Linux build image, and the oldest the packages are meant to
      # run on. (Canonical publishes no public parameter for its images.)
      AMI="$(
        aws_out ec2 describe-images --owners 099720109477 \
          --filters "Name=name,Values=ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*" \
            "Name=state,Values=available" \
          --query 'sort_by(Images,&CreationDate)[-1].ImageId' \
          --output text
      )"
      ;;
    windows)
      AMI="$(
        aws_out ssm get-parameter \
          --name /aws/service/ami-windows-latest/Windows_Server-2022-English-Full-Base \
          --query Parameter.Value --output text
      )"
      ;;
  esac
  [ -n "$AMI" ] && [ "$AMI" != "None" ] || die "No image was found for $SYSTEM in $REGION."
}

price_per_hour() {
  # The on-demand price of an hour of the instance type, from the price list
  # service (which lives in us-east-1); nothing when it cannot be read.
  local operating="Linux"
  [ "$SYSTEM" = windows ] && operating="Windows"
  aws_cli us-east-1 pricing get-products \
    --service-code AmazonEC2 \
    --max-results 1 \
    --filters \
      "Type=TERM_MATCH,Field=instanceType,Value=$INSTANCE_TYPE" \
      "Type=TERM_MATCH,Field=regionCode,Value=$REGION" \
      "Type=TERM_MATCH,Field=operatingSystem,Value=$operating" \
      "Type=TERM_MATCH,Field=preInstalledSw,Value=NA" \
      "Type=TERM_MATCH,Field=tenancy,Value=Shared" \
      "Type=TERM_MATCH,Field=capacitystatus,Value=Used" \
    --output json 2>/dev/null </dev/null | python3 -c '
import json, sys

try:
    data = json.load(sys.stdin)
except ValueError:
    raise SystemExit(0)
for item in data.get("PriceList", []):
    terms = (json.loads(item) if isinstance(item, str) else item)["terms"]["OnDemand"]
    for term in terms.values():
        for dimension in term["priceDimensions"].values():
            if dimension.get("unit") in ("Hrs", "hours"):
                print(dimension["pricePerUnit"]["USD"])
                raise SystemExit(0)
' || true
}

wait_for_ssm_instance() {
  local instance_id="$1"
  local label="$2"
  local deadline=$((SECONDS + 1500))
  local status
  echo "Waiting for the $label machine to register with SSM: $instance_id" >&2
  while [ "$SECONDS" -lt "$deadline" ]; do
    status="$(
      aws_out ssm describe-instance-information \
        --filters "Key=InstanceIds,Values=$instance_id" \
        --query 'InstanceInformationList[0].PingStatus' \
        --output text 2>/dev/null || true
    )"
    if [ "$status" = "Online" ]; then
      return 0
    fi
    sleep 10
  done
  echo "Timed out waiting for the $label machine to register with SSM: $instance_id" >&2
  return 1
}

send_ssm_command() {
  # Run a script on the machine through SSM; print the command's id.
  local system="$1"
  local document="AWS-RunShellScript"
  local script="$2"
  local parameters
  [ "$system" = windows ] && document="AWS-RunPowerShellScript"
  parameters="$(mktemp -t crystal-lattice-build-lab.parameters.XXXXXX)"
  python3 - "$parameters" "$script" <<'PY'
import json, sys

with open(sys.argv[1], "w", encoding="utf-8") as handle:
    json.dump({"commands": [sys.argv[2]]}, handle)
PY
  local command_id
  command_id="$(
    aws_out ssm send-command \
      --instance-ids "$3" \
      --document-name "$document" \
      --parameters "file://$parameters" \
      --comment "crystal-lattice build lab" \
      --query Command.CommandId \
      --output text
  )"
  rm -f "$parameters"
  printf '%s\n' "$command_id"
}

wait_ssm_command() {
  local command_id="$1"
  local instance_id="$2"
  local timeout="${3:-900}"
  local deadline=$((SECONDS + timeout))
  local status
  while [ "$SECONDS" -lt "$deadline" ]; do
    status="$(
      aws_out ssm get-command-invocation \
        --command-id "$command_id" \
        --instance-id "$instance_id" \
        --query Status \
        --output text 2>/dev/null || true
    )"
    case "$status" in
      Success) return 0 ;;
      Failed|Cancelled|TimedOut|Cancelling)
        aws_out ssm get-command-invocation \
          --command-id "$command_id" \
          --instance-id "$instance_id" \
          --query '{Status:Status,Stdout:StandardOutputContent,Stderr:StandardErrorContent}' \
          --output json >&2 || true
        return 1
        ;;
    esac
    sleep 5
  done
  echo "Timed out waiting for the command $command_id on $instance_id" >&2
  return 1
}

ssm_output() {
  aws_out ssm get-command-invocation \
    --command-id "$1" --instance-id "$2" \
    --query StandardOutputContent --output text
}

base64_file_one_line() {
  if base64 --help 2>&1 | grep -q -- '-w'; then
    base64 -w 0 "$1"
  else
    base64 < "$1" | tr -d '\n'
  fi
}

fill_bootstrap() {
  # The bootstrap script of the system with its placeholders filled: the
  # public key, the setup script, and the files it reads.
  python3 - "$LAB_DIR/bootstrap/$1" "$SSH_PUBLIC_KEY" "$PACKAGE" "$BUILD_USER" <<'PY'
import base64, pathlib, re, sys

script = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
package = pathlib.Path(sys.argv[3])
encoded = lambda path: base64.b64encode(path.read_bytes()).decode("ascii")
fills = {
    "@@PUBLIC_KEY@@": pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").strip(),
    "@@USER@@": sys.argv[4],
}
files = {
    "@@SETUP@@": package / "scripts" / ("setup-linux-build-machine.sh" if "linux" in sys.argv[1] else "setup-windows-build-vm.ps1"),
    "@@TOOLS@@": package / "scripts" / "windows-tools.txt",
    "@@PACKAGES@@": package / "scripts" / "linux-packages.txt",
    "@@NODE_VERSION@@": package / ".node-version",
    "@@RUST_TOOLCHAIN@@": package / "src-tauri" / "rust-toolchain.toml",
}
for placeholder, path in files.items():
    if placeholder in script:
        script = script.replace(placeholder, encoded(path))
for placeholder, value in fills.items():
    script = script.replace(placeholder, value)
# A placeholder is a name in capitals between two at signs; a comment may
# mention the form.
left = [line for line in script.splitlines() if re.search(r"@@[A-Z_]+@@", line)]
if left:
    raise SystemExit("a placeholder was left in the bootstrap script: " + left[0])
sys.stdout.write(script)
PY
}

fetch_host_key() {
  # The machine's host key, read through SSM (a channel that is already
  # authenticated), so that SSH can be told it beforehand.
  local instance_id="$1"
  local script command_id
  if [ "$SYSTEM" = windows ]; then
    script='& "$env:WINDIR\System32\OpenSSH\ssh-keyscan.exe" -t ed25519 localhost 2>$null'
  else
    script='ssh-keyscan -t ed25519 localhost 2>/dev/null'
  fi
  command_id="$(send_ssm_command "$SYSTEM" "$script" "$instance_id")"
  wait_ssm_command "$command_id" "$instance_id" 120
  ssm_output "$command_id" "$instance_id" | awk '$2 == "ssh-ed25519" { print $2 " " $3; exit }'
}

known_hosts_for() {
  # A file naming the machine's key for the local port of a forward.
  local port="$1"
  local key_file
  key_file="$(state_path host.key)"
  [ -s "$key_file" ] || die "No host key of $(stack_of) yet: up.sh reads it, or forward.sh --refresh-key."
  mkdir -p "$STATE_DIR"
  printf '[localhost]:%s %s\n' "$port" "$(cat "$key_file")" > "$(state_path "$port.known_hosts")"
  state_path "$port.known_hosts"
}

free_port() {
  python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])'
}

forward_host() {
  # Where a forward goes to on the machine: its own address, because the
  # Windows agent refuses "localhost" ("Forwarding to IP address localhost is
  # forbidden").
  if [ "$SYSTEM" = windows ]; then stack_output PrivateIp; else printf 'localhost\n'; fi
}

forward_command() {
  # The arguments of a forward of the machine's SSH port to a local port.
  local host
  host="$(forward_host)"
  FORWARD_COMMAND=(aws)
  [ -n "$PROFILE" ] && FORWARD_COMMAND+=(--profile "$PROFILE")
  FORWARD_COMMAND+=(
    --region "$REGION"
    ssm start-session
    --target "$1"
    --document-name AWS-StartPortForwardingSessionToRemoteHost
    --parameters "$(printf '{"host":["%s"],"portNumber":["22"],"localPortNumber":["%s"]}' "$host" "$2")"
  )
}

start_forward() {
  # In the foreground: the local port leads to the machine's SSH port, through
  # SSM. No port of the machine is open to the network.
  forward_command "$1" "$2"
  "${FORWARD_COMMAND[@]}"
}

start_forward_in_background() {
  # The forward as a process group of its own, so that it can be stopped
  # whole: the CLI starts the session-manager plugin as its child.
  forward_command "$1" "$2"
  python3 -c 'import os, sys; os.setpgrp(); os.execvp(sys.argv[1], sys.argv[1:])' \
    "${FORWARD_COMMAND[@]}" > "$(state_path forward.log)" 2>&1 &
}

wait_for_port() {
  local port="$1"
  local deadline=$((SECONDS + 90))
  while [ "$SECONDS" -lt "$deadline" ]; do
    if nc -z 127.0.0.1 "$port" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  echo "The forward on local port $port did not open; see $(state_path forward.log)" >&2
  return 1
}

install_tools() {
  # The build tools on a machine that is up, and its host key for SSH.
  local instance="$1"
  local bootstrap="linux.sh" script command_id timeout=2400
  [ "$SYSTEM" = windows ] && bootstrap="windows.ps1" && timeout=3600
  if [ "$AMI_WAS_BAKED" -eq 1 ]; then
    echo "   the image was baked with the tools: nothing to install."
  elif [ "$SKIP_SETUP" -eq 0 ]; then
    echo "== installing the build tools on the machine (Linux: a few minutes; Windows: about 20)"
    script="$(fill_bootstrap "$bootstrap")"
    command_id="$(send_ssm_command "$SYSTEM" "$script" "$instance")"
    if ! wait_ssm_command "$command_id" "$instance" "$timeout"; then
      ssm_output "$command_id" "$instance" | tail -n 40 >&2 || true
      die "The tools could not be installed. The machine stays for a look (status.sh, forward.sh) until it terminates itself; bootstrap.sh tries again."
    fi
    ssm_output "$command_id" "$instance" | grep -E '^(==|version|rustc|node|Python|Build Tools|LLVM installer|clang)' | tail -n 14 || true
  fi
  mkdir -p "$STATE_DIR"
  fetch_host_key "$instance" > "$(state_path host.key)"
  [ -s "$(state_path host.key)" ] || die "The host key of the machine could not be read through SSM."
}

ready_message() {
  # What to do next, once a machine is ready.
  local instance="$1"
  local system="$SYSTEM" region="$REGION" user="$BUILD_USER" system_upper
  local type="${INSTANCE_TYPE:-$(default_instance_type)}"
  system_upper="$(uppercase)"
  if [ "$JSON_OUTPUT" -eq 1 ]; then
    printf '{"system":"%s","region":"%s","instance_id":"%s","instance_type":"%s","ami":"%s","baked":%s,"user":"%s"}\n' \
      "$SYSTEM" "$REGION" "$instance" "$type" "$AMI" "$AMI_WAS_BAKED" "$BUILD_USER"
    return
  fi
  local target="linux-amd64" forms="app app-with-cli" package="python3 desktop/crystal-lattice-manage/scripts"
  [ "$SYSTEM" = windows ] && target="windows-amd64" && forms="app app-with-cli cli"
  cat <<EOF

The $system machine is ready.

  instance: $instance ($type, $region)
  account:  $user
  forms:     $forms
  it terminates itself ${SELF_SHUTDOWN_MINUTES} minutes after it started.

Build there, from the repository root (one form per command):

  deploy/aws-build-lab/run.sh --system $system -- $package/build.py build --target $target --form app

Check what was built there, once per form:

  deploy/aws-build-lab/run.sh --system $system -- $package/package-check.py $system --directory $package/../build/release/<version>/$target/app

A shell on the machine, in another terminal:

  deploy/aws-build-lab/forward.sh --system $system

Done: deploy/aws-build-lab/down.sh --system $system
EOF
}

machine_description() {
  # One line per existing machine: instance, state, type, hours since it
  # started, and what an hour costs.
  local instance state type started hours price
  instance="$(instance_id)"
  started="$(
    aws_out ec2 describe-instances --instance-ids "$instance" \
      --query 'Reservations[0].Instances[0].[State.Name,InstanceType,LaunchTime]' \
      --output text
  )"
  state="$(printf '%s' "$started" | awk '{print $1}')"
  type="$(printf '%s' "$started" | awk '{print $2}')"
  hours="$(
    printf '%s' "$started" | python3 -c '
import datetime, sys
fields = sys.stdin.read().split()
# The CLI prints 2026-12-22T14:52:04+00:00; the stand-in of the offline test, a space.
launched = datetime.datetime.fromisoformat(" ".join(fields[2:]))
print(int((datetime.datetime.now(datetime.timezone.utc) - launched).total_seconds() // 3600))
'
  )"
  price="$(
    INSTANCE_TYPE="$type" price_per_hour
  )"
  printf '%s machine %s: %s, %s, %s hours since it started%s\n' \
    "$SYSTEM" "$instance" "$state" "$type" "$hours" \
    "$( [ -n "$price" ] && printf ', %s USD an hour' "$price" )"
}
