"""macOS backend: launchd LaunchAgents.

One service is one LaunchAgent in the user's ``gui`` domain. The agent runs
the ``service run`` supervisor; launchd starts it at login (``RunAtLoad``)
and restarts it whenever it exits (``KeepAlive``), throttled by
``ThrottleInterval``.

Control goes through the modern ``launchctl`` subcommands:

- ``bootstrap gui/<uid> <plist>``  load (and start) the agent;
- ``bootout gui/<uid>/<label>``    stop and unload it (the plist stays);
- ``kickstart [-k] gui/<uid>/<label>`` start a loaded agent, or kill and
  restart it with ``-k``;
- ``print gui/<uid>/<label>``      state, pid, and last exit status.

The recorded environment is written to the plist's ``EnvironmentVariables``
because launchd starts agents with a minimal environment: without it the
supervisor could not even import the application in a bundled runtime, whose
launcher normally exports ``PYTHONPATH``.
"""

from __future__ import annotations

import os
import plistlib
import subprocess
import time
from pathlib import Path
from typing import Callable

from ..backend import BackendOperationError, BackendState
from ..definition import ServiceDefinition, label_for
from ..status import pid_alive

THROTTLE_INTERVAL_SECONDS = 5
COMMAND_TIMEOUT_SECONDS = 30.0
UNLOAD_WAIT_SECONDS = 20.0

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


class LaunchdBackend:
    kind = "launchd"

    def __init__(
        self,
        *,
        home: Path | None = None,
        uid: int | None = None,
        runner: Runner | None = None,
    ) -> None:
        self._home = (home or Path.home()).expanduser()
        self._uid = os.getuid() if uid is None else uid
        self._runner: Runner = runner or _default_runner

    # -- locations ---------------------------------------------------------

    @property
    def agents_dir(self) -> Path:
        return self._home / "Library" / "LaunchAgents"

    @property
    def domain_target(self) -> str:
        return f"gui/{self._uid}"

    def service_target(self, definition: ServiceDefinition) -> str:
        return f"{self.domain_target}/{label_for(definition.name)}"

    def plist_path(self, definition: ServiceDefinition) -> Path:
        return self.agents_dir / f"{label_for(definition.name)}.plist"

    # -- unit --------------------------------------------------------------

    def build_plist(self, definition: ServiceDefinition) -> dict[str, object]:
        """Return the LaunchAgent property list for *definition*."""
        return {
            "Label": label_for(definition.name),
            "ProgramArguments": [
                *definition.launch_command,
                "service",
                "run",
                "--name",
                definition.name,
            ],
            "WorkingDirectory": str(definition.project_dir),
            "EnvironmentVariables": dict(definition.environment),
            "RunAtLoad": True,
            "KeepAlive": True,
            "ThrottleInterval": THROTTLE_INTERVAL_SECONDS,
            "StandardOutPath": str(definition.log_file),
            "StandardErrorPath": str(definition.log_file),
        }

    def _write_plist(self, definition: ServiceDefinition) -> Path:
        path = self.plist_path(definition)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as handle:
            plistlib.dump(self.build_plist(definition), handle)
        return path

    # -- launchctl ---------------------------------------------------------

    def _launchctl(self, *args: str) -> subprocess.CompletedProcess[str]:
        try:
            return self._runner(["launchctl", *args])
        except (OSError, subprocess.SubprocessError) as exc:
            raise BackendOperationError(f"launchctl {args[0]} failed: {exc}") from exc

    def _is_loaded(self, definition: ServiceDefinition) -> bool:
        return self._launchctl("print", self.service_target(definition)).returncode == 0

    def _bootstrap(self, definition: ServiceDefinition) -> None:
        path = self.plist_path(definition)
        if not path.is_file():
            path = self._write_plist(definition)
        result = self._launchctl("bootstrap", self.domain_target, str(path))
        if result.returncode != 0:
            raise BackendOperationError(
                _failure(
                    "bootstrap", definition, result, "the agent could not be loaded"
                )
            )

    def _bootout(self, definition: ServiceDefinition) -> bool:
        """Unload the agent; return ``True`` when it was loaded.

        ``bootout`` returns before the agent's process has exited, and
        launchd keeps the entry (state ``SIGTERMed``) until it has. This
        waits for that, so ``stop`` returns when nothing is running.
        """
        if not self._is_loaded(definition):
            return False
        result = self._launchctl("bootout", self.service_target(definition))
        if result.returncode != 0 and self._is_loaded(definition):
            raise BackendOperationError(
                _failure(
                    "bootout", definition, result, "the agent could not be stopped"
                )
            )
        self._wait_until_stopped(definition)
        return True

    def _wait_until_stopped(self, definition: ServiceDefinition) -> bool:
        deadline = time.monotonic() + UNLOAD_WAIT_SECONDS
        while time.monotonic() < deadline:
            result = self._launchctl("print", self.service_target(definition))
            if result.returncode != 0:
                return True
            fields = parse_print_output(result.stdout)
            pid = fields.get("pid")
            if not isinstance(pid, int) or not pid_alive(pid):
                return True
            time.sleep(0.25)
        return False

    # -- ServiceBackend ----------------------------------------------------

    def install(self, definition: ServiceDefinition) -> None:
        self._write_plist(definition)

    def start(self, definition: ServiceDefinition) -> None:
        if self._is_loaded(definition):
            result = self._launchctl("kickstart", self.service_target(definition))
            if result.returncode != 0:
                raise BackendOperationError(
                    _failure(
                        "kickstart",
                        definition,
                        result,
                        "the agent could not be started",
                    )
                )
            return
        self._bootstrap(definition)

    def stop(self, definition: ServiceDefinition) -> None:
        self._bootout(definition)

    def restart(self, definition: ServiceDefinition) -> None:
        if self._is_loaded(definition):
            result = self._launchctl("kickstart", "-k", self.service_target(definition))
            if result.returncode != 0:
                raise BackendOperationError(
                    _failure(
                        "kickstart",
                        definition,
                        result,
                        "the agent could not be restarted",
                    )
                )
            return
        self._bootstrap(definition)

    def uninstall(self, definition: ServiceDefinition) -> None:
        self._bootout(definition)
        try:
            self.plist_path(definition).unlink(missing_ok=True)
        except OSError as exc:
            raise BackendOperationError(
                f"could not remove {self.plist_path(definition)}: {exc}"
            ) from exc

    def inspect(self, definition: ServiceDefinition) -> BackendState:
        unit_present = self.plist_path(definition).is_file()
        result = self._launchctl("print", self.service_target(definition))
        if result.returncode != 0:
            return BackendState(
                backend=self.kind,
                installed=False,
                unit_present=unit_present,
                running=False,
                detail="not loaded",
            )
        fields = parse_print_output(result.stdout)
        raw_pid = fields.get("pid")
        pid = (
            raw_pid
            if isinstance(raw_pid, int) and not isinstance(raw_pid, bool)
            else None
        )
        raw_status = fields.get("last_exit_code")
        last_exit = (
            raw_status
            if isinstance(raw_status, int) and not isinstance(raw_status, bool)
            else None
        )
        raw_state = fields.get("state")
        state = raw_state if isinstance(raw_state, str) else ""
        return BackendState(
            backend=self.kind,
            installed=True,
            unit_present=unit_present,
            # launchd keeps a terminating agent listed with its pid and a
            # state such as ``SIGTERMed``; only ``running`` means running.
            running=state == "running",
            pid=pid,
            last_exit_status=last_exit,
            detail=state or "loaded",
        )


