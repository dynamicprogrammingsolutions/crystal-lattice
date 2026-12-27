"""Exercise the normal SSH portal deployment on a second, isolated Compose project."""

import secrets
import subprocess
import time

import requests
import hosted_auth_aws as aws
import portal_login as portal


def wait_for_base(issuer):
    for path in ("custom/crystal-bridge.yaml", "custom/crystal-lattice-login.yaml"):
        deadline = time.monotonic() + 360
        while time.monotonic() < deadline:
            try:
                row = issuer.one("managed/blueprints/", "path", path)
                if row["enabled"] and row["status"] == "successful":
                    break
                if row["enabled"] and row["status"] == "error":
                    issuer.api("managed/blueprints/" + row["pk"] + "/apply/", {})
                    time.sleep(10)
            except (
                ValueError,
                RuntimeError,
                requests.ConnectionError,
                requests.Timeout,
            ):
                pass
            time.sleep(3)
        else:
            raise RuntimeError(f"Unready base identity blueprint {path}")


def prepare(test):
    instance = test.instance
    directory = test.directory
    bridge, origin, admin = test.host.public, test.origin, test.admin
    shell = test.shell
    key = directory / "access"
    cfg = directory / "ssh_config"
    subprocess.run(
        [
            "ssh-keygen",
            "-q",
            "-t",
            "ed25519",
            "-f",
            str(key),
            "-N",
            "",
            "-C",
            "disposable",
        ],
        check=True,
    )
    pub = key.with_suffix(".pub").read_text().strip()
    fingerprint = shell(
        f"""umask 077
    install -d -o ec2-user -g ec2-user -m 700 /home/ec2-user/.ssh /home/ec2-user/project
    printf '%s\\n' '{pub}' >>/home/ec2-user/.ssh/authorized_keys
    chown ec2-user:ec2-user /home/ec2-user/.ssh/authorized_keys
    usermod -aG docker ec2-user
    install -d -o ec2-user -g ec2-user -m 700 /home/ec2-user/.docker/cli-plugins
    install -m 755 -o ec2-user -g ec2-user /usr/local/lib/docker/cli-plugins/docker-compose /home/ec2-user/.docker/cli-plugins/docker-compose
    cat /etc/ssh/ssh_host_ed25519_key.pub"""
    ).splitlines()[-1]
    assert fingerprint.startswith("ssh-ed25519 ")
    (directory / "known_hosts").write_text(f"{instance} {fingerprint}\n")
    cfg.write_text(
        f"""Host {instance}
      User ec2-user
      IdentityFile {key}
      IdentitiesOnly yes
      BatchMode yes
      StrictHostKeyChecking yes
      HostKeyAlgorithms ssh-ed25519
      UserKnownHostsFile {directory}/known_hosts
      ProxyCommand aws --region {test.region} ssm start-session --target %h --document-name AWS-StartSSHSession --parameters portNumber=%p
    """
    )
    ssh = ["ssh", "-F", str(cfg), instance]
    path = "/home/ec2-user/project"

    def remote(cmd, **kwargs):
        return subprocess.run(
            [*ssh, "set -euo pipefail; cd ~/project; " + cmd],
            env=test.env,
            check=True,
            **kwargs,
        )

    remote("docker compose version")
    values = {
        k: secrets.token_hex(40)
        for k in (
            "AUTHENTIK_SECRET_KEY",
            "AUTHENTIK_BOOTSTRAP_PASSWORD",
            "AUTHENTIK_BOOTSTRAP_TOKEN",
            "BRIDGE_TOKEN_SECRET",
            "PG_PASS",
            "BRIDGE_ADMIN_SECRET",
            "BRIDGE_ADMIN_CLIENT_SECRET",
            "BRIDGE_ADMIN_ACTION_KEY",
        )
    }
    values.update(
        AUTHENTIK_URL=origin,
        BRIDGE_ADMIN_URL=admin,
        BRIDGE_PUBLIC_URL=bridge,
        BRIDGE_ADMIN_OPEN_REGISTRATION="true",
        BRIDGE_SHARED_ORIGIN="true",
        BRIDGE_OIDC_CLIENT_ID="crystal-bridge-public",
        BRIDGE_OIDC_AUDIENCE="crystal-bridge-public",
        BRIDGE_OIDC_ISSUER=origin + "/application/o/crystal-bridge/",
        AUTHENTIK_EMAIL__FROM="bridge@example.org",
        AUTHENTIK_EMAIL__HOST="inbox",
        AUTHENTIK_EMAIL__PORT="1025",
        AUTHENTIK_EMAIL__USE_TLS="false",
        COMPOSE_PORT_HTTP="127.0.0.1:9001",
        BRIDGE_PORT="127.0.0.1:4001",
    )
    test.issuer = portal.Issuer(origin, values["AUTHENTIK_BOOTSTRAP_TOKEN"])
    test.env.update(
        BRIDGE_REMOTE="ec2-user@" + instance,
        BRIDGE_REMOTE_DIR=path + "/source",
        BRIDGE_REMOTE_ENV_FILE=path + "/runtime.env",
        BRIDGE_COMPOSE_PROJECT="prepared",
        BRIDGE_COMPOSE_OVERRIDE=path + "/override.yml",
        BRIDGE_PUBLIC_URL=bridge,
        BRIDGE_ADMIN_URL=admin,
        BRIDGE_ADMIN_IMAGE="cl-portal:prepared",
        SSH_OPTS="-F " + str(cfg),
        BRIDGE_ADMIN_REVISION="HEAD",
    )
    private = "".join(f"{k}={v}\n" for k, v in values.items())
    remote("umask 077; cat >runtime.env", input=private.encode())
    remote(
        """set -eu
mkdir -p source state/{data,templates,certs}
chmod 777 state/{data,templates,certs}
cat >override.yml <<'END'
services:
  bridge:
    image: cl-bridge:prepared
  authentik-server:
    volumes:
      - /home/ec2-user/project/state/data:/data
      - /home/ec2-user/project/state/templates:/templates
  authentik-worker:
    volumes:
      - /home/ec2-user/project/state/data:/data
      - /home/ec2-user/project/state/templates:/templates
      - /home/ec2-user/project/state/certs:/certs
END
printf 'prepared\\n' >source/.bridge-sync-source
tar xf - -C source
chmod -R u+rwX,go+rX source""",
        input=subprocess.check_output(
            [
                "git",
                "-C",
                str(aws.ROOT),
                "archive",
                "HEAD:bridge-elixir",
                "deploy/authentik/user_settings.py",
                "deploy/authentik/branding",
                "deploy/authentik/blueprints",
                "deploy/authentik/compose.yml",
            ]
        ),
    )
    remote(
        """docker tag "$(docker inspect -f '{{.Image}}' authentik-bridge-admin-1)" cl-portal:prepared
    docker tag "$(docker inspect -f '{{.Image}}' authentik-bridge-1)" cl-bridge:prepared
    docker stop authentik-bridge-admin-1 authentik-bridge-1 authentik-authentik-worker-1 authentik-authentik-server-1
    docker stop authentik-postgresql-1
    docker network create --label com.docker.compose.project=prepared --label com.docker.compose.network=default prepared_default
    docker network connect --alias inbox prepared_default portal-inbox
    cd source
    docker compose -p prepared --env-file ../runtime.env -f deploy/authentik/compose.yml -f ../override.yml up -d --no-build postgresql authentik-server authentik-worker bridge"""
    )
    script = aws.DEPLOY / "remote-docker/portal.sh"
    aws.eventually(lambda: aws.healthy(origin + "/-/health/live/"), timeout=480)
    # The prepared deployment starts from a working, discoverable issuer.
    # Finish base blueprint import before adding the independent overlay.
    wait_for_base(test.issuer)
    test.run(script, "identity", stream=True)
    portal.wait_for_blueprints(test.issuer)
    aws.eventually(
        lambda: aws.healthy(
            origin + "/application/o/crystal-bridge/.well-known/openid-configuration"
        )
    )
    test.prepare_accounts()
    reader = portal.provision(test.issuer, "operator")
    remote(
        "umask 077; cat >>runtime.env",
        input=("BRIDGE_ADMIN_API_TOKEN=" + reader + "\n").encode(),
    )
    test.run(script, "up", stream=True)
    return reader, values["BRIDGE_ADMIN_ACTION_KEY"]


def verify(test, inbox):
    reader, key = prepare(test)
    # Only the disposable Mailpit database is shared between the two runs.
    requests.delete(inbox + "/api/v1/messages", timeout=10).raise_for_status()
    test.test_workflows(inbox, reader, key)
    script = aws.DEPLOY / "remote-docker/portal.sh"
    query = 'docker inspect -f "{{.Id}}" prepared-postgresql-1 prepared-bridge-1 prepared-authentik-worker-1 prepared-authentik-server-1'
    before = test.shell(query)
    for mode in ("identity", "up"):
        test.run(script, mode, stream=True)
    assert test.shell(query) == before
    with portal.sync_playwright() as pw, pw.chromium.launch() as browser:
        page = portal.sign_in_portal(browser, test.admin, test.password, "reviewer")
        page.get_by_role("button", name="Users", exact=True).click()
        page.get_by_role("button", name="prior-user@example.invalid").wait_for()
    print("Prepared-host release reapplied with stable service IDs", flush=True)
