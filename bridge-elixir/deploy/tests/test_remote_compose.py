"""Sync/Compose regressions with real Git/rsync and a local SSH-command adapter.

Docker and public HTTP are recording boundaries here; this is not remote E2E.
"""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess

import pytest


DEPLOY = Path(__file__).parents[1] / "remote-docker"
MANAGED = ("crystal-lattice-login.yaml", "crystal-bridge.yaml")


def executable(path, text):
    path.write_text("#!/usr/bin/env python3\n" + text)
    path.chmod(0o700)


@pytest.fixture
def deployment(tmp_path):
    repo = tmp_path / "checkout"
    scripts = repo / "bridge-elixir/deploy/remote-docker"
    scripts.mkdir(parents=True)
    for name in ("deploy.sh", "sync-compose.sh"):
        shutil.copyfile(DEPLOY / name, scripts / name)
    (repo / "scripts").mkdir()
    for name in ("release_environment.py", "deployment_environment.py"):
        shutil.copyfile(DEPLOY.parents[2] / "scripts" / name, repo / "scripts" / name)
    for name in ("deploy_bridge.py", "deploy_authentik.py", "deploy_portal.py"):
        shutil.copyfile(DEPLOY / name, scripts / name)
    scripts_map = json.loads((DEPLOY.parents[2] / "package.json").read_text())["scripts"]
    (repo / "package.json").write_text(json.dumps({"scripts": scripts_map}))
    blueprints = repo / "bridge-elixir/deploy/authentik/blueprints"
    blueprints.mkdir(parents=True)
    for name in MANAGED:
        (blueprints / name).write_text("previous " + name)
    (repo / "bridge-elixir/compose.yml").write_text("services: {}\n")
    (repo / "bridge-elixir/source.txt").write_text("committed")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Fixture", "-c",
         "user.email=fixture@example.invalid", "commit", "-qm", "Fixture"],
        check=True,
    )
    for name in MANAGED:
        (blueprints / name).write_text(f"committed {name}\n")
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Fixture", "-c",
         "user.email=fixture@example.invalid", "commit", "-qam", "Updated login"],
        check=True,
    )
    (repo / "bridge-elixir/.env").write_text("LOCAL_SECRET=never-upload")
    remote = tmp_path / "remote with spaces"
    remote.mkdir()
    runtime = remote / "runtime.env"
    runtime.write_text("PG_PASS=preserve-this-private-value\n")
    data = remote / "authentik-data"
    data.mkdir()
    (data / "identity").write_text("preserve-existing-identity")
    binaries = tmp_path / "bin"
    binaries.mkdir()
    executable(binaries / "ssh", """
import os,subprocess,sys
assert sys.argv[-2] == 'fixture'
raise SystemExit(subprocess.run(['bash','-c',sys.argv[-1]],env=os.environ).returncode)
""")
    executable(binaries / "rsync", f"""
import shlex,subprocess,sys
args=sys.argv[1:]
if ':' in args[-1]: args[-1]=shlex.split(args[-1].split(':',1)[1])[0]
raise SystemExit(subprocess.run([{shutil.which('rsync')!r},*args]).returncode)
""")
    executable(binaries / "realpath", """
from pathlib import Path
import sys
print(Path(sys.argv[-1]).resolve())
""")
    executable(binaries / "docker", """
import json,os,sys
with open(os.environ['COMMAND_LOG'],'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')
if 'sha512sum' in sys.argv and os.environ.get('WRONG_MOUNT'): raise SystemExit(1)
if 'exec' in sys.argv and 'ak' in sys.argv:
    if os.environ.get('FAIL_APPLY'): raise SystemExit(1)
    print('AUTHENTIK_BLUEPRINTS_APPLIED')
raise SystemExit(1 if os.environ.get('FAIL_BUILD') and 'build' in sys.argv else 0)
""")
    executable(binaries / "curl", """
import json,os,sys
issuer = 'https://auth.example.invalid/application/o/crystal-bridge/'
if sys.argv[-1].endswith('/bridge/v1/authentication'):
    print(json.dumps({'authentication':{'mode':'oidc','issuer':issuer}}))
elif sys.argv[-1].endswith('/.well-known/openid-configuration'):
    print(json.dumps({'issuer':'wrong' if os.environ.get('WRONG_ISSUER') else issuer}))
else:
    print('{"protocol_version":1}')
""")
    env = {
        **os.environ,
        "PATH": str(binaries) + os.pathsep + os.environ["PATH"],
        "BRIDGE_REMOTE": "fixture",
        "BRIDGE_REMOTE_DIR": str(remote / "source"),
        "BRIDGE_COMPOSE_FILE": "compose.yml",
        "BRIDGE_COMPOSE_PROJECT": "fixture",
        "BRIDGE_REMOTE_ENV_FILE": str(runtime),
        "BRIDGE_PUBLIC_URL": "https://bridge.example.invalid",
        "COMMAND_LOG": str(tmp_path / "commands.jsonl"),
        "CRYSTAL_LATTICE_CONFIG_DIR": str(tmp_path / "config"),
    }
    # Do not let a developer's deployment settings escape into the fixture.
    for name in ("BRIDGE_COMPOSE_OVERRIDE", "SSH_OPTS", "RSYNC_OPTS"):
        env.pop(name, None)

    def run(args=(), *, npm=False, target="bridge", **overrides):
        prefix = ["npm", "run", f"deploy:{target}", "--"] if npm else ["bash", str(scripts / "deploy.sh")]
        return subprocess.run(
            [*prefix, *args], cwd=repo,
            env={**env, **overrides}, capture_output=True, text=True,
        )

    env["CHECKOUT"] = str(repo)
    return run, env, remote


