"""Combined service status.

The status merges three independent signals:

- the OS service manager's view (from the backend),
- whether the recorded supervisor and server processes are alive,
- whether the server answers ``GET /api/health`` on its recorded port.

The health check is decisive for ``running``; the other signals explain why a
service is not running.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

from .backend import BackendState, ServiceBackend, backend_for_platform
from .definition import (
    ServiceDefinition,
    load_definition,
    read_run_state,
    services_root,
)

STATE_NOT_INSTALLED = "not_installed"
STATE_STOPPED = "stopped"
STATE_STARTING = "starting"
STATE_RUNNING = "running"
STATE_DEGRADED = "degraded"
STATE_FAILED = "failed"

# A young process that does not answer health yet is "starting"; an old one
# that does not answer is "degraded".
STARTING_WINDOW_SECONDS = 30.0
HEALTH_TIMEOUT_SECONDS = 2.0
HEALTH_PATH = "/api/health"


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
) -> tuple[str, str]:
    """Return the combined state and a short explanation."""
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
        age = None if started_at is None else max(0.0, now - started_at)
        if age is not None and age < STARTING_WINDOW_SECONDS:
            return (
                STATE_STARTING,
                f"processes are up; health check pending ({age:.0f}s)",
            )
        return STATE_DEGRADED, "processes are up but the HTTP health check fails"
    if backend_state.last_exit_status not in (None, 0):
        return (
            STATE_FAILED,
            f"last exit status {backend_state.last_exit_status}; see the service log",
        )
    return STATE_STOPPED, "no process is running"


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
    state, detail = evaluate_state(
        definition_present=True,
        backend_state=backend_state,
        supervisor_alive=supervisor_alive,
        server_alive=server_alive,
        healthy=healthy,
        started_at=started_at if isinstance(started_at, (int, float)) else None,
        now=now,
    )
    return {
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
    }


__all__ = [
    "STATE_DEGRADED",
    "STATE_FAILED",
    "STATE_NOT_INSTALLED",
    "STATE_RUNNING",
    "STATE_STARTING",
    "STATE_STOPPED",
    "check_health",
    "collect_status",
    "evaluate_state",
    "pid_alive",
    "status_document",
]
