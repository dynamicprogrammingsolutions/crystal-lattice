"""Native macOS service lifecycle test against the real launchd.

Runs the shared lifecycle body through real ``crystal-lattice service``
subprocesses against the current user's ``gui`` launchd domain: install →
health → status → forced crash → launchd restart → stop → start → uninstall.

Isolation: a unique service name, a temporary ``HOME`` (so the plist lands
in the temporary ``Library/LaunchAgents`` and the application uses a
plugin-free config), and a temporary services root. Teardown boots the agent
out and removes the plist even when the test fails.

Marked ``integration`` and ``service``. Run with::

    pytest application/python/tests/test_service_macos_integration.py -m 'integration and service' -q
"""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

import service_harness as harness
from agent_terminal_app.service.backends.launchd import THROTTLE_INTERVAL_SECONDS
from agent_terminal_app.service.definition import label_for

pytestmark = [pytest.mark.integration, pytest.mark.service]

NAME_PREFIX = "cl-svc-test-"


def _service_target(name: str) -> str:
    return f"gui/{os.getuid()}/{label_for(name)}"


def _launchd_available() -> str | None:
    if sys.platform != "darwin":
        return "launchd backend is macOS only"
    if shutil.which("launchctl") is None:
        return "launchctl is not available"
    result = subprocess.run(
        ["launchctl", "print", f"gui/{os.getuid()}"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return (
            "the user's gui launchd domain is not reachable from this session "
            f"(launchctl print gui/{os.getuid()} failed)"
        )
    return None


def _launchctl(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["launchctl", *args], capture_output=True, text=True, timeout=60, check=False
    )


@pytest.fixture
def workspace(tmp_path: Path) -> dict[str, Path | str]:
    reason = _launchd_available()
    if reason is not None:
        pytest.skip(reason)
    home = tmp_path / "home"
    services = tmp_path / "services"
    project = harness.make_project_dir(tmp_path, "project")
    harness.make_env(home, services)
    harness.write_minimal_config(home)
    name = f"{NAME_PREFIX}{uuid.uuid4().hex[:10]}"
    plist = home / "Library" / "LaunchAgents" / f"{label_for(name)}.plist"
    context: dict[str, Path | str] = {
        "home": home,
        "services": services,
        "project": project,
        "name": name,
        "plist": plist,
    }
    yield context
    # Teardown: never leave an agent or a plist behind, even after a failure.
    _launchctl("bootout", _service_target(name))
    if plist.exists():
        plist.unlink()
    shutil.rmtree(services, ignore_errors=True)


def _run_cli(context: dict[str, Path | str], *args: str) -> harness.CliResult:
    env = harness.make_env(context["home"], context["services"])  # type: ignore[arg-type]
    return harness.subprocess_runner(env)(list(args))


def test_launchd_service_lifecycle(workspace: dict[str, Path | str]) -> None:
    name = str(workspace["name"])
    port = harness.reserve_port()

    def assert_unit() -> None:
        plist_path = workspace["plist"]
        assert isinstance(plist_path, Path) and plist_path.is_file()
        with open(plist_path, "rb") as handle:
            plist = plistlib.load(handle)
        # Starts at login, kept alive, runs the supervisor in the project.
        assert plist["Label"] == label_for(name)
        assert plist["RunAtLoad"] is True
        assert plist["KeepAlive"] is True
        assert plist["ThrottleInterval"] == THROTTLE_INTERVAL_SECONDS
        assert plist["WorkingDirectory"] == str(workspace["project"])  # type: ignore[arg-type]
        arguments = plist["ProgramArguments"]
        assert arguments[2:6] == ["agent_terminal_app", "service", "run", "--name"]
        assert arguments[6] == name
        # The services root travels in the unit, not only the environment.
        assert arguments[7:] == ["--services-dir", str(workspace["services"])]
        # launchd gives agents no shell environment: the recorded one is in the unit.
        environment = plist["EnvironmentVariables"]
        assert environment["CRYSTAL_SERVICES_DIR"] == str(workspace["services"])
        assert environment["HOME"] == str(workspace["home"])
        assert "PATH" in environment
        assert _launchctl("print", _service_target(name)).returncode == 0

    harness.run_lifecycle(
        lambda args: _run_cli(workspace, *args),
        name=name,
        project_dir=workspace["project"],  # type: ignore[arg-type]
        port=port,
        services_dir=workspace["services"],  # type: ignore[arg-type]
        home_dir=workspace["home"],  # type: ignore[arg-type]
        on_installed=assert_unit,
    )

    # Uninstalled: no agent, no plist, no definition.
    assert _launchctl("print", _service_target(name)).returncode != 0
    assert not workspace["plist"].exists()  # type: ignore[union-attr]
    assert not (workspace["services"] / name).exists()  # type: ignore[operator]


def test_install_rolls_back_when_server_never_becomes_healthy(
    workspace: dict[str, Path | str],
) -> None:
    """A registered service whose server cannot run leaves no agent behind.

    The project has an invalid local config, so every launchd start of the
    server fails. ``install`` waits for health and gives up once the server
    has been started again and again without answering, then removes the
    launchd registration (otherwise launchd would keep restarting it) and
    keeps the definition and log for inspection.
    """
    name = str(workspace["name"])
    project = workspace["project"]
    assert isinstance(project, Path)
    (project / ".crystal" / "config.json").write_text("{ this is not json")

    result = _run_cli(
        workspace,
        "install",
        "--project-dir",
        str(project),
        "--name",
        name,
        "--port",
        str(harness.reserve_port()),
    )

    assert result.code == 1, result
    document = result.json
    assert document["success"] is False
    error = document["error"]
    # The wait names why it ended: the server kept starting without answering
    # (here), no process is running, or the time was up.
    assert (
        "times without answering" in error
        or "no process is running" in error
        or "did not become healthy" in error
    ), error
    assert "unit was removed" in error
    # Registration rolled back; definition and log kept for inspection.
    assert _launchctl("print", _service_target(name)).returncode != 0
    assert not workspace["plist"].exists()  # type: ignore[union-attr]
    services = workspace["services"]
    assert isinstance(services, Path)
    assert (services / name / "definition.json").is_file()
    log_text = (services / name / "service.log").read_text(errors="replace")
    assert "[service " in log_text

    # The kept definition can still be inspected and uninstalled.
    status = _run_cli(workspace, "status", "--name", name)
    assert status.code == 1
    assert status.json["state"] == "stopped"
    uninstalled = _run_cli(workspace, "uninstall", "--name", name)
    assert uninstalled.code == 0, uninstalled
    assert not (services / name).exists()


def test_launchd_slow_start(workspace: dict[str, Path | str]) -> None:
    """A first start that installs a slow plugin stays `starting`, however long it takes, and `install` waits."""
    harness.run_slow_start(
        lambda args: _run_cli(workspace, *args),
        name=str(workspace["name"]),
        project_dir=workspace["project"],  # type: ignore[arg-type]
        port=harness.reserve_port(),
        services_dir=workspace["services"],  # type: ignore[arg-type]
        home_dir=workspace["home"],  # type: ignore[arg-type]
    )
