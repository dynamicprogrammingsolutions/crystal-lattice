"""The ``crystal-lattice service`` command group.

Every verb except ``run`` accepts ``--json`` and exits ``0`` on success
(``status``: only when the service is running), ``1`` on failure, and ``2``
on invalid usage (argparse). A busy configured port is reported the same way
the server reports it, with exit code ``2``.

``install``, ``start``, and ``restart`` wait for the server to answer its
health check. Installing plugins can take a long time, so they wait for up to
an hour while the server is alive; they give up earlier when no process is
running or when the server has been started three times. In text mode they
print each change of what the server is doing. ``Ctrl+C`` ends the waiting
and leaves the service as it is.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

from ..project_profile import (
    ProjectPortUnavailableError,
    listening_pid,
    port_is_available,
    resolve_project_profile,
)
from ..server_flags import add_server_arguments, server_args_from_namespace
from .args import ReinstallChanges, ReinstallError, apply_changes
from .backend import (
    UNSUPPORTED_BACKEND,
    BackendOperationError,
    ServiceBackend,
    UnsupportedBackendError,
    backend_for_platform,
)
from .definition import (
    LOG_LEVELS,
    ServiceDefinition,
    ServiceDefinitionError,
    ServiceNotFoundError,
    ServiceNameError,
    delete_definition,
    find_name_conflict,
    list_definitions,
    load_definition,
    save_definition,
    services_root,
    read_run_state,
    set_log_level,
    slugify_name,
    validate_name,
)
from .env import capture_environment
from .runner import run_service
from .status import (
    STATE_RUNNING,
    check_health,
    pid_alive,
    read_startup_record,
    status_document,
)
from ..startup_phase import startup_phase_detail

# How long ``install``, ``start``, and ``restart`` wait for the server to
# answer while it is alive. Preparing plugins can take a long time.
HEALTH_WAIT_SECONDS = 3600.0
# The wait ends earlier when no process has been running for this long.
DEAD_GRACE_SECONDS = 15.0
# ... or when the server was started this many times since the wait began.
MAX_STARTS_DURING_WAIT = 3
# While the server says nothing more precise than "still waiting", the wait
# says so this often; each change of what the server is doing is said at once.
QUIET_ANNOUNCE_SECONDS = 10.0
# The service manager needs a moment to start the supervisor; a process that
# is not there yet is not announced.
START_GRACE_SECONDS = 2.0
DEFAULT_LOG_LINES = 50


class ServiceOperationError(RuntimeError):
    """A verb could not be completed; the message is shown to the user."""


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crystal-lattice service",
        description=(
            "Run a project's Crystal Lattice server as a managed OS service "
            "that starts at login/boot and restarts after a crash."
        ),
        # ``--bonjour`` must not be read as an abbreviation of
        # ``--bonjour-port``: every option is written in full.
        allow_abbrev=False,
    )
    json_flag = argparse.ArgumentParser(add_help=False)
    json_flag.add_argument(
        "--json",
        action="store_true",
        help="print machine-readable JSON",
    )
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")
    sub.required = True

    install = sub.add_parser(
        "install", parents=[json_flag], help="register and start a service"
    )
    project = install.add_mutually_exclusive_group(required=True)
    project.add_argument(
        "--project-dir",
        type=str,
        help="project directory to register (the directory you normally start the server in)",
    )
    project.add_argument(
        "--here",
        action="store_true",
        help="register the current directory",
    )
    install.add_argument(
        "--name",
        type=str,
        default=None,
        help="service name (default: the project profile name as a slug)",
    )
    add_server_arguments(install)
    install.add_argument(
        "--log-level",
        type=str.upper,
        choices=LOG_LEVELS,
        default=None,
        help=(
            "log level of the server (LOG_LEVEL); the server's default when omitted. "
            "Change it later with: crystal-lattice service set-log-level"
        ),
    )

    for verb, help_text in (
        ("start", "start an installed service"),
        ("stop", "stop a running service (it stays installed)"),
        ("restart", "stop then start a service"),
    ):
        child = sub.add_parser(verb, parents=[json_flag], help=help_text)
        child.add_argument("--name", required=True)

    status = sub.add_parser(
        "status", parents=[json_flag], help="show the combined state of a service"
    )
    status.add_argument(
        "--name",
        default=None,
        help="service name (default: every installed service)",
    )

    logs = sub.add_parser(
        "logs", parents=[json_flag], help="show or follow the service log"
    )
    logs.add_argument("--name", required=True)
    logs.add_argument(
        "--follow",
        action="store_true",
        help="keep printing as the log grows (Ctrl+C to stop)",
    )
    logs.add_argument(
        "--lines",
        type=int,
        default=DEFAULT_LOG_LINES,
        help=f"number of trailing lines to print first (default: {DEFAULT_LOG_LINES})",
    )

    uninstall = sub.add_parser(
        "uninstall",
        parents=[json_flag],
        help="stop a service and remove its definition",
    )
    uninstall.add_argument("--name", required=True)

    reinstall = sub.add_parser(
        "reinstall",
        parents=[json_flag],
        help=(
            "install a service again from its own definition with the tool in use, "
            "changing only what is named"
        ),
    )
    reinstall.add_argument("--name", required=True)
    network = reinstall.add_mutually_exclusive_group()
    network.add_argument(
        "--network",
        action="store_true",
        help="let other devices on this network reach the server",
    )
    network.add_argument(
        "--local-only",
        action="store_true",
        help="let only this computer reach the server",
    )
    # The names avoid being prefixes of the top-level command's options:
    # that command collects what follows ``service`` and would find
    # ``--bonjour`` ambiguous next to ``--bonjour-port``.
    bonjour = reinstall.add_mutually_exclusive_group()
    bonjour.add_argument(
        "--advertise",
        action="store_true",
        help="advertise the server on this network (experimental)",
    )
    bonjour.add_argument(
        "--no-advertise", action="store_true", help="stop advertising the server"
    )
    bridge = reinstall.add_mutually_exclusive_group()
    bridge.add_argument(
        "--use-bridge",
        action="store_true",
        help="register with the bridge named in the configuration",
    )
    bridge.add_argument(
        "--no-bridge", action="store_true", help="stop registering with a bridge"
    )
    for option, help_text in (
        ("--bonjour-service-name", "the name advertised on this network; '' for the workspace's own name"),
        ("--bridge-display-name", "the name at the bridge; '' for the workspace's own name"),
        ("--bridge-url", "the bridge address for this service; '' for the configured address"),
    ):
        reinstall.add_argument(option, default=None, metavar="NAME", help=help_text)
    reinstall.add_argument(
        "--port", type=int, default=None, help="the port the server listens on"
    )

    sub.add_parser("list", parents=[json_flag], help="list installed services")

    set_level = sub.add_parser(
        "set-log-level",
        parents=[json_flag],
        help="set the log level a service's server runs at; a restart applies it",
    )
    set_level.add_argument("--name", required=True)
    set_level.add_argument(
        "--level",
        type=str.upper,
        choices=[*LOG_LEVELS, "DEFAULT"],
        required=True,
        help="a log level, or 'default' for the server's own default",
    )

    run = sub.add_parser(
        "run",
        help="run a service in the foreground (the OS service manager starts this)",
    )
    run.add_argument("--name", required=True)
    run.add_argument(
        "--services-dir",
        default=None,
        help=argparse.SUPPRESS,  # set by the OS unit; overrides CRYSTAL_SERVICES_DIR
    )
    run.add_argument(
        "--restart-on-failure",
        action="store_true",
        help=argparse.SUPPRESS,  # set by backends whose manager does not restart
    )
    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def run_service_command(
    argv: list[str],
    *,
    backend: ServiceBackend | None = None,
    stdout: Callable[[str], None] | None = None,
    health_wait: float = HEALTH_WAIT_SECONDS,
) -> int:
    """Parse *argv* and execute one ``service`` verb; return the exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)  # exits 2 on usage errors
    emit = stdout if stdout is not None else _print_stdout
    try:
        return _dispatch(args, emit, backend=backend, health_wait=health_wait)
    except ProjectPortUnavailableError as exc:
        return _fail(args, emit, str(exc), code=2)
    except (
        ServiceDefinitionError,
        ServiceNameError,
        UnsupportedBackendError,
        BackendOperationError,
    ) as exc:
        return _fail(args, emit, str(exc))
    except ServiceOperationError as exc:
        return _fail(args, emit, str(exc))


