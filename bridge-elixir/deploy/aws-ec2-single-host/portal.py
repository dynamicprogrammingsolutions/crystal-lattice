"""Manage the independent portal stack on the single-host EC2 installation."""

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import sys
import time

from botocore.exceptions import ClientError
import boto3
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "authentik/portal"))
from bootstrap import Issuer, provision, wait_for_blueprints  # noqa: E402


def outputs(stack):
    return {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}


def mail_settings():
    values = {}
    for key in (
        "HOST",
        "PORT",
        "USERNAME",
        "PASSWORD",
        "USE_TLS",
        "USE_SSL",
        "FROM",
        "TIMEOUT",
    ):
        name = "AUTHENTIK_EMAIL__" + key
        if name in os.environ:
            values[name] = os.environ[name]
    for key in ("HOST", "FROM"):
        if not values.get("AUTHENTIK_EMAIL__" + key):
            raise ValueError(f"Set AUTHENTIK_EMAIL__{key}")
    tls = values.get("AUTHENTIK_EMAIL__USE_TLS", "true")
    ssl = values.get("AUTHENTIK_EMAIL__USE_SSL", "false")
    if (tls, ssl) not in [("true", "false"), ("false", "true"), ("false", "false")]:
        raise ValueError("Choose STARTTLS or implicit TLS, never both")
    if not 0 < int(values.get("AUTHENTIK_EMAIL__PORT", "587")) <= 65535:
        raise ValueError("Invalid SMTP port")
    if any(
        "\n" in value or "\r" in value or "\x00" in value for value in values.values()
    ):
        raise ValueError("Expected single-line settings")
    return values


