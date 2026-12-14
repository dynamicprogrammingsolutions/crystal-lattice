"""The ``crystal-lattice service`` command group.

Every verb except ``run`` accepts ``--json`` and exits ``0`` on success
(``status``: only when the service is running), ``1`` on failure, and ``2``
on invalid usage (argparse). A busy configured port is reported the same way
the server reports it, with exit code ``2``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

from ..project_profile import ProjectPortUnavailableError, resolve_project_profile
from ..server_flags import add_server_arguments, server_args_from_namespace
from .backend import (
    UNSUPPORTED_BACKEND,
    BackendOperationError,
    ServiceBackend,
    UnsupportedBackendError,
    backend_for_platform,
)
from .definition import (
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
    slugify_name,
    validate_name,
)
from .env import capture_environment
from .runner import run_service
from .status import STATE_RUNNING, check_health, status_document

HEALTH_WAIT_SECONDS = 30.0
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

    sub.add_parser("list", parents=[json_flag], help="list installed services")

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
    if verb == "list":
        return _list(args, emit, backend=backend)
    if verb in {"start", "stop", "restart"}:
        return _control(args, emit, backend=backend, health_wait=health_wait)
    if verb == "status":
        return _status(args, emit, backend=backend)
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


def _wait_for_health(port: int, *, timeout: float = HEALTH_WAIT_SECONDS) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check_health(port):
            return True
        time.sleep(0.25)
    return False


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

    profile = resolve_project_profile(
        project_dir,
        cli_name=args.bonjour_service_name or args.bridge_display_name,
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
    healthy = _wait_for_health(definition.port, timeout=health_wait)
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
                    f"the service did not become healthy within "
                    f"{health_wait:.0f}s; the {selected_backend.kind} unit was removed "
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
    healthy = (
        _wait_for_health(definition.port, timeout=health_wait)
        if args.verb in {"start", "restart"}
        else None
    )
    document = _status_document_for(definition, selected_backend)
    document.update({"action": args.verb})
    if healthy is False:
        document.update(
            {
                "success": False,
                "error": (
                    f"the service did not become healthy within "
                    f"{health_wait:.0f}s; see {definition.log_file}"
                ),
            }
        )
    _emit(args, emit, document)
    return 0 if healthy is not False else 1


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
