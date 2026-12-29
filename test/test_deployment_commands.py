"""Root npm commands select local configuration before calling package deployers."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path):
    repo = tmp_path / "checkout"
    (repo / "scripts").mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts/deploy.sh", repo / "scripts/deploy.sh")
    scripts = json.loads((ROOT / "package.json").read_text())["scripts"]
    (repo / "package.json").write_text(json.dumps({"scripts": scripts}))
    for path, label in [
        ("bridge-elixir/deploy/remote-docker/deploy.sh", "base"),
        ("bridge-elixir/deploy/remote-docker/portal.sh", "portal"),
        ("cloud-orchestrator/deploy/remote-docker/deploy.sh", "cloud"),
    ]:
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "python3 - \"$@\" <<'PY'\n"
            "import json,os,sys\n"
            "with open(os.environ['COMMAND_LOG'],'a') as f:\n"
            f" f.write(json.dumps([{label!r},sys.argv[1:],"
            "os.environ.get('BRIDGE_ADMIN_REVISION')])+ '\\n')\n"
            "PY\n"
        )
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Fixture",
        ],
        check=True,
    )
    env = {
        **os.environ,
        "HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": "",
        "COMMAND_LOG": str(tmp_path / "commands.jsonl"),
    }
    values = {
        "BRIDGE_REMOTE": "fixture",
        "BRIDGE_REMOTE_DIR": "/home/fixture/source",
        "BRIDGE_REMOTE_ENV_FILE": "/home/fixture/private.env",
        "BRIDGE_COMPOSE_PROJECT": "fixture",
        "BRIDGE_PUBLIC_URL": "https://bridge.example.invalid",
        "BRIDGE_ADMIN_URL": "https://bridge.example.invalid",
        "BRIDGE_ADMIN_IMAGE": "fixture:reviewed",
        "BRIDGE_AUTHENTIK_PROFILE": "base",
    }

    def settings(path=None, **extra):
        path = path or Path(env["HOME"]) / ".config/crystal-lattice/bridge-deploy.env"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "".join(f"{k}={shlex.quote(v)}\n" for k, v in {**values, **extra}.items())
        )
        return path

    def run(component="bridge", args=(), worktree=None):
        return subprocess.run(
            ["npm", "run", f"deploy:{component}", "--", *args],
            cwd=worktree or repo,
            env=env,
            text=True,
            capture_output=True,
        )

    def commands():
        path = Path(env["COMMAND_LOG"])
        return (
            [json.loads(line) for line in path.read_text().splitlines()]
            if path.exists()
            else []
        )

    return repo, env, settings, run, commands


@pytest.mark.parametrize(
    "profile,expected",
    [
        ("base", [("base", ["--authentik"])]),
        ("portal", [("base", ["--authentik"]), ("portal", ["identity"])]),
    ],
)
def test_authentik_profile_dispatch(checkout, profile, expected):
    repo, _, settings, run, commands = checkout
    settings(BRIDGE_AUTHENTIK_PROFILE=profile)
    result = run("authentik")
    assert result.returncode == 0, result.stderr
    assert [(row[0], row[1]) for row in commands()] == expected
    revision = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    assert all(row[2] == revision for row in commands())


def test_portal_dispatch_and_explicit_configuration(checkout, tmp_path):
    _, _, settings, run, commands = checkout
    config = settings(
        tmp_path / "another target.env", BRIDGE_AUTHENTIK_PROFILE="portal"
    )
    result = run("portal", ("--config", str(config)))
    assert result.returncode == 0, result.stderr
    assert commands()[0][:2] == ["portal", ["up"]]


def test_xdg_configuration_shared_by_real_worktrees(checkout, tmp_path):
    repo, env, settings, run, commands = checkout
    env["XDG_CONFIG_HOME"] = str(tmp_path / "user settings")
    settings(Path(env["XDG_CONFIG_HOME"]) / "crystal-lattice/bridge-deploy.env")
    second = tmp_path / "second worktree"
    subprocess.run(
        ["git", "-C", str(repo), "worktree", "add", "--detach", str(second)],
        check=True,
        capture_output=True,
    )
    for tree in (repo, second):
        result = run(worktree=tree)
        assert result.returncode == 0, result.stderr
        assert not (tree / ".crystal").exists()
    assert [row[0] for row in commands()] == ["base", "base"]


def test_never_falls_back_to_checkout_or_inherited_target(checkout):
    repo, env, settings, run, commands = checkout
    settings(repo / ".crystal/bridge-deploy.env")
    env["BRIDGE_REMOTE"] = "inherited-host"
    result = run()
    assert result.returncode == 2
    assert "Missing deployment configuration:" in result.stderr
    assert commands() == []
    settings(BRIDGE_REMOTE="")
    result = run()
    assert result.returncode == 2
    assert "Set BRIDGE_REMOTE" in result.stderr
    assert commands() == []


def test_target_file_can_source_private_values_and_check_is_local(checkout, tmp_path):
    _, _, settings, run, commands = checkout
    target = settings(tmp_path / "operator/target.env")
    config = tmp_path / "local.env"
    config.write_text(f"source {shlex.quote(str(target))}\n")
    result = run(args=("--config", str(config), "--check"))
    assert result.returncode == 0, result.stderr
    assert "Target: fixture" in result.stdout
    assert commands() == []


@pytest.mark.parametrize(
    "args", [("--sha", "not-a-commit"), ("--unknown",), ("--config",)]
)
def test_invalid_arguments_never_deploy(checkout, args):
    _, _, settings, run, commands = checkout
    settings()
    assert run(args=args).returncode != 0
    assert commands() == []


def test_cloud_uses_its_user_configuration(checkout):
    _, env, _, run, commands = checkout
    config = Path(env["HOME"]) / ".config/crystal-lattice/cloud-deploy.env"
    config.parent.mkdir(parents=True)
    config.write_text(
        "CLOUD_ORCHESTRATOR_REMOTE=fixture\nCLOUD_ORCHESTRATOR_PUBLIC_URL=https://cloud.example.invalid\n"
    )
    result = run("cloud")
    assert result.returncode == 0, result.stderr
    assert commands()[0][:2] == ["cloud", []]


def test_selected_revision_is_passed_to_both_identity_steps(checkout):
    repo, _, settings, run, commands = checkout
    revision = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    (repo / "change").write_text("newer unrelated checkout")
    subprocess.run(["git", "-C", str(repo), "add", "change"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Next",
        ],
        check=True,
    )
    settings(BRIDGE_AUTHENTIK_PROFILE="portal")
    result = run("authentik", ("--sha", revision))
    assert result.returncode == 0, result.stderr
    assert len(commands()) == 2
    assert all(row[2] == revision for row in commands())


def test_invalid_profile_cannot_deploy_a_partial_identity(checkout):
    _, _, settings, run, commands = checkout
    settings(BRIDGE_AUTHENTIK_PROFILE="typo")
    result = run("authentik")
    assert result.returncode == 2
    assert "must be base or portal" in result.stderr
    assert commands() == []