class Portal:
    def __init__(self, name, region):
        self.name = name
        self.region = region
        self.session = boto3.Session(region_name=region)
        self.cf = self.session.client("cloudformation")
        self.manager = self.session.client("secretsmanager")
        self.stack = name + "-portal"
        self.base = name + "-single-host"
        record = self.describe(self.base)
        self.host = outputs(record)
        self.instance = self.host["InstanceId"]
        self.params = {
            v["ParameterKey"]: v["ParameterValue"] for v in record["Parameters"]
        }
        self.bucket = self.params["SourceBucket"]
        self.repository = self.params["BridgeRepository"]
        self.auth = self.host["AuthentikUrl"]
        self.public = self.host["BridgeHttpUrl"].removesuffix("/health")

    def describe(self, name):
        stack = self.cf.describe_stacks(StackName=name)["Stacks"][0]
        tags = {i["Key"]: i["Value"] for i in stack["Tags"]}
        if (
            tags.get("StackName") != self.name
            or tags.get("Component") != "bridge"
            or tags.get("Purpose") != os.environ.get("BRIDGE_AWS_PURPOSE", "user")
        ):
            raise ValueError("Unexpected stack ownership")
        if stack["StackStatus"] not in (
            "CREATE_COMPLETE",
            "UPDATE_COMPLETE",
            "UPDATE_ROLLBACK_COMPLETE",
        ):
            raise RuntimeError(f"Stack {name} is {stack['StackStatus']}")
        return stack

    def bridge_origin(self):
        # Never remove an existing CloudFront distribution during an upgrade.
        try:
            existing = outputs(self.describe(self.stack))
        except ClientError as error:
            if error.response["Error"][
                "Code"
            ] != "ValidationError" or "does not exist" not in str(error):
                raise
            return self.public
        return self.public if existing["PortalUrl"] == self.public else ""

    def edge(self):
        host = self.session.client("ec2").describe_instances(
            InstanceIds=[self.instance]
        )["Reservations"][0]["Instances"][0]
        role = self.cf.describe_stack_resource(
            StackName=self.base, LogicalResourceId="Role"
        )["StackResourceDetail"]["PhysicalResourceId"]
        subprocess.run(
            [
                "aws",
                "--region",
                self.region,
                "cloudformation",
                "deploy",
                "--stack-name",
                self.stack,
                "--template-file",
                str(HERE / "portal.yaml"),
                "--capabilities",
                "CAPABILITY_NAMED_IAM",
                "--no-fail-on-empty-changeset",
                "--parameter-overrides",
                "OriginHost=" + host["PublicDnsName"],
                "BridgeOrigin=" + self.bridge_origin(),
                "HostRole=" + role,
                "SourceBucket=" + self.bucket,
                "ProfilePrefix=" + self.name + "/portal",
                "--tags",
                "Project=crystal-lattice",
                "Component=bridge",
                "Purpose=" + os.environ.get("BRIDGE_AWS_PURPOSE", "user"),
                "StackName=" + self.name,
            ],
            check=True,
        )
        print("PortalUrl=" + outputs(self.describe(self.stack))["PortalUrl"])

    def secret(self, arn):
        return self.manager.get_secret_value(SecretId=arn)["SecretString"]

    def execute(self, script):
        ssm = self.session.client("ssm")
        job = ssm.send_command(
            InstanceIds=[self.instance],
            DocumentName="AWS-RunShellScript",
            Parameters={"commands": [script], "executionTimeout": ["1200"]},
        )["Command"]["CommandId"]
        print("SSM command", job, flush=True)
        for _ in range(310):
            time.sleep(4)
            try:
                result = ssm.get_command_invocation(
                    CommandId=job, InstanceId=self.instance
                )
            except ssm.exceptions.InvocationDoesNotExist:
                continue
            if result["Status"] == "Success":
                return
            if result["Status"] not in ("Pending", "InProgress", "Delayed"):
                raise RuntimeError(
                    f"SSM command {job} ended with {result['Status']}. Inspect private host diagnostics."
                )
        raise TimeoutError("Timed out waiting for portal installation")

    def install(self, revision, operator):
        config = outputs(self.describe(self.stack))
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("Use the full PortalRevision from the portal build")
        image = self.session.client("ecr").describe_images(
            repositoryName=self.repository,
            imageIds=[{"imageTag": "portal-" + revision}],
        )["imageDetails"][0]
        uri = self.params["BridgeImageUri"].split("@")[0] + "@" + image["imageDigest"]
        registration = os.environ.get("BRIDGE_ADMIN_OPEN_REGISTRATION", "false")
        if registration not in ("true", "false"):
            raise ValueError("Use true or false for open registration")
        smtp = mail_settings()
        arn = config["PortalSecretArn"]
        if not self.manager.describe_secret(SecretId=arn).get("VersionIdsToStages"):
            if not operator:
                raise ValueError(
                    "Pass --operator with an existing regular username on first installation"
                )
            credentials = {
                name: secrets.token_hex(40)
                for name in (
                    "BRIDGE_ADMIN_ACTION_KEY",
                    "BRIDGE_ADMIN_CLIENT_SECRET",
                    "BRIDGE_ADMIN_SECRET",
                )
            }
            self.manager.put_secret_value(
                SecretId=arn, SecretString=json.dumps(credentials)
            )
        credentials = json.loads(self.secret(arn))
        if not credentials.get("BRIDGE_ADMIN_API_TOKEN") and not operator:
            raise ValueError("Missing initial operator")
        if credentials.get("BRIDGE_ADMIN_API_TOKEN") and operator:
            raise ValueError("Already bootstrapped. Omit --operator on updates.")
        mail_arn = config["MailSecretArn"]
        if (
            not self.manager.describe_secret(SecretId=mail_arn).get(
                "VersionIdsToStages"
            )
            or json.loads(self.secret(mail_arn)) != smtp
        ):
            self.manager.put_secret_value(
                SecretId=mail_arn, SecretString=json.dumps(smtp)
            )

        def apply(mode):
            settings = dict(
                REGION=self.region,
                IMAGE=uri,
                PROFILE=f"s3://{self.bucket}/{self.name}/portal/{revision}/profile.tar.gz",
                REVISION=revision,
                AUTHENTIK_URL=self.auth,
                BRIDGE_ADMIN_URL=config["PortalUrl"],
                BRIDGE_PUBLIC_URL=self.public,
                BRIDGE_ADMIN_OPEN_REGISTRATION=registration,
                PORTAL_SECRET=arn,
                MAIL_SECRET=config["MailSecretArn"],
                MODE=mode,
            )
            command = "#!/bin/bash\nset -euo pipefail\n" + "".join(
                f"export {key}={shlex.quote(value)}\n"
                for key, value in settings.items()
            )
            locations = (
                HERE.parent / "remote-docker/nginx-portal-locations.conf"
            ).read_text()
            host_script = (HERE / "portal-host.sh").read_text()
            self.execute(command + host_script.replace("# PORTAL_LOCATIONS", locations))

        apply("identity")
        if "BRIDGE_ADMIN_API_TOKEN" not in credentials:
            issuer = Issuer(self.auth, self.secret(self.host["AdminApiTokenSecretArn"]))
            wait_for_blueprints(issuer)
            credentials["BRIDGE_ADMIN_API_TOKEN"] = provision(issuer, operator)
            self.manager.put_secret_value(
                SecretId=arn, SecretString=json.dumps(credentials)
            )
        apply("portal")
        for _ in range(60):
            try:
                response = requests.get(config["PortalUrl"] + "/api/public", timeout=10)
                if response.ok and response.json()["bridge"] == self.public:
                    break
            except (requests.RequestException, ValueError, KeyError):
                pass
            time.sleep(5)
        else:
            raise RuntimeError("Portal did not advertise the expected bridge")
        print("PortalUrl=" + config["PortalUrl"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["edge", "up"])
    parser.add_argument("--stack-name", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--operator")
    parser.add_argument("--revision", default=None)
    args = parser.parse_args()
    if os.getenv("ALLOW_AWS_DEPLOY") != "1":
        parser.error("Set ALLOW_AWS_DEPLOY=1")
    portal = Portal(args.stack_name, args.region)
    if args.action == "edge":
        portal.edge()
    else:
        portal.install(
            args.revision
            or subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
            ).strip(),
            args.operator,
        )


if __name__ == "__main__":
    main()
