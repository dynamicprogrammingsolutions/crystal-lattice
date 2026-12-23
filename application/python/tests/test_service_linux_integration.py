"""Native Linux service lifecycle test against the real systemd user manager.

Runs the shared lifecycle body through real ``crystal-lattice service``
subprocesses against the current user's systemd user manager: install →
health → status → forced crash → systemd restart → stop → start → uninstall.

Isolation: a unique service name, a temporary ``HOME`` for the application
(plugin-free config, isolated ``projects.json``) and a temporary services
root. The only thing placed in the real account home is the unit link in
``~/.config/systemd/user/``, which ``uninstall`` removes; teardown removes
it too when a test fails.

The second test, ``test_boot_start``, is driven in two phases by the Docker
wrapper (``test_service_linux_docker.py``), which restarts the container
between them to stand in for a machine boot.

Marked ``integration`` and ``service``. Run with::

    pytest application/python/tests/test_service_linux_integration.py -m 'integration and service' -q
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

import service_harness as harness
from agent_terminal_app.service.backends.systemd import unit_name

pytestmark = [pytest.mark.integration, pytest.mark.service]

NAME_PREFIX = "cl-svc-test-"
BOOT_PHASE_ENV = "CRYSTAL_SERVICE_BOOT_PHASE"
BOOT_NAME = "cl-svc-boot"
# Under the account home: /tmp is emptied on boot in the container, and the
# boot test needs its definition, HOME, and unit file to survive the restart.
BOOT_STATE_DIR = Path("~/.cache/crystal-lattice-service-boot-test").expanduser()


def _user_manager_available() -> str | None:
    if sys.platform != "linux":
        return "systemd backend is Linux only"
    if not os.environ.get("XDG_RUNTIME_DIR"):
        return "XDG_RUNTIME_DIR is not set; no systemd user session in this environment"
    result = subprocess.run(
        ["systemctl", "--user", "show", "-p", "Version"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return f"systemctl --user is not usable: {(result.stderr or result.stdout).strip()}"
    return None


def _account_home() -> Path:
    import pwd

    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def _cleanup(name: str) -> None:
    subprocess.run(
        ["systemctl", "--user", "disable", "--now", unit_name(name)],
        capture_output=True,
        check=False,
        timeout=60,
    )
    link = _account_home() / ".config" / "systemd" / "user" / unit_name(name)
    if link.is_symlink() or link.exists():
        link.unlink()
    subprocess.run(
        ["systemctl", "--user", "daemon-reload"],
        capture_output=True,
        check=False,
        timeout=60,
    )


@pytest.fixture
def workspace(tmp_path: Path) -> dict[str, Path | str]:
    reason = _user_manager_available()
    if reason is not None:
        pytest.skip(reason)
    home = tmp_path / "home"
    services = tmp_path / "services"
    project = harness.make_project_dir(tmp_path, "project")
    harness.make_env(home, services)
    harness.write_minimal_config(home)
    name = f"{NAME_PREFIX}{uuid.uuid4().hex[:10]}"
    context: dict[str, Path | str] = {
        "home": home,
        "services": services,
        "project": project,
        "name": name,
    }
    yield context
    _cleanup(name)


def _run_cli(context: dict[str, Path | str], *args: str) -> harness.CliResult:
    env = harness.make_env(context["home"], context["services"])  # type: ignore[arg-type]
    return harness.subprocess_runner(env)(list(args))


def _unit_link(name: str) -> Path:
    return _account_home() / ".config" / "systemd" / "user" / unit_name(name)


def test_systemd_service_lifecycle(workspace: dict[str, Path | str]) -> None:
    name = str(workspace["name"])
    services = workspace["services"]
    assert isinstance(services, Path)
    port = harness.reserve_port()

    def assert_unit() -> None:
        # The unit file lives with the service and is linked into the manager's path.
        unit_file = services / name / unit_name(name)
        text = unit_file.read_text()
        assert "Restart=on-failure" in text
        assert "WantedBy=default.target" in text
        assert f"WorkingDirectory={workspace['project']}" in text  # type: ignore[str-bytes]
        exec_start = next(
            line for line in text.splitlines() if line.startswith("ExecStart=")
        )
        assert exec_start.endswith(
            f"agent_terminal_app service run --name {name} "
            f"--services-dir {workspace['services']}"
        )
        environment = [
            line for line in text.splitlines() if line.startswith("Environment=")
        ]
        assert any(
            line.startswith("Environment=CRYSTAL_SERVICES_DIR=") for line in environment
        )
        assert any(line.startswith("Environment=HOME=") for line in environment)
        link = _unit_link(name)
        assert link.is_symlink() and link.resolve() == unit_file.resolve()
        # Enabled for boot, and lingering so boot start needs no login.
        assert (
            subprocess.run(
                ["systemctl", "--user", "is-enabled", unit_name(name)],
                capture_output=True,
                text=True,
            ).stdout.strip()
            == "enabled"
        )
        linger = subprocess.run(
            [
                "loginctl",
                "show-user",
                os.environ.get("USER") or _account_home().name,
                "-p",
                "Linger",
            ],
            capture_output=True,
            text=True,
        ).stdout
        assert "Linger=yes" in linger, linger

    harness.run_lifecycle(
        lambda args: _run_cli(workspace, *args),
        name=name,
        project_dir=workspace["project"],  # type: ignore[arg-type]
        port=port,
        services_dir=services,
        home_dir=workspace["home"],  # type: ignore[arg-type]
        on_installed=assert_unit,
    )

    assert not _unit_link(name).exists() and not _unit_link(name).is_symlink()


def test_boot_start(tmp_path: Path) -> None:
    """Two phases around a container restart (see the Docker wrapper).

    ``install`` phase: install a service and leave it running.
    ``verify`` phase: after the restart the service must be running without
    anyone starting it; then uninstall it.
    """
    phase = os.environ.get(BOOT_PHASE_ENV)
    if phase not in {"install", "verify"}:
        pytest.skip(f"only run from the Docker wrapper ({BOOT_PHASE_ENV} not set)")
    if phase == "verify":
        # The user manager is started by lingering during boot; give it a
        # moment before the availability check looks for its bus.
        bus = Path(os.environ["XDG_RUNTIME_DIR"]) / "bus"
        deadline = time.monotonic() + 90.0
        while time.monotonic() < deadline and not bus.exists():
            time.sleep(1.0)
    reason = _user_manager_available()
    if reason is not None:
        pytest.skip(reason)
    import json

    home = BOOT_STATE_DIR / "home"
    services = BOOT_STATE_DIR / "services"
    project = BOOT_STATE_DIR / "project"
    harness.make_env(home, services)
    project.mkdir(parents=True, exist_ok=True)
    (project / ".crystal").mkdir(exist_ok=True)
    harness.write_minimal_config(home)
    env = harness.make_env(home, services)
    run = harness.subprocess_runner(env)

    if phase == "install":
        _cleanup(BOOT_NAME)
        port = harness.reserve_port()
        result = run(
            [
                "install",
                "--project-dir",
                str(project),
                "--name",
                BOOT_NAME,
                "--port",
                str(port),
            ]
        )
        assert result.code == 0 and result.json["state"] == "running", result
        (BOOT_STATE_DIR / "port.json").write_text(json.dumps({"port": port}))
        return

    port = json.loads((BOOT_STATE_DIR / "port.json").read_text())["port"]
    # Nothing was started by hand after the restart.
    status = run(["status", "--name", BOOT_NAME])
    assert status.code == 0, status
    document = status.json
    assert document["state"] == "running", document
    assert document["backend_running"] is True, document
    assert harness.is_healthy(port)
    active = subprocess.run(
        ["systemctl", "--user", "is-active", unit_name(BOOT_NAME)],
        capture_output=True,
        text=True,
    )
    assert active.stdout.strip() == "active", active.stdout + active.stderr
    uninstalled = run(["uninstall", "--name", BOOT_NAME])
    assert uninstalled.code == 0, uninstalled


def test_systemd_slow_start(workspace: dict[str, Path | str]) -> None:
    """A first start that installs a slow plugin stays `starting`, however long it takes, and `install` waits."""
    harness.run_slow_start(
        lambda args: _run_cli(workspace, *args),
        name=str(workspace["name"]),
        project_dir=workspace["project"],  # type: ignore[arg-type]
        port=harness.reserve_port(),
        services_dir=workspace["services"],  # type: ignore[arg-type]
        home_dir=workspace["home"],  # type: ignore[arg-type]
    )
