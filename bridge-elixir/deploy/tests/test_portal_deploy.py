"""Local portal installer checks. The hosted suite exercises live deployment."""

import importlib.util
import json
import os
import secrets
from pathlib import Path
import subprocess
import sys

import pytest

SINGLE = Path(__file__).parents[1] / "aws-ec2-single-host"


@pytest.fixture
def installer(monkeypatch):
    monkeypatch.setattr(sys, "path", sys.path[:])
    spec = importlib.util.spec_from_file_location(
        "portal_deployer", SINGLE / "portal.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("AUTHENTIK_EMAIL__FROM", "bridge@example.org")
    monkeypatch.setenv("AUTHENTIK_EMAIL__HOST", "mail.example.org")
    for key in ("PORT", "USE_SSL", "USE_TLS", "PASSWORD", "USERNAME", "TIMEOUT"):
        monkeypatch.delenv("AUTHENTIK_EMAIL__" + key, raising=False)
    return module


@pytest.mark.parametrize(
    "bad",
    [
        {"PORT": "65536"},
        {"USE_SSL": "true", "USE_TLS": "true"},
        {"HOST": ""},
        {"PASSWORD": "first\nsecond"},
    ],
)
def test_invalid_mail_settings(installer, monkeypatch, bad):
    for key, value in bad.items():
        monkeypatch.setenv("AUTHENTIK_EMAIL__" + key, value)
    with pytest.raises(ValueError):
        installer.mail_settings()


def test_host_settings_are_private_and_compose_round_trips_passwords(
    tmp_path, monkeypatch, installer
):
    # Exercise the same env writer as the SSM host command, with fake secret references.
    source = (
        (SINGLE / "portal-host.sh")
        .read_text()
        .split("python3 - <<'PY'\n", 1)[1]
        .split("\nPY\n", 1)[0]
    )
    password = 'pa$$ word "\\" ${UNSET} #fin'
    monkeypatch.setenv("AUTHENTIK_EMAIL__PASSWORD", password)
    mail = installer.mail_settings()
    runtime = {
        key: "private-" + key
        for key in [
            "BRIDGE_ADMIN_SECRET",
            "BRIDGE_ADMIN_CLIENT_SECRET",
            "BRIDGE_ADMIN_ACTION_KEY",
            "BRIDGE_ADMIN_API_TOKEN",
        ]
    }
    data = {"private-mail": mail, "private-portal": runtime}

    def secret(args):
        return json.dumps(data[args[args.index("--secret-id") + 1]])

    for key, value in dict(
        REGION="region",
        MAIL_SECRET="private-mail",
        PORTAL_SECRET="private-portal",
        BRIDGE_ADMIN_OPEN_REGISTRATION="false",
        AUTHENTIK_URL="https://auth.example.org",
        BRIDGE_ADMIN_URL="https://portal.example.org",
        BRIDGE_PUBLIC_URL="https://bridge.example.org",
        IMAGE="portal:fixture",
    ).items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(tmp_path)
    with monkeypatch.context() as scoped:
        scoped.setattr(subprocess, "check_output", secret)
        exec(compile(source, "portal-host.sh", "exec"), {})
    path = tmp_path / ".portal.env"
    assert path.stat().st_mode & 0o777 == 0o600
    base = SINGLE.parent / "authentik"
    if os.getenv("RUN_PORTAL_COMPOSE_TESTS") != "1":
        pytest.skip(
            "Set RUN_PORTAL_COMPOSE_TESTS=1 with Docker Compose and postgres:16-alpine installed"
        )
    # `compose config` escapes dollar signs again. Check the actual environment
    # of created (never started) containers with a local, disposable project.
    project = "cl-portal-env-" + secrets.token_hex(5)
    override = tmp_path / "images.yml"
    services = [
        "authentik-server",
        "authentik-worker",
        "bridge-admin",
        "bridge",
        "postgresql",
    ]
    override.write_text(
        json.dumps(
            {"services": {name: {"image": "postgres:16-alpine"} for name in services}}
        )
    )
    provider_file = tmp_path / "bridge-social.env"
    provider_values = {
        "BRIDGE_APPLE_PRIVATE_KEY": "-----BEGIN PRIVATE KEY-----\nfixture-value\n-----END PRIVATE KEY-----\n",
        "BRIDGE_APPLE_KEY_ID": "fixture-key",
        "BRIDGE_APPLE_TEAM_ID": "fixture-team",
        "BRIDGE_APPLE_SERVICES_ID": "fixture-service",
        "BRIDGE_GOOGLE_CLIENT_ID": "fixture-id",
        "BRIDGE_GOOGLE_CLIENT_SECRET": "test-$value",
    }
    provider_file.write_text(
        "".join(
            k + "=" + json.dumps(v.replace("$", "$$")) + "\n"
            for k, v in provider_values.items()
        )
    )
    compose = [
        "docker",
        "compose",
        "-p",
        project,
        "--env-file",
        str(base / ".env.example"),
        "--env-file",
        str(path),
        "-f",
        str(base / "compose.yml"),
        "-f",
        str(base / "portal/compose.yml"),
        "--env-file",
        str(provider_file),
        "-f",
        str(base / "social.yml"),
        "-f",
        str(override),
    ]
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("AUTHENTIK_", "BRIDGE_", "COMPOSE_", "PG_"))
    }
    try:
        subprocess.run(
            [*compose, "create", "--no-build", "--pull", "never"], env=env, check=True
        )
        ids = subprocess.check_output(
            [*compose, "ps", "-aq"], env=env, text=True
        ).split()
        rows = json.loads(subprocess.check_output(["docker", "inspect", *ids], env=env))
        settings = {
            row["Config"]["Labels"]["com.docker.compose.service"]: dict(
                entry.split("=", 1) for entry in row["Config"]["Env"]
            )
            for row in rows
        }
    finally:
        subprocess.run([*compose, "down", "--volumes"], env=env, check=True)
    for service, environment in settings.items():
        for key, value in provider_values.items():
            if service in ("authentik-worker", "authentik-server"):
                assert environment.get(key) == value
            else:
                assert key not in environment
    for name in ("authentik-worker", "authentik-server"):
        assert settings[name]["AUTHENTIK_EMAIL__PASSWORD"] == password
        assert "BRIDGE_ADMIN_API_TOKEN" not in settings[name]
    for name in ("bridge-admin", "bridge", "postgresql"):
        assert "AUTHENTIK_EMAIL__PASSWORD" not in settings[name]
    for key, value in runtime.items():
        assert settings["bridge-admin"][key] == value


