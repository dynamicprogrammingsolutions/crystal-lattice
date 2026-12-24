"""Gated portal qualification on a disposable single-host CloudFormation installation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

import requests
from playwright.sync_api import sync_playwright

import hosted_auth_aws as aws
import portal_login as portal
import prepared_portal
from authentik_browser import enroll, grant

SINGLE = aws.DEPLOY / "aws-ec2-single-host"
sys.path.insert(0, str(SINGLE))
from portal import Portal, outputs  # noqa: E402


class Qualification(aws.Deployment):
    def __init__(self, directory, region, receipt, previous=None):
        super().__init__(directory, region, receipt, previous, single_host=True)
        self.deadline = time.monotonic() + 2 * 60 * 60
        self.addons = [self.name + "-portal", self.name + "-portal-builder"]
        self.env.update(
            AWS_DEFAULT_REGION=region,
            AWS_PAGER="",
            AUTHENTIK_EMAIL__FROM="bridge@example.org",
            AUTHENTIK_EMAIL__HOST="inbox",
            AUTHENTIK_EMAIL__PORT="1025",
            AUTHENTIK_EMAIL__USE_TLS="false",
            AUTHENTIK_EMAIL__USE_SSL="false",
            BRIDGE_ADMIN_OPEN_REGISTRATION="true",
            BRIDGE_HOSTED_AUTH_TRANSFERS="1",
        )
        for k in tuple(self.env):
            if k.startswith("AUTHENTIK_EMAIL__") and k.split("__")[1] in (
                "USERNAME",
                "PASSWORD",
                "TIMEOUT",
            ):
                self.env.pop(k)
        self.password = secrets.token_urlsafe(27)

    def cleanup(self):
        if self.started:
            # The portal's IAM policy depends on the instance role.
            for name in self.addons:
                self.delete_stack(name)
        super().cleanup()

    def remove_bucket(self):
        args = dict(Bucket=self.bucket, ExpectedBucketOwner=self.account)
        if self.created_bucket and not aws.absent(
            self.s3.head_bucket, ["404", "NoSuchBucket"], **args
        ):
            for obj in self.s3.list_objects_v2(
                **args, Prefix=self.name + "/portal/"
            ).get("Contents", []):
                if not re.fullmatch(
                    self.name + r"/portal/[0-9a-f]{40}/(image|profile)\.tar\.gz",
                    obj["Key"],
                ):
                    raise RuntimeError("Unexpected portal artifact")
                self.s3.delete_object(**args, Key=obj["Key"])
        super().remove_bucket()

    def shell(self, cmd):
        return aws.shell_output(
            self.session,
            self.instance,
            "#!/bin/bash\nset -euo pipefail\ncd /opt/crystal-authentik/deploy/authentik\n"
            + cmd,
        )

    @contextmanager
    def mailbox(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        inbox = f"http://127.0.0.1:{port}"
        proxy = subprocess.Popen(
            [
                "aws",
                "ssm",
                "start-session",
                "--target",
                self.instance,
                "--document-name",
                "AWS-StartPortForwardingSession",
                "--parameters",
                json.dumps({"portNumber": ["8025"], "localPortNumber": [str(port)]}),
            ],
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            aws.eventually(
                lambda: aws.healthy(inbox + "/api/v1/messages"), timeout=90, interval=2
            )
            if proxy.poll() is not None:
                raise RuntimeError("Mailbox tunnel failed")
            yield inbox
        finally:
            if proxy.poll() is None:
                os.killpg(proxy.pid, signal.SIGTERM)
            proxy.wait(timeout=15)

    def compose(self, action, service):
        if service != "inbox" or action not in ("stop", "start"):
            raise ValueError("Expected test mailbox")
        self.shell("docker " + action + " portal-inbox")

    def build(self, revision):
        self.env["BRIDGE_ADMIN_REVISION"] = revision
        try:
            result = self.run(SINGLE / "portal-build.sh", *self.args)
        except RuntimeError:
            # The disposable stack removes its log group during teardown.
            # Collect only build failure summaries before that happens.
            self.build_failure()
            raise
        if "PortalRevision=" + revision not in result:
            raise RuntimeError("Unexpected portal revision")

    def build_failure(self):
        from botocore.exceptions import ClientError

        try:
            client = self.session.client("codebuild")
            job = client.list_builds_for_project(
                projectName=self.name + "-portal-bridge-builder"
            )["ids"]
            if not job:
                return
            logs = client.batch_get_builds(ids=job[:1])["builds"][0]["logs"]
            rows = self.session.client("logs").get_log_events(
                logGroupName=logs["groupName"],
                logStreamName=logs["streamName"],
                limit=120,
            )["events"]
            for row in rows:
                message = row["message"]
                if re.match(r"^#\d+ (ERROR|[0-9.]+ .*error)|^ERROR:", message, re.I):
                    print(re.sub(r"https?://\S+", "[URL]", message)[:240], flush=True)
        except (ClientError, KeyError) as error:
            print("Build diagnostics unavailable", type(error).__name__, flush=True)

    def install(self, revision, first=False):
        self.run(
            sys.executable,
            SINGLE / "portal.py",
            "up",
            *self.args,
            "--revision",
            revision,
            *(["--operator", "operator"] if first else []),
            stream=True,
        )
        aws.eventually(lambda: aws.healthy(self.admin + "/api/public"))

    def prepare(self):
        self.host = Portal(self.name, self.region)
        self.instance = self.host.instance
        self.origin = self.host.auth
        self.env["BRIDGE_PUBLIC_URL"] = self.host.public
        self.issuer = portal.Issuer(
            self.origin, (self.directory / "admin-token").read_text()
        )
        self.client = self.env["BRIDGE_OIDC_CLIENT_ID"]
        self.prepare_accounts()

    def prepare_accounts(self):
        self.operator = portal.account(self.issuer, "operator", self.password)
        self.reviewer = portal.account(self.issuer, "reviewer", self.password)
        portal.account(self.issuer, "ordinary", self.password)
        for user in ["baseline1", "baseline2"]:
            self.add_member(
                "bridge-users", portal.account(self.issuer, user, self.password)
            )
        self.slug = "crystal-bridge-invitation-enrollment"
        flow = self.issuer.one("flows/instances/", "slug", self.slug)
        self.legacy = self.issuer.api(
            "stages/invitation/invitations/",
            dict(name="pre-portal", flow=flow["pk"], single_use=True, expiring=False),
        )["pk"]

    def add_member(self, group, pk):
        ref = self.issuer.one("core/groups/", "name", group)["pk"]
        self.issuer.api(f"core/groups/{ref}/add_user/", {"pk": pk})

    def capacity(self, loaded):
        grants = {
            k: grant(self.origin, self.client, u + "@example.org", self.password)
            for k, u in [("owner", "baseline1"), ("other", "baseline2")]
        }
        script = Path(__file__).with_name("portal_capacity.py").read_text()
        ssm = self.session.client("ssm")
        job = ssm.send_command(
            InstanceIds=[self.instance],
            DocumentName="AWS-RunShellScript",
            Parameters={
                "commands": [
                    "rm -f /tmp/cl-portal-finish\npython3 - <<'SAMPLE'\n"
                    + script
                    + "\nSAMPLE"
                ]
            },
        )["Command"]["CommandId"]
        time.sleep(5)

        def timed(fn, *args):
            start = time.monotonic()
            fn(*args)
            return round(time.monotonic() - start, 2)

        def login():
            return [
                timed(
                    grant,
                    self.origin,
                    self.client,
                    "baseline1@example.org",
                    self.password,
                )
                for _ in range(3)
            ]

        with ThreadPoolExecutor(max_workers=3) as pool:
            transfers = pool.submit(
                timed, portal.proxy_check, self.directory, self.env, grants
            )
            logins = pool.submit(login)
            burst = pool.submit(self.burst) if loaded else None
            print(
                "SDK transfer test seconds",
                transfers.result(),
                "login seconds",
                logins.result(),
                "portal requests",
                burst.result() if burst else [],
                flush=True,
            )
        time.sleep(12)
        self.shell("touch /tmp/cl-portal-finish")
        ssm.get_waiter("command_executed").wait(CommandId=job, InstanceId=self.instance)
        result = ssm.get_command_invocation(CommandId=job, InstanceId=self.instance)
        data = json.loads(result["StandardOutputContent"])
        print("Host metrics", json.dumps(data), flush=True)
        assert ("bridge-admin_peak" in data) == loaded
        assert not any(
            max(row)
            for key, row in data.items()
            if key.endswith("_restarts") or key == "oom"
        )

    def burst(self):
        with sync_playwright() as driver, driver.chromium.launch() as browser:
            page = portal.sign_in_portal(browser, self.admin, self.password)
            page.get_by_role("searchbox").wait_for()
            results = page.evaluate(
                """async()=>{
              const {csrf}=await (await fetch('/api/session')).json();
              return Promise.all(Array.from({length:6},async()=>{
                const start=performance.now();
                const response=await fetch('/api/operations/list',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:'{}'});
                return [response.status, Math.round(performance.now()-start)];
              }))}"""
            )
            assert all(r[0] == 200 for r in results), results
            return results

    def test_workflows(self, inbox, reader, action_key):
        self.add_member("bridge-administrators", self.reviewer)
        enroll(
            self.origin,
            self.slug,
            "itoken=" + self.legacy,
            "prior-user",
            self.password,
            portal=self.admin,
        )
        assert grant(
            self.origin, self.client, "prior-user@example.invalid", self.password
        )
        portal.command_checks(self.issuer, reader, action_key)
        with sync_playwright() as pw, pw.chromium.launch() as browser:
            portal.portal_session_check(browser, self.admin, self.origin, self.password)
            args = (browser, self.admin, self.issuer, inbox, self.password)
            owner = portal.enrollment_check(*args)
            other, denied = portal.request_check(*args)
            portal.competing_reviews(*args)
            portal.interrupted_check(*args)
            portal.mail_outage(*args, self.compose)
            portal.login_checks(
                browser, self.admin, self.issuer, self.operator, self.password
            )
        grants = portal.sdk_check(
            self.directory,
            self.env,
            self.origin,
            None,
            owner,
            other,
            denied,
            self.password,
        )
        with sync_playwright() as pw, pw.chromium.launch() as browser:
            portal.disable_check(
                browser,
                self.admin,
                self.host.public,
                self.issuer,
                other,
                self.password,
                grants,
            )
        assert (
            grant(
                self.origin,
                self.client,
                other + "@example.org",
                self.password,
                denied=True,
                denied_callback=True,
            )
            is None
        )
        if os.environ.get("PORTAL_WAIT_FOR_EXPIRY") == "1":
            portal.wait_for_expiry(
                self.host.public, True, grants["other"]["access_token"]
            )

        return owner

    def verify_restore(self):
        print(
            self.shell(
                """set -eu
