#!/usr/bin/env bash
# A stand-in for the AWS CLI, for the offline test: it records every call in
# $FAKE_LOG and answers what the lab expects. A session it is asked to start
# listens on the local port, as the real forward would.
set -euo pipefail
echo "$*" >> "$FAKE_LOG"
args=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --region|--profile) shift 2 ;;
    *) args+=("$1"); shift ;;
  esac
done
call="${args[*]}"
# The name of the stack a call is about (its option is the first argument).
stack_name() {
  local option="${1:---stack-name}"
  local i
  for i in "${!args[@]}"; do
    if [ "${args[$i]}" = "$option" ]; then
      stack_name="${args[$((i + 1))]}"
      return
    fi
  done
  stack_name=""
}
case "$call" in
  "ec2 describe-vpcs"*) echo "vpc-fake" ;;
  "ec2 describe-subnets"*) echo "subnet-fake" ;;
  "ec2 describe-images --owners 099720109477"*) echo "ami-public" ;;
  "ssm get-parameter --name /crystal-lattice/build-lab/"*) exit 255 ;;
  "ssm get-parameter"*) echo "ami-windows" ;;
  "pricing get-products"*)
    echo '{"PriceList":["{\"terms\":{\"OnDemand\":{\"1\":{\"priceDimensions\":{\"1\":{\"unit\":\"Hrs\",\"pricePerUnit\":{\"USD\":\"0.1664\"}}}}}}}"]}' ;;
  "cloudformation validate-template"*) echo "{}" ;;
  "cloudformation deploy"*)
    stack_name ""
    echo "$stack_name" >> "$FAKE_LOG.stacks" ;;
  "cloudformation delete-stack"*)
    stack_name ""
    grep -vxF "$stack_name" "$FAKE_LOG.stacks" > "$FAKE_LOG.stacks.new" || true
    mv "$FAKE_LOG.stacks.new" "$FAKE_LOG.stacks" ;;
  "ec2 create-image"*) echo "ami-fake" ;;
  "cloudformation wait"*|"ec2 wait"*|"ec2 reboot-instances"*|"ssm put-parameter"*|"ec2 deregister-image"*|"ssm delete-parameter"*) echo "ok" ;;
  "cloudformation describe-stacks"*)
    stack_name "--stack-name"
    grep -qxF "$stack_name" "$FAKE_LOG.stacks" 2>/dev/null || exit 255
    case "$call" in *PrivateIp*) echo "10.0.0.5" ;; *) echo "i-fake" ;; esac ;;
  "ssm describe-instance-information"*) echo "Online" ;;
  "ssm send-command"*)
    # Every command's parameters are kept, one JSON document per line.
    for argument in "${args[@]}"; do
      case "$argument" in file://*) cat "${argument#file://}" >> "$FAKE_LOG.parameters"; echo >> "$FAKE_LOG.parameters" ;; esac
    done
    echo "command-fake" ;;
  "ssm get-command-invocation"*)
    case "$call" in
      *StandardOutputContent*) printf '# localhost:22 SSH-2.0-OpenSSH\r\nlocalhost ssh-ed25519 AAAAFAKEKEY\r\n' ;;
      *) echo "Success" ;;
    esac ;;
  "ec2 describe-instances --instance-ids i-fake"*)
    case "$call" in
      *"Instances[0].State.Name"*) echo "running" ;;
      *) printf 'running\tt3a.xlarge\t%s\n' "$(date -u '+%Y-%m-%d %H:%M:%S+00:00')" ;;
    esac ;;
  "ec2 describe-images --owners self"*) echo "" ;;
  "ec2 describe-images --image-ids"*)
    case "$call" in
      *"Images[0].State"*) echo "available" ;;
      *) echo "ami-fake" ;;
    esac ;;
  "ssm start-session"*)
    python3 - "${args[${#args[@]}-1]}" <<'PY'
import json, os, socket, sys, time
parameters = json.loads(sys.argv[1])
port = int(parameters["localPortNumber"][0])
listener = socket.socket()
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", port))
listener.listen(1)
open(os.environ["FAKE_PORT_READY"], "w").write(str(port))
while True:
    time.sleep(1)
PY
    ;;
  *) echo "fake aws: unexpected call: $call" >&2; exit 3 ;;
esac