def test_stack_must_belong_to_same_deployment(installer, monkeypatch):
    from unittest.mock import Mock

    monkeypatch.delenv("BRIDGE_AWS_PURPOSE", raising=False)
    client = installer.Portal.__new__(installer.Portal)
    client.name = "my-stack"
    client.cf = Mock()
    client.cf.describe_stacks.return_value = {
        "Stacks": [
            {
                "StackStatus": "CREATE_COMPLETE",
                "Tags": [
                    {"Key": "StackName", "Value": "another-stack"},
                    {"Key": "Purpose", "Value": "user"},
                    {"Key": "Component", "Value": "bridge"},
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="ownership"):
        client.describe("my-stack-portal")


def test_bridge_setup_preserves_the_installed_identity_profile():
    # The earlier cloud-init phase already starts the database and issuer.
    # A subsequent bridge update must not reconcile those services without
    # their private SMTP and portal overlay.
    import shlex

    template = (SINGLE / "host.yaml").read_text()
    commands = (
        template.split("  BridgeSetup:", 1)[1].split("Outputs:", 1)[0].splitlines()
    )
    updates = [
        shlex.split(line)
        for line in commands
        if "docker compose " in line and " up " in line
    ]
    assert len(updates) == 1
    assert updates[0][-1] == "bridge" and "--no-deps" in updates[0]


@pytest.mark.parametrize("options", ["", "-o BatchMode=yes -p 2222"])
def test_portal_ssh_options_with_system_bash(tmp_path, options):
    # Bash 3.2 on macOS treats expansion of an empty array as an unset
    # variable with set -u. Capture the actual command before any remote work.
    ssh = tmp_path / "ssh"
    ssh.write_text(
        '#!/bin/sh\ncat >/dev/null\nfor arg do\n  printf "%s\\n" "$arg"\n'
        '  if [ "$arg" = deploy@example.invalid ]; then exit 73; fi\ndone\nexit 74\n'
    )
    ssh.chmod(0o700)
    env = {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "BRIDGE_REMOTE": "deploy@example.invalid",
        "BRIDGE_REMOTE_DIR": "/srv/bridge/source",
        "BRIDGE_REMOTE_ENV_FILE": "/srv/bridge/runtime.env",
        "BRIDGE_COMPOSE_PROJECT": "demo",
        "BRIDGE_ADMIN_URL": "https://admin.example.invalid",
        "BRIDGE_PUBLIC_URL": "https://bridge.example.invalid",
        "BRIDGE_ADMIN_IMAGE": "example:release",
        "SSH_OPTS": options,
    }
    result = subprocess.run(
        ["/bin/bash", SINGLE.parent / "remote-docker/portal.sh", "identity"],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 73, result.stderr
    assert result.stdout.splitlines() == [*options.split(), env["BRIDGE_REMOTE"]]


def test_social_overlay_survives_ssh_release(tmp_path):
    """The operator must be able to reopen Compose after SSH staging is gone."""
    source = tmp_path / "source"
    source.mkdir()
    (source / ".bridge-sync-source").write_text("demo\n")
    runtime = tmp_path / "private.env"
    runtime.write_text("EXAMPLE=value\n")
    providers = tmp_path / "bridge-social.env"
    providers.write_text("BRIDGE_GOOGLE_CLIENT_SECRET=private-value\n")
    providers.chmod(0o600)
    # Execute the real archive and remote shell in a local project. Stop before
    # any containers are changed. Provide Linux stat syntax on macOS.
    tools = {
        "ssh": 'exec bash -c "$2"',
        "flock": "exit 0",
        "docker": 'case "$*" in *"config --quiet") exit 0;; *) exit 73;; esac',
    }
    if sys.platform == "darwin":
        tools["stat"] = 'exec /usr/bin/stat -f %Lp "$3"'
    for name, body in tools.items():
        tool = tmp_path / name
        tool.write_text("#!/bin/bash\n" + body + "\n")
        tool.chmod(0o700)
    result = subprocess.run(
        ["bash", SINGLE.parent / "remote-docker/portal.sh", "identity"],
        env={
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "BRIDGE_REMOTE": "deploy@example.invalid",
            "BRIDGE_REMOTE_DIR": str(source),
            "HOME": str(tmp_path),
            "BRIDGE_REMOTE_ENV_FILE": str(runtime),
            "BRIDGE_COMPOSE_PROJECT": "demo",
            "BRIDGE_ADMIN_URL": "https://admin.example.invalid",
            "BRIDGE_PUBLIC_URL": "https://bridge.example.invalid",
            "BRIDGE_ADMIN_IMAGE": "example:release",
        },
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 73, result.stderr
    store = tmp_path / "portal-releases"
    assert not list(store.glob("stage.*"))
    (override,) = store.glob("*.override.yml")
    revision = override.name.removesuffix(".override.yml")
    overlay = (store / f"{revision}.social.yml").read_text()
    assert "private-value" not in overlay
    assert "${PORTAL_RELEASE}/social/sources.yaml" in overlay
    assert (store / revision / "social/sources.yaml").is_file()
    # The script packages the selected Git revision, which may predate the filter.
    if "crystal_logging" in (store / revision / "social/user_settings.py").read_text():
        assert (store / revision / "social/crystal_logging.py").is_file()
        assert (
            "${PORTAL_RELEASE}/social/crystal_logging.py:/data/crystal_logging.py:ro"
            in override.read_text()
        )


@pytest.mark.parametrize(
    "existing", [None, "https://bridge.example.org", "https://admin.example.org"]
)
def test_edge_preserves_existing_portal_origin(installer, existing):
    from unittest.mock import Mock
    from botocore.exceptions import ClientError

    client = installer.Portal.__new__(installer.Portal)
    client.stack = "sample-portal"
    client.public = "https://bridge.example.org"
    client.describe = Mock()
    if existing is None:
        client.describe.side_effect = ClientError(
            {"Error": {"Code": "ValidationError", "Message": "Stack does not exist"}},
            "DescribeStacks",
        )
    else:
        client.describe.return_value = {
            "Outputs": [{"OutputKey": "PortalUrl", "OutputValue": existing}]
        }
    assert client.bridge_origin() == (
        "" if existing and existing != client.public else client.public
    )
    client.describe.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Forbidden"}}, "DescribeStacks"
    )
    with pytest.raises(ClientError):
        client.bridge_origin()
