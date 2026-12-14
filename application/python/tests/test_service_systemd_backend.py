"""Unit tests for the Linux systemd backend.

``systemctl`` and ``loginctl`` are replaced by a recording runner, so these
tests prove the unit file content and the exact commands without a user
manager. The real manager is exercised by ``test_service_linux_integration.py``
and ``test_service_linux_docker.py``.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import pytest

from agent_terminal_app.service import ServiceDefinition
from agent_terminal_app.service.backend import BackendOperationError
from agent_terminal_app.service.backends.systemd import (
    RESTART_SECONDS,
    SystemdBackend,
    create_backend,
    escape_environment_value,
    parse_show_output,
    unit_name,
)

SHOW_RUNNING = "ActiveState=active\nSubState=running\nMainPID=51234\nExecMainStatus=0\nUnitFileState=enabled\n"


class RecordingRunner:
    def __init__(self, show: str | None = None, present: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.show = show
        self.fail: set[str] = set()
        self.present = present

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        program = Path(argv[0]).name
        verb = argv[2] if program == "systemctl" and argv[1] == "--user" else argv[1]
        if program == "systemctl" and verb in {"link", "enable"}:
            self.present = True
        if program == "systemctl" and verb in {"disable"}:
            self.present = False
        if verb in self.fail:
            return subprocess.CompletedProcess(argv, 1, "", f"{program}: {verb} failed")
        if program == "systemctl" and verb == "show":
            if not self.present:
                return subprocess.CompletedProcess(
                    argv, 1, "", "Unit crystal-lattice-demo.service could not be found."
                )
            return subprocess.CompletedProcess(argv, 0, self.show or SHOW_RUNNING, "")
        return subprocess.CompletedProcess(argv, 0, "", "")

    @property
    def commands(self) -> list[str]:
        return [" ".join(call) for call in self.calls]


@pytest.fixture
def definition(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ServiceDefinition:
    services = tmp_path / "services"
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(services))
    return ServiceDefinition(
        name="demo",
        project_dir=tmp_path / "my project",
        launch_command=("/opt/app/bin/python3", "-m", "agent_terminal_app"),
        server_args=("--port", "8123"),
        port=8123,
        backend="systemd",
        created_at=time.time(),
        environment={
            "PATH": "/usr/bin:/bin",
            "PYTHONPATH": "/opt/app:/opt/core",
            "GREETING": 'say "hi"\\',
        },
    )


def _backend(tmp_path: Path, runner: RecordingRunner) -> SystemdBackend:
    return SystemdBackend(home=tmp_path / "home", runner=runner)


def test_create_backend() -> None:
    assert create_backend().kind == "systemd"


def test_unit_name_and_escaping() -> None:
    assert unit_name("demo") == "crystal-lattice-demo.service"
    assert escape_environment_value('a"b\\c') == '"a\\"b\\\\c"'


def test_build_unit(tmp_path: Path, definition: ServiceDefinition) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)

    unit = backend.build_unit(definition)

    assert unit.startswith("[Unit]\n")
    assert "Description=Crystal Lattice server for demo" in unit
    assert "Type=simple" in unit
    assert f"WorkingDirectory={definition.project_dir}" in unit
    services_root = definition.run_state_file.parent.parent
    assert (
        "ExecStart=/opt/app/bin/python3 -m agent_terminal_app service run --name demo "
        f"--services-dir {services_root}" in unit
    )
    # Recorded environment becomes Environment= lines, sorted and quoted.
    assert 'Environment=GREETING="say \\"hi\\"\\\\"' in unit
    assert 'Environment=PATH="/usr/bin:/bin"' in unit
    assert 'Environment=PYTHONPATH="/opt/app:/opt/core"' in unit
    assert "Restart=on-failure" in unit
    assert f"RestartSec={RESTART_SECONDS}" in unit
    assert "WantedBy=default.target" in unit
    # Nothing is written by build_unit alone.
    assert not backend.unit_path(definition).exists()


def test_install_writes_links_enables_and_lingers(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)

    backend.install(definition)

    unit_file = backend.unit_path(definition)
    assert (
        unit_file == definition.run_state_file.parent / "crystal-lattice-demo.service"
    )
    assert unit_file.is_file()
    assert "systemctl --user link" in runner.commands[0]
    assert runner.commands[0].endswith(str(unit_file))
    assert runner.commands[1:] == [
        "systemctl --user daemon-reload",
        "systemctl --user enable crystal-lattice-demo.service",
        "loginctl enable-linger " + runner.calls[-1][-1],
    ]
    assert backend.linger_enabled is True


def test_install_reports_when_linger_is_not_possible(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    runner.fail.add("enable-linger")
    backend = _backend(tmp_path, runner)

    backend.install(definition)  # not fatal: the service still starts on demand

    assert backend.linger_enabled is False
    assert "will not start at boot" in backend.linger_detail
    assert "loginctl: enable-linger failed" in backend.linger_detail
    state = backend.inspect(definition)
    assert "will not start at boot" in state.detail


def test_existing_link_to_the_same_unit_is_reused(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)
    backend._write_unit(definition)
    link = backend.link_path(definition)
    link.parent.mkdir(parents=True)
    link.symlink_to(backend.unit_path(definition))

    backend._link_unit(definition)

    assert runner.commands == []


def test_existing_link_to_another_unit_is_an_error(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)
    backend._write_unit(definition)
    link = backend.link_path(definition)
    link.parent.mkdir(parents=True)
    other = tmp_path / "other.service"
    other.write_text("[Unit]\n")
    link.symlink_to(other)

    with pytest.raises(BackendOperationError) as excinfo:
        backend._link_unit(definition)
    assert "already exists" in str(excinfo.value)
    assert runner.commands == []


def test_start_when_linked_only_starts(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(present=True)
    backend = _backend(tmp_path, runner)
    backend._write_unit(definition)
    link = backend.link_path(definition)
    link.parent.mkdir(parents=True)
    link.symlink_to(backend.unit_path(definition))

    backend.start(definition)

    assert runner.commands == ["systemctl --user start crystal-lattice-demo.service"]


def test_start_when_unlinked_links_reloads_and_starts(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)
    backend.start(definition)
    assert [c.split(" ")[2] for c in runner.commands] == [
        "link",
        "daemon-reload",
        "start",
    ]


def test_stop_and_restart(tmp_path: Path, definition: ServiceDefinition) -> None:
    runner = RecordingRunner(
        present=True,
        show="ActiveState=inactive\nSubState=dead\nMainPID=0\nExecMainStatus=0\nUnitFileState=enabled\n",
    )
    backend = _backend(tmp_path, runner)
    backend.stop(definition)
    assert runner.commands[0] == "systemctl --user stop crystal-lattice-demo.service"

    runner.calls.clear()
    backend.restart(definition)
    assert runner.commands == ["systemctl --user restart crystal-lattice-demo.service"]


def test_failed_stop_is_reported(tmp_path: Path, definition: ServiceDefinition) -> None:
    runner = RecordingRunner(present=True)
    runner.fail.add("stop")
    backend = _backend(tmp_path, runner)
    backend._write_unit(definition)  # the unit exists, so a failed stop matters
    with pytest.raises(BackendOperationError) as excinfo:
        backend.stop(definition)
    assert "systemctl --user stop" in str(excinfo.value)
    assert "systemctl: stop failed" in str(excinfo.value)


def test_uninstall_disables_and_removes_link_and_unit(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(present=True)
    backend = _backend(tmp_path, runner)
    backend.install(definition)
    runner.calls.clear()

    backend.uninstall(definition)

    assert runner.commands == [
        "systemctl --user stop crystal-lattice-demo.service",
        "systemctl --user disable crystal-lattice-demo.service",
        "systemctl --user daemon-reload",
    ]
    assert not backend.link_path(definition).is_symlink()
    assert not backend.unit_path(definition).exists()


@pytest.mark.parametrize(
    ("show", "running", "pid", "last_exit", "installed"),
    [
        (SHOW_RUNNING, True, 51234, 0, True),
        (
            "ActiveState=activating\nSubState=start\nMainPID=0\nExecMainStatus=0\nUnitFileState=enabled\n",
            False,
            None,
            0,
            True,
        ),
        # systemd lists a unit while it is deactivating; that is not running.
        (
            "ActiveState=active\nSubState=deactivating\nMainPID=51234\nExecMainStatus=0\nUnitFileState=enabled\n",
            False,
            51234,
            0,
            True,
        ),
        (
            "ActiveState=failed\nSubState=failed\nMainPID=0\nExecMainStatus=137\nUnitFileState=enabled\n",
            False,
            None,
            137,
            True,
        ),
        (
            "ActiveState=inactive\nSubState=dead\nMainPID=0\nExecMainStatus=0\nUnitFileState=enabled\n",
            False,
            None,
            0,
            True,
        ),
        (
            "ActiveState=inactive\nSubState=dead\nMainPID=0\nExecMainStatus=0\nUnitFileState=disabled\n",
            False,
            None,
            0,
            False,
        ),
    ],
)
def test_inspect_states(
    tmp_path: Path,
    definition: ServiceDefinition,
    show: str,
    running: bool,
    pid: int | None,
    last_exit: int | None,
    installed: bool,
) -> None:
    backend = _backend(tmp_path, RecordingRunner(present=True, show=show))
    backend._write_unit(definition)  # the manager knows the unit, so the file exists
    state = backend.inspect(definition)
    assert state.backend == "systemd"
    assert state.running is running
    assert state.pid == pid
    assert state.last_exit_status == last_exit
    assert state.installed is installed
    assert state.unit_present is True


def test_inspect_unknown_unit(tmp_path: Path, definition: ServiceDefinition) -> None:
    backend = _backend(tmp_path, RecordingRunner(present=False))
    state = backend.inspect(definition)
    assert state.installed is False
    assert state.running is False
    assert "could not be found" in state.detail
    assert state.unit_present is False


def test_parse_show_output() -> None:
    assert parse_show_output(
        "ActiveState=active\nSubState=running\nKey=Value=With=Equals\n"
    ) == {
        "activestate": "active",
        "substate": "running",
        "key": "Value=With=Equals",
    }
    assert parse_show_output("") == {}
