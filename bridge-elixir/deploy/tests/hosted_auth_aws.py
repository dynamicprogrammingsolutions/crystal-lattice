"""Fresh EC2/CloudFront fixture for the hosted-auth SDK and browser E2E."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import time
from threading import RLock
from uuid import UUID

import boto3
from botocore.exceptions import ClientError, WaiterError
from playwright.sync_api import sync_playwright
import requests

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "bridge-elixir/deploy"


def absent(call, codes, **kwargs):
    try:
        call(**kwargs)
    except ClientError as error:
        if error.response["Error"]["Code"] in codes:
            return True
        raise
    return False


def eventually(check, timeout=360, interval=6):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(interval)
    raise RuntimeError(f"Timed out waiting for {check.__name__}")


def healthy(url):
    try:
        return requests.get(url, timeout=8).ok
    except requests.RequestException:
        return False


class Deployment:
    def __init__(self, directory, region, receipt, previous=None, single_host=False):
        self.directory = directory
        self.session = boto3.Session(region_name=region)
        account = self.session.client("sts").get_caller_identity()["Account"]
        self.region = region
        self.receipt = receipt
        if previous and previous["account"] != account:
            raise RuntimeError("The receipt belongs to a different AWS account")
        self.name = (
            previous["name"] if previous else f"cl-oidc-e2e-{secrets.token_hex(5)}"
        )
        if not re.fullmatch(r"cl-oidc-e2e-[a-f0-9]{10}", self.name):
            raise ValueError("Invalid E2E resource name")
        self.account = account
        self.bucket = f"{self.name}-{account}-{region}"
        self.repository = f"{self.name}/bridge"
        self.cf = self.session.client("cloudformation")
        self.s3 = self.session.client("s3")
        self.ecr = self.session.client("ecr")
        self.single_host = (previous or {}).get("single_host", single_host)
        suffixes = (
            ("single-host", "builder")
            if self.single_host
            else ("edge", "origin", "builder", "authentik")
        )
        self.stacks = [f"{self.name}-{suffix}" for suffix in suffixes]
        self.resources = (previous or {}).get("resources", {})
        self.storage = (previous or {}).get("storage", {})
        self.record_lock = RLock()
        self.created_bucket = (previous or {}).get("created_bucket", False)
        self.created_repo = (previous or {}).get("created_repo", False)
        self.deadline = time.monotonic() + 90 * 60
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("BRIDGE_", "COOKIE", "AWS_STACK_NAME"))
        }
        self.env.update(
            AWS_REGION=region,
            ALLOW_AWS_DEPLOY="1",
            BRIDGE_AWS_PURPOSE="hosted-auth-e2e",
            BRIDGE_SOURCE_BUCKET=self.bucket,
            BRIDGE_ECR_REPOSITORY=self.repository,
            BRIDGE_AWS_EC2_STATE_DIR=str(directory / "deploy-state"),
            BRIDGE_AUTH_MODE="oidc",
            BRIDGE_PAIRING_MODE="disabled",
            BRIDGE_OIDC_CLIENT_ID="crystal-bridge-public",
            BRIDGE_OIDC_AUDIENCE="crystal-bridge-public",
            PYTHON=sys.executable,
            BRIDGE_SINGLE_HOST_STATE_DIR=str(directory / "deploy-state"),
            BRIDGE_HOSTED_AUTH_LAYOUT="single-host" if self.single_host else "separate",
        )
        self.args = ["--stack-name", self.name, "--region", region]
        self.started = bool(previous)
        print(
            f"AWS account {account}, {region}, stacks {self.stacks}, bucket {self.bucket}",
            flush=True,
        )

    def record(self):
        with self.record_lock:
            record = dict(
                account=self.account,
                single_host=self.single_host,
                region=self.region,
                name=self.name,
                created_bucket=self.created_bucket,
                created_repo=self.created_repo,
                resources=self.resources,
                storage=self.storage,
            )
            pending = self.receipt.with_suffix(".tmp")
            pending.write_text(json.dumps(record, indent=2))
            pending.replace(self.receipt)

    def run(self, *args, private=False, cwd=ROOT, stream=False):
        # Never combine stdout with stderr: admin-password and admin-token return secrets on stdout.
        proc = subprocess.Popen(
            [str(arg) for arg in args],
            cwd=cwd,
            env=self.env,
            stdout=None if stream else subprocess.PIPE,
            start_new_session=True,
            text=True,
        )
        try:
            out, _ = proc.communicate(timeout=max(1, self.deadline - time.monotonic()))
        except BaseException:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise
        if proc.returncode:
            raise RuntimeError(
                f"{Path(args[0]).name} failed with status {proc.returncode}"
            )
        if private:
            return out.strip()
        return out

    def describe(self, stack):
        try:
            return self.cf.describe_stacks(StackName=stack)["Stacks"][0]
        except ClientError as error:
            if error.response["Error"][
                "Code"
            ] == "ValidationError" and "does not exist" in str(error):
                return None
            raise

    def up(self):
        if any(self.describe(stack) for stack in self.stacks):
            raise RuntimeError("Test stack name already exists")
        if not absent(
            self.ecr.describe_repositories,
            ["RepositoryNotFoundException"],
            repositoryNames=[self.repository],
        ):
            raise RuntimeError("Test repository already exists")
        if not absent(self.s3.head_bucket, ["404", "NoSuchBucket"], Bucket=self.bucket):
            raise RuntimeError("Test bucket already exists")
        self.started = True
        self.record()
        params = (
            {}
            if self.region == "us-east-1"
            else {"CreateBucketConfiguration": {"LocationConstraint": self.region}}
        )
        self.s3.create_bucket(Bucket=self.bucket, **params)
        self.created_bucket = True
        self.record()
        self.ecr.create_repository(
            repositoryName=self.repository,
            tags=[{"Key": "StackName", "Value": self.name}],
        )
        self.created_repo = True
        self.record()
        if self.single_host:
            self.up_single_host()
            return
        auth = DEPLOY / "authentik/aws/deploy.sh"
        print("Deploying fresh identity host and building bridge image", flush=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            build = pool.submit(self.run, DEPLOY / "aws-ec2/build.sh", *self.args)
            outputs = self.run(auth, "up", *self.args)
            values = dict(
                line.split("=", 1) for line in outputs.splitlines() if "=" in line
            )
            self.env["BRIDGE_OIDC_ISSUER"] = values["OidcIssuer"]
            self.env["AUTHENTIK_E2E_URL"] = values["AuthentikUrl"]
            for action in ("admin-password", "admin-token"):
                (self.directory / action).write_text(
                    self.run(auth, action, *self.args, private=True)
                )
            build.result()
        print("Deploying bridge origin and edge with the published issuer", flush=True)
        result = json.loads(self.run(DEPLOY / "aws-ec2/up.sh", *self.args, "--json"))
        self.env.update(
            BRIDGE_E2E_URL=result["bridgeWebSocketUrl"],
            BRIDGE_HOSTED_AUTH_DIR=str(self.directory),
        )
        self.env["BRIDGE_HOSTED_AUTH_STACK"] = self.name

    def up_single_host(self):
        script = DEPLOY / "aws-ec2-single-host/deploy.sh"
        print(
            "Building and deploying one Authentik/bridge EC2 host (t3.small)",
            flush=True,
        )
        self.run(script, "build", *self.args)
        result = json.loads(self.run(script, "up", *self.args, "--json"))
        self.env.update(
            BRIDGE_OIDC_ISSUER=result["oidcIssuer"],
            AUTHENTIK_E2E_URL=result["authentikUrl"],
            BRIDGE_E2E_URL=result["bridgeWebSocketUrl"],
            BRIDGE_HOSTED_AUTH_DIR=str(self.directory),
            BRIDGE_HOSTED_AUTH_STACK=self.name,
        )
        for action in ("admin-password", "admin-token"):
            (self.directory / action).write_text(
                self.run(script, action, *self.args, private=True)
            )
        inspect_host(self.env)

    def delete_stack(self, stack):
        record = self.describe(stack)
        if not record:
            return
        tags = {row["Key"]: row["Value"] for row in record["Tags"]}
        if (
            tags.get("StackName") != self.name
            or tags.get("Purpose") != "hosted-auth-e2e"
        ):
            raise RuntimeError(f"Unexpected owner for {stack}")
        stack_id = record["StackId"]
        resources = self.cf.list_stack_resources(StackName=stack_id)[
            "StackResourceSummaries"
        ]
        with self.record_lock:
            self.resources[stack] = [
                (row["ResourceType"], row["PhysicalResourceId"])
                for row in resources
                if row.get("PhysicalResourceId")
            ]
            for kind, resource in self.resources[stack]:
                if kind == "AWS::EC2::Instance":
                    instance = self.session.client("ec2").describe_instances(
                        InstanceIds=[resource]
                    )["Reservations"][0]["Instances"][0]
                    self.storage[resource] = dict(
                        volumes=[
                            row["Ebs"]["VolumeId"]
                            for row in instance.get("BlockDeviceMappings", [])
                            if row["Ebs"].get("DeleteOnTermination")
                        ],
                        interfaces=[
                            row["NetworkInterfaceId"]
                            for row in instance.get("NetworkInterfaces", [])
                            if row.get("Attachment", {}).get("DeleteOnTermination")
                        ],
                    )
            self.record()
        if record["StackStatus"] != "DELETE_IN_PROGRESS":
            self.cf.delete_stack(StackName=stack_id)
        self.cf.get_waiter("stack_delete_complete").wait(
            StackName=stack_id, WaiterConfig={"Delay": 15, "MaxAttempts": 180}
        )
        if self.describe(stack):
            raise RuntimeError(f"{stack} still exists after teardown")

    def remove_repository(self):
        if not self.created_repo:
            return
        params = {"repositoryNames": [self.repository]}
        if not absent(
            self.ecr.describe_repositories, ["RepositoryNotFoundException"], **params
        ):
            repo = self.ecr.describe_repositories(**params)["repositories"][0]
            tags = self.ecr.list_tags_for_resource(resourceArn=repo["repositoryArn"])[
                "tags"
            ]
            if {"Key": "StackName", "Value": self.name} not in tags:
                raise RuntimeError("Unexpected ECR repository owner")
            self.ecr.delete_repository(repositoryName=self.repository, force=True)
        if not absent(
            self.ecr.describe_repositories, ["RepositoryNotFoundException"], **params
        ):
            raise RuntimeError("ECR repository remains")

    def remove_bucket(self):
        if not self.created_bucket:
            return
        params = {"Bucket": self.bucket, "ExpectedBucketOwner": self.account}
        if not absent(self.s3.head_bucket, ["404", "NoSuchBucket"], **params):
            for key in ("authentik-source.tar.gz", "bridge-source.tar.gz"):
                self.s3.delete_object(**params, Key=f"{self.name}/{key}")
            self.s3.delete_bucket(**params)
        if not absent(self.s3.head_bucket, ["404", "NoSuchBucket"], **params):
            raise RuntimeError("Source bucket remains")

    def cleanup(self):
        if not self.started:
            return
        print(f"Cleaning up {self.name}", flush=True)
        errors = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = [pool.submit(self.delete_stack, name) for name in self.stacks]
            for result in results:
                try:
                    result.result()
                except Exception as error:
                    errors.append(str(error))
        self.record()
        for action in (self.remove_repository, self.remove_bucket):
            try:
                action()
            except Exception as error:
                errors.append(str(error))
        for rows in self.resources.values():
            for kind, resource in rows:
                if kind == "AWS::SecretsManager::Secret":
                    manager = self.session.client("secretsmanager")
                    eventually(
                        lambda: absent(
                            manager.describe_secret,
                            ["ResourceNotFoundException"],
                            SecretId=resource,
                        )
                    )
                elif kind == "AWS::CloudFront::Distribution":
                    if not absent(
                        self.session.client("cloudfront").get_distribution,
                        ["NoSuchDistribution"],
                        Id=resource,
                    ):
                        errors.append(f"Distribution {resource} remains")
                elif kind == "AWS::EC2::Instance":
                    self.session.client("ec2").get_waiter("instance_terminated").wait(
                        InstanceIds=[resource]
                    )
                elif kind == "AWS::Logs::LogGroup":
                    groups = self.session.client("logs").describe_log_groups(
                        logGroupNamePrefix=resource
                    )["logGroups"]
                    if any(g["logGroupName"] == resource for g in groups):
                        errors.append(f"Log group {resource} remains")
                elif kind == "AWS::SSM::Association":
                    if not absent(
                        self.session.client("ssm").describe_association,
                        ["AssociationDoesNotExist"],
                        AssociationId=resource,
                    ):
                        errors.append(f"SSM association {resource} remains")
                elif kind == "AWS::CodeBuild::Project":
                    if self.session.client("codebuild").batch_get_projects(
                        names=[resource]
                    )["projects"]:
                        errors.append(f"Build project {resource} remains")
        ec2 = self.session.client("ec2")
        for storage in self.storage.values():
            for volume in storage["volumes"]:
                if not absent(
                    ec2.describe_volumes, ["InvalidVolume.NotFound"], VolumeIds=[volume]
                ):
                    errors.append(f"Root disk {volume} remains")
            for interface in storage["interfaces"]:
                if not absent(
                    ec2.describe_network_interfaces,
                    ["InvalidNetworkInterfaceID.NotFound"],
                    NetworkInterfaceIds=[interface],
                ):
                    errors.append(f"Network interface {interface} remains")
        if errors:
            raise RuntimeError("; ".join(errors))
        self.receipt.unlink(missing_ok=True)
        print(f"Verified cleanup of {self.name}", flush=True)


def owned_instances(env):
    session = boto3.Session(region_name=env["AWS_REGION"])
    name = env["BRIDGE_HOSTED_AUTH_STACK"]
    if not re.fullmatch(r"cl-oidc-e2e-[a-f0-9]{10}", name):
        raise ValueError("Invalid E2E stack name")
    cf = session.client("cloudformation")
    single = env.get("BRIDGE_HOSTED_AUTH_LAYOUT") == "single-host"
    suffixes = ("single-host",) if single else ("origin", "authentik")
    ids = []
    for suffix in suffixes:
        stack = cf.describe_stacks(StackName=name + "-" + suffix)["Stacks"][0]
        tags = {row["Key"]: row["Value"] for row in stack["Tags"]}
        if tags.get("StackName") != name or tags.get("Purpose") != "hosted-auth-e2e":
            raise RuntimeError("Unexpected owner for test target")
        resources = cf.list_stack_resources(StackName=stack["StackId"])[
            "StackResourceSummaries"
        ]
        ids.extend(
            row["PhysicalResourceId"]
            for row in resources
            if row["ResourceType"] == "AWS::EC2::Instance"
        )
    if len(set(ids)) != (1 if single else 2):
        raise RuntimeError("Unexpected test instance count")
    return session, ids


def shell_output(session, instance, command):
    ssm = session.client("ssm")
    command_id = ssm.send_command(
        DocumentName="AWS-RunShellScript",
        InstanceIds=[instance],
        Parameters={"commands": [command]},
    )["Command"]["CommandId"]
    ssm.get_waiter("command_executed").wait(CommandId=command_id, InstanceId=instance)
    result = ssm.get_command_invocation(CommandId=command_id, InstanceId=instance)
    if result["Status"] != "Success":
        raise RuntimeError("Owned test host inspection failed")
    return result["StandardOutputContent"].strip()


def inspect_host(env):
    session, ids = owned_instances(env)
    if len(ids) != 1:
        raise RuntimeError("Memory acceptance requires one combined host")
    command = """python3 - <<'INSPECT'
