"""The ``service run`` supervisor process.

This is the program the OS service manager starts. It:

1. loads the service definition;
2. changes into the recorded project directory and applies the recorded
   environment, so the server resolves its configuration exactly as a manual
   start in that directory would;
3. starts the server as a child process with its output appended to the
   service log;
4. records both pids in ``run.json``;
5. waits for the child; on ``SIGTERM``/``SIGINT`` it terminates the child,
   removes ``run.json`` and exits ``0``; otherwise it exits with the child's
   status so the OS manager's restart policy sees abnormal exits.

If a server from a previous supervisor is still alive (the previous
supervisor was killed without cleaning up), it is terminated first so the
port is free for the new server.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .definition import (
    ServiceDefinition,
    read_run_state,
    remove_run_state,
    write_run_state,
)
from .status import pid_alive

TERMINATE_GRACE_SECONDS = 10.0


def _forward_signal(signum: int, frame: object) -> None:
    """Turn SIGTERM/SIGINT into ``KeyboardInterrupt`` inside ``child.wait()``."""
    raise KeyboardInterrupt


def _terminate_pid(pid: int, *, grace: float) -> bool:
    """Terminate *pid* with SIGTERM, escalating to SIGKILL after *grace*."""
    if not pid_alive(pid):
        return True
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return not pid_alive(pid)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    return False


def _stop_stale_server(definition: ServiceDefinition) -> None:
    state = read_run_state(definition.name)
    if not state:
        return
    previous_supervisor = state.get("supervisor_pid")
    previous_server = state.get("server_pid")
    supervisor_is_me = previous_supervisor == os.getpid()
    if (
        not supervisor_is_me
        and isinstance(previous_supervisor, int)
        and pid_alive(previous_supervisor)
    ):
        # Another supervisor is live for this service; leave it alone.
        return
    if isinstance(previous_server, int) and pid_alive(previous_server):
        _terminate_pid(previous_server, grace=TERMINATE_GRACE_SECONDS)
    remove_run_state(definition.name)


def _child_environment(definition: ServiceDefinition) -> dict[str, str]:
    environment = dict(os.environ)
    environment.update(definition.environment)
    return environment


def _exit_code_for(returncode: int | None) -> int:
    if returncode is None:
        return 1
    if returncode < 0:
        return 128 - returncode
    return returncode


def run_service(name: str, definition: ServiceDefinition | None = None) -> int:
    """Run the server for *name* until it exits; return the exit code."""
    if definition is None:
        from .definition import load_definition

        definition = load_definition(name)
    project_dir = Path(definition.project_dir)
    if not project_dir.is_dir():
        print(
            f"service {name!r}: project directory does not exist: {project_dir}",
            file=sys.stderr,
        )
        return 2

    os.chdir(project_dir)
    os.environ.update(definition.environment)
    _stop_stale_server(definition)

    log_file = definition.log_file
    log_file.parent.mkdir(parents=True, exist_ok=True)
    command = [*definition.launch_command, "--server", *definition.server_args]
    started = time.time()
    with open(log_file, "ab") as log:
        log.write(
            (
                f"\n[service {name}] supervisor pid={os.getpid()} starting "
                f"{command!r} in {str(project_dir)!r} at {started:.0f}\n"
            ).encode("utf-8")
        )
        log.flush()
        child = subprocess.Popen(  # noqa: S603 - recorded launch command
            command,
            cwd=str(project_dir),
            env=_child_environment(definition),
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
        write_run_state(
            name,
            supervisor_pid=os.getpid(),
            server_pid=child.pid,
        )
        previous: dict[int, Any] = {}
        for signum in (signal.SIGTERM, signal.SIGINT):
            try:
                previous[signum] = signal.getsignal(signum)
                signal.signal(signum, _forward_signal)
            except (ValueError, OSError):  # pragma: no cover - non-main thread
                pass
        try:
            returncode = child.wait()
        except KeyboardInterrupt:
            _terminate_pid(child.pid, grace=TERMINATE_GRACE_SECONDS)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:  # pragma: no cover - defensive
                pass
            return 0
        finally:
            remove_run_state(name)
            for signum, handler in previous.items():
                try:
                    signal.signal(signum, handler)
                except (ValueError, OSError):  # pragma: no cover
                    pass
        return _exit_code_for(returncode)


__all__ = ["run_service"]
