"""Linux backend: systemd user units.

One service is one user unit. The unit file lives with the service
(``~/.crystal/services/<name>/crystal-lattice-<name>.service``) and is
linked into ``~/.config/systemd/user/`` with ``systemctl --user link``:
a user manager only loads units from its own unit path, so the link is what
makes the service visible to it, and ``enable`` then creates the
``default.target.wants`` entry that starts it at boot once lingering is
enabled for the user. The unit runs the ``service run`` supervisor; systemd
restarts it after a failure (``Restart=on-failure``).

Control goes through ``systemctl --user``:

- ``link <unit file>``            make the unit visible to the manager;
- ``daemon-reload``               after linking or removing a unit;
- ``enable`` / ``disable``        start at boot (with linger);
- ``start`` / ``stop`` / ``restart``;
- ``show -p ActiveState,SubState,MainPID,ExecMainStatus``  state.

The recorded environment is written as ``Environment=`` lines because a
user manager started at boot does not load the shell profile. Lingering is
enabled with ``loginctl enable-linger``; when that is not possible (no
``systemd-logind``, for example in some containers) the unit still starts
and stops on demand and the limitation is reported.
"""

from __future__ import annotations

import getpass
import os
import subprocess
import time
from pathlib import Path
from typing import Callable

from ..backend import BackendOperationError, BackendState
from ..definition import ServiceDefinition, service_dir
from ..status import pid_alive

RESTART_SECONDS = 3
COMMAND_TIMEOUT_SECONDS = 60.0
LINGER_INFO = (
    "lingering is not enabled for this user; the service will not start at boot"
)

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


def _account_home() -> Path:
    try:
        import pwd

        return Path(pwd.getpwuid(os.getuid()).pw_dir)
    except Exception:
        return Path.home()


def unit_name(name: str) -> str:
    """Unit file name for service *name* (the name is already a safe slug)."""
    return f"crystal-lattice-{name}.service"


