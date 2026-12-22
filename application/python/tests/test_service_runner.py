"""Integration tests for the ``service run`` supervisor with a real server.

The supervisor is started the way an OS service manager would start it: as a
separate process running ``crystal-lattice service run --name <name>``. The
server it starts is the real HTTP server; health is checked over HTTP. A
small test backend injected into the in-process CLI calls start/stop the same
way, so install, status, logs, stop, and uninstall are exercised through the
command group.

Marked ``integration`` and ``service``. Run with::

    pytest application/python/tests/test_service_runner.py -m 'integration and service' -q
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from agent_terminal_app.service import (
    BackendState,
    ServiceDefinition,
    ServiceBackend,
    save_definition,
)
from agent_terminal_app.service.cli import run_service_command
from agent_terminal_app.service.definition import read_run_state
from agent_terminal_app.service.status import STATE_RUNNING, STATE_STOPPED, pid_alive

import service_harness as harness

pytestmark = [pytest.mark.integration, pytest.mark.service]


class ForegroundTestBackend:
    """Starts ``service run`` as a detached process, like an OS manager would.

    It has no restart policy; crash restarts are proven by the real backends.
    """

    kind = "test-foreground"

    def __init__(self, env: dict[str, str]) -> None:
        self._env = env
        self._processes: dict[str, subprocess.Popen[str]] = {}

    def install(self, definition: ServiceBackend) -> None:
        return None

    def start(self, definition: ServiceBackend) -> None:
        process = subprocess.Popen(
            [*definition.launch_command, "service", "run", "--name", definition.name],
            cwd=str(definition.project_dir),
            env=self._env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self._processes[definition.name] = process

    def stop(self, definition: ServiceBackend) -> None:
        state = read_run_state(definition.name) or {}
        supervisor_pid = state.get("supervisor_pid")
        if isinstance(supervisor_pid, int):
            harness.terminate_pid(supervisor_pid)
        process = self._processes.pop(definition.name, None)
        if process is not None:
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:  # pragma: no cover - defensive
                process.kill()

    def restart(self, definition: ServiceBackend) -> None:
        self.stop(definition)
        self.start(definition)

    def uninstall(self, definition: ServiceBackend) -> None:
        self.stop(definition)

    def inspect(self, definition: ServiceBackend) -> BackendState:
        state = read_run_state(definition.name)
        supervisor_pid = state.get("supervisor_pid") if state else None
        alive = pid_alive(supervisor_pid)
        return BackendState(
            backend=self.kind,
            installed=True,
            unit_present=True,
            running=alive if state is not None else False,
            pid=supervisor_pid if alive else None,
            last_exit_status=None if alive or state is not None else 0,
        )


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    home = tmp_path / "home"
    services = tmp_path / "services"
    project = harness.make_project_dir(tmp_path, "demo")
    env = harness.make_env(home, services)
    harness.write_minimal_config(home)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(services))
    return {"home": home, "services": services, "project": project, "env": env}


def _runner(backend: ServiceBackend) -> Any:
    def run(args: list[str]) -> harness.CliResult:
        lines: list[str] = []
        code = run_service_command(
            [*args, "--json"], backend=backend, stdout=lines.append, health_wait=60.0
        )
        return harness.CliResult(code, "\n".join(lines))

    return run


def _start_supervisor(env: dict[str, str], name: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-m", "agent_terminal_app", "service", "run", "--name", name],
        cwd=str(harness.ROOT),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def _definition(
    name: str, project_dir: Path, port: int, env: dict[str, str]
) -> ServiceDefinition:
    return ServiceDefinition(
        name=name,
        project_dir=project_dir,
        launch_command=(
            str(Path(sys.executable).absolute()),
            "-m",
            "agent_terminal_app",
        ),
        server_args=("--host", "127.0.0.1", "--port", str(port)),
        port=port,
        backend="test-foreground",
        created_at=time.time(),
        environment={
            "CRYSTAL_SERVICES_DIR": env["CRYSTAL_SERVICES_DIR"],
            "HOME": env["HOME"],
        },
    )


def test_install_status_logs_stop_start_uninstall_with_real_server(
    workspace: dict[str, Any],
) -> None:
    port = harness.reserve_port()
    backend = ForegroundTestBackend(workspace["env"])
    run = _runner(backend)
    services: Path = workspace["services"]
    project: Path = workspace["project"]

    result = run(
        [
            "install",
            "--project-dir",
            str(project),
            "--name",
            "demo",
            "--port",
            str(port),
        ]
    )
    assert result.code == 0, result
    assert result.json["state"] == STATE_RUNNING, result
    assert harness.is_healthy(port)

    definition = json.loads((services / "demo" / "definition.json").read_text())
    assert definition["port"] == port
    assert definition["project_dir"] == str(project.resolve())
    assert definition["server_args"] == ["--port", str(port)], definition

    result = run(["status", "--name", "demo"])
    assert result.code == 0, result
    assert result.json["state"] == STATE_RUNNING
    assert pid_alive(result.json["pid"])
    assert pid_alive(result.json["supervisor_pid"])
    assert result.json["backend"] == "test-foreground"
    assert result.json["healthy"] is True

    result = run(["logs", "--name", "demo", "--lines", "200"])
    assert result.code == 0, result
    log_text = (services / "demo" / "service.log").read_text()
    assert "[service demo] supervisor pid=" in log_text
    assert f"http://127.0.0.1:{port}" in log_text

    result = run(["stop", "--name", "demo"])
    assert result.code == 0, result
    assert harness.wait_for_no_health(port)
    assert not (services / "demo" / "run.json").exists()
    result = run(["status", "--name", "demo"])
    assert result.code == 1
    assert result.json["state"] == STATE_STOPPED

    result = run(["start", "--name", "demo"])
    assert result.code == 0 and result.json["state"] == STATE_RUNNING, result
    assert harness.is_healthy(port)

    result = run(["uninstall", "--name", "demo"])
    assert result.code == 0, result
    assert harness.wait_for_no_health(port)
    assert not (services / "demo").exists()
    # Per-workspace configuration stays: the project entry created at install
    # is still there (a --port given on the command line is never stored).
    projects_file = workspace["home"] / ".crystal" / "projects.json"
    entry = json.loads(projects_file.read_text())["projects"][str(project.resolve())]
    assert entry["name"] == "demo"


def test_supervisor_exits_with_child_status_after_crash(
    workspace: dict[str, Any],
) -> None:
    port = harness.reserve_port()
    save_definition(_definition("crash", workspace["project"], port, workspace["env"]))
    supervisor = _start_supervisor(workspace["env"], "crash")
    try:
        assert harness.wait_for_health(port), services_log(workspace, "crash")
        state = read_run_state("crash") or {}
        server_pid = state.get("server_pid")
        assert pid_alive(server_pid)
        os.kill(server_pid, signal.SIGKILL)
        assert supervisor.wait(timeout=30) == 137
        assert not pid_alive(server_pid)
    finally:
        if supervisor.poll() is None:
            supervisor.kill()
            supervisor.wait(timeout=10)
    assert not read_run_state("crash")


def test_supervisor_terminates_child_on_sigterm(workspace: dict[str, Any]) -> None:
    port = harness.reserve_port()
    save_definition(_definition("term", workspace["project"], port, workspace["env"]))
    supervisor = _start_supervisor(workspace["env"], "term")
    try:
        assert harness.wait_for_health(port), services_log(workspace, "term")
        server_pid = (read_run_state("term") or {}).get("server_pid")
        assert pid_alive(server_pid)
        os.kill(supervisor.pid, signal.SIGTERM)
        assert supervisor.wait(timeout=30) == 0
        assert not pid_alive(server_pid)
        assert harness.wait_for_no_health(port)
    finally:
        if supervisor.poll() is None:
            supervisor.kill()
            supervisor.wait(timeout=10)
    assert not read_run_state("term")


def test_supervisor_replaces_stale_server_from_killed_supervisor(
    workspace: dict[str, Any],
) -> None:
    port = harness.reserve_port()
    save_definition(_definition("stale", workspace["project"], port, workspace["env"]))
    first = _start_supervisor(workspace["env"], "stale")
    try:
        assert harness.wait_for_health(port), services_log(workspace, "stale")
        stale_server_pid = (read_run_state("stale") or {}).get("server_pid")
        # The supervisor dies without cleaning up; its server keeps running.
        os.kill(first.pid, signal.SIGKILL)
        first.wait(timeout=10)
        assert pid_alive(stale_server_pid)
    finally:
        if first.poll() is None:
            first.kill()
            first.wait(timeout=10)

    second = _start_supervisor(workspace["env"], "stale")
    try:
        # The new supervisor writes its run state only after it has replaced
        # the stale server; health alone is not proof (the stale one serves too).
        assert harness.wait_until(
            lambda: (read_run_state("stale") or {}).get("supervisor_pid") == second.pid
        ), services_log(workspace, "stale")
        assert harness.wait_for_health(port), services_log(workspace, "stale")
        assert not pid_alive(stale_server_pid)
        assert (read_run_state("stale") or {}).get("server_pid") != stale_server_pid
        os.kill(second.pid, signal.SIGTERM)
        assert second.wait(timeout=30) == 0
    finally:
        if second.poll() is None:
            second.kill()
            second.wait(timeout=10)


def test_supervisor_requires_definition_and_project_directory(
    workspace: dict[str, Any],
) -> None:
    env = workspace["env"]
    missing = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_terminal_app",
            "service",
            "run",
            "--name",
            "ghost",
        ],
        cwd=str(harness.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert missing.returncode == 1
    assert "No service named 'ghost'" in missing.stderr + missing.stdout

    save_definition(
        _definition(
            "gone", workspace["home"] / "removed-project", harness.reserve_port(), env
        )
    )
    gone = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_terminal_app",
            "service",
            "run",
            "--name",
            "gone",
        ],
        cwd=str(harness.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert gone.returncode == 2
    assert "does not exist" in gone.stderr + gone.stdout


def services_log(workspace: dict[str, Any], name: str) -> str:
    path = workspace["services"] / name / "service.log"
    return path.read_text(errors="replace") if path.exists() else "(no log yet)"


def _failing_definition(name: str, workspace: dict[str, Any]) -> ServiceDefinition:
    return ServiceDefinition(
        name=name,
        project_dir=workspace["project"],
        launch_command=(
            str(Path(sys.executable).absolute()),
            "-c",
            "import sys; sys.exit(3)",
        ),
        server_args=(),
        port=harness.reserve_port(),
        backend="test",
        created_at=time.time(),
        environment={"CRYSTAL_SERVICES_DIR": workspace["env"]["CRYSTAL_SERVICES_DIR"]},
    )


def test_supervisor_restarts_failing_server_when_asked(
    workspace: dict[str, Any],
) -> None:
    """``--restart-on-failure``: the supervisor restarts an abnormal server
    itself (for service managers that do not), and records the restart."""
    save_definition(_failing_definition("loop", workspace))
    supervisor = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "agent_terminal_app",
            "service",
            "run",
            "--name",
            "loop",
            "--restart-on-failure",
        ],
        cwd=str(harness.ROOT),
        env=workspace["env"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    log = workspace["services"] / "loop" / "service.log"

    def text() -> str:
        return log.read_text(errors="replace") if log.exists() else ""

    try:
        # The first failure is reported, then the server is started again.
        assert harness.wait_until(
            lambda: "restarting in 3s" in text() and text().count("starting [") >= 2,
            timeout=30,
        ), text()
        os.kill(supervisor.pid, signal.SIGTERM)
        assert supervisor.wait(timeout=30) == 0
    finally:
        if supervisor.poll() is None:
            supervisor.kill()
            supervisor.wait(timeout=10)
    assert not read_run_state("loop")


def test_supervisor_exits_with_failing_server_by_default(
    workspace: dict[str, Any],
) -> None:
    """Without the flag the supervisor exits with the server's status so the
    service manager's own restart policy fires."""
    save_definition(_failing_definition("fail", workspace))
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_terminal_app",
            "service",
            "run",
            "--name",
            "fail",
        ],
        cwd=str(harness.ROOT),
        env=workspace["env"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 3
    assert not read_run_state("fail")
