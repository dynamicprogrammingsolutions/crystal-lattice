"""Windows backend: Task Scheduler tasks.

One service is one per-user scheduled task under ``Crystal Lattice\\<name>``
that runs at logon, without administrator rights, only while the user is
logged on. The task runs the ``service run`` supervisor.

Control goes through the in-box tools:

- ``schtasks /create /tn <task> /xml <file> /f``  define the task from XML
  (the command-line flags cannot express restart-on-failure);
- ``schtasks /run`` / ``/end`` / ``/delete``;
- PowerShell ``Get-ScheduledTask`` / ``Get-ScheduledTaskInfo`` for the state
  and last result, because ``schtasks /query`` prints localized column
  names and status words.

A scheduled task cannot start before sign-in; the optional pre-logon Windows
service is a separate subtask.

Known limits to verify on Windows (tracked in the owning task):

- whether ``RestartOnFailure`` restarts the task when the supervisor exits
  non-zero after a server crash;
- whether ``schtasks /end`` ends the whole process tree (supervisor and
  server) or only the action process;
- whether a console window appears at logon for the ``cmd.exe`` action.
"""

from __future__ import annotations

import getpass
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable

from ..backend import BackendOperationError, BackendState
from ..definition import ServiceDefinition

TASK_FOLDER = "Crystal Lattice"
RESTART_INTERVAL = "PT1M"
RESTART_COUNT = 999
COMMAND_TIMEOUT_SECONDS = 60.0
_NAMESPACE = "http://schemas.microsoft.com/windows/2004/02/mit/task"

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]


def _default_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=COMMAND_TIMEOUT_SECONDS,
        check=False,
    )


def task_path(name: str) -> str:
    """Task Scheduler path of service *name*."""
    return f"{TASK_FOLDER}\\{name}"


def user_id() -> str:
    domain = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
    user = os.environ.get("USERNAME") or getpass.getuser()
    return f"{domain}\\{user}" if domain else user


def build_task_xml(definition: ServiceDefinition) -> str:
    """Return the task definition XML for *definition* (schema 1.2)."""
    ET.register_namespace("", _NAMESPACE)

    def tag(name: str) -> str:
        return f"{{{_NAMESPACE}}}{name}"

    root = ET.Element(tag("Task"), {"version": "1.2"})
    info = ET.SubElement(root, tag("RegistrationInfo"))
    ET.SubElement(info, tag("Description")).text = (
        f"Crystal Lattice server for {definition.name} ({definition.project_dir})"
    )
    triggers = ET.SubElement(root, tag("Triggers"))
    logon = ET.SubElement(triggers, tag("LogonTrigger"))
    ET.SubElement(logon, tag("Enabled")).text = "true"
    ET.SubElement(logon, tag("UserId")).text = user_id()
    principals = ET.SubElement(root, tag("Principals"))
    principal = ET.SubElement(principals, tag("Principal"), {"id": "Author"})
    ET.SubElement(principal, tag("UserId")).text = user_id()
    ET.SubElement(principal, tag("LogonType")).text = "InteractiveToken"
    ET.SubElement(principal, tag("RunLevel")).text = "LeastPrivilege"
    settings = ET.SubElement(root, tag("Settings"))
    for name, text in (
        ("MultipleInstancesPolicy", "IgnoreNew"),
        ("DisallowStartIfOnBatteries", "false"),
        ("StopIfGoingOnBatteries", "false"),
        ("AllowHardTerminate", "true"),
        ("StartWhenAvailable", "false"),
        ("RunOnlyIfNetworkAvailable", "false"),
        ("AllowStartOnDemand", "true"),
        ("Enabled", "true"),
        ("Hidden", "false"),
        ("RunOnlyIfIdle", "false"),
        ("WakeToRun", "false"),
        # No time limit: the service runs until stopped.
        ("ExecutionTimeLimit", "PT0S"),
    ):
        ET.SubElement(settings, tag(name)).text = text
    idle = ET.SubElement(settings, tag("IdleSettings"))
    ET.SubElement(idle, tag("StopOnIdleEnd")).text = "false"
    ET.SubElement(idle, tag("RestartOnIdle")).text = "false"
    restart = ET.SubElement(settings, tag("RestartOnFailure"))
    ET.SubElement(restart, tag("Interval")).text = RESTART_INTERVAL
    ET.SubElement(restart, tag("Count")).text = str(RESTART_COUNT)
    actions = ET.SubElement(root, tag("Actions"), {"Context": "Author"})
    exec_element = ET.SubElement(actions, tag("Exec"))
    ET.SubElement(exec_element, tag("Command")).text = "cmd.exe"
    words = [*definition.launch_command, "service", "run", "--name", definition.name]
    ET.SubElement(exec_element, tag("Arguments")).text = "/c " + " ".join(
        _cmd_quote(part, always=index == 0) for index, part in enumerate(words)
    )
    ET.SubElement(exec_element, tag("WorkingDirectory")).text = str(
        definition.project_dir
    )
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def _cmd_quote(part: str, *, always: bool = False) -> str:
    """Quote *part* for ``cmd.exe``; the program path is always quoted."""
    return f'"{part}"' if always or any(ch in part for ch in ' "') else part


