"""Unit tests for the macOS launchd backend.

``launchctl`` is replaced by a recording runner, so these tests prove the
plist content and the exact commands without touching the real launchd
domain. The real domain is exercised by ``test_service_macos_integration.py``.
"""

from __future__ import annotations

import plistlib
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

from agent_terminal_app.service import ServiceDefinition
from agent_terminal_app.service.backend import BackendOperationError
from agent_terminal_app.service.backends.launchd import (
    THROTTLE_INTERVAL_SECONDS,
    LaunchdBackend,
    create_backend,
    parse_print_output,
)
from agent_terminal_app.service.definition import label_for

PRINT_SAMPLE = """\
gui/501/dev.crystallattice.server.demo = {
\tactive count = 1
\tpath = /Users/tester/Library/LaunchAgents/dev.crystallattice.server.demo.plist
\tstate = running
\tprogram = /usr/bin/python3
\t...
\tpid = 51234
\t...
\tlast exit code = 0
\t...
\tevents = {
\t\tstate = active
\t}
}
"""


class RecordingRunner:
    def __init__(self, loaded: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.loaded = loaded
        self.fail: dict[str, str] = {}

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        verb = argv[1]
        if verb in self.fail:
            return subprocess.CompletedProcess(argv, 1, "", self.fail[verb])
        if verb == "print":
            if self.loaded:
                return subprocess.CompletedProcess(argv, 0, PRINT_SAMPLE, "")
            return subprocess.CompletedProcess(
                argv, 113, "", "Could not find service ... in domain for uid: 501"
            )
        if verb == "bootstrap":
            self.loaded = True
        elif verb == "bootout":
            self.loaded = False
        return subprocess.CompletedProcess(argv, 0, "", "")

    @property
    def verbs(self) -> list[str]:
        return [call[1] for call in self.calls]


@pytest.fixture
def definition(tmp_path: Path) -> ServiceDefinition:
    return ServiceDefinition(
        name="demo",
        project_dir=tmp_path / "project",
        launch_command=("/opt/app/python/bin/python3", "-m", "agent_terminal_app"),
        server_args=("--port", "8123"),
        port=8123,
        backend="launchd",
        created_at=time.time(),
        environment={"PATH": "/usr/bin", "PYTHONPATH": "/opt/app"},
    )


def _backend(tmp_path: Path, runner: RecordingRunner) -> LaunchdBackend:
    return LaunchdBackend(home=tmp_path / "home", uid=501, runner=runner)


def test_create_backend_uses_current_user_domain() -> None:
    backend = create_backend()
    assert backend.kind == "launchd"
    assert backend.domain_target.startswith("gui/")


def test_install_writes_launch_agent_plist(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)

    backend.install(definition)

    assert runner.verbs == []
    path = tmp_path / "home" / "Library" / "LaunchAgents" / f"{label_for('demo')}.plist"
    assert path.is_file()
    with open(path, "rb") as handle:
        plist = plistlib.load(handle)
    assert plist["Label"] == "dev.crystallattice.server.demo"
    assert plist["ProgramArguments"] == [
        "/opt/app/python/bin/python3",
        "-m",
        "agent_terminal_app",
        "service",
        "run",
        "--name",
        "demo",
        "--services-dir",
        str(definition.run_state_file.parent.parent),
    ]
    assert plist["WorkingDirectory"] == str(definition.project_dir)
    assert plist["RunAtLoad"] is True
    assert plist["KeepAlive"] is True
    assert plist["ThrottleInterval"] == THROTTLE_INTERVAL_SECONDS
    assert plist["StandardOutPath"] == str(definition.log_file)
    assert plist["StandardErrorPath"] == str(definition.log_file)
    assert plist["EnvironmentVariables"] == definition.environment
    # Absolute paths only: launchd does not expand ~ or variables.
    for value in (
        plist["WorkingDirectory"],
        plist["StandardOutPath"],
        plist["ProgramArguments"][0],
    ):
        assert value.startswith("/")


def test_start_bootstraps_when_not_loaded(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=False)
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    backend.start(definition)

    plist = str(backend.plist_path(definition))
    assert runner.calls == [
        ["launchctl", "print", "gui/501/dev.crystallattice.server.demo"],
        ["launchctl", "bootstrap", "gui/501", plist],
    ]


def test_start_kickstarts_when_loaded(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=True)
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    backend.start(definition)

    assert runner.verbs == ["print", "kickstart"]
    assert runner.calls[1] == [
        "launchctl",
        "kickstart",
        "gui/501/dev.crystallattice.server.demo",
    ]


def test_stop_boots_out_and_keeps_the_plist(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=True)
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    backend.stop(definition)

    # bootout returns before launchd has dropped the agent; the backend
    # polls ``print`` once more so ``stop`` means "nothing is running".
    target = "gui/501/dev.crystallattice.server.demo"
    assert runner.calls == [
        ["launchctl", "print", target],
        ["launchctl", "bootout", target],
        ["launchctl", "print", target],
    ]
    assert backend.plist_path(definition).is_file()


def test_stop_when_not_loaded_is_a_no_op(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=False)
    backend = _backend(tmp_path, runner)
    backend.stop(definition)
    assert runner.verbs == ["print"]


def test_restart_kickstarts_with_kill_when_loaded(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=True)
    backend = _backend(tmp_path, runner)
    backend.install(definition)
    backend.restart(definition)
    assert runner.calls[1] == [
        "launchctl",
        "kickstart",
        "-k",
        "gui/501/dev.crystallattice.server.demo",
    ]


def test_restart_bootstraps_when_not_loaded(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=False)
    backend = _backend(tmp_path, runner)
    backend.install(definition)
    backend.restart(definition)
    assert runner.verbs == ["print", "bootstrap"]


def test_uninstall_boots_out_and_removes_plist(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=True)
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    backend.uninstall(definition)

    assert runner.verbs == ["print", "bootout", "print"]
    assert not backend.plist_path(definition).exists()


def test_uninstall_without_registration_removes_plist_only(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=False)
    backend = _backend(tmp_path, runner)
    backend.install(definition)
    backend.uninstall(definition)
    assert runner.verbs == ["print"]
    assert not backend.plist_path(definition).exists()


def test_inspect_reports_running_agent(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=True)
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    state = backend.inspect(definition)

    assert state.backend == "launchd"
    assert state.installed is True
    assert state.unit_present is True
    assert state.running is True
    assert state.pid == 51234
    assert state.last_exit_status == 0
    assert state.detail == "running"


def test_inspect_treats_terminating_agent_as_not_running(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    """Right after ``bootout`` launchd still lists the agent as ``SIGTERMed``."""

    class Terminating(RecordingRunner):
        def __call__(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
            self.calls.append(list(argv))
            if argv[1] == "print":
                return subprocess.CompletedProcess(
                    argv,
                    0,
                    "\tstate = SIGTERMed\n\tpid = 51234\n\tlast exit code = 0\n",
                    "",
                )
            return subprocess.CompletedProcess(argv, 0, "", "")

    backend = _backend(tmp_path, Terminating(loaded=True))
    state = backend.inspect(definition)
    assert state.running is False
    assert state.pid == 51234


def test_inspect_reports_not_loaded_agent(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=False)
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    state = backend.inspect(definition)

    assert state.installed is False
    assert state.unit_present is True
    assert state.running is False
    assert state.pid is None
    assert state.last_exit_status is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "\tstate = running\n\tpid = 42\n\tlast exit code = 0\n",
            {"state": "running", "pid": 42, "last_exit_code": 0},
        ),
        (
            "\tstate = not running\n\tlast exit code = 137\n",
            {"state": "not running", "last_exit_code": 137},
        ),
        ("\tlast exit code = (never exited)\n", {}),
        (
            "\tstate = running\n\tevents = {\n\t\tstate = active\n\t}\n",
            {"state": "running"},
        ),
        ("", {}),
        ("\tpid = abc\n", {}),
    ],
)
def test_parse_print_output(text: str, expected: dict[str, Any]) -> None:
    assert parse_print_output(text) == expected


