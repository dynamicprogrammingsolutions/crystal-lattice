"""Combined service status.

The status merges three independent signals:

- the OS service manager's view (from the backend),
- whether the recorded supervisor and server processes are alive,
- whether the server answers ``GET /api/health`` on its recorded port,
- what the server says it is doing before it answers (its startup record),
- how a client can reach the server (``address``, ``discovery``, ``bridge``),
- whether something else holds the port when no server runs.

The health check is decisive for ``running``; the other signals explain why a
service is not running. A server that reports it is preparing its plugins is
``starting`` for as long as it takes, and is not called ``degraded``.
"""

from __future__ import annotations

import json
import os
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Mapping

from .backend import BackendState, ServiceBackend, backend_for_platform
from .definition import (
    ServiceDefinition,
    connection_record_path,
    load_definition,
    read_run_state,
    services_root,
    startup_record_path,
)
from ..bonjour import get_local_ip
from ..project_profile import known_profile
from ..startup_phase import PHASE_PREPARING_PLUGINS, startup_phase_detail

STATE_NOT_INSTALLED = "not_installed"
STATE_STOPPED = "stopped"
STATE_STARTING = "starting"
STATE_RUNNING = "running"
STATE_DEGRADED = "degraded"
STATE_FAILED = "failed"

# A young process that does not answer health yet is "starting"; an old one
# that does not answer is "degraded". The age counts from the process's start,
# or from the last change of its startup phase.
STARTING_WINDOW_SECONDS = 30.0
HEALTH_TIMEOUT_SECONDS = 2.0
HEALTH_PATH = "/api/health"
PORT_PROBE_TIMEOUT_SECONDS = 0.5

# The hosts only this computer reaches; anything else is reachable from the network.
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
# What the server binds to when no ``--host`` is recorded.
DEFAULT_HOST = "127.0.0.1"
DEFAULT_NETWORK_HOST = "0.0.0.0"

# The states of the bridge connection of a server; ``not_configured`` is for
# one that was given the bridge but no address.
BRIDGE_CONNECTED = "connected"
BRIDGE_CONNECTING = "connecting"
BRIDGE_SIGN_IN_REQUIRED = "sign_in_required"
BRIDGE_DISCONNECTED = "disconnected"
BRIDGE_ERROR = "error"
BRIDGE_NOT_CONFIGURED = "not_configured"


def pid_alive(pid: Any) -> bool:
    """Return ``True`` when a process with *pid* exists.

    ``os.kill(pid, 0)`` is used on POSIX. On Windows it would terminate the
    process, so the Win32 API is queried instead.
    """
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    if sys.platform == "win32":
        return _pid_alive_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _pid_alive_windows(pid: int) -> bool:  # pragma: no cover - Windows only
    import ctypes
    from ctypes import wintypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]  # Windows only
    # Declare HANDLE types: ctypes defaults to 32-bit ints, which truncates
    # 64-bit handles and made every lookup fail.
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.GetExitCodeProcess.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def check_health(
    port: int, *, host: str = "127.0.0.1", timeout: float = HEALTH_TIMEOUT_SECONDS
) -> bool:
    """Return ``True`` when ``GET /api/health`` answers with an OK payload."""
    if not isinstance(port, int) or isinstance(port, bool) or port <= 0:
        return False
    url = f"http://{host}:{port}{HEALTH_PATH}"
    try:
        with urllib.request.urlopen(
            url, timeout=timeout
        ) as response:  # noqa: S310 - loopback only
            if response.status != 200:
                return False
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return False
    return isinstance(payload, dict) and payload.get("status") == "ok"