def _print_stdout(line: str) -> None:
    print(line)


def _report_early_failure(args: argparse.Namespace, exc: Exception) -> None:
    """Report a ``run`` failure that happened before the service log exists.

    Under Task Scheduler on Windows the supervisor runs as ``pythonw.exe``
    without standard streams, so a missing definition would otherwise be
    invisible. Write it to ``<services root>/<name>/launcher.log``.
    """
    message = f"service run --name {args.name}: {exc}\n"
    if sys.stdout is not None:
        print(f"error: {exc}", file=sys.stderr)
        return
    root = Path(args.services_dir) if args.services_dir else services_root()
    try:
        path = root / args.name / "launcher.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(message)
    except OSError:
        pass


def _emit(args: argparse.Namespace, emit: Callable[[str], None], document: Any) -> None:
    if args.json:
        emit(json.dumps(document, indent=2, sort_keys=True))
    else:
        emit(_render_text(document))


def _fail(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    message: str,
    *,
    code: int = 1,
) -> int:
    if getattr(args, "json", False):
        emit(json.dumps({"success": False, "error": message}, indent=2))
    else:
        emit(f"error: {message}")
    return code


_TEXT_SKIP = {"schema_version"}
_TEXT_LEADING = ("name", "state", "detail", "success", "action", "error")