def test_redeploy_removes_stale_source_preserves_private_state(deployment):
    run, env, remote = deployment
    result = run()
    assert result.returncode == 0, result.stderr
    source = remote / "source"
    (source / "stale.txt").write_text("deleted upstream")
    result = run()
    assert result.returncode == 0, result.stderr
    assert not (source / "stale.txt").exists()
    assert not (source / ".env").exists()
    assert (source / "source.txt").read_text() == "committed"
    assert (remote / "runtime.env").read_text() == "PG_PASS=preserve-this-private-value\n"
    assert (remote / "authentik-data/identity").read_text() == "preserve-existing-identity"
    commands = [json.loads(line) for line in Path(env["COMMAND_LOG"]).read_text().splitlines()]
    assert commands[-1][-5:] == ["up", "-d", "--no-deps", "--wait", "bridge"]
    assert all("authentik-worker" not in command for command in commands)
    assert "preserve-this-private-value" not in result.stdout + result.stderr


def test_failed_build_does_not_replace_running_service(deployment):
    run, env, _ = deployment
    result = run(FAIL_BUILD="1")
    assert result.returncode != 0
    commands = [json.loads(line) for line in Path(env["COMMAND_LOG"]).read_text().splitlines()]
    assert any("build" in command for command in commands)
    assert not any("up" in command for command in commands)


def test_refuses_unowned_nonempty_source(deployment):
    run, _, remote = deployment
    source = remote / "source"
    source.mkdir()
    protected = source / "existing-data"
    protected.write_text("keep")
    result = run()
    assert result.returncode != 0
    assert "not owned" in result.stderr
    assert protected.read_text() == "keep"


def test_refuses_environment_inside_source(deployment):
    run, _, remote = deployment
    source = remote / "source"
    source.mkdir()
    private = source / "private.env"
    private.write_text("secret")
    result = run(BRIDGE_REMOTE_ENV_FILE=str(private))
    assert result.returncode != 0
    assert "outside" in result.stderr
    assert private.read_text() == "secret"


def test_refuses_wrong_project(deployment):
    run, _, _ = deployment
    assert run().returncode == 0
    result = run(BRIDGE_COMPOSE_PROJECT="another")
    assert result.returncode != 0
    assert "another Compose project" in result.stderr