archives=(.portal-releases/backup.*/database.dump)
archive=${archives[0]}
test -s "$archive"
pg(){ docker compose -f compose.yml exec -T postgresql "$@"; }
name=portal_recovery_$(date +%s)
pg createdb -U authentik "$name"
trap 'pg dropdb -U authentik "$name"' EXIT
pg pg_restore --no-owner --exit-on-error -U authentik --dbname "$name" < "$archive"
query="select md5(string_agg(uuid::text, ',' order by uuid)) from authentik_core_user where username in ('operator','baseline1','baseline2','reviewer','ordinary') having count(*)=5"
original=$(pg psql -U authentik -d authentik -tA -c "$query")
restored=$(pg psql -U authentik -d "$name" -tA -c "$query")
[[ -n $original && $original == "$restored" ]]
echo 'Isolated recovery verified five matching account IDs'
"""
            )
        )

    def verify_releases(self, inbox, owner, previous, current):
        self.env["BRIDGE_ADMIN_OPEN_REGISTRATION"] = "false"
        address = "upgrade-review@example.org"

        def identity():
            accounts = [
                self.issuer.one("core/users/", "email", u)["uid"]
                for u in [
                    "baseline1@example.org",
                    "prior-user@example.invalid",
                    owner + "@example.org",
                    "reviewer@example.org",
                ]
            ]
            return (
                accounts,
                self.host.secret(self.output["PortalSecretArn"]),
                self.shell(
                    'docker inspect -f "{{.Id}}" authentik-bridge-1 authentik-postgresql-1'
                ),
            )

        before = identity()
        with sync_playwright() as pw, pw.chromium.launch() as browser:
            page = portal.sign_in_portal(browser, self.admin, self.password, "reviewer")
            portal.send_invitation(page, address)
        link = portal.email_link(
            inbox, address, "Join Crystal Lattice", self.origin + "/if/flow/"
        )
        for version in [previous, current]:
            with ThreadPoolExecutor(max_workers=1) as pool:
                deployment = pool.submit(self.install, version)
                probes = []
                while not deployment.done():
                    probes.append(aws.healthy(self.host.public + "/health"))
                    time.sleep(3)
                deployment.result()
            assert probes and all(probes)
            if before != identity():
                raise RuntimeError(
                    "Deployment changed account, credential or service identity"
                )
            assert grant(
                self.origin, self.client, owner + "@example.org", self.password
            )
            with sync_playwright() as pw, pw.chromium.launch() as browser:
                page = portal.sign_in_portal(
                    browser,
                    self.admin,
                    self.password,
                    "reviewer",
                    legacy=version == previous,
                )
                # The previous release displayed invitation actions inline.
                page.get_by_text(address, exact=True).wait_for()
                if page.get_by_role("button", name=address, exact=True).count():
                    portal.open_entry(page, address)
                page.get_by_role("button", name="Copy link").click()
                page.get_by_text("Invitation link copied.").wait_for()
                if page.evaluate("navigator.clipboard.readText()") != link:
                    raise RuntimeError("Invitation link changed")
                portal.closed_check(
                    browser, self.admin, self.origin, legacy=version == previous
                )
            print("Checked version", version, "bridge probes", len(probes), flush=True)

    def check(self):
        if any(self.describe(name) for name in self.addons):
            raise RuntimeError("Test stack collision")
        self.up()
        self.prepare()
        self.shell(
            """if [ "$(wc -l </proc/swaps)" = 1 ]; then
 test ! -e /var/cl-test.swap
 umask 077
 dd if=/dev/zero of=/var/cl-test.swap bs=1M count=2048 status=none
 chmod 600 /var/cl-test.swap
 mkswap /var/cl-test.swap >/dev/null
 swapon /var/cl-test.swap