# ---------------------------------------------------------------------------
# Output parsing
# ---------------------------------------------------------------------------


def parse_print_output(text: str) -> dict[str, int | str]:
    """Return the top-level ``key = value`` fields of ``launchctl print``.

    Only lines indented by exactly one tab are top-level fields; nested
    sections (which repeat keys such as ``state``) are ignored.
    """
    fields: dict[str, int | str] = {}
    for line in text.splitlines():
        if not line.startswith("\t") or line.startswith("\t\t"):
            continue
        key, separator, value = line[1:].partition(" = ")
        if not separator:
            continue
        value = value.strip()
        if key in {"pid", "last exit code"}:
            if value.lstrip("-").isdigit():
                fields["pid" if key == "pid" else "last_exit_code"] = int(value)
        elif key == "state":
            fields["state"] = value
    return fields


def _failure(
    verb: str,
    definition: ServiceDefinition,
    result: subprocess.CompletedProcess[str],
    summary: str,
) -> str:
    output = (result.stderr or result.stdout or "").strip().splitlines()
    detail = output[-1] if output else f"exit status {result.returncode}"
    return (
        f"launchctl {verb} for service {definition.name!r}: {summary} ({detail}). "
        f"See {definition.log_file}."
    )


def create_backend() -> LaunchdBackend:
    return LaunchdBackend()


__all__ = [
    "LaunchdBackend",
    "THROTTLE_INTERVAL_SECONDS",
    "create_backend",
    "parse_print_output",
]