def evaluate_state(
    *,
    definition_present: bool,
    backend_state: BackendState,
    supervisor_alive: bool,
    server_alive: bool,
    healthy: bool,
    started_at: float | None,
    now: float,
    startup_phase: str | None = None,
    startup_detail: str | None = None,
    startup_updated_at: float | None = None,
    runtime_missing_path: str | None = None,
    port_in_use: bool = False,
    port: int | None = None,
) -> tuple[str, str]:
    """Return the combined state and a short explanation.

    ``startup_*`` come from the server's startup record when it belongs to
    the running server. ``runtime_missing_path`` is the interpreter of the
    launch command when it no longer exists. ``port_in_use`` says that
    another program holds the port while nothing of this service runs.
    """
    if healthy:
        return STATE_RUNNING, "HTTP health check passed"
    if not definition_present:
        if backend_state.unit_present:
            return (
                STATE_NOT_INSTALLED,
                f"{backend_state.backend} unit exists without a service definition",
            )
        return STATE_NOT_INSTALLED, "no service definition"
    if server_alive or supervisor_alive or backend_state.running:
        # A server that says it is preparing plugins is making progress,
        # however long it takes.
        if startup_phase == PHASE_PREPARING_PLUGINS:
            return STATE_STARTING, startup_detail or "preparing plugins"
        started = started_at
        if startup_updated_at is not None:
            started = startup_updated_at
        age = None if started is None else max(0.0, now - started)
        if age is not None and age < STARTING_WINDOW_SECONDS:
            return (
                STATE_STARTING,
                f"processes are up; health check pending ({age:.0f}s)",
            )
        return STATE_DEGRADED, "processes are up but the HTTP health check fails"
    if runtime_missing_path is not None:
        return (
            STATE_STOPPED,
            "the Python this service was installed with no longer exists "
            f"({runtime_missing_path}); install the service again",
        )
    taken = f"; port {port} is in use by another program" if port_in_use else ""
    if backend_state.last_exit_status not in (None, 0):
        return (
            STATE_FAILED,
            f"last exit status {backend_state.last_exit_status}{taken}; see the service log",
        )
    return STATE_STOPPED, f"no process is running{taken}"


