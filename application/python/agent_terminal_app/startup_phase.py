"""What a server is doing before it answers, written for ``service status``.

The supervisor of a service passes ``CRYSTAL_SERVICE_STARTUP_RECORD``, the
path of a small file. While the server prepares its plugins, and until it
answers its health check, it writes its phase there. ``crystal-lattice
service status`` reads the file, so that a start which takes minutes is
reported as progress and not as a failure.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, TextIO

from .service.definition import STARTUP_RECORD_ENV, SUPERVISOR_PID_ENV

PHASE_PREPARING_PLUGINS = "preparing_plugins"
PHASE_STARTING = "starting"

# What the server does with a plugin: checks it, or installs it.
ACTION_CHECK = "check"
ACTION_INSTALL = "install"

ProgressCallback = Callable[[str, Mapping[str, Any]], None]

# The events that change the record.
_RECORDED_EVENTS = (
    "plugin_resolve_started",
    "plugin_resolve_finished",
    "plugin_resolve_failed",
    "plugin_install_started",
    "plugin_install_finished",
    "plugin_install_failed",
)


def _place(index: Any, total: Any) -> str:
    if isinstance(index, int) and isinstance(total, int) and total > 0:
        return f" ({index} of {total})"
    return ""


def startup_phase_detail(record: Mapping[str, Any]) -> str:
    """The phase of a record in words, as a status detail."""
    phase = record.get("phase")
    if phase == PHASE_PREPARING_PLUGINS:
        place = _place(record.get("index"), record.get("total"))
        plugin = record.get("plugin") or "plugins"
        if record.get("action") == ACTION_INSTALL:
            return f"installing plugin: {plugin}{place}"
        return f"preparing plugins: {plugin}{place}"
    if phase == PHASE_STARTING:
        return "starting; health check pending"
    return str(phase) if phase else ""


def process_identity() -> dict[str, int]:
    """The process writing a record, and the supervisor that started it.

    A server names its supervisor so that a reader can tell its record from
    the record of an earlier server. On Windows the supervisor starts a
    venv's ``python.exe``, which starts the interpreter as a child process:
    the pid the supervisor knows is then not the server's own.
    """
    identity: dict[str, int] = {"pid": os.getpid()}
    supervisor = os.environ.get(SUPERVISOR_PID_ENV, "")
    if supervisor.isdigit():
        identity["supervisor_pid"] = int(supervisor)
    return identity


class StartupPhaseRecorder:
    """Writes the startup record of one server.

    A record that cannot be written is skipped: it must never keep a server
    from starting.
    """

    def __init__(self, path: Path) -> None:
        self._path = path

    def _write(self, record: dict[str, Any]) -> None:
        record.update(process_identity())
        record["updated_at"] = time.time()
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._path.with_name(self._path.name + ".tmp")
            temporary.write_text(json.dumps(record) + "\n", encoding="utf-8")
            os.replace(temporary, self._path)
        except OSError:
            pass

    def preparing_plugins(
        self,
        *,
        plugin: str,
        index: Optional[int],
        total: Optional[int],
        action: str,
    ) -> None:
        self._write(
            {
                "phase": PHASE_PREPARING_PLUGINS,
                "plugin": plugin,
                "index": index,
                "total": total,
                "action": action,
            }
        )

    def starting(self) -> None:
        self._write({"phase": PHASE_STARTING})

    def clear(self) -> None:
        try:
            self._path.unlink(missing_ok=True)
        except OSError:
            pass


def recorder_from_environment(
    environ: Optional[Mapping[str, str]] = None,
) -> Optional[StartupPhaseRecorder]:
    """The recorder the supervisor asked for, when the server runs under one."""
    source = os.environ if environ is None else environ
    path = source.get(STARTUP_RECORD_ENV)
    if not path:
        return None
    return StartupPhaseRecorder(Path(path))


def console_for_progress() -> Optional[TextIO]:
    """stderr when a person is looking at it.

    A redirected stream is a file that receives the log anyway; a person at
    a terminal gets one line per plugin.
    """
    isatty = getattr(sys.stderr, "isatty", None)
    try:
        looking = bool(isatty and isatty())
    except (ValueError, OSError):
        looking = False
    return sys.stderr if looking else None


class StartupProgress:
    """The progress callback the application gives to the plugin manager.

    It keeps the startup record current and shows one line per plugin on the
    console when a person is looking at one. The application log receives the
    events from the plugin manager itself.
    """

    def __init__(
        self,
        *,
        recorder: Optional[StartupPhaseRecorder] = None,
        console: Optional[TextIO] = None,
    ) -> None:
        self._recorder = recorder
        self._console = console
        self._action = ACTION_CHECK

    def __call__(self, event: str, fields: Mapping[str, Any]) -> None:
        if event not in _RECORDED_EVENTS:
            return
        plugin = fields.get("plugin")
        index = fields.get("index")
        total = fields.get("total")
        if event == "plugin_resolve_started":
            self._action = ACTION_CHECK
            self._show(f"Preparing plugin: {plugin}{_place(index, total)}")
        elif event == "plugin_install_started":
            self._action = ACTION_INSTALL
        if self._recorder is not None:
            self._recorder.preparing_plugins(
                plugin=str(plugin or ""),
                index=index if isinstance(index, int) else None,
                total=total if isinstance(total, int) else None,
                action=self._action,
            )

    def _show(self, line: str) -> None:
        if self._console is not None:
            try:
                print(line, file=self._console, flush=True)
            except (ValueError, OSError):
                self._console = None

    def starting(self) -> None:
        if self._recorder is not None:
            self._recorder.starting()

    def finished(self) -> None:
        if self._recorder is not None:
            self._recorder.clear()


__all__ = [
    "ACTION_CHECK",
    "ACTION_INSTALL",
    "PHASE_PREPARING_PLUGINS",
    "PHASE_STARTING",
    "ProgressCallback",
    "StartupPhaseRecorder",
    "StartupProgress",
    "console_for_progress",
    "recorder_from_environment",
    "startup_phase_detail",
]