class TaskSchedulerBackend:
    kind = "task_scheduler"

    def __init__(
        self, *, runner: Runner | None = None, xml_dir: Path | None = None
    ) -> None:
        self._runner: Runner = runner or _default_runner
        self._xml_dir = xml_dir

    # -- locations ---------------------------------------------------------

    @property
    def xml_dir(self) -> Path:
        return self._xml_dir or (Path.home() / ".crystal" / "services" / "_tasks")

    def xml_path(self, definition: ServiceDefinition) -> Path:
        return self.xml_dir / f"{definition.name}.xml"

    # -- commands ----------------------------------------------------------

    def _run(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        try:
            return self._runner(list(argv))
        except (OSError, subprocess.SubprocessError) as exc:
            raise BackendOperationError(f"{argv[0]} failed: {exc}") from exc

    def _checked(
        self,
        result: subprocess.CompletedProcess[str],
        verb: str,
        definition: ServiceDefinition,
    ) -> None:
        if result.returncode != 0:
            raise BackendOperationError(_failure(verb, definition, result))

    def _task(self, definition: ServiceDefinition) -> str:
        return task_path(definition.name)

    # -- ServiceBackend ----------------------------------------------------

    def install(self, definition: ServiceDefinition) -> None:
        path = self.xml_path(definition)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(build_task_xml(definition), encoding="utf-16")
        result = self._run(
            [
                "schtasks",
                "/create",
                "/tn",
                self._task(definition),
                "/xml",
                str(path),
                "/f",
            ]
        )
        self._checked(result, "/create", definition)

    def start(self, definition: ServiceDefinition) -> None:
        self._checked(
            self._run(["schtasks", "/run", "/tn", self._task(definition)]),
            "run",
            definition,
        )

    def stop(self, definition: ServiceDefinition) -> None:
        result = self._run(["schtasks", "/end", "/tn", self._task(definition)])
        if result.returncode != 0 and self.inspect(definition).installed:
            raise BackendOperationError(_failure("/end", definition, result))
        self._wait_until_stopped(definition)

    def restart(self, definition: ServiceDefinition) -> None:
        state = self.inspect(definition)
        if state.running:
            self.stop(definition)
        self.start(definition)

    def uninstall(self, definition: ServiceDefinition) -> None:
        self._run(["schtasks", "/end", "/tn", self._task(definition)])
        self._run(["schtasks", "/delete", "/tn", self._task(definition), "/f"])
        try:
            self.xml_path(definition).unlink(missing_ok=True)
        except OSError:
            pass

    def _wait_until_stopped(self, definition: ServiceDefinition) -> bool:
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            if not self.inspect(definition).running:
                return True
            time.sleep(0.5)
        return not self.inspect(definition).running

    def inspect(self, definition: ServiceDefinition) -> BackendState:
        """State from PowerShell (locale-independent enum names)."""
        script = (
            "$ErrorActionPreference='Stop';"
            f"$t = Get-ScheduledTask -TaskName '{definition.name}' -TaskPath '{TASK_FOLDER}\\' ;"
            "$i = $t | Get-ScheduledTaskInfo;"
            "Write-Output ('STATE=' + $t.State);"
            "Write-Output ('RESULT=' + $i.LastTaskResult)"
        )
        result = self._run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]
        )
        if result.returncode != 0:
            return BackendState(
                backend=self.kind,
                installed=False,
                unit_present=False,
                running=False,
                detail=_last_line(result.stderr or result.stdout) or "task not found",
            )
        fields = dict(
            line.split("=", 1) for line in result.stdout.splitlines() if "=" in line
        )
        state = fields.get("STATE", "").strip()
        last_result = _int(fields.get("RESULT"))
        return BackendState(
            backend=self.kind,
            installed=True,
            unit_present=True,
            running=state == "Running",
            last_exit_status=(
                last_result if last_result not in (None, 0, 267009, 267011) else None
            ),
            detail=state or "unknown",
        )


def _int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value.strip())
    except ValueError:
        return None


def _last_line(text: str) -> str:
    lines = (text or "").strip().splitlines()
    return lines[-1].strip() if lines else ""


def _failure(
    verb: str, definition: ServiceDefinition, result: subprocess.CompletedProcess[str]
) -> str:
    detail = (
        _last_line(result.stderr or result.stdout) or f"exit status {result.returncode}"
    )
    return (
        f"schtasks {verb} for service {definition.name!r} failed ({detail}). "
        f"See {definition.log_file}."
    )


def create_backend() -> TaskSchedulerBackend:
    return TaskSchedulerBackend()


__all__ = [
    "TASK_FOLDER",
    "TaskSchedulerBackend",
    "build_task_xml",
    "create_backend",
    "task_path",
]