import json, pathlib, subprocess
mem = {line.split(':')[0]: int(line.split()[1])*1024 for line in pathlib.Path('/proc/meminfo').read_text().splitlines() if ':' in line and len(line.split()) >= 2}
oom = dict(line.split() for line in pathlib.Path('/proc/vmstat').read_text().splitlines())['oom_kill']
containers = []
for container in subprocess.check_output(['docker','ps','-aq'], text=True).split():
    data = json.loads(subprocess.check_output(['docker','inspect',container], text=True))[0]
    state = data['State']
    peak = None
    if state['Running']:
        path = pathlib.Path('/proc')/str(state['Pid'])/'cgroup'
        group = next(line.split(':',2)[2] for line in path.read_text().splitlines() if line.startswith('0::'))
        counter = pathlib.Path('/sys/fs/cgroup')/group.lstrip('/')/'memory.peak'
        if counter.exists(): peak = int(counter.read_text())
    containers.append(dict(service=data['Config']['Labels'].get('com.docker.compose.service'), running=state['Running'], oom_killed=state['OOMKilled'], memory_peak_bytes=peak))
print(json.dumps(dict(mem_total_bytes=mem['MemTotal'], mem_available_bytes=mem['MemAvailable'], oom_kills=int(oom), containers=containers)))
INSPECT"""
    metrics = json.loads(shell_output(session, ids[0], command))
    expected = {"bridge", "authentik-server", "authentik-worker", "postgresql"}
    if {row["service"] for row in metrics["containers"]} != expected:
        raise RuntimeError(
            "The combined host does not run exactly the four production services"
        )
    if metrics["oom_kills"] or any(
        not row["running"] or row["oom_killed"] for row in metrics["containers"]
    ):
        raise RuntimeError(
            "The combined host experienced an OOM kill or stopped service"
        )
    if not 1.8 * 1024**3 < metrics["mem_total_bytes"] <= 2 * 1024**3:
        raise RuntimeError(
            "The acceptance instance does not have the requested 2 GiB capacity"
        )
    instance = session.client("ec2").describe_instances(InstanceIds=ids)[
        "Reservations"
    ][0]["Instances"][0]
    metrics.update(instance_id=ids[0], instance_type=instance["InstanceType"])
    print(json.dumps(metrics), flush=True)


def reboot():
    session, ids = owned_instances(os.environ)
    ssm = session.client("ssm")

    def boot_id(instance):
        command = ssm.send_command(
            DocumentName="AWS-RunShellScript",
            InstanceIds=[instance],
            Parameters={"commands": ["cat /proc/sys/kernel/random/boot_id"]},
        )["Command"]["CommandId"]
        ssm.get_waiter("command_executed").wait(CommandId=command, InstanceId=instance)
        return UUID(
            ssm.get_command_invocation(CommandId=command, InstanceId=instance)[
                "StandardOutputContent"
            ].strip()
        )

    previous = {instance: boot_id(instance) for instance in ids}
    session.client("ec2").reboot_instances(InstanceIds=ids)

    def both_rebooted():
        try:
            return all(boot_id(instance) != previous[instance] for instance in ids)
        except (ClientError, WaiterError):
            return False

    eventually(both_rebooted, timeout=600)
    eventually(lambda: healthy(os.environ["AUTHENTIK_E2E_URL"] + "/-/health/live/"))
    eventually(
        lambda: healthy(
            os.environ["BRIDGE_E2E_URL"]
            .replace("wss:", "https:")
            .split("/ws/websocket")[0]
            + "/health"
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reboot", action="store_true")
    mode.add_argument("--inspect-host", action="store_true")
    parser.add_argument("--single-host", action="store_true")
    mode.add_argument("--cleanup-receipt", type=Path)
    args = parser.parse_args()
    if os.environ.get("RUN_AWS_BRIDGE_TESTS") != "1":
        parser.error("Select the gated AWS integration command")
    if args.inspect_host:
        inspect_host(os.environ)
        return
    if args.reboot:
        reboot()
        return
    os.umask(0o077)

    def interrupt(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    with tempfile.TemporaryDirectory(prefix="cl-oidc-e2e-") as tmp:
        directory = Path(tmp)
        receipt = args.cleanup_receipt or directory.with_suffix(".json")
        if args.cleanup_receipt:
            previous = json.loads(receipt.read_text())
            Deployment(directory, previous["region"], receipt, previous).cleanup()
            return
        with sync_playwright() as playwright:
            playwright.chromium.launch().close()
        deployment = Deployment(
            directory,
            os.environ.get("AWS_REGION", "eu-west-1"),
            receipt,
            single_host=args.single_host,
        )
        print(f"Cleanup receipt: {receipt}", flush=True)
        try:
            deployment.up()
            deployment.run(
                "npm",
                "exec",
                "--",
                "vitest",
                "run",
                "--config",
                "vitest.integration.config.ts",
                "src/integration/__tests__/bridge.aws-auth.e2e.integration.test.ts",
                cwd=ROOT / "packages/frontend-sdk",
                stream=True,
            )
        finally:
            deployment.cleanup()


if __name__ == "__main__":
    main()
