"""Unit tests for the Windows Task Scheduler backend.

``schtasks`` and ``powershell`` are replaced by a recording runner, so these
tests prove the task XML and the exact commands on any platform. The real
Task Scheduler is exercised by ``test_service_windows_integration.py``.
"""

from __future__ import annotations

import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from agent_terminal_app.service import ServiceDefinition
from agent_terminal_app.service.backend import BackendOperationError
from agent_terminal_app.service.backends.task_scheduler import (
    RESTART_COUNT,
    RESTART_INTERVAL,
    TASK_FOLDER,
    _NAMESPACE,
    TaskSchedulerBackend,
    build_task_xml,
    create_backend,
    task_path,
)

NS = {"t": _NAMESPACE}


class RecordingRunner:
    def __init__(
        self,
        state: str | None = "Ready",
        result: int = 0,
        states: list[str] | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.state = state
        self.states = states  # successive states for successive PowerShell calls
        self.result = result
        self.fail: set[str] = set()

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        program = Path(argv[0]).name
        if program == "schtasks":
            verb = argv[1]
            if verb in self.fail:
                return subprocess.CompletedProcess(
                    argv, 1, "", f"ERROR: {verb} refused"
                )
            return subprocess.CompletedProcess(
                argv, 0, "SUCCESS: The scheduled task operation completed.", ""
            )
        if self.states:
            self.state = self.states.pop(0)
        if self.state is None:
            return subprocess.CompletedProcess(
                argv, 1, "", "No MSFT_ScheduledTask objects found"
            )
        return subprocess.CompletedProcess(
            argv, 0, f"STATE={self.state}\nRESULT={self.result}\n", ""
        )

    @property
    def commands(self) -> list[str]:
        return [" ".join(call) for call in self.calls]


@pytest.fixture
def definition(tmp_path: Path) -> ServiceDefinition:
    return ServiceDefinition(
        name="demo",
        project_dir=Path(r"C:\Users\tester\Dev\demo project"),
        launch_command=(
            r"C:\Users\tester\.local\opt\crystal-lattice-cli\python\python.exe",
            "-m",
            "agent_terminal_app",
        ),
        server_args=("--port", "8123"),
        port=8123,
        backend="task_scheduler",
        created_at=time.time(),
        environment={"PATH": r"C:\Windows\system32"},
    )


def _backend(tmp_path: Path, runner: RecordingRunner) -> TaskSchedulerBackend:
    return TaskSchedulerBackend(runner=runner, xml_dir=tmp_path / "tasks")


def test_create_backend_and_task_path() -> None:
    assert create_backend().kind == "task_scheduler"
    assert task_path("demo") == f"{TASK_FOLDER}\\demo"


def test_build_task_xml(
    tmp_path: Path, definition: ServiceDefinition, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("USERDOMAIN", "DESKTOP")
    monkeypatch.setenv("USERNAME", "tester")
    # Realistic: the services root lives under a user profile with spaces.
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(tmp_path / "services dir"))

    root = ET.fromstring(build_task_xml(definition))

    assert root.tag == f"{{{_NAMESPACE}}}Task" and root.get("version") == "1.2"
    assert root.findtext("t:RegistrationInfo/t:Description", namespaces=NS).startswith(
        "Crystal Lattice server for demo"
    )
    # Logon trigger for the current user only; runs while logged on, least privilege.
    assert root.findtext("t:Triggers/t:LogonTrigger/t:Enabled", namespaces=NS) == "true"
    assert (
        root.findtext("t:Triggers/t:LogonTrigger/t:UserId", namespaces=NS)
        == "DESKTOP\\tester"
    )
    assert (
        root.findtext("t:Principals/t:Principal/t:LogonType", namespaces=NS)
        == "InteractiveToken"
    )
    assert (
        root.findtext("t:Principals/t:Principal/t:RunLevel", namespaces=NS)
        == "LeastPrivilege"
    )
    settings = root.find("t:Settings", NS)
    assert settings is not None
    assert settings.findtext("t:ExecutionTimeLimit", namespaces=NS) == "PT0S"
    assert (
        settings.findtext("t:RestartOnFailure/t:Interval", namespaces=NS)
        == RESTART_INTERVAL
    )
    assert settings.findtext("t:RestartOnFailure/t:Count", namespaces=NS) == str(
        RESTART_COUNT
    )
    assert settings.findtext("t:MultipleInstancesPolicy", namespaces=NS) == "IgnoreNew"
    assert settings.findtext("t:DisallowStartIfOnBatteries", namespaces=NS) == "false"
    assert settings.findtext("t:StopIfGoingOnBatteries", namespaces=NS) == "false"
    # Action: the launch command with the supervisor, in the project directory.
    assert root.findtext("t:Actions/t:Exec/t:Command", namespaces=NS) == "cmd.exe"
    arguments = root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=NS)
    services_root = tmp_path / "services dir"
    assert " " in str(services_root)  # the quoting below is exercised
    # /s /c "…": cmd strips only the outer quotes, so the quoted program path
    # and the quoted services directory survive; output lands in the log.
    assert arguments == (
        '/s /c ""C:\\Users\\tester\\.local\\opt\\crystal-lattice-cli\\python\\python.exe" -m '
        f'agent_terminal_app service run --name demo --services-dir "{services_root}" '
        # Task Scheduler does not restart a failed action; the supervisor does.
        "--restart-on-failure "
        f'>> "{services_root / "demo" / "launcher.log"}" 2>&1"'
    )
    assert root.findtext("t:Actions/t:Exec/t:WorkingDirectory", namespaces=NS) == str(
        definition.project_dir
    )
    # Secrets never travel through the task; the environment comes from the definition at run time.
    assert "PATH" not in build_task_xml(definition)