fi
free -m; cat /proc/swaps; df -h /"""
        )
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=aws.ROOT, text=True
        ).strip()
        with ThreadPoolExecutor(max_workers=2) as pool:
            build = pool.submit(self.build, revision)
            self.run(
                sys.executable, SINGLE / "portal.py", "edge", *self.args, stream=True
            )
            build.result()
        self.output = outputs(self.host.describe(self.host.stack))
        self.admin = self.output["PortalUrl"]
        assert self.admin == self.host.public
        self.shell(
            "docker run -d --name portal-inbox --network authentik_default --network-alias inbox -p 127.0.0.1:8025:8025 axllent/mailpit:v1.27.8 >/dev/null"
        )
        self.install(revision, first=True)
        with self.mailbox() as inbox:
            self.shell("docker stop authentik-bridge-admin-1")
            assert requests.get(self.admin + "/api/public", timeout=15).status_code in (
                502,
                503,
                504,
            )
            assert aws.healthy(self.host.public + "/health")
            self.capacity(False)
            self.shell("docker start authentik-bridge-admin-1")
            aws.eventually(lambda: aws.healthy(self.admin + "/api/public"))
            self.capacity(True)
            credentials = json.loads(self.host.secret(self.output["PortalSecretArn"]))
            owner = self.test_workflows(
                inbox,
                credentials["BRIDGE_ADMIN_API_TOKEN"],
                credentials["BRIDGE_ADMIN_ACTION_KEY"],
            )
            self.verify_restore()
            previous = os.environ.get("BRIDGE_PORTAL_PREVIOUS_REVISION")
            if previous:
                if not re.fullmatch("[a-f0-9]{40}", previous) or previous == revision:
                    raise ValueError("Provide a distinct full Git revision")
                self.build(previous)
                self.verify_releases(inbox, owner, previous, revision)
            else:
                print(
                    "Version rollback not run. Set BRIDGE_PORTAL_PREVIOUS_REVISION to include it."
                )

        with self.mailbox() as inbox:
            prepared_portal.verify(self, inbox)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cleanup-receipt", type=Path)
    args = parser.parse_args()
    if os.getenv("RUN_AWS_BRIDGE_TESTS") != "1":
        parser.error("Set RUN_AWS_BRIDGE_TESTS=1")
    os.umask(0o077)

    def interrupt(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    os.environ["BRIDGE_AWS_PURPOSE"] = "hosted-auth-e2e"
    with tempfile.TemporaryDirectory(prefix="cl-portal-aws-") as tmp:
        d = Path(tmp)
        receipt = args.cleanup_receipt or d.with_suffix(".json")
        if args.cleanup_receipt:
            previous = json.loads(receipt.read_text())
            if not previous.get("single_host"):
                raise ValueError("Expected single-host receipt")
            Qualification(d, previous["region"], receipt, previous).cleanup()
            return
        if not shutil.which("session-manager-plugin"):
            parser.error("Install the Session Manager plugin for mailbox forwarding")
        with sync_playwright() as pw:
            pw.chromium.launch().close()
        test = Qualification(d, os.environ.get("AWS_REGION", "eu-west-1"), receipt)
        print("Cleanup receipt:", receipt, flush=True)
        try:
            test.check()
        finally:
            test.cleanup()


if __name__ == "__main__":
    main()
