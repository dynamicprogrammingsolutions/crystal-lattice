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
    read_run_state,
    remove_run_state,
    ServiceDefinition,
    SERVICES_DIR_ENV,
    STARTUP_RECORD_ENV,
    SUPERVISOR_PID_ENV,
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


def _child_creation_flags() -> int:
    """Process creation flags for the server child.

    On Windows a console program started from a process without a console
    (the supervisor runs as ``pythonw.exe`` under Task Scheduler) allocates a
    new console in the interactive session: a visible window, and measured at
    30+ seconds before the interpreter even started in a VM.
    ``CREATE_NO_WINDOW`` prevents the console.
    """
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


# ``SUPERVISOR_PID_ENV`` is defined with the other variables the supervisor
# passes to the server, in ``definition``, so that the server can name the
# supervisor without importing it.
# A service log above this size is moved aside at the next start of the
# service, so that the log stays bounded.
SERVICE_LOG_ROTATE_BYTES = 10 * 1024 * 1024


def _child_environment(definition: ServiceDefinition) -> dict[str, str]:
    environment = dict(os.environ)
    environment.update(definition.environment)
    # The server watches this and exits when the supervisor is gone: on
    # Windows ``schtasks /end`` terminates only the supervisor (pythonw), and
    # a SIGKILLed supervisor elsewhere cannot clean up either.
    environment[SUPERVISOR_PID_ENV] = str(os.getpid())
    environment[STARTUP_RECORD_ENV] = str(definition.startup_record_file)
    if definition.log_level:
        environment["LOG_LEVEL"] = definition.log_level
    return environment


def _rotate_log(log_file: Path) -> Path | None:
    """Move *log_file* aside when it grew too large; return where, or None."""
    try:
        if not log_file.is_file() or log_file.stat().st_size < SERVICE_LOG_ROTATE_BYTES:
            return None
        kept = log_file.with_name(log_file.name + ".1")
        os.replace(log_file, kept)
        return kept
    except OSError:
        return None


def _exit_code_for(returncode: int | None) -> int:
    if returncode is None:
        return 1
    if returncode < 0:
        return 128 - returncode
    return returncode


RESTART_DELAY_SECONDS = 3.0
RESTART_MAX_DELAY_SECONDS = 60.0
STABLE_RUN_SECONDS = 30.0


def run_service(
    name: str,
    definition: ServiceDefinition | None = None,
    *,
    services_dir: str | Path | None = None,
    restart_on_failure: bool = False,
) -> int:
    """Run the server for *name* until it exits; return the exit code.

    *services_dir* is the services root the OS unit passes explicitly
    (``--services-dir``): a service manager may start the supervisor without
    the environment that told the installing command where the definitions
    live.

    Without *restart_on_failure* the supervisor exits with the server's
    status so the service manager's restart policy fires. With it, an
    abnormal server exit is handled here (restart after a delay that backs
    off up to a minute, reset once a run lasted 30 seconds); this is for
    service managers that do not restart on a non-zero action exit, such as
    Windows Task Scheduler.
    """
    if services_dir is not None:
        os.environ[SERVICES_DIR_ENV] = str(services_dir)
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
    if _rotate_log(log_file) is not None:
        print(f"service {name!r}: moved the previous service log to {log_file}.1", file=sys.stderr)
    command = [*definition.launch_command, "--server", *definition.server_args]
    delay = RESTART_DELAY_SECONDS
    previous = _install_termination_handlers()
    try:
        with open(log_file, "ab") as log:
            while True:
                started = time.time()
                _append(
                    log,
                    f"\n[service {name}] supervisor pid={os.getpid()} starting "
                    f"{command!r} in {str(project_dir)!r} at {started:.0f}\n",
                )
                child = subprocess.Popen(  # noqa: S603 - recorded launch command
                    command,
                    cwd=str(project_dir),
                    env=_child_environment(definition),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    creationflags=_child_creation_flags(),
                )
                write_run_state(name, supervisor_pid=os.getpid(), server_pid=child.pid)
                try:
                    returncode = child.wait()
                except KeyboardInterrupt:  # SIGTERM/SIGINT forwarded
                    _terminate_pid(child.pid, grace=TERMINATE_GRACE_SECONDS)
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:  # pragma: no cover - defensive
                        pass
                    remove_run_state(name)
                    return 0
                code = _exit_code_for(returncode)
                if code == 0 or not restart_on_failure:
                    remove_run_state(name)
                    return code
                ran_for = time.time() - started
                if ran_for >= STABLE_RUN_SECONDS:
                    delay = RESTART_DELAY_SECONDS
                _append(
                    log,
                    f"[service {name}] server exited with status {code} after "
                    f"{ran_for:.0f}s; restarting in {delay:.0f}s\n",
                )
                try:
                    time.sleep(delay)
                except KeyboardInterrupt:  # stopped during the restart delay
                    remove_run_state(name)
                    return 0
                delay = min(delay * 2, RESTART_MAX_DELAY_SECONDS)
    except KeyboardInterrupt:  # pragma: no cover - stopped before the first start
        remove_run_state(name)
        return 0
    finally:
        _restore_termination_handlers(previous)


def _append(log: Any, line: str) -> None:
    log.write(line.encode("utf-8"))
    log.flush()


def _install_termination_handlers() -> dict[int, Any]:
    previous: dict[int, Any] = {}
    for signum in _termination_signals():
        try:
            previous[signum] = signal.getsignal(signum)
            signal.signal(signum, _forward_signal)
        except (ValueError, OSError):  # pragma: no cover - non-main thread
            pass
    return previous


def _restore_termination_handlers(previous: dict[int, Any]) -> None:
    for signum, handler in previous.items():
        try:
            signal.signal(signum, handler)
        except (ValueError, OSError):  # pragma: no cover
            pass


def _termination_signals() -> tuple[int, ...]:
    signals = [signal.SIGTERM]
    if hasattr(signal, "SIGINT"):
        signals.append(signal.SIGINT)
    return tuple(signals)


__all__ = ["SERVICE_LOG_ROTATE_BYTES", "STARTUP_RECORD_ENV", "SUPERVISOR_PID_ENV", "run_service"]