def _address_text(address: dict[str, Any]) -> str:
    parts = [f"{address['local_url']} (this computer)"]
    if address.get("network_url"):
        parts.append(f"{address['network_url']} (this network)")
    elif address.get("network"):
        parts.append("no address on this network was found")
    return "; ".join(parts)


def _discovery_text(discovery: dict[str, Any]) -> str:
    if not discovery.get("enabled"):
        return "off"
    name = discovery.get("name")
    return f"advertised as {name!r}" if name else "advertised"


def _bridge_text(bridge: dict[str, Any]) -> str:
    if not bridge.get("enabled"):
        return "off"
    if not bridge.get("url"):
        return "enabled, but no bridge address was found"
    state = bridge.get("state")
    return f"{bridge['url']}, {state}" if state else str(bridge["url"])


# Sections whose text is written for a person rather than dumped.
_TEXT_SECTIONS = {
    "address": _address_text,
    "discovery": _discovery_text,
    "bridge": _bridge_text,
}


def _render_text(document: Any) -> str:
    if isinstance(document, list):
        return (
            "\n\n".join(_render_text(item) for item in document)
            or "No services installed."
        )
    if not isinstance(document, dict):
        return str(document)
    lines: list[str] = []
    leading = [key for key in _TEXT_LEADING if key in document]
    for key in leading + sorted(set(document) - set(leading)):
        value = document[key]
        if key in _TEXT_SKIP or value is None:
            continue
        if key in _TEXT_SECTIONS and isinstance(value, dict):
            lines.append(f"{key}: {_TEXT_SECTIONS[key](value)}")
            continue
        if isinstance(value, (dict, list)):
            value = json.dumps(value, sort_keys=True)
        lines.append(f"{key.replace('_', ' ')}: {value}")
    return "\n".join(lines)


def _dispatch(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
    health_wait: float,
) -> int:
    verb = args.verb
    if verb == "install":
        return _install(args, emit, backend=backend, health_wait=health_wait)
    if verb == "uninstall":
        return _uninstall(args, emit, backend=backend)
    if verb == "reinstall":
        return _reinstall(args, emit, backend=backend, health_wait=health_wait)
    if verb == "list":
        return _list(args, emit, backend=backend)
    if verb in {"start", "stop", "restart"}:
        return _control(args, emit, backend=backend, health_wait=health_wait)
    if verb == "status":
        return _status(args, emit, backend=backend)
    if verb == "set-log-level":
        return _set_log_level(args, emit)
    if verb == "logs":
        return _logs(args, emit)
    if verb == "run":
        try:
            return run_service(
                args.name,
                services_dir=args.services_dir,
                restart_on_failure=args.restart_on_failure,
            )
        except ServiceNotFoundError as exc:
            _report_early_failure(args, exc)
            return 1
    raise AssertionError(f"unknown service verb {verb!r}")


# ---------------------------------------------------------------------------
# Verbs
# ---------------------------------------------------------------------------


def _backend(backend: ServiceBackend | None) -> ServiceBackend:
    return backend if backend is not None else backend_for_platform()


def _load(
    args: argparse.Namespace, backend: ServiceBackend | None
) -> tuple[ServiceDefinition, ServiceBackend]:
    definition = load_definition(args.name)
    return definition, _backend(backend)