def test_install_writes_xml_and_creates_task(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)

    backend.install(definition)

    xml_path = backend.xml_path(definition)
    assert xml_path == tmp_path / "tasks" / "demo.xml"
    ET.fromstring(
        xml_path.read_text(encoding="utf-16")
    )  # valid XML, UTF-16 as schtasks expects
    assert runner.commands == [
        f"schtasks /create /tn {TASK_FOLDER}\\demo /xml {xml_path} /f"
    ]


def test_start_runs_the_task(tmp_path: Path, definition: ServiceDefinition) -> None:
    runner = RecordingRunner()
    _backend(tmp_path, runner).start(definition)
    assert runner.commands == [f"schtasks /run /tn {TASK_FOLDER}\\demo"]


def test_stop_ends_the_task_and_waits_for_it(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    # Still "Running" right after /end, then "Ready": stop returns only then.
    runner = RecordingRunner(states=["Running", "Running", "Ready"])
    backend = _backend(tmp_path, runner)

    backend.stop(definition)

    assert runner.commands[0] == f"schtasks /end /tn {TASK_FOLDER}\\demo"
    polls = [
        command for command in runner.commands[1:] if "Get-ScheduledTask" in command
    ]
    assert len(polls) == 3


def test_restart_when_not_running_just_runs(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner(state="Ready")
    backend = _backend(tmp_path, runner)
    backend.restart(definition)
    # The state is read first (PowerShell) to decide whether a stop is needed.
    assert "Get-ScheduledTask" in runner.commands[0]
    assert runner.commands[1:] == [f"schtasks /run /tn {TASK_FOLDER}\\demo"]


def test_uninstall_ends_deletes_and_removes_xml(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    backend = _backend(tmp_path, runner)
    backend.install(definition)
    runner.calls.clear()

    backend.uninstall(definition)

    assert runner.commands == [
        f"schtasks /end /tn {TASK_FOLDER}\\demo",
        f"schtasks /delete /tn {TASK_FOLDER}\\demo /f",
    ]
    assert not backend.xml_path(definition).exists()


def test_failed_create_is_reported(
    tmp_path: Path, definition: ServiceDefinition
) -> None:
    runner = RecordingRunner()
    runner.fail.add("/create")
    backend = _backend(tmp_path, runner)
    with pytest.raises(BackendOperationError) as excinfo:
        backend.install(definition)
    assert "schtasks /create" in str(excinfo.value)
    assert "ERROR: /create refused" in str(excinfo.value)


@pytest.mark.parametrize(
    ("state", "result", "running", "last_exit", "installed"),
    [
        ("Running", 267009, True, None, True),
        ("Ready", 0, False, None, True),
        ("Ready", 1, False, 1, True),
        ("Ready", 267011, False, None, True),  # 0x41303: has not yet run
        (None, 0, False, None, False),
    ],
)
def test_inspect_states(
    tmp_path: Path,
    definition: ServiceDefinition,
    state: str | None,
    result: int,
    running: bool,
    last_exit: int | None,
    installed: bool,
) -> None:
    backend = _backend(tmp_path, RecordingRunner(state=state, result=result))
    observed = backend.inspect(definition)
    assert observed.running is running
    assert observed.last_exit_status == last_exit
    assert observed.installed is installed
    assert observed.backend == "task_scheduler"
    if state is None:
        assert "No MSFT_ScheduledTask" in observed.detail
    else:
        assert observed.detail == state


def test_action_uses_pythonw_when_available(tmp_path: Path) -> None:
    """A console action makes Task Scheduler create a console window in the
    interactive session (visible at logon, and slow to start); pythonw has
    no console."""
    scripts = tmp_path / "venv" / "Scripts"
    scripts.mkdir(parents=True)
    (scripts / "python.exe").write_bytes(b"")
    (scripts / "pythonw.exe").write_bytes(b"")
    definition = ServiceDefinition(
        name="demo",
        project_dir=Path(r"C:\Users\tester\Dev\demo project"),
        launch_command=(str(scripts / "python.exe"), "-m", "agent_terminal_app"),
        server_args=(),
        port=8123,
        backend="task_scheduler",
        created_at=0.0,
    )

    root = ET.fromstring(build_task_xml(definition))

    assert root.findtext("t:Actions/t:Exec/t:Command", namespaces=NS) == str(
        scripts / "pythonw.exe"
    )
    arguments = root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=NS)
    # Command is the program; Arguments start at the module (an earlier
    # version repeated the program path here, and pythonw took it as a script).
    assert arguments is not None and arguments.startswith(
        "-m agent_terminal_app service run"
    )
    assert "pythonw.exe" not in arguments
    assert "cmd.exe" not in arguments and ">>" not in arguments
    assert " --services-dir " in arguments