def test_parse_print_output_ignores_nested_fields() -> None:
    fields = parse_print_output(PRINT_SAMPLE)
    assert fields == {"state": "running", "pid": 51234, "last_exit_code": 0}


def test_failed_bootstrap_reports_the_manager_error(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=False)
    runner.fail["bootstrap"] = (
        "Bootstrap failed: 5: Input/output error\nSee the launchd man page"
    )
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    with pytest.raises(BackendOperationError) as excinfo:
        backend.start(definition)

    message = str(excinfo.value)
    assert "bootstrap" in message
    assert "could not be loaded" in message
    assert "See the launchd man page" in message  # last output line, not the whole dump
    assert "Bootstrap failed: 5" not in message
    assert str(definition.log_file) in message


def test_failed_bootout_while_still_loaded_is_reported(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(loaded=True)
    runner.fail["bootout"] = "Boot-out failed: 3: No such process"
    backend = _backend(tmp_path, runner)
    backend.install(definition)

    with pytest.raises(BackendOperationError) as excinfo:
        backend.stop(definition)

    assert "could not be stopped" in str(excinfo.value)


def test_unavailable_launchctl_binary_is_reported(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    def missing(argv: list[str]) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError(argv[0])

    backend = LaunchdBackend(home=tmp_path, uid=501, runner=missing)
    with pytest.raises(BackendOperationError) as excinfo:
        backend.stop(definition)
    assert "launchctl print failed" in str(excinfo.value)