class WaitInterrupted(Exception):
    """The user ended the waiting; the service is left as it is."""


def _wait_for_ready(
    definition: ServiceDefinition,
    *,
    timeout: float,
    announce: Callable[[str], None] | None = None,
) -> tuple[bool, str | None]:
    """Wait for the server of *definition* to answer its health check.

    Returns whether it answered, and why not otherwise. The wait lasts up to
    *timeout* while the server is alive, and ends earlier when no process has
    been running for a while or when the server was started again and again.

    *announce*, when given, is called with each change of what the server is
    doing, and, while it says nothing more precise than that it is waiting,
    every ten seconds.
    """
    deadline = time.monotonic() + timeout
    began = time.monotonic()
    dead_since: float | None = None
    last_detail: str | None = None
    last_quiet_announce = began
    first_started_at = (read_run_state(definition.name) or {}).get("started_at")
    starts = 0

    def current_detail() -> str:
        record = read_startup_record(definition.name) or {}
        return startup_phase_detail(record)

    while time.monotonic() < deadline:
        if check_health(definition.port):
            return True, None
        run_state = read_run_state(definition.name) or {}
        server_alive = pid_alive(run_state.get("server_pid"))
        supervisor_alive = pid_alive(run_state.get("supervisor_pid"))
        started_at = run_state.get("started_at")
        if started_at != first_started_at:
            first_started_at = started_at
            starts += 1
            if starts >= MAX_STARTS_DURING_WAIT:
                return False, (
                    f"the server was started {starts} times without answering; "
                    f"see {definition.log_file}"
                )
        now = time.monotonic()
        if server_alive or supervisor_alive:
            dead_since = None
            detail = current_detail()
            if detail:
                # The server says what it is doing: each change is said at once.
                if announce is not None and detail != last_detail:
                    announce(detail)
                    last_detail = detail
            elif announce is not None and now - last_quiet_announce >= QUIET_ANNOUNCE_SECONDS:
                announce(f"waiting for the health check ({now - began:.0f}s)")
                last_quiet_announce = now
                last_detail = None
        else:
            dead_since = now if dead_since is None else dead_since
            if now - dead_since >= DEAD_GRACE_SECONDS:
                return False, f"no process is running; see {definition.log_file}"
            if announce is not None and now - began >= START_GRACE_SECONDS and now - last_quiet_announce >= QUIET_ANNOUNCE_SECONDS:
                announce("no process is running")
                last_quiet_announce = now
                last_detail = None
        time.sleep(0.25)
    return False, f"the service did not become healthy within {timeout:.0f}s"


def _announce(line: str) -> None:
    """Show what the server is doing, on stderr: stdout holds the document."""
    print(f"waiting: {line}", file=sys.stderr, flush=True)


_INTERRUPTED_NOTE = (
    "stopped waiting; the service is left as it is. Check with "
    "'crystal-lattice service status --name {name}', stop it with "
    "'crystal-lattice service stop --name {name}'."
)


