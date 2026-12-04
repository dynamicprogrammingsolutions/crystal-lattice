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
    npm_script = json.loads((DEPLOY.parents[2] / "package.json").read_text())["scripts"]["deploy:bridge"]
    (repo / "package.json").write_text(json.dumps({"scripts": {"deploy:bridge": npm_script}}))
    (repo / "bridge-elixir/compose.yml").write_text("services: {}\n")
    (repo / "bridge-elixir/source.txt").write_text("committed")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "bridge-elixir/compose.yml", "bridge-elixir/source.txt"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Fixture", "-c",
         "user.email=fixture@example.invalid", "commit", "-qm", "Fixture"],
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
raise SystemExit(1 if os.environ.get('FAIL_BUILD') and 'build' in sys.argv else 0)
""")
    executable(binaries / "curl", """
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
    }
    # Do not let a developer's deployment settings escape into the fixture.
    for name in ("BRIDGE_COMPOSE_OVERRIDE", "SSH_OPTS", "RSYNC_OPTS"):
        env.pop(name, None)

    def run(args=(), *, npm=False, **overrides):
        prefix = ["npm", "run", "deploy:bridge", "--"] if npm else ["bash", str(scripts / "deploy.sh")]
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


def test_npm_loads_checkout_configuration(deployment):
    run, env, remote = deployment
    settings = Path(env["CHECKOUT"]) / ".crystal/bridge-deploy.env"
    settings.parent.mkdir()
    bridge_vars = {key: value for key, value in env.items() if key.startswith("BRIDGE_")}
    settings.write_text("".join(f"{key}={shlex.quote(value)}\n" for key, value in bridge_vars.items()))

    result = run(npm=True, **dict.fromkeys(bridge_vars, ""))

    assert result.returncode == 0, result.stderr
    assert (remote / "source/source.txt").read_text() == "committed"
    assert not (remote / "source/.crystal").exists()


def test_npm_requires_checkout_configuration_even_with_inherited_target(deployment):
    run, _, remote = deployment

    result = run(npm=True)

    assert result.returncode == 2
    assert "Missing .crystal/bridge-deploy.env" in result.stderr
    assert not (remote / "source").exists()


def test_npm_does_not_inherit_target_when_checkout_config_has_no_target(deployment):
    run, env, remote = deployment
    settings = Path(env["CHECKOUT"]) / ".crystal/bridge-deploy.env"
    settings.parent.mkdir()
    settings.write_text("# Configure target before deploying\n")

    result = run(npm=True)

    assert result.returncode == 2
    assert "Set BRIDGE_REMOTE in .crystal/bridge-deploy.env" in result.stderr
    assert not (remote / "source").exists()