def escape_environment_value(value: str) -> str:
    """Quote *value* for an ``Environment=`` line (system.unit syntax)."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


class SystemdBackend:
    kind = "systemd"

    def __init__(
        self,
        *,
        home: Path | None = None,
        runner: Runner | None = None,
    ) -> None:
        # The user manager derives its unit path from the account's home
        # directory, not from the client's HOME; resolve it the same way so
        # the link lands where the manager looks.
        self._home = (home or _account_home()).expanduser()
        self._runner: Runner = runner or _default_runner
        self.linger_enabled: bool | None = None
        self.linger_detail: str = ""

    # -- locations ---------------------------------------------------------

    @property
    def units_dir(self) -> Path:
        """The user manager's unit path (where the link lives)."""
        return self._home / ".config" / "systemd" / "user"

    def unit_path(self, definition: ServiceDefinition) -> Path:
        """The unit file, stored next to the service definition."""
        return service_dir(definition.name) / unit_name(definition.name)

    def link_path(self, definition: ServiceDefinition) -> Path:
        """The link in the user manager's unit path."""
        return self.units_dir / unit_name(definition.name)

    # -- unit --------------------------------------------------------------

    def build_unit(self, definition: ServiceDefinition) -> str:
        """Return the user unit file content for *definition*."""
        lines = [
            "[Unit]",
            f"Description=Crystal Lattice server for {definition.name}",
            "After=network.target",
            "",
            "[Service]",
            "Type=simple",
            f"WorkingDirectory={definition.project_dir}",
            "ExecStart="
            + " ".join(
                _quote_exec(part)
                for part in (
                    *definition.launch_command,
                    "service",
                    "run",
                    "--name",
                    definition.name,
                )
            ),
        ]
        for key in sorted(definition.environment):
            lines.append(
                f"Environment={key}={escape_environment_value(definition.environment[key])}"
            )
        lines.extend(
            [
                "Restart=on-failure",
                f"RestartSec={RESTART_SECONDS}",
                # The supervisor stops the server itself and exits 0; let it.
                "KillMode=control-group",
                "TimeoutStopSec=30",
                "",
                "[Install]",
                "WantedBy=default.target",
            ]
        )
        return "\n".join(lines) + "\n"

    def _write_unit(self, definition: ServiceDefinition) -> Path:
        path = self.unit_path(definition)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.build_unit(definition), encoding="utf-8")
        return path

    def _link_unit(self, definition: ServiceDefinition) -> None:
        """Link the unit file into the user manager's unit path."""
        unit_file = self.unit_path(definition)
        link = self.link_path(definition)
        if link.is_symlink() and link.resolve() == unit_file.resolve():
            return
        if link.exists() or link.is_symlink():
            raise BackendOperationError(
                f"a different unit named {unit_name(definition.name)!r} already exists "
                f"at {link}; remove it or choose another service name"
            )
        link.parent.mkdir(parents=True, exist_ok=True)
        self._checked(self._systemctl("link", str(unit_file)), "link", definition)
        if not (link.exists() or link.is_symlink()):
            # Some systemctl versions only link within the unit search path;
            # create the link directly so the manager can load the unit.
            link.symlink_to(unit_file)

    # -- commands ----------------------------------------------------------

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        try:
            return self._runner(list(args))
        except (OSError, subprocess.SubprocessError) as exc:
            raise BackendOperationError(f"{' '.join(args[:2])} failed: {exc}") from exc

    def _systemctl(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self._run("systemctl", "--user", *args)

    def _unit(self, definition: ServiceDefinition) -> str:
        return unit_name(definition.name)

    def _checked(
        self,
        result: subprocess.CompletedProcess[str],
        verb: str,
        definition: ServiceDefinition,
    ) -> None:
        if result.returncode != 0:
            raise BackendOperationError(_failure(verb, definition, result))

    def _enable_linger(self, definition: ServiceDefinition) -> None:
        try:
            user = getpass.getuser()
        except Exception:
            user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
        if not user:
            self.linger_enabled = False
            self.linger_detail = LINGER_INFO + " (current user name unknown)"
            return
        result = self._run("loginctl", "enable-linger", user)
        if result.returncode == 0:
            self.linger_enabled = True
            self.linger_detail = ""
            return
        lines = (result.stderr or result.stdout or "").strip().splitlines()
        self.linger_enabled = False
        self.linger_detail = LINGER_INFO + (f" ({lines[-1]})" if lines else "")

    def _wait_until_stopped(self, definition: ServiceDefinition) -> bool:
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            state = self.inspect(definition)
            if not state.running and not (
                isinstance(state.pid, int) and pid_alive(state.pid)
            ):
                return True
            time.sleep(0.25)
        return False

    # -- ServiceBackend ----------------------------------------------------

    def install(self, definition: ServiceDefinition) -> None:
        self._write_unit(definition)
        self._link_unit(definition)
        self._checked(self._systemctl("daemon-reload"), "daemon-reload", definition)
        self._checked(
            self._systemctl("enable", self._unit(definition)), "enable", definition
        )
        self._enable_linger(definition)

    def _linked(self, definition: ServiceDefinition) -> bool:
        link = self.link_path(definition)
        return link.exists() or link.is_symlink()

    def start(self, definition: ServiceDefinition) -> None:
        if not self.unit_path(definition).is_file():
            self._write_unit(definition)
        if not self._linked(definition):
            self._link_unit(definition)
            self._checked(self._systemctl("daemon-reload"), "daemon-reload", definition)
        self._checked(
            self._systemctl("start", self._unit(definition)), "start", definition
        )

    def stop(self, definition: ServiceDefinition) -> None:
        result = self._systemctl("stop", self._unit(definition))
        if result.returncode != 0 and self.inspect(definition).unit_present:
            raise BackendOperationError(_failure("stop", definition, result))
        self._wait_until_stopped(definition)

    def restart(self, definition: ServiceDefinition) -> None:
        self._checked(
            self._systemctl("restart", self._unit(definition)), "restart", definition
        )

    def uninstall(self, definition: ServiceDefinition) -> None:
        self._systemctl("stop", self._unit(definition))
        self._systemctl("disable", self._unit(definition))
        link = self.link_path(definition)
        try:
            link.unlink(missing_ok=True)
            self.unit_path(definition).unlink(missing_ok=True)
        except OSError as exc:
            raise BackendOperationError(f"could not remove {link}: {exc}") from exc
        self._systemctl("daemon-reload")

    def inspect(self, definition: ServiceDefinition) -> BackendState:
        unit_present = self.unit_path(definition).is_file() or self._linked(definition)
        result = self._systemctl(
            "show",
            self._unit(definition),
            "-p",
            "ActiveState,SubState,MainPID,ExecMainStatus,UnitFileState",
        )
        if result.returncode != 0:
            return BackendState(
                backend=self.kind,
                installed=False,
                unit_present=unit_present,
                running=False,
                detail=_last_line(result.stderr or result.stdout) or "unit not loaded",
            )
        fields = parse_show_output(result.stdout)
        active = fields.get("activestate", "")
        sub = fields.get("substate", "")
        main_pid = _int(fields.get("mainpid"))
        if main_pid == 0:
            main_pid = None
        # A unit that systemd lists while it is deactivating is not running.
        running = active == "active" and sub != "deactivating"
        enabled = fields.get("unitfilestate", "") == "enabled"
        detail = f"{active}/{sub}" if sub else active
        if self.linger_detail and enabled:
            detail = f"{detail}; {self.linger_detail}"
        return BackendState(
            backend=self.kind,
            installed=enabled or active not in {"", "inactive"},
            unit_present=unit_present,
            running=running,
            pid=main_pid,
            last_exit_status=_int(fields.get("execmainstatus")),
            detail=detail,
        )


# ---------------------------------------------------------------------------
# Parsing and formatting helpers
# ---------------------------------------------------------------------------


def parse_show_output(text: str) -> dict[str, str]:
    """Return the ``Key=Value`` lines of ``systemctl show``."""
    fields: dict[str, str] = {}
    for line in text.splitlines():
        key, separator, value = line.partition("=")
        if separator and key:
            fields[key.strip().lower()] = value.strip()
    return fields


def _last_line(text: str) -> str:
    lines = (text or "").strip().splitlines()
    return lines[-1].strip() if lines else ""


def _int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _quote_exec(part: str) -> str:
    """Quote one ``ExecStart=`` word (systemd unit escaping)."""
    if part and not any(ch in part for ch in " \t\"\\'$%<>|&;#"):
        return part
    return '"' + part.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _failure(
    verb: str, definition: ServiceDefinition, result: subprocess.CompletedProcess[str]
) -> str:
    detail = (
        _last_line(result.stderr or result.stdout) or f"exit status {result.returncode}"
    )
    return (
        f"systemctl --user {verb} for service {definition.name!r} failed ({detail}). "
        f"See {definition.log_file}."
    )


def create_backend() -> SystemdBackend:
    return SystemdBackend()


__all__ = [
    "RESTART_SECONDS",
    "SystemdBackend",
    "create_backend",
    "escape_environment_value",
    "parse_show_output",
    "unit_name",
]