def _install(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
    health_wait: float,
) -> int:
    if args.project_dir:
        project_dir = Path(args.project_dir).expanduser()
    else:
        project_dir = Path.cwd()
    if not project_dir.is_dir():
        raise ServiceOperationError(f"project directory does not exist: {project_dir}")
    project_dir = project_dir.resolve()

    selected_backend = _backend(backend)
    if selected_backend.kind == UNSUPPORTED_BACKEND:
        raise UnsupportedBackendError(
            sys.platform, getattr(selected_backend, "backend_name", None)
        )

    # No name is passed: the profile's own name is the default for automatic
    # discovery and for the bridge, and a name flag names only its own.
    profile = resolve_project_profile(
        project_dir,
        cli_port=args.port,
        cli_bridge_server_id=args.bridge_server_id,
        cli_bridge_url=args.bridge_url,
    )
    name = validate_name(args.name) if args.name else slugify_name(profile.name)

    conflict = find_name_conflict(name, project_dir)
    if conflict is not None:
        raise ServiceOperationError(
            f"A service named {name!r} already exists for {conflict.project_dir}; "
            "choose another name with --name."
        )
    try:
        existing = load_definition(name)
    except ServiceDefinitionError:
        existing = None
    if existing is not None:
        raise ServiceOperationError(
            f"A service named {name!r} is already installed for {existing.project_dir}; "
            f"run 'crystal-lattice service uninstall --name {name}' first."
        )

    definition = ServiceDefinition(
        name=name,
        project_dir=project_dir,
        launch_command=(
            str(Path(sys.executable).absolute()),
            "-m",
            "agent_terminal_app",
        ),
        server_args=tuple(server_args_from_namespace(args)),
        port=profile.port,
        backend=selected_backend.kind,
        created_at=time.time(),
        environment=capture_environment(),
        log_level=args.log_level,
    )
    save_definition(definition)
    try:
        selected_backend.install(definition)
    except UnsupportedBackendError:
        delete_definition(name)
        raise
    except Exception as exc:
        raise ServiceOperationError(
            f"The {selected_backend.kind} unit could not be registered: {exc}. "
            f"The definition was kept at {services_root() / name}."
        ) from exc

    selected_backend.start(definition)
    try:
        healthy, reason = _wait_for_ready(
            definition,
            timeout=health_wait,
            announce=None if args.json else _announce,
        )
    except KeyboardInterrupt:
        document = _status_document_for(definition, selected_backend)
        document.update(
            {
                "action": "install",
                "success": True,
                "waiting": "interrupted",
                "note": _INTERRUPTED_NOTE.format(name=definition.name),
            }
        )
        _emit(args, emit, document)
        return 0
    document = _status_document_for(definition, selected_backend)
    document.update({"action": "install"})
    if not healthy:
        # Roll the OS registration back so nothing keeps restarting a
        # service that never came up; the definition and log stay for
        # inspection.
        try:
            selected_backend.uninstall(definition)
        except Exception:
            pass
        document = _status_document_for(definition, selected_backend)
        document.update(
            {
                "action": "install",
                "success": False,
                "error": (
                    f"{reason}; the {selected_backend.kind} unit was removed "
                    f"and the definition kept; see {definition.log_file}"
                ),
            }
        )
    _emit(args, emit, document)
    return 0 if healthy else 1


def _status_document_for(
    definition: ServiceDefinition, backend: ServiceBackend
) -> dict[str, Any]:
    document = status_document(definition, backend.inspect(definition), now=time.time())
    document["success"] = True
    return document


def _uninstall(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
) -> int:
    definition, selected_backend = _load(args, backend)
    selected_backend.uninstall(definition)
    delete_definition(definition.name)
    document = {
        "success": True,
        "action": "uninstall",
        "name": definition.name,
        "project_dir": str(definition.project_dir),
        "services_root": str(services_root()),
    }
    _emit(args, emit, document)
    return 0


def _reinstall(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
    health_wait: float,
) -> int:
    definition, selected_backend = _load(args, backend)
    if selected_backend.kind == UNSUPPORTED_BACKEND:
        raise UnsupportedBackendError(
            sys.platform, getattr(selected_backend, "backend_name", None)
        )
    changes = ReinstallChanges(
        network=None if not args.network and not args.local_only else args.network,
        bonjour=None if not args.advertise and not args.no_advertise else args.advertise,
        bridge=None if not args.use_bridge and not args.no_bridge else args.use_bridge,
        bonjour_service_name=args.bonjour_service_name,
        bridge_display_name=args.bridge_display_name,
        bridge_url=args.bridge_url,
        port=args.port,
    )
    try:
        server_args = apply_changes(definition.server_args, changes)
    except ReinstallError as exc:
        raise ServiceOperationError(str(exc)) from exc
    port = changes.port if changes.port is not None else definition.port

    before = selected_backend.inspect(definition)
    was_running = bool(before.running) or check_health(definition.port)
    if was_running:
        selected_backend.stop(definition)
    if port != definition.port and not port_is_available(port):
        if was_running:
            selected_backend.start(definition)
        raise ProjectPortUnavailableError(port, "--port", listening_pid(port))
    try:
        selected_backend.uninstall(definition)
    except BackendOperationError:
        # A unit that is not there cannot be removed; install creates it.
        pass
    updated = dataclasses.replace(
        definition,
        launch_command=(str(Path(sys.executable).absolute()), "-m", "agent_terminal_app"),
        server_args=tuple(server_args),
        port=port,
        backend=selected_backend.kind,
    )
    save_definition(updated)
    try:
        selected_backend.install(updated)
    except UnsupportedBackendError:
        save_definition(definition)
        raise
    except Exception as exc:
        raise ServiceOperationError(
            f"The {selected_backend.kind} unit could not be registered: {exc}. "
            f"The definition was kept at {services_root() / updated.name}."
        ) from exc
    if was_running:
        selected_backend.start(updated)
    try:
        healthy, reason = (
            _wait_for_ready(
                updated,
                timeout=health_wait,
                announce=None if args.json else _announce,
            )
            if was_running
            else (None, None)
        )
    except KeyboardInterrupt:
        document = _status_document_for(updated, selected_backend)
        document.update(
            {
                "action": "reinstall",
                "changes": changes.requested(),
                "success": True,
                "waiting": "interrupted",
                "note": _INTERRUPTED_NOTE.format(name=updated.name),
            }
        )
        _emit(args, emit, document)
        return 0
    document = _status_document_for(updated, selected_backend)
    document.update({"action": "reinstall", "changes": changes.requested()})
    if healthy is False:
        document.update(
            {"success": False, "error": f"{reason}; see {updated.log_file}"}
        )
    _emit(args, emit, document)
    return 0 if healthy is not False else 1