def test_unknown_option_cannot_accidentally_deploy(deployment):
    run, _, remote = deployment
    result = run(args=("--dry-run",))
    assert result.returncode == 2
    assert not (remote / "source").exists()


def test_npm_loads_user_configuration(deployment):
    run, env, remote = deployment
    settings = Path(env["CRYSTAL_LATTICE_CONFIG_DIR"]) / "bridge-deploy.env"
    settings.parent.mkdir(parents=True)
    bridge_vars = {key: value for key, value in env.items() if key.startswith("BRIDGE_")}
    settings.write_text("".join(f"{key}={shlex.quote(value)}\n" for key, value in bridge_vars.items()))

    result = run(npm=True, **dict.fromkeys(bridge_vars, ""))

    assert result.returncode == 0, result.stderr
    assert (remote / "source/source.txt").read_text() == "committed"
    for name in MANAGED:
        assert (remote / "source/deploy/authentik/blueprints" / name).read_text() == f"committed {name}\n"
    assert not (remote / "source/.crystal").exists()


def test_npm_reports_missing_values_when_no_user_configuration(deployment):
    run, _, remote = deployment

    result = run(npm=True, BRIDGE_REMOTE="", BRIDGE_PUBLIC_URL="")

    assert result.returncode == 2
    assert "BRIDGE_REMOTE" in result.stderr
    assert not (remote / "source").exists()


def test_npm_reports_missing_target_when_not_exported_or_configured(deployment):
    run, env, remote = deployment
    settings = Path(env["CRYSTAL_LATTICE_CONFIG_DIR"]) / "bridge-deploy.env"
    settings.parent.mkdir(parents=True)
    settings.write_text("# Configure target before deploying\n")

    result = run(npm=True, BRIDGE_REMOTE="")

    assert result.returncode == 2
    assert "BRIDGE_REMOTE" in result.stderr
    assert not (remote / "source").exists()


@pytest.fixture
def prepared(deployment):
    run, env, remote = deployment
    checkout = Path(env["CHECKOUT"])
    settings = Path(env["CRYSTAL_LATTICE_CONFIG_DIR"]) / "bridge-deploy.env"
    settings.parent.mkdir(parents=True)
    override = remote / "site settings.yml"
    override.write_text("services: {}\n")
    keys = (
        "BRIDGE_REMOTE",
        "BRIDGE_REMOTE_DIR",
        "BRIDGE_COMPOSE_PROJECT",
        "BRIDGE_REMOTE_ENV_FILE",
        "BRIDGE_PUBLIC_URL",
        "BRIDGE_COMPOSE_FILE",
    )
    settings.write_text(
        "".join(f"{key}={shlex.quote(env[key])}\n" for key in keys)
        + f"BRIDGE_COMPOSE_OVERRIDE={shlex.quote(str(override))}\n"
        + "BRIDGE_AUTHENTIK_PROFILE=base\n"
    )
    (settings.parent / "authentik-deploy.env").write_text(f'. "{settings}"\n')
    live = remote / "source/deploy/authentik/blueprints"
    live.mkdir(parents=True)
    (remote / "source/.bridge-sync-source").write_text("fixture\n")
    (remote / "source/compose.yml").write_text("services: {}\n")
    for name in MANAGED:
        (live / name).write_text("previous " + name)
    (live / "social-sources.yaml").write_text("operator-managed")
    return run, env, remote, live


def test_bridge_sync_preserves_watched_blueprints(prepared):
    run, _, _, live = prepared
    result = run(npm=True)
    assert result.returncode == 0, result.stderr
    for name in MANAGED:
        assert (live / name).read_text() == "previous " + name
    assert (live / "social-sources.yaml").read_text() == "operator-managed"