def port_is_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Return ``True`` when something accepts connections on *port*.

    Asked only when no server of the service runs, so an answer comes from
    another program. Nothing is sent.
    """
    if not isinstance(port, int) or isinstance(port, bool) or port <= 0:
        return False
    target = host if host and host != DEFAULT_NETWORK_HOST else "127.0.0.1"
    try:
        with socket.create_connection((target, port), timeout=PORT_PROBE_TIMEOUT_SECONDS):
            return True
    except OSError:
        return False


def read_connection_record(name: str) -> dict[str, Any] | None:
    """The server's connection record, or ``None`` when absent or unreadable."""
    try:
        data = json.loads(connection_record_path(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def live_connection_record(
    record: Mapping[str, Any] | None,
    server_pid: Any,
    server_alive: bool,
    supervisor_pid: Any = None,
) -> dict[str, Any] | None:
    """The connection record when it belongs to the running server."""
    return live_startup_record(record, server_pid, server_alive, supervisor_pid)


def _recorded_option(arguments: list[str], name: str) -> str | None:
    """The value of ``--name value`` or ``--name=value`` in *arguments*."""
    for index, argument in enumerate(arguments):
        if argument == name and index + 1 < len(arguments):
            return arguments[index + 1]
        if argument.startswith(name + "=") and len(argument) > len(name) + 1:
            return argument.split("=", 1)[1]
    return None


def _flag(arguments: list[str], name: str) -> bool:
    return name in arguments


def bind_host(server_args: "tuple[str, ...] | list[str]") -> str:
    """Where the server of these arguments listens, by the server's own rule."""
    recorded = _recorded_option(list(server_args), "--host")
    if recorded:
        return recorded
    return DEFAULT_NETWORK_HOST if _flag(list(server_args), "--enable-bonjour") else DEFAULT_HOST


def _configured_bridge_url(project_dir: Path) -> str | None:
    """``application.bridge_url`` of the configuration the server would load."""
    candidates = [
        project_dir / ".crystal" / "config.json",
        Path("~/.crystal/config.json").expanduser(),
    ]
    for candidate in candidates:
        if not candidate.is_file():
            continue
        try:
            document = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        application = document.get("application") if isinstance(document, dict) else None
        value = application.get("bridge_url") if isinstance(application, dict) else None
        return value if isinstance(value, str) and value.strip() else None
    return None


def _live(record: Mapping[str, Any] | None, section: str) -> dict[str, Any]:
    value = record.get(section) if record is not None else None
    return dict(value) if isinstance(value, Mapping) else {}


def reachability(
    definition: ServiceDefinition, record: Mapping[str, Any] | None
) -> dict[str, Any]:
    """How a client can reach the server of *definition*.

    The options a service was installed with say what holds whether or not
    it runs; the record of the running server says what holds now.
    """
    arguments = list(definition.server_args)
    profile = known_profile(definition.project_dir)

    host = str(record.get("host")) if record and record.get("host") else bind_host(arguments)
    recorded_port = record.get("port") if record is not None else None
    port = (
        recorded_port
        if isinstance(recorded_port, int) and not isinstance(recorded_port, bool)
        else definition.port
    )
    network = host not in LOOPBACK_HOSTS
    network_url = None
    if network:
        address = get_local_ip()
        if address not in LOOPBACK_HOSTS:
            network_url = f"http://{address}:{port}"

    discovery_live = _live(record, "discovery")
    discovery_enabled = bool(
        discovery_live.get("enabled", _flag(arguments, "--enable-bonjour"))
    )
    discovery_name = (
        discovery_live.get("name")
        or _recorded_option(arguments, "--bonjour-service-name")
        or (profile.name if profile is not None else None)
    )
    discovery: dict[str, Any] = {"enabled": discovery_enabled, "name": discovery_name}
    if discovery_live:
        discovery["registered"] = discovery_live.get("registered")

    bridge_live = _live(record, "bridge")
    bridge_enabled = bool(
        bridge_live.get(
            "enabled", _flag(arguments, "--enable-bridge") or "--bridge-url" in arguments
        )
    )
    bridge_url = (
        bridge_live.get("url")
        or _recorded_option(arguments, "--bridge-url")
        or (profile.bridge_url if profile is not None else None)
        or _configured_bridge_url(definition.project_dir)
    )
    bridge_name = (
        bridge_live.get("name")
        or _recorded_option(arguments, "--bridge-display-name")
        or (profile.name if profile is not None else None)
    )
    recorded_server_id = _recorded_option(arguments, "--bridge-server-id")
    profile_server_id = profile.bridge_server_id if profile is not None else ""
    bridge: dict[str, Any] = {
        "enabled": bridge_enabled,
        "url": bridge_url if bridge_enabled else None,
        "name": bridge_name if bridge_enabled else None,
        "server_id": (
            bridge_live.get("server_id") or recorded_server_id or profile_server_id or None
            if bridge_enabled
            else None
        ),
        "state": None,
    }
    if bridge_enabled:
        if record is not None:
            bridge["state"] = bridge_live.get("state") or BRIDGE_CONNECTING
        elif not bridge_url:
            bridge["state"] = BRIDGE_NOT_CONFIGURED
    return {
        "address": {
            "host": host,
            "port": port,
            "network": network,
            "local_url": f"http://127.0.0.1:{port}",
            "network_url": network_url,
        },
        "discovery": discovery,
        "bridge": bridge,
    }


def collect_status(
    name: str,
    *,
    backend: ServiceBackend | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Return the status document for *name*.

    Raises :class:`ServiceNotFoundError` when no definition exists; the
    caller decides whether that is an error or a ``not_installed`` report.
    """
    import time

    definition = load_definition(name)
    backend = backend or backend_for_platform()
    backend_state = backend.inspect(definition)
    return status_document(
        definition,
        backend_state,
        now=time.time() if now is None else now,
    )


def read_startup_record(name: str) -> dict[str, Any] | None:
    """The server's startup record, or ``None`` when absent or unreadable."""
    try:
        data = json.loads(startup_record_path(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _names_the_process(recorded: Any, running: Any) -> bool:
    """Whether a record's pid is the pid *running* says is up."""
    return (
        not isinstance(running, bool)
        and isinstance(running, int)
        and not isinstance(recorded, bool)
        and recorded == running
    )


def live_startup_record(
    record: Mapping[str, Any] | None,
    server_pid: Any,
    server_alive: bool,
    supervisor_pid: Any = None,
) -> dict[str, Any] | None:
    """The record when it belongs to the running server.

    A record of an earlier server, or of one that is gone, says nothing.

    The server is the process that wrote the record. On POSIX it is the
    process the supervisor started. On Windows the supervisor starts a
    venv's ``python.exe``, which starts the interpreter as a child, so there
    the record is recognized by the supervisor it names instead, as long as
    its writer is still alive.
    """
    if not record or not server_alive:
        return None
    if _names_the_process(record.get("pid"), server_pid):
        return dict(record)
    writer = record.get("pid")
    if _names_the_process(record.get("supervisor_pid"), supervisor_pid) and pid_alive(writer):
        return dict(record)
    return None


def missing_runtime_path(definition: ServiceDefinition) -> str | None:
    """The interpreter of the launch command when it no longer exists.

    A bare command name is looked up on ``PATH`` at start and is not judged.
    """
    if not definition.launch_command:
        return None
    program = definition.launch_command[0]
    separators = [os.sep] + ([os.altsep] if os.altsep else [])
    if not any(separator in program for separator in separators):
        return None
    return None if Path(program).exists() else program


def application_log_path(definition: ServiceDefinition) -> Path | None:
    """Where the server of the service writes its application log.

    From the recorded ``--log-file``, which wins even next to
    ``--no-log-file``; ``None`` with ``--no-log-file`` alone; otherwise the
    server's default, ``.crystal/crystal.log`` in the project directory. A
    relative path is relative to the project directory, where the server runs.
    """
    arguments = list(definition.server_args)
    for index, argument in enumerate(arguments):
        if argument == "--log-file" and index + 1 < len(arguments):
            return _in_project(definition, arguments[index + 1])
        if argument.startswith("--log-file=") and len(argument) > len("--log-file="):
            return _in_project(definition, argument.split("=", 1)[1])
    if "--no-log-file" in arguments:
        return None
    return Path(definition.project_dir) / ".crystal" / "crystal.log"


def _in_project(definition: ServiceDefinition, path: str) -> Path:
    resolved = Path(path).expanduser()
    return resolved if resolved.is_absolute() else Path(definition.project_dir) / resolved


def status_document(
    definition: ServiceDefinition,
    backend_state: BackendState,
    *,
    now: float,
) -> dict[str, Any]:
    run_state = read_run_state(definition.name) or {}
    supervisor_pid = run_state.get("supervisor_pid")
    server_pid = run_state.get("server_pid")
    started_at = run_state.get("started_at")
    supervisor_alive = pid_alive(supervisor_pid)
    server_alive = pid_alive(server_pid)
    healthy = check_health(definition.port)
    record = live_startup_record(
        read_startup_record(definition.name), server_pid, server_alive, supervisor_pid
    )
    startup_updated_at = None
    if record is not None and isinstance(record.get("updated_at"), (int, float)):
        startup_updated_at = float(record["updated_at"])
    runtime_missing_path = missing_runtime_path(definition)
    connection = live_connection_record(
        read_connection_record(definition.name), server_pid, server_alive, supervisor_pid
    )
    reach = reachability(definition, connection)
    address = reach["address"]
    # Only a service with nothing running can have its port held by another
    # program; while its own processes are up, a listener is theirs.
    port_in_use = False
    if not healthy and not (server_alive or supervisor_alive or backend_state.running):
        port_in_use = port_is_in_use(definition.port, address["host"])
    state, detail = evaluate_state(
        definition_present=True,
        backend_state=backend_state,
        supervisor_alive=supervisor_alive,
        server_alive=server_alive,
        healthy=healthy,
        started_at=started_at if isinstance(started_at, (int, float)) else None,
        now=now,
        startup_phase=record.get("phase") if record is not None else None,
        startup_detail=startup_phase_detail(record) if record is not None else None,
        startup_updated_at=startup_updated_at,
        runtime_missing_path=runtime_missing_path,
        port_in_use=port_in_use,
        port=definition.port,
    )
    document: dict[str, Any] = {
        "name": definition.name,
        "state": state,
        "detail": detail,
        "backend": backend_state.backend,
        "backend_installed": backend_state.installed,
        "backend_running": backend_state.running,
        "last_exit_status": backend_state.last_exit_status,
        "supervisor_pid": supervisor_pid if supervisor_alive else None,
        "pid": server_pid if server_alive else None,
        "healthy": healthy,
        "port": definition.port,
        "project_dir": str(definition.project_dir),
        "log_file": str(definition.log_file),
        "services_root": str(services_root()),
        "runtime_missing": runtime_missing_path is not None,
        "port_in_use": port_in_use,
        "address": address,
        "discovery": reach["discovery"],
        "bridge": reach["bridge"],
        "log_level": definition.log_level,
        "application_log_file": (
            str(path) if (path := application_log_path(definition)) is not None else None
        ),
    }
    if record is not None:
        document.update(
            {
                "startup_phase": record.get("phase"),
                "startup_detail": startup_phase_detail(record),
                "startup_plugin": record.get("plugin"),
                "startup_index": record.get("index"),
                "startup_total": record.get("total"),
                "startup_action": record.get("action"),
            }
        )
    return document


__all__ = [
    "BRIDGE_CONNECTED",
    "BRIDGE_CONNECTING",
    "BRIDGE_DISCONNECTED",
    "BRIDGE_ERROR",
    "BRIDGE_NOT_CONFIGURED",
    "BRIDGE_SIGN_IN_REQUIRED",
    "LOOPBACK_HOSTS",
    "STATE_DEGRADED",
    "STATE_FAILED",
    "STATE_NOT_INSTALLED",
    "STATE_RUNNING",
    "STATE_STARTING",
    "STATE_STOPPED",
    "application_log_path",
    "bind_host",
    "check_health",
    "collect_status",
    "evaluate_state",
    "live_connection_record",
    "live_startup_record",
    "missing_runtime_path",
    "port_is_in_use",
    "reachability",
    "read_connection_record",
    "read_startup_record",
    "pid_alive",
    "status_document",
]