def _list(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
) -> int:
    selected_backend = _backend(backend)
    documents = []
    for definition in list_definitions():
        documents.append(_status_document_for(definition, selected_backend))
    if not args.json and not documents:
        emit("No services installed.")
        return 0
    _emit(args, emit, documents)
    return 0


def _control(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
    health_wait: float,
) -> int:
    definition, selected_backend = _load(args, backend)
    if args.verb == "start":
        selected_backend.start(definition)
    elif args.verb == "stop":
        selected_backend.stop(definition)
    else:
        selected_backend.restart(definition)
    try:
        healthy, reason = (
            _wait_for_ready(
                definition,
                timeout=health_wait,
                announce=None if args.json else _announce,
            )
            if args.verb in {"start", "restart"}
            else (None, None)
        )
    except KeyboardInterrupt:
        document = _status_document_for(definition, selected_backend)
        document.update(
            {
                "action": args.verb,
                "success": True,
                "waiting": "interrupted",
                "note": _INTERRUPTED_NOTE.format(name=definition.name),
            }
        )
        _emit(args, emit, document)
        return 0
    document = _status_document_for(definition, selected_backend)
    document.update({"action": args.verb})
    if healthy is False:
        document.update(
            {
                "success": False,
                "error": f"{reason}; see {definition.log_file}",
            }
        )
    _emit(args, emit, document)
    return 0 if healthy is not False else 1


def _set_log_level(
    args: argparse.Namespace,
    emit: Callable[[str], None],
) -> int:
    level = None if args.level == "DEFAULT" else args.level
    definition = set_log_level(args.name, level)
    document = {
        "success": True,
        "action": "set-log-level",
        "name": definition.name,
        "log_level": definition.log_level,
        "note": (
            "applies when the server starts again: crystal-lattice service "
            f"restart --name {definition.name}"
        ),
    }
    _emit(args, emit, document)
    return 0


def _status(
    args: argparse.Namespace,
    emit: Callable[[str], None],
    *,
    backend: ServiceBackend | None,
) -> int:
    if args.name is None:
        return _list(args, emit, backend=backend)
    definition, selected_backend = _load(args, backend)
    document = _status_document_for(definition, selected_backend)
    _emit(args, emit, document)
    return 0 if document["state"] == STATE_RUNNING else 1


def _logs(args: argparse.Namespace, emit: Callable[[str], None]) -> int:
    definition = load_definition(args.name)
    log_file = definition.log_file
    if not log_file.is_file():
        raise ServiceOperationError(f"service log does not exist yet: {log_file}")
    if args.lines < 0:
        raise ServiceOperationError("--lines must not be negative")
    with open(log_file, "rb") as handle:
        lines = handle.read().decode("utf-8", errors="replace").splitlines()
    tail = lines[-args.lines :] if args.lines else []
    for line in tail:
        emit(line)
    if not args.follow:
        return 0
    if args.json:
        emit(json.dumps({"success": True, "action": "logs", "name": definition.name}))
        return 0
    with open(log_file, "rb") as handle:
        handle.seek(0, 2)
        try:
            while True:
                chunk = handle.read()
                if chunk:
                    emit(chunk.decode("utf-8", errors="replace").rstrip("\n"))
                time.sleep(0.25)
        except KeyboardInterrupt:
            return 0


__all__ = [
    "ServiceOperationError",
    "build_parser",
    "run_service_command",
]