def test_bridge_sync_preserves_existing_portal_policy_bundle(prepared):
    run, _, _, live = prepared
    portal = live.parent / "portal"
    (portal / "blueprints").mkdir(parents=True)
    policy = portal / "blueprints/operations.expr"
    policy.write_text("installed expression")
    (portal / "compose.yml").write_text("installed settings")
    result = run(npm=True)
    assert result.returncode == 0, result.stderr
    assert policy.read_text() == "installed expression"
    assert (portal / "compose.yml").read_text() == "installed settings"


def test_authentik_update_backs_up_only_managed_files_and_checks_application(prepared):
    run, env, remote, live = prepared
    (remote / "source/unrelated").write_text("stay")
    for _ in range(2):
        result = run(npm=True, target="authentik")
        assert result.returncode == 0, result.stderr
        assert "preserve-this-private-value" not in result.stdout + result.stderr
    [backup] = remote.glob("authentik-blueprints.*")
    assert set(p.name for p in backup.iterdir()) == set(MANAGED)
    for name in MANAGED:
        assert (backup / name).read_text() == "previous " + name
        assert (live / name).read_text() == f"committed {name}\n"
    assert (live / "social-sources.yaml").read_text() == "operator-managed"
    assert (remote / "source/unrelated").read_text() == "stay"
    assert (
        remote / "runtime.env"
    ).read_text() == "PG_PASS=preserve-this-private-value\n"
    commands = [
        json.loads(line) for line in Path(env["COMMAND_LOG"]).read_text().splitlines()
    ]
    assert sum("ak" in command for command in commands) == 2
    assert all(str(remote / "site settings.yml") in cmd for cmd in commands)
    assert all(not {"build", "up", "down", "restart"} & set(cmd) for cmd in commands)


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "other-project",
        "symlink",
        "dirty",
        "legacy",
        "unknown-option",
        "wrong-mount",
        "local-edit",
        "unowned",
    ],
)
def test_authentik_refuses_unprepared_or_unsafe_updates(prepared, kind):
    run, env, remote, live = prepared
    checkout = Path(env["CHECKOUT"])
    settings = Path(env["CRYSTAL_LATTICE_CONFIG_DIR"]) / "bridge-deploy.env"
    if kind == "missing":
        settings.unlink()
    if kind == "unowned":
        (remote / "source/.bridge-sync-source").unlink()
    if kind == "other-project":
        (remote / "source/.bridge-sync-source").write_text("other")
    if kind == "local-edit":
        (live / MANAGED[1]).write_text("operator change")
    if kind == "symlink":
        (live / MANAGED[1]).unlink()
        (live / MANAGED[1]).symlink_to(remote / "runtime.env")
    if kind == "dirty":
        (
            checkout / "bridge-elixir/deploy/authentik/blueprints" / MANAGED[0]
        ).write_text("pending change")
    if kind == "legacy":
        settings.write_text("BRIDGE_REMOTE=fixture\n")
    args = ["--unknown"] if kind == "unknown-option" else []
    result = run(
        args=args,
        npm=True,
        target="authentik",
        WRONG_MOUNT="1" if kind == "wrong-mount" else "",
    )
    assert result.returncode != 0
    if kind == "local-edit":
        assert "Unrecognized remote" in result.stderr
        assert (live / MANAGED[1]).read_text() == "operator change"
    assert (live / MANAGED[0]).read_text() == "previous " + MANAGED[0]
    assert (
        remote / "runtime.env"
    ).read_text() == "PG_PASS=preserve-this-private-value\n"
    assert not list(remote.glob("authentik-blueprints.*"))


@pytest.mark.parametrize("failure", ["FAIL_APPLY", "WRONG_ISSUER"])
def test_authentik_verification_failure_cannot_report_success(prepared, failure):
    run, _, remote, _ = prepared
    result = run(npm=True, target="authentik", **{failure: "1"})
    assert result.returncode != 0
    assert "Authentik blueprints verified" not in result.stdout
    [backup] = remote.glob("authentik-blueprints.*")
    assert (backup / MANAGED[0]).read_text() == "previous " + MANAGED[0]
