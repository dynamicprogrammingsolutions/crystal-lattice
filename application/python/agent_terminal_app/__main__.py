from __future__ import annotations

import argparse
from functools import partial
import atexit
import getpass
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Literal, Optional, TextIO

from .action_rendering import is_local_interactive_output, render_action_result

from .runtime_layout import RuntimeLayout, load_runtime_layout
from .cors import (
    CORS_ORIGINS_ENV,
    CORS_ORIGINS_FLAG,
    CorsOriginError,
    cors_origins_from_environment,
    describe_cors_origins,
)
from . import webapp
from .runtime_environment import (
    collect_additional_dotenv_values as _collect_additional_dotenv_values,
)
from .service.runner import SUPERVISOR_PID_ENV
from .project_profile import (
    ProjectProfile,
    ProjectPortUnavailableError,
    resolve_project_profile,
)
from .bonjour import get_local_ip
from .server_flags import add_server_arguments
from .server_integration_settings import (
    BridgeApplicationSettings,
    parse_bridge_application_settings,
)


CLI_DISTRIBUTION = "crystal-lattice-cli"


def _cli_version() -> str:
    """The release of the command-line tool that is installed."""
    import importlib.metadata

    try:
        return importlib.metadata.version(CLI_DISTRIBUTION)
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _version_document(runtime_layout: Any) -> dict[str, Any]:
    """What ``crystal-lattice version`` reports about the installation."""
    import platform

    layout = getattr(runtime_layout, "layout", None)
    if not isinstance(layout, str):
        layout = runtime_layout.to_resolved_dict().get("layout")
    return {
        "name": CLI_DISTRIBUTION,
        "version": _cli_version(),
        "layout": layout,
        "python": platform.python_version(),
        "platform": f"{sys.platform}-{platform.machine()}",
    }


def _run_version_command(arguments: list[str], runtime_layout: Any) -> int:
    json_output = "--json" in arguments
    document = _version_document(runtime_layout)
    if json_output:
        print(json.dumps(document, indent=2, sort_keys=True))
        return 0
    print(f"crystal-lattice {document['version']}")
    for key in ("layout", "python", "platform"):
        print(f"{key}: {document.get(key)}")
    return 0


# Records of the standard library's loggers, such as uvicorn and the bridge
# client, are rendered like the structured log, so that each destination
# holds one format.
_RECORD_FORMAT = "%(asctime)s [%(levelname)-8s] %(message)s logger=%(name)s"
_RECORD_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
# The console shows what a person needs by default; the application log holds
# what diagnosis needs.
_DEFAULT_CONSOLE_LEVEL = "WARNING"
_DEFAULT_FILE_LEVEL = "INFO"


class _RecordFormatter(logging.Formatter):
    """Renders a library's records and passes the structured log's lines through."""

    def format(self, record: logging.LogRecord) -> str:
        if getattr(record, "structured_rendered", False):
            return record.getMessage()
        return super().format(record)


def _resolve_log_levels(
    log_level: Optional[str], log_file_level: Optional[str]
) -> tuple[int, int]:
    """Return the console level and the application log's level.

    The console: ``--log-level``, then ``LOG_LEVEL``, else WARNING. The
    application log: ``--log-file-level``, then ``LOG_FILE_LEVEL``, else INFO.
    A console level below the file's default lowers the file level too, so
    that asking for debug gives debug in both places; a file level that was
    set explicitly is kept.
    """
    console_name = (log_level or os.getenv("LOG_LEVEL") or _DEFAULT_CONSOLE_LEVEL).upper()
    console_level = getattr(logging, console_name, logging.WARNING)
    file_level_is_set = bool(log_file_level or os.getenv("LOG_FILE_LEVEL"))
    file_name = (log_file_level or os.getenv("LOG_FILE_LEVEL") or _DEFAULT_FILE_LEVEL).upper()
    file_level = getattr(logging, file_name, logging.INFO)
    if not file_level_is_set and console_level < file_level:
        file_level = console_level
    return console_level, file_level


def _configure_logging(
    log_file: Optional[str],
    *,
    log_level: Optional[str] = None,
    log_file_level: Optional[str] = None,
    disable_structlog_colors: bool,
    structlog_output_stream: Any | None = None,
) -> None:
    """Configure logging for the terminal application.

    Two destinations, each with its own level. The console is the stream the
    caller gives, at the console level. The application log is ``log_file``
    at the file level, rotated by size, and holds everything the console
    shows. The structured log and the records of the standard library's
    loggers take both.
    """
    console_level, file_level = _resolve_log_levels(log_level, log_file_level)

    # The structured log reads its levels from the environment, and so do
    # child processes, such as tool hosts.
    os.environ["LOG_LEVEL"] = logging.getLevelName(console_level)
    os.environ["LOG_FILE_LEVEL"] = logging.getLevelName(file_level)

    try:
        from agent_core.utils import configure_logging as configure_structlog

        structlog_colors = None if not disable_structlog_colors else False
        configure_structlog(
            colors=structlog_colors,
            log_file_path=log_file,
            output_stream=structlog_output_stream,
            log_file_level=logging.getLevelName(file_level),
        )
    except Exception:
        # Defensive: never let logging configuration prevent startup.
        pass

    # Records of the standard library's loggers take the same two destinations.
    from agent_core.utils import log_file_handler

    root = logging.getLogger()
    for existing in list(root.handlers):
        if getattr(existing, "_crystal_lattice_handler", False):
            root.removeHandler(existing)
            existing.close()
    root.setLevel(min(console_level, file_level))
    formatter = _RecordFormatter(_RECORD_FORMAT, _RECORD_DATE_FORMAT)
    console_handler = logging.StreamHandler(structlog_output_stream or sys.stdout)
    console_handler.setLevel(console_level)
    console_handler.setFormatter(formatter)
    console_handler._crystal_lattice_handler = True  # type: ignore[attr-defined]
    root.addHandler(console_handler)
    # The application log is written by one rotating handler; the structured
    # log's lines pass through the formatter unchanged.
    file_handler = log_file_handler()
    if file_handler is not None:
        file_handler.setFormatter(formatter)
        file_handler._crystal_lattice_handler = True  # type: ignore[attr-defined]
        root.addHandler(file_handler)


def _configure_fastapi_logging(fastapi_log_file: Optional[str]) -> None:
    """Route uvicorn/FastAPI logs to a dedicated file when requested.

    Uvicorn configures its own logging by default. When running the FastAPI
    server in a background thread alongside the interactive console, that
    default behavior produces noisy stdout output.

    This helper configures relevant loggers with a FileHandler and disables
    propagation so they don't also show up on stdout.
    """

    if not fastapi_log_file:
        return

    try:
        Path(fastapi_log_file).expanduser().resolve().parent.mkdir(
            parents=True, exist_ok=True
        )
    except Exception:
        # If the directory can't be created, let FileHandler raise with a clear error.
        pass

    # The web server's own records follow the console level: by default a
    # request does not add a line to the log.
    web_level = getattr(logging, os.getenv("LOG_LEVEL", _DEFAULT_CONSOLE_LEVEL), logging.WARNING)

    handler = logging.FileHandler(fastapi_log_file)
    handler.setLevel(web_level)
    handler.setFormatter(_RecordFormatter(_RECORD_FORMAT, _RECORD_DATE_FORMAT))

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi", "starlette"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.addHandler(handler)
        logger.setLevel(web_level)
        logger.propagate = False


# ---------------------------------------------------------------------------
# CLI resolution helpers
# ---------------------------------------------------------------------------


def _resolve_effective_host(args: argparse.Namespace) -> str:
    """Resolve the effective bind host.

    When ``--host`` is not explicitly passed (``None``), auto-select
    ``0.0.0.0`` if Bonjour is enabled (so the server is reachable on the
    LAN), otherwise default to ``127.0.0.1``.
    """
    if args.host is not None:
        return args.host
    return "0.0.0.0" if args.enable_bonjour else "127.0.0.1"


def _resolve_log_file(args: argparse.Namespace) -> Optional[str]:
    """Resolve the log file path.

    Defaults to ``.crystal/crystal.log`` when no ``--log-file`` is given
    and ``--no-log-file`` is not set.  An explicit ``--log-file`` always
    wins, even when ``--no-log-file`` is also present.
    """
    if args.log_file is not None:
        return args.log_file
    if args.no_log_file:
        return None
    return str(Path(".crystal") / "crystal.log")


def _resolve_fastapi_log_file(
    args: argparse.Namespace, log_file: Optional[str]
) -> Optional[str]:
    """Resolve the FastAPI log file, defaulting to the main log file."""
    if args.fastapi_log_file is not None:
        return args.fastapi_log_file
    return log_file


def _publish_cors_origins(args: argparse.Namespace) -> list[str]:
    """Put the cross-origin setting into the environment for the API server.

    The flag wins over the environment variable. The server application reads
    the variable when it is imported, so it is set here, before it starts. An
    entry that is not an origin stops the server.
    """
    given = getattr(args, "cors_origins", None)
    if given is not None:
        os.environ[CORS_ORIGINS_ENV] = given
    try:
        origins = cors_origins_from_environment()
    except CorsOriginError as error:
        raise SystemExit(f"[crystal-lattice] {CORS_ORIGINS_FLAG}: {error}") from error
    if origins:
        print(
            f"[crystal-lattice] Cross-origin access: {describe_cors_origins(origins)}",
            flush=True,
        )
    return origins


def _format_startup_summary(
    *,
    project_name: str,
    config_path: Path,
    session_root: Path,
    host: str,
    port: int,
    bonjour_service_name: Optional[str] = None,
    bridge_url: Optional[str] = None,
    lan_ip: Optional[str] = None,
) -> str:
    """Format a consolidated startup summary for server/console modes.

    When *host* is ``0.0.0.0``, *lan_ip* is used for the displayed HTTP
    URL (the caller resolves it via :func:`bonjour.get_local_ip`).
    Otherwise *host* is shown directly.

    Only lines for active features are included.  The returned string
    does not have a trailing newline.
    """
    if host == "0.0.0.0" and lan_ip is not None:
        http_host = lan_ip
    elif host == "0.0.0.0":
        http_host = "127.0.0.1"
    else:
        http_host = host

    lines = [
        f"[crystal-lattice] Starting {project_name}",
        f"  Config:    {config_path}",
        f"  Sessions:  {session_root}",
        f"  HTTP:      http://{http_host}:{port}",
    ]
    if bonjour_service_name is not None:
        lines.append(
            f"  Bonjour:   {bonjour_service_name} (discoverable on local network)"
        )
    if bridge_url is not None:
        lines.append(f"  Bridge:    {bridge_url}")
    return "\n".join(lines)


def _run_terminal_headless(
    app: Any,
    logger: Optional[logging.Logger] = None,
) -> None:
    """Run the terminal with pipe input and dummy output (no TTY required).

    The full console code path runs (session creation, event polling,
    completer setup, ``Session started`` message).  The prompt blocks on
    a pipe; SIGTERM sends EOF to the pipe, causing ``prompt_async()`` to
    raise ``EOFError`` and the loop to exit cleanly.

    Uses ``prompt_toolkit``'s ``create_pipe_input()`` and ``DummyOutput()``
    via ``create_app_session()`` so that the ``PromptSession`` created inside
    ``_run_terminal()`` picks up the non-TTY input/output without any changes
    to ``terminal.py``.
    """
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    # run_terminal is imported lazily (same as in main()) to avoid
    # pulling in prompt_toolkit and the terminal module before logging
    # is configured.
    from .terminal import run_terminal

    with create_pipe_input() as pipe_input:
        import signal

        signal.signal(signal.SIGTERM, lambda *_: pipe_input.send_text("\x04"))
        with create_app_session(input=pipe_input, output=DummyOutput()):
            run_terminal(logger=logger, app_instance=app)


_DEFAULT_CONFIG_COPY_EXCLUDES = {"auth", ".plugin_cache", "__pycache__"}


def _ignore_default_config_entries(_directory: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name in _DEFAULT_CONFIG_COPY_EXCLUDES
        or name.endswith(".pyc")
        or name.endswith(".pyo")
        or name.endswith(".log")
    }


def _ensure_default_config(path: Path, layout: RuntimeLayout) -> Path:
    """Create the bundled portable default config at ``path`` if missing.

    The default configuration lives under ``default_config/`` alongside the
    prompt assets it references via ``${env:CONFIG_DIR}``. Bootstrapping a
    new config therefore copies those support files into the target config
    directory and writes the bundled ``config.json`` content to the requested
    path.
    """

    template_dir = layout.default_config_template
    template = template_dir / "config.json"

    try:
        text = template.read_text(encoding="utf-8")
    except Exception as exc:
        raise RuntimeError(
            f"Could not read default config template at {template}: {exc}"
        ) from exc

    target = path.expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)

    for source in template_dir.iterdir():
        if source.name == "config.json" or source.name in _DEFAULT_CONFIG_COPY_EXCLUDES:
            continue

        destination = target.parent / source.name
        if destination.exists():
            continue

        if source.is_dir():
            shutil.copytree(source, destination, ignore=_ignore_default_config_entries)
        else:
            shutil.copy2(source, destination)

    target.write_text(text, encoding="utf-8")
    return target


def _ensure_crystal_gitignore(crystal_dir: Path) -> None:
    """Ensure a .gitignore exists in the given .crystal directory.

    The file ignores all contents of the directory except the .gitignore
    itself so that generated sessions and configs are not committed by
    default.
    """

    try:
        gitignore = crystal_dir / ".gitignore"
        if gitignore.exists():
            return
        crystal_dir.mkdir(parents=True, exist_ok=True)
        gitignore.write_text("*\n!.gitignore\n", encoding="utf-8")
    except Exception:
        # Defensive: failures here should not prevent startup.
        pass


# Hosts that only this computer can reach.
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _build_server_integration_config(
    args: argparse.Namespace,
    *,
    server_mod: object,
    profile: Optional[ProjectProfile] = None,
    bridge_application: Optional[BridgeApplicationSettings] = None,
    effective_host: str = "127.0.0.1",
    effective_port: int = 8000,
):
    """Build explicit server integration config from CLI args and profile.

    When *profile* is provided, its resolved values (port, bridge_server_id,
    name, bridge_url) are used as defaults — the profile already incorporates
    CLI overrides passed to ``ProjectProfileManager.resolve()``.
    """

    bridge_settings = bridge_application or BridgeApplicationSettings()
    profile_name = profile.name if profile is not None else None
    profile_bridge_server_id = profile.bridge_server_id if profile is not None else None
    profile_bridge_url = profile.bridge_url if profile is not None else None

    bonjour_config = None
    service_name = None
    if args.enable_bonjour:
        advertised_port = (
            args.bonjour_port if args.bonjour_port is not None else effective_port
        )
        service_name = args.bonjour_service_name or profile_name or "Agent Terminal App"
        bonjour_config = server_mod.BonjourRuntimeConfig(  # type: ignore[attr-defined]
            service_name=service_name,
            port=advertised_port,
        )

    # Bridge is enabled when --bridge-url is given OR --enable-bridge is set.
    bridge_enabled = args.bridge_url is not None or args.enable_bridge

    bridge_config = None
    if bridge_enabled:
        # Resolve bridge URL: CLI > profile > config.
        # When profile is provided, it already incorporates the CLI --bridge-url
        # override.  When profile is None, fall back to args.bridge_url directly.
        if profile is not None:
            bridge_url = profile_bridge_url or bridge_settings.bridge_url
        else:
            bridge_url = args.bridge_url or bridge_settings.bridge_url

        if not bridge_url:
            # Bridge was requested but no URL was found.
            print(
                "[agent_terminal_app] Bridge enabled but no bridge URL found "
                "(set --bridge-url, add bridge_url to .crystal/profile.json, "
                "or add application.bridge_url to config.json). "
                "Skipping bridge registration."
            )
        else:
            display_name = (
                args.bridge_display_name or profile_name or "Agent Terminal App"
            )
            location = args.bridge_location
            local_http_base = args.bridge_local_http_base
            if not local_http_base:
                local_http_base = f"http://{effective_host}:{effective_port}"

            bridge_mod = server_mod.bridge_mod  # type: ignore[attr-defined]
            from .bridge_auth_registry import credential_revision, get_credential

            bridge_config = bridge_mod.BridgeConfig(
                bridge_url=bridge_url,
                server_id=profile_bridge_server_id
                or args.bridge_server_id
                or str(uuid.uuid4()),
                display_name=display_name,
                computer_name=socket.gethostname() or "localhost",
                location=location,
                local_http_base=local_http_base,
                bridge_http_base=getattr(args, "bridge_http_base", None) or None,
                credential_provider=get_credential,
                credential_revision=credential_revision,
                server_token=bridge_settings.server_token,
                ws_max_size_bytes=bridge_settings.ws_max_size_bytes,
                http_timeout_seconds=bridge_settings.http_timeout_seconds,
                request_chunk_size_bytes=bridge_settings.http_chunk_size_bytes,
                request_chunking_threshold_bytes=(
                    bridge_settings.http_chunk_threshold_bytes
                ),
                response_chunking_threshold_bytes=(
                    bridge_settings.http_chunk_threshold_bytes
                ),
                max_body_bytes=bridge_settings.http_max_body_bytes,
                debug=bridge_settings.debug,
                exit_on_superseded=args.bridge_exit_on_superseded,
                local_guard=args.bridge_local_guard,
                takeover_local=args.bridge_takeover_local,
            )

    # How the server can be reached is recorded for ``service status``, whether
    # or not anything is advertised.
    connection_config = server_mod.ConnectionRuntimeConfig(  # type: ignore[attr-defined]
        host=effective_host,
        port=effective_port,
        network=effective_host not in LOOPBACK_HOSTS,
        discovery_enabled=args.enable_bonjour,
        discovery_name=service_name if args.enable_bonjour else None,
        bridge_enabled=bridge_config is not None,
        bridge_url=bridge_config.bridge_url if bridge_config is not None else None,
        bridge_name=bridge_config.display_name if bridge_config is not None else None,
        bridge_server_id=bridge_config.server_id if bridge_config is not None else None,
    )
    return server_mod.ServerIntegrationRuntimeConfig(  # type: ignore[attr-defined]
        bonjour=bonjour_config,
        bridge=bridge_config,
        connection=connection_config,
    )


def _set_terminal_title(title: str) -> None:
    """Best-effort update of the terminal window title.

    On POSIX terminals, use a standard ANSI escape sequence.
    On Windows, fall back to the ``title`` console command.
    Failures are silently ignored so that unsupported terminals
    are unaffected. A stream that is not a terminal, such as a pipe or a
    file, gets nothing: the sequence would only be noise there.
    """
    isatty = getattr(sys.stdout, "isatty", None)
    try:
        looking = bool(isatty and isatty())
    except (ValueError, OSError):
        looking = False
    if not looking:
        return
    try:
        # Windows consoles (cmd/PowerShell) don't reliably support the
        # xterm title escape, but they do support the "title" command.
        if sys.platform.startswith("win"):
            import os

            os.system(f"title {title}")
        else:
            sys.stdout.write(f"\033]0;{title}\a")
            sys.stdout.flush()
    except Exception:
        # Never let title handling break startup.
        pass


def _command_argparse_type(expected_type: str):
    if expected_type == "integer":
        return int
    if expected_type == "number":
        return float
    return str


def _application_action_map(agent_app: Any) -> dict[tuple[str, str], dict[str, Any]]:
    get_actions = getattr(agent_app, "get_application_actions", None)
    if not callable(get_actions):
        return {}
    actions = get_actions()
    result: dict[tuple[str, str], dict[str, Any]] = {}
    if not isinstance(actions, list):
        return result
    for action in actions:
        if not isinstance(action, dict):
            continue
        plugin = action.get("plugin")
        action_id = action.get("id")
        if isinstance(plugin, str) and isinstance(action_id, str):
            result[(plugin, action_id)] = action
    return result


def _parse_contributed_command(
    command: dict[str, Any],
    action_def: dict[str, Any],
    argv: list[str],
) -> dict[str, Any]:
    parser = argparse.ArgumentParser(
        prog=f"crystal-lattice {command['name']}",
        description=str(command.get("description") or command["name"]),
    )
    raw_action_inputs = action_def.get("inputs")
    action_inputs = raw_action_inputs if isinstance(raw_action_inputs, dict) else {}
    raw_args = command.get("args")
    args_spec = raw_args if isinstance(raw_args, list) else []
    for entry in args_spec:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name")
        flags = entry.get("flags")
        if not isinstance(name, str) or not name:
            continue
        if not isinstance(flags, list) or not all(
            isinstance(flag, str) and flag for flag in flags
        ):
            continue
        raw_action_input = action_inputs.get(name)
        action_input = raw_action_input if isinstance(raw_action_input, dict) else {}
        expected_type = str(entry.get("type") or action_input.get("type") or "string")
        required = bool(action_input.get("required", False))
        default = action_input.get("default")
        help_text = str(entry.get("help") or "")
        if expected_type == "boolean":
            parser.add_argument(
                *flags,
                dest=name,
                action="store_true",
                default=bool(default) if default is not None else False,
                help=help_text,
            )
        else:
            kwargs: dict[str, Any] = {
                "dest": name,
                "type": _command_argparse_type(expected_type),
                "required": required,
                "help": help_text,
            }
            if default is not None:
                kwargs["default"] = default
            parser.add_argument(*flags, **kwargs)
    parsed = parser.parse_args(argv)
    values = {
        key: value
        for key, value in vars(parsed).items()
        if value is not None and value != []
    }
    return values


def _redact_command_text(text: str, sensitive_values: list[str]) -> str:
    redacted = text
    for value in sorted(set(sensitive_values), key=len, reverse=True):
        if value:
            redacted = redacted.replace(value, "[redacted]")
    return redacted


def _redact_json(value: Any, sensitive_values: list[str]) -> Any:
    """*value* with every sensitive string replaced, at any depth."""
    if isinstance(value, str):
        return _redact_command_text(value, sensitive_values)
    if isinstance(value, dict):
        return {key: _redact_json(item, sensitive_values) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_json(item, sensitive_values) for item in value]
    return value


def _render_command_result(
    result: dict[str, Any],
    *,
    sensitive_values: list[str] | None = None,
    json_output: bool = False,
    output: TextIO | None = None,
) -> None:
    """Print one action result for a person, or as one JSON line for a program."""
    known_sensitive_values = sensitive_values or []
    if json_output:
        data = result.get("data") if isinstance(result.get("data"), dict) else result
        line = json.dumps(
            _redact_json(data, known_sensitive_values),
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        )
        # Flushes: a program reads each line as it happens, through a pipe.
        print(
            _redact_command_text(line, known_sensitive_values),
            file=output,
            flush=True,
        )
        return
    render_action_result(
        result,
        lambda line: print(_redact_command_text(line, known_sensitive_values), file=output),
    )


def _parse_command_ui_args(
    command: dict[str, Any],
    action_def: dict[str, Any],
    argv: list[str],
) -> dict[str, Any]:
    if command.get("legacy") is True:
        legacy = {
            **command,
            "name": " ".join(command.get("path") or []),
        }
        return _parse_contributed_command(legacy, action_def, argv)

    parser = argparse.ArgumentParser(
        prog=f"crystal-lattice {' '.join(command.get('path') or [])}",
        description=str(command.get("description") or command.get("label") or ""),
        allow_abbrev=command.get("scope") != "session",
    )
    if command.get("scope") == "session":
        parser.add_argument(
            "--session",
            required=True,
            metavar="ID",
            help="Saved session to inspect or act on",
        )
        if command.get("structured_output") is True:
            parser.add_argument("--format", choices=("text", "json"), default="text")
    if isinstance(command.get("browser"), dict):
        parser.add_argument(
            "--no-open",
            dest="_terminal_no_open",
            action="store_true",
            help="print the browser URL without opening it",
        )
    if command.get("json_output") is True:
        parser.add_argument(
            "--json",
            dest="_terminal_json",
            action="store_true",
            help="print each result as one JSON line, for a program",
        )
    dialog = command.get("dialog")
    inputs = (
        dialog.get("inputs")
        if isinstance(dialog, dict) and dialog.get("kind") == "form"
        else []
    )
    required_sensitive_fields: list[str] = []
    for field in inputs if isinstance(inputs, list) else []:
        if not isinstance(field, dict):
            continue
        name = field.get("name")
        if not isinstance(name, str) or not name:
            continue
        field_type = str(field.get("type") or "string")
        if field_type in {"secret", "password"}:
            if field.get("required") is True:
                required_sensitive_fields.append(name)
            continue
        flag = "--" + name.replace("_", "-")
        kwargs: dict[str, Any] = {
            "dest": name,
            "required": bool(field.get("required", False)),
            "help": str(field.get("description") or field.get("label") or ""),
        }
        if field_type in {"boolean", "checkbox"}:
            kwargs["action"] = "store_true"
        elif field_type == "integer":
            kwargs["type"] = int
        elif field_type == "number":
            kwargs["type"] = float
        elif field_type in {"select", "dropdown"}:
            options = field.get("options")
            kwargs["choices"] = [
                option.get("value") if isinstance(option, dict) else option
                for option in (options or [])
            ]
        else:
            kwargs["type"] = str
        if "default" in field:
            kwargs["default"] = field["default"]
        parser.add_argument(flag, **kwargs)
    parsed = parser.parse_args(argv)
    if required_sensitive_fields:
        parser.error(
            "required sensitive fields must be entered through the interactive "
            "terminal /action flow: " + ", ".join(required_sensitive_fields)
        )
    return {name: value for name, value in vars(parsed).items() if value is not None}


def _map_standalone_command_params(
    command: dict[str, Any],
    dialog_values: dict[str, Any],
    *,
    session: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fixed = command.get("fixed_params")
    params = dict(fixed) if isinstance(fixed, dict) else {}
    mappings = command.get("param_map")
    if not isinstance(mappings, dict):
        return params
    roots: dict[str, Any] = {
        "dialog": dialog_values,
        "context": context or {"ui_context": "cli_command"},
        "form": {},
        "session": session or {},
        "message": {},
    }
    for name, source in mappings.items():
        if (
            not isinstance(name, str)
            or not isinstance(source, str)
            or not source.startswith("$")
            or "." not in source
        ):
            continue
        prefix, _, path = source[1:].partition(".")
        current: Any = roots.get(prefix)
        found = prefix in roots
        for part in [piece for piece in path.split(".") if piece]:
            if not isinstance(current, dict) or part not in current:
                found = False
                break
            current = current[part]
        if found:
            params[name] = current
    return params


def _command_result_path(result: dict[str, Any], path: Any) -> Any:
    if not isinstance(path, str) or not path:
        return None
    current: Any = result
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def _command_browser_applies(
    browser: dict[str, Any],
    result: dict[str, Any],
) -> bool:
    when = browser.get("when")
    if not isinstance(when, dict):
        return True
    return _command_result_path(result, when.get("result_path")) == when.get("equals")


def _run_standalone_command_element(
    app: Any,
    command: dict[str, Any],
    params: dict[str, Any],
    *,
    session: dict[str, Any] | None = None,
    output: TextIO | None = None,
) -> None:
    if command.get("disabled") is True:
        reason = command.get("disabled_reason") or command.get("description")
        raise RuntimeError(
            "command is disabled"
            + (f": {reason}" if isinstance(reason, str) and reason else "")
        )
    params = dict(params)
    no_open = bool(params.pop("_terminal_no_open", False))
    json_output = bool(params.pop("_terminal_json", False))
    context = {"ui_context": "cli_command"}
    structured = session is not None and command.get("structured_output") is True
    output_format = params.pop("format", "text") if structured else "text"
    if session is not None:
        if params.pop("session") != session["session_id"]:
            raise ValueError("Session changed during command resolution")
        context["session_id"] = session["session_id"]
    action_params = (
        params
        if command.get("legacy") is True
        else _map_standalone_command_params(
            command, params, session=session, context=context
        )
    )
    if (
        session is not None
        and action_params.get("session_id", session["session_id"])
        != session["session_id"]
    ):
        raise ValueError("Command cannot target a different session")
    render = partial(
        _render_command_result, json_output=json_output, output=output
    )
    executed = app.execute_action_with_metadata(
        command["plugin"],
        command["action_id"],
        action_params,
        action_owner=command.get("action_owner"),
        context=context,
    )
    result = executed.result
    if structured:
        if output_format == "json":
            print(json.dumps(result["data"], ensure_ascii=False), file=output)
        else:
            body = result["display"]["body"]
            print(body, end="" if body.endswith("\n") else "\n", file=output)
        return
    render(result)
    browser = command.get("browser")
    if (
        not no_open
        and isinstance(browser, dict)
        and browser.get("auto_open_local") is True
        and _command_browser_applies(browser, result)
        and is_local_interactive_output()
    ):
        display = result.get("display")
        actions = display.get("actions") if isinstance(display, dict) else None
        url = next(
            (
                action.get("url")
                for action in (actions or [])
                if isinstance(action, dict)
                and action.get("kind") == "open_url"
                and isinstance(action.get("url"), str)
                and action.get("url")
            ),
            None,
        )
        if isinstance(url, str):
            try:
                webbrowser.open(url)
            except Exception:
                pass
    foreground = command.get("foreground")
    if not isinstance(foreground, dict):
        return

    attempt_id = _command_result_path(
        result,
        foreground.get("attempt_id_path"),
    )
    state_path = foreground.get("state_path")
    pending = set(foreground.get("pending_states") or ["pending"])
    terminal = set(
        (foreground.get("success_states") or [])
        + (foreground.get("failure_states") or [])
        + (foreground.get("cancelled_states") or [])
        + (foreground.get("expired_states") or [])
    )
    interval = foreground.get("poll_interval_seconds", 0.5)
    if not isinstance(interval, (int, float)) or interval <= 0:
        interval = 0.5
    interval = min(float(interval), 5.0)
    state = _command_result_path(result, state_path)
    sensitive_values: list[str] = []
    try:
        while True:
            continuation = foreground.get("continuation")
            continuation_states = (
                set(continuation.get("states") or [])
                if isinstance(continuation, dict)
                else set()
            )
            if isinstance(continuation, dict) and state in continuation_states:
                if not sys.stdin.isatty():
                    raise RuntimeError(
                        "foreground command continuation requires an interactive terminal"
                    )
                secret_value = getpass.getpass(
                    f"{continuation.get('prompt') or 'Secret value'}: "
                )
                sensitive_values.append(secret_value)
                continuation_params = dict(continuation.get("fixed_params") or {})
                attempt_param = continuation.get("attempt_param")
                input_param = continuation.get("input_param")
                if isinstance(attempt_param, str) and attempt_param:
                    continuation_params[attempt_param] = attempt_id
                if isinstance(input_param, str) and input_param:
                    continuation_params[input_param] = secret_value
                try:
                    result = app.execute_action_with_metadata(
                        continuation.get("plugin") or command["plugin"],
                        continuation["action_id"],
                        continuation_params,
                        context=context,
                        action_owner=(
                            continuation.get("action_owner")
                            or command.get("action_owner")
                        ),
                    ).result
                except Exception as exc:
                    message = _redact_command_text(str(exc), sensitive_values)
                    if message != str(exc):
                        raise RuntimeError(message) from None
                    raise
                render(result)
                state = _command_result_path(result, state_path)
                continue
            if state not in pending:
                break
            time.sleep(interval)
            status = foreground.get("status")
            if not isinstance(status, dict):
                raise RuntimeError("foreground command is missing status action")
            step_params = dict(status.get("fixed_params") or {})
            attempt_param = status.get("attempt_param")
            if isinstance(attempt_param, str) and attempt_param:
                step_params[attempt_param] = attempt_id
            result = app.execute_action_with_metadata(
                status.get("plugin") or command["plugin"],
                status["action_id"],
                step_params,
                context=context,
                action_owner=status.get("action_owner") or command.get("action_owner"),
            ).result
            next_state = _command_result_path(result, state_path)
            if next_state != state or next_state in terminal:
                render(result)
            state = next_state
    except KeyboardInterrupt as exc:
        cancel = foreground.get("cancel")
        if isinstance(cancel, dict):
            cancel_params = dict(cancel.get("fixed_params") or {})
            attempt_param = cancel.get("attempt_param")
            if isinstance(attempt_param, str) and attempt_param:
                cancel_params[attempt_param] = attempt_id
            cancel_result = app.execute_action_with_metadata(
                cancel.get("plugin") or command["plugin"],
                cancel["action_id"],
                cancel_params,
                context=context,
                action_owner=cancel.get("action_owner") or command.get("action_owner"),
            ).result
            render(cancel_result)
        raise SystemExit(130) from exc
    if terminal and state not in terminal:
        raise RuntimeError(f"foreground command returned undeclared state {state!r}")


def _run_builtin_bundle_command(
    args: argparse.Namespace,
    runtime_layout: RuntimeLayout,
    parser: argparse.ArgumentParser,
) -> None:
    bundle_parser = argparse.ArgumentParser(
        prog=f"{Path(sys.argv[0]).name} bundle",
        description="Build an optimized config-specific Crystal Lattice bundle.",
    )
    bundle_parser.add_argument(
        "--config",
        type=str,
        default=args.config,
        required=args.config is None,
        help="config file used to select preinstalled plugins",
    )
    bundle_parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="directory where the optimized bundle archive is written",
    )
    bundle_parser.add_argument(
        "--version",
        type=str,
        default=None,
        help="override version used in artifact names",
    )
    bundle_parser.add_argument(
        "--no-archive",
        action="store_true",
        help="build the optimized bundle directory but do not create an archive",
    )

    bundle_args = bundle_parser.parse_args(list(args.command_args or []))
    bundle_script = runtime_layout.bundle_script
    if runtime_layout.layout != "python-runtime" or bundle_script is None:
        parser.error(
            "the bundle command is only supported from the full bundled-Python "
            "Crystal Lattice package"
        )
    if not bundle_script.is_file():
        parser.error(f"bundle builder script is missing: {bundle_script}")

    config_path = Path(bundle_args.config).expanduser().resolve()
    if not config_path.is_file():
        parser.error(f"bundle config does not exist: {config_path}")

    command = [
        sys.executable,
        str(bundle_script),
        "--config",
        str(config_path),
    ]
    if bundle_args.output:
        command.extend(["--output", str(Path(bundle_args.output).expanduser())])
    if bundle_args.version:
        command.extend(["--version", bundle_args.version])
    if bundle_args.no_archive:
        command.append("--no-archive")

    env = os.environ.copy()
    runtime_root = runtime_layout.manifest_dir.parent.parent.parent
    python_paths = [
        runtime_root / "core" / "python",
        runtime_root / "application" / "python",
    ]
    existing_pythonpath = env.get("PYTHONPATH")
    values = [*(str(path) for path in python_paths)]
    if existing_pythonpath:
        values.append(existing_pythonpath)
    env["PYTHONPATH"] = os.pathsep.join(values)
    try:
        subprocess.run(command, cwd=str(bundle_script.parents[1]), env=env, check=True)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from exc


def _resolve_config_and_session_paths(
    args: argparse.Namespace,
    runtime_layout: RuntimeLayout,
    parser: argparse.ArgumentParser,
) -> tuple[Path, Path]:
    default_local_config = runtime_layout.user_path("local_config")
    default_home_config = runtime_layout.user_path("home_config")
    default_config = runtime_layout.user_path("default_config")
    default_session_root = runtime_layout.user_path("default_sessions_dir")

    if args.config_local:
        config_path = default_local_config
        if not config_path.is_file():
            try:
                config_path = _ensure_default_config(config_path, runtime_layout)
            except Exception as exc:  # pragma: no cover - defensive
                parser.error(f"Could not create default config at {config_path}: {exc}")
    elif args.config is not None:
        config_path = Path(args.config).expanduser()
        if not config_path.is_file():
            try:
                config_path = _ensure_default_config(config_path, runtime_layout)
            except Exception as exc:  # pragma: no cover - defensive
                parser.error(f"Could not create default config at {config_path}: {exc}")
    else:
        if default_local_config.is_file():
            config_path = default_local_config
        elif default_home_config.is_file():
            config_path = default_home_config
        else:
            try:
                config_path = _ensure_default_config(default_config, runtime_layout)
            except Exception as exc:  # pragma: no cover - defensive
                parser.error(
                    f"Could not create default config at {default_config}: {exc}"
                )

    session_root = (
        Path(args.sessions_dir).expanduser()
        if args.sessions_dir is not None
        else default_session_root
    )

    try:
        session_root.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        parser.error(f"Could not create sessions directory {session_root}: {exc}")

    crystal_from_config = (
        config_path.parent if config_path.parent.name == ".crystal" else None
    )
    crystal_from_sessions = (
        session_root
        if session_root.name == ".crystal"
        else session_root.parent if session_root.parent.name == ".crystal" else None
    )
    for crystal_dir in (crystal_from_config, crystal_from_sessions):
        if crystal_dir is not None:
            _ensure_crystal_gitignore(crystal_dir)

    return config_path.resolve(), session_root.resolve()


_LOCAL_HEADLESS_COMMANDS = frozenset(
    {
        "agents",
        "models",
        "run",
        "inspect",
        "history",
        "sessions",
        "messages",
        "snapshots",
    }
)
_MAX_RUN_SETTING_ASSIGNMENTS = 64
_MAX_RUN_SETTING_ASSIGNMENT_CHARS = 4096


def _command_parser(name: str, description: str) -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        prog=f"crystal-lattice {name}",
        description=description,
    )


def _render_progress_to_stderr(progress: Any) -> None:
    suffix = ""
    if progress.kind == "request_started":
        suffix = f" (session={progress.session_id}, request={progress.request_id})"
    print(f"[{progress.kind}] {progress.message}{suffix}", file=sys.stderr, flush=True)


def _render_progress_jsonl_to_stderr(progress: Any) -> None:
    print(
        json.dumps(
            progress.to_dict(),
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        file=sys.stderr,
        flush=True,
    )


def _run_agents_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser("agents", "List configured agents")
    command_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
    )
    command_parser.add_argument(
        "--details",
        action="store_true",
        help="include safe effective defaults and configurable fields",
    )
    parsed = command_parser.parse_args(command_args)

    from .local_runtime import open_runtime

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                agents = runtime.list_agents()
                descriptors = runtime.list_agent_descriptors() if parsed.details else ()
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    if parsed.format == "json":
        payload: dict[str, Any] = {"agents": list(agents)}
        if parsed.details:
            payload["agent_descriptors"] = list(descriptors)
        print(json.dumps(payload, ensure_ascii=False))
        return
    if parsed.details:
        for descriptor in descriptors:
            settings = descriptor.get("effective_settings")
            settings = settings if isinstance(settings, dict) else {}
            print(
                "\t".join(
                    (
                        str(descriptor.get("id") or ""),
                        str(descriptor.get("provider_route") or ""),
                        str(settings.get("model") or ""),
                        str(settings.get("reasoning_effort") or ""),
                    )
                )
            )
        return
    for agent_id in agents:
        print(agent_id)


def _run_models_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser("models", "Discover models for a configured agent")
    command_parser.add_argument("--agent", required=True)
    command_parser.add_argument("--format", choices=["text", "json"], default="text")
    parsed = command_parser.parse_args(command_args)

    from .local_runtime import open_runtime

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                models = runtime.list_models(agent_id=parsed.agent)
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    if parsed.format == "json":
        print(
            json.dumps(
                {"agent_id": parsed.agent, "models": list(models)},
                ensure_ascii=False,
            )
        )
        return
    for model in models:
        print(
            "\t".join(
                str(model.get(key) or "")
                .replace("\t", " ")
                .replace("\r", " ")
                .replace("\n", " ")
                for key in ("id", "name", "description")
            )
        )


def _read_run_prompt(
    parsed: argparse.Namespace,
    command_parser: argparse.ArgumentParser,
) -> str:
    if parsed.prompt is not None:
        prompt = parsed.prompt
    elif parsed.prompt_file is not None:
        try:
            prompt = Path(parsed.prompt_file).expanduser().read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            command_parser.error(f"could not read prompt file: {exc}")
    else:
        try:
            prompt = sys.stdin.read()
        except (OSError, UnicodeError) as exc:
            command_parser.error(f"could not read prompt from stdin: {exc}")
    if not isinstance(prompt, str) or not prompt.strip():
        command_parser.error("prompt must not be empty")
    return prompt


def _parse_run_setting_assignments(
    assignments: list[str],
    command_parser: argparse.ArgumentParser,
) -> dict[str, Any]:
    if len(assignments) > _MAX_RUN_SETTING_ASSIGNMENTS:
        command_parser.error(
            f"--set may be repeated at most {_MAX_RUN_SETTING_ASSIGNMENTS} times"
        )

    overrides: dict[str, Any] = {}
    for assignment in assignments:
        if len(assignment) > _MAX_RUN_SETTING_ASSIGNMENT_CHARS:
            command_parser.error(
                "--set assignment exceeds "
                f"{_MAX_RUN_SETTING_ASSIGNMENT_CHARS} characters"
            )
        if "=" not in assignment:
            command_parser.error("--set must use KEY=VALUE")
        key, raw_value = assignment.split("=", 1)
        key = key.strip()
        if not key:
            command_parser.error("--set key must not be empty")
        if any(character.isspace() for character in key):
            command_parser.error("--set key must not contain whitespace")
        try:
            value = json.loads(raw_value)
        except json.JSONDecodeError:
            value = raw_value
        overrides[key] = value
    return overrides


def _instruction_append_arguments(command_parser: argparse.ArgumentParser) -> None:
    source = command_parser.add_mutually_exclusive_group()
    source.add_argument(
        "--instructions-append", help="append literal instructions for this run"
    )
    source.add_argument(
        "--instructions-append-file", help="read appended instructions from UTF-8 text"
    )


def _read_instruction_append(
    parsed: argparse.Namespace, command_parser: argparse.ArgumentParser
) -> str | None:
    value = parsed.instructions_append
    if parsed.instructions_append_file is not None:
        try:
            value = Path(parsed.instructions_append_file).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            command_parser.error(str(exc))
    if value is not None and not value.strip():
        command_parser.error("appended instructions must be non-empty")
    return value


def _run_inspect_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser(
        "inspect", "Inspect effective settings and instructions without inference"
    )
    target = command_parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--agent")
    target.add_argument("--session")
    command_parser.add_argument(
        "--set", action="append", default=[], metavar="KEY=VALUE"
    )
    command_parser.add_argument("--format", choices=["text", "json"], default="text")
    command_parser.add_argument(
        "--instructions", action="store_true", help="include full instructions"
    )
    command_parser.add_argument(
        "--output", help="write full instructions to a UTF-8 file"
    )
    _instruction_append_arguments(command_parser)
    parsed = command_parser.parse_args(command_args)
    overrides = _parse_run_setting_assignments(parsed.set, command_parser)
    appended = _read_instruction_append(parsed, command_parser)
    from .local_runtime import open_runtime

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                inspection = runtime.inspect_run(
                    agent_id=parsed.agent,
                    session_id=parsed.session,
                    overrides=overrides,
                    instructions_append=appended,
                )
        if parsed.output is not None:
            Path(parsed.output).write_text(inspection.instructions, encoding="utf-8")
    except (OSError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
    if parsed.format == "text" and parsed.instructions:
        print(inspection.instructions)
    elif parsed.format == "text":
        summary = inspection.to_dict()
        print(f"Agent: {inspection.agent_id}")
        print(f"Model: {inspection.model or 'Unavailable'}")
        print(
            f"Reasoning settings: {json.dumps(inspection.reasoning_settings, ensure_ascii=False)}"
        )
        print(f"Instructions: {summary['instructions_length']} characters")
        print(f"SHA-256: {summary['instructions_sha256']}")
    else:
        print(
            json.dumps(
                inspection.to_dict(include_instructions=parsed.instructions),
                ensure_ascii=False,
            )
        )


def _run_agent_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser(
        "run",
        "Run a configured agent task or continue a persisted session",
    )
    target = command_parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--agent")
    target.add_argument("--session")
    prompt_source = command_parser.add_mutually_exclusive_group(required=True)
    prompt_source.add_argument("--prompt")
    prompt_source.add_argument("--prompt-file")
    prompt_source.add_argument("--stdin", action="store_true")
    prompt_source.add_argument(
        "--resend",
        action="store_true",
        help=(
            "retry the current persisted session history without appending "
            "another user message"
        ),
    )
    command_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
    )
    command_parser.add_argument("--timeout", type=float, default=None)
    command_parser.add_argument("--no-progress", action="store_true")
    _instruction_append_arguments(command_parser)
    command_parser.add_argument(
        "--progress-format",
        choices=["text", "jsonl"],
        default="text",
        help="render bounded progress as human text or JSON Lines on stderr",
    )
    command_parser.add_argument(
        "--full-result",
        action="store_true",
        help="emit the complete legacy JSON result instead of compact JSON",
    )
    command_parser.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help=(
            "apply one request-scoped setting; JSON values are decoded and "
            "other values remain strings"
        ),
    )
    command_parser.add_argument(
        "--ephemeral",
        action="store_true",
        help="run without retaining a session; follow-ups are unavailable",
    )
    parsed = command_parser.parse_args(command_args)
    if parsed.ephemeral and parsed.session is not None:
        command_parser.error("--ephemeral cannot be combined with --session")
    if parsed.full_result and parsed.format != "json":
        command_parser.error("--full-result requires --format json")
    if parsed.resend and parsed.session is None:
        command_parser.error("--resend requires --session")
    if parsed.resend and parsed.ephemeral:
        command_parser.error("--resend cannot be combined with --ephemeral")
    prompt = None if parsed.resend else _read_run_prompt(parsed, command_parser)
    overrides = _parse_run_setting_assignments(parsed.set, command_parser)
    appended = _read_instruction_append(parsed, command_parser)

    from .local_runtime import open_runtime

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                progress = (
                    None
                    if parsed.no_progress
                    else (
                        _render_progress_jsonl_to_stderr
                        if parsed.progress_format == "jsonl"
                        else _render_progress_to_stderr
                    )
                )
                if parsed.resend:
                    assert parsed.session is not None
                    result = runtime.resend(
                        parsed.session,
                        overrides=overrides,
                        instructions_append=appended,
                        timeout=parsed.timeout,
                        on_progress=progress,
                    )
                else:
                    assert prompt is not None
                    result = runtime.run(
                        prompt,
                        agent_id=parsed.agent,
                        session_id=parsed.session,
                        overrides=overrides,
                        instructions_append=appended,
                        timeout=parsed.timeout,
                        on_progress=progress,
                        persistence=("ephemeral" if parsed.ephemeral else "persisted"),
                    )
    except KeyboardInterrupt as exc:
        print("Agent request interrupted", file=sys.stderr)
        raise SystemExit(130) from exc
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    if parsed.format == "json":
        payload = result.to_dict() if parsed.full_result else result.to_compact_dict()
        print(json.dumps(payload, ensure_ascii=False))
    else:
        if result.output_text:
            print(result.output_text)
        if result.persistence == "persisted":
            print(
                f"[session] {result.session_id} (request={result.request_id})",
                file=sys.stderr,
            )
        else:
            print(
                f"[request] {result.request_id} (ephemeral)",
                file=sys.stderr,
            )

    if result.status == "succeeded":
        return
    if result.error is not None:
        print(result.error.message, file=sys.stderr)
        if result.error.category == "timeout":
            raise SystemExit(124)
    raise SystemExit(1)


def _render_compact_history_text(history: Any) -> None:
    for message in history.messages:
        flags: list[str] = []
        if message.content_truncated:
            flags.append("truncated")
        if message.content_omitted:
            flags.append("content omitted")
        suffix = f" [{' | '.join(flags)}]" if flags else ""
        print(f"[{message.index}] {message.role}: {message.content}{suffix}")
    if history.omitted_message_count:
        print(
            f"[history] {history.omitted_message_count} earlier selected "
            "message(s) omitted",
            file=sys.stderr,
        )


def _session_read_source_arguments(command_parser: argparse.ArgumentParser) -> None:
    source = command_parser.add_mutually_exclusive_group()
    source.add_argument(
        "--live",
        action="store_true",
        help="read the live session even when a snapshot is selected",
    )
    source.add_argument(
        "--snapshot",
        metavar="SNAPSHOT_ID",
        help="read one snapshot without selecting it",
    )


def _resolved_cli_read_source(
    parsed: argparse.Namespace,
) -> tuple[Literal["selected", "live", "snapshot"], str | None]:
    if parsed.live:
        return "live", None
    if parsed.snapshot is not None:
        return "snapshot", parsed.snapshot
    return "selected", None


def _render_read_view_to_stderr(view: Any) -> None:
    if not isinstance(view, dict):
        return
    kind = str(view.get("kind") or "unknown")
    snapshot_id = view.get("snapshot_id")
    suffix = (
        f" snapshot={snapshot_id}"
        if isinstance(snapshot_id, str) and snapshot_id
        else ""
    )
    readonly = " readonly" if view.get("readonly") is True else ""
    print(f"[view] {kind}{suffix}{readonly}", file=sys.stderr)


def _run_history_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser(
        "history",
        "Inspect compact session history or one canonical message",
    )
    command_parser.add_argument("--session", required=True)
    command_parser.add_argument("--index", type=int)
    command_parser.add_argument("--start", type=int)
    command_parser.add_argument("--end", type=int)
    command_parser.add_argument(
        "--role",
        action="append",
        choices=["system", "user", "assistant", "tool"],
    )
    command_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
    )
    _session_read_source_arguments(command_parser)
    parsed = command_parser.parse_args(command_args)
    if parsed.index is not None and (
        parsed.start is not None or parsed.end is not None or parsed.role is not None
    ):
        command_parser.error("--index cannot be combined with range or role options")

    from .local_runtime import open_runtime

    source, snapshot_id = _resolved_cli_read_source(parsed)

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                if parsed.index is not None:
                    full_message = runtime.get_message(
                        parsed.session,
                        parsed.index,
                        source=source,
                        snapshot_id=snapshot_id,
                    )
                    history = None
                else:
                    full_message = None
                    history = runtime.history(
                        parsed.session,
                        start=parsed.start,
                        end=parsed.end,
                        roles=parsed.role,
                        source=source,
                        snapshot_id=snapshot_id,
                    )
    except (FileNotFoundError, IndexError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    if full_message is not None:
        if parsed.format == "json":
            print(json.dumps(full_message, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(full_message, ensure_ascii=False, indent=2))
        return

    assert history is not None
    if parsed.format == "json":
        print(json.dumps(history.to_dict(), ensure_ascii=False, indent=2))
    else:
        _render_compact_history_text(history)
        _render_read_view_to_stderr(
            history.view.to_dict() if history.view is not None else None
        )


def _query_projection_arguments(command_parser: argparse.ArgumentParser) -> None:
    command_parser.add_argument(
        "--include",
        action="append",
        metavar="JSONPATH",
        help="retain JSONPath matches and their structural ancestors",
    )
    command_parser.add_argument(
        "--exclude",
        action="append",
        metavar="JSONPATH",
        help="remove JSONPath matches after inclusion",
    )
    command_parser.add_argument(
        "--format",
        choices=["text", "json", "tsv", "csv"],
        default="text",
    )


def _coerce_cli_session_filters(
    runtime: Any,
    assignments: list[str],
    command_parser: argparse.ArgumentParser,
) -> dict[str, object]:
    from .session_query import coerce_session_filter_assignments

    try:
        return coerce_session_filter_assignments(
            runtime.application,
            assignments,
        )
    except ValueError as exc:
        command_parser.error(str(exc))
    raise AssertionError("argparse error must exit")


def _run_sessions_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser(
        "sessions",
        "List plugin-filtered session summaries",
    )
    command_parser.add_argument(
        "--filter",
        action="append",
        default=[],
        metavar="ID=VALUE",
        help="apply a filter declared by an active application plugin",
    )
    command_parser.add_argument(
        "--no-filter-defaults",
        action="store_true",
        help="ignore plugin-declared filter defaults",
    )
    command_parser.add_argument("--limit", type=int)
    command_parser.add_argument(
        "--session",
        help="return one exact session summary without collection filters",
    )
    _query_projection_arguments(command_parser)
    parsed = command_parser.parse_args(command_args)
    if parsed.session is not None and (
        parsed.filter
        or parsed.no_filter_defaults
        or parsed.limit is not None
        or parsed.include is not None
        or parsed.exclude is not None
    ):
        command_parser.error(
            "--session cannot be combined with filters, limits, or projection"
        )

    from .local_runtime import open_runtime
    from .query_rendering import render_sessions_document

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                if parsed.session is not None:
                    summary = runtime.get_session_summary(parsed.session)
                    document = {"session": summary}
                else:
                    filter_values = _coerce_cli_session_filters(
                        runtime,
                        parsed.filter,
                        command_parser,
                    )
                    document = runtime.list_sessions(
                        filter_values=filter_values,
                        apply_filter_defaults=not parsed.no_filter_defaults,
                        limit=parsed.limit,
                        include=parsed.include,
                        exclude=parsed.exclude,
                    )
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    try:
        rendering_document = (
            {"sessions": [document["session"]]}
            if parsed.session is not None and parsed.format != "json"
            else document
        )
        rendered = render_sessions_document(rendering_document, parsed.format)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
    print(rendered, end="")


def _run_messages_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser(
        "messages",
        "List one canonical session message range",
    )
    command_parser.add_argument("--session", required=True)
    command_parser.add_argument("--start", type=int)
    command_parser.add_argument("--end", type=int)
    _session_read_source_arguments(command_parser)
    _query_projection_arguments(command_parser)
    parsed = command_parser.parse_args(command_args)

    from .local_runtime import open_runtime
    from .query_rendering import render_messages_document

    source, snapshot_id = _resolved_cli_read_source(parsed)

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                document = runtime.list_messages(
                    parsed.session,
                    start=parsed.start,
                    end=parsed.end,
                    include=parsed.include,
                    exclude=parsed.exclude,
                    source=source,
                    snapshot_id=snapshot_id,
                )
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    try:
        rendered = render_messages_document(
            document,
            parsed.format,
            session_id=parsed.session,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
    print(rendered, end="")
    if parsed.format != "json" and isinstance(document, dict):
        _render_read_view_to_stderr(document.get("view"))


def _run_snapshots_command(
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    command_parser = _command_parser(
        "snapshots",
        "List read-only snapshots for one session",
    )
    command_parser.add_argument("--session", required=True)
    command_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
    )
    parsed = command_parser.parse_args(command_args)

    from .local_runtime import open_runtime

    try:
        with redirect_stdout(sys.stderr):
            with open_runtime(
                config_path=config_path,
                session_root=session_root,
                runtime_layout=runtime_layout,
                env_overrides=env_overrides,
            ) as runtime:
                inventory = runtime.list_snapshots(parsed.session)
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    if parsed.format == "json":
        print(json.dumps(inventory.to_dict(), ensure_ascii=False, indent=2))
        return
    for snapshot in inventory.snapshots:
        selected = "*" if snapshot.selected else "-"
        print(
            "\t".join(
                (
                    selected,
                    snapshot.snapshot_id,
                    snapshot.created_at,
                    str(snapshot.message_count),
                    " ".join(snapshot.reason.split()),
                )
            )
        )


def _run_session_plugin_command(
    command: str,
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    """Resolve an advertised command using the selected session's plugin set."""
    from agent_app.command_ui import match_command_path
    from .local_runtime import open_runtime

    selector = argparse.ArgumentParser(
        prog=f"crystal-lattice {command}", add_help=False, allow_abbrev=False
    )
    selector.add_argument("--session", required=True, action="append", metavar="ID")
    target, _ = selector.parse_known_args(command_args)
    if len(target.session) != 1:
        selector.error("Specify --session exactly once")
    session_id = target.session[0]
    output = sys.stdout
    try:
        with redirect_stdout(sys.stderr), open_runtime(
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        ) as runtime:
            app = runtime.application
            loaded = app.load_session(session_id)
            if loaded is None:
                selector.error(f"Session {session_id!r} not found")
            commands = app.get_session_command_ui_elements_for_session(
                *loaded,
                "cli_command",
                reserved_paths=[
                    (name,) for name in sorted({*_LOCAL_HEADLESS_COMMANDS, "bundle"})
                ],
            )
            element, argv = match_command_path(commands, [command, *command_args])
            if element is None or element.get("scope") != "session":
                selector.error(
                    f"Command {command!r} is unavailable for session {session_id!r}"
                )
            with redirect_stdout(output):
                params = _parse_command_ui_args(element, {}, argv)
            # Keep diagnostics off stdout for machine-readable results.
            with redirect_stdout(
                sys.stderr if element.get("structured_output") else output
            ):
                _run_standalone_command_element(
                    app, element, params, session=loaded[2].to_dict(), output=output
                )
    except (FileNotFoundError, KeyError, RuntimeError, ValueError) as exc:
        selector.error(str(exc))
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc


def _run_local_headless_command(
    command: str,
    command_args: list[str],
    *,
    config_path: Path,
    session_root: Path,
    runtime_layout: RuntimeLayout,
    env_overrides: dict[str, str],
) -> None:
    if command == "inspect":
        _run_inspect_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "agents":
        _run_agents_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "run":
        _run_agent_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "models":
        _run_models_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "history":
        _run_history_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "sessions":
        _run_sessions_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "messages":
        _run_messages_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    if command == "snapshots":
        _run_snapshots_command(
            command_args,
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return
    raise ValueError(f"Unknown local headless command: {command}")


def _start_supervisor_watchdog() -> None:
    """Exit the server when the ``service run`` supervisor that started it is gone.

    Started only when the server runs under a supervisor (the supervisor sets
    the pid in the environment). Without this, a supervisor that is killed
    without cleaning up (``schtasks /end`` on Windows terminates only the
    action process) leaves the server running as an orphan.
    """
    raw_pid = os.environ.get(SUPERVISOR_PID_ENV)
    if not raw_pid or not raw_pid.isdigit():
        return
    supervisor_pid = int(raw_pid)
    from .service.status import pid_alive

    def watch() -> None:
        while True:
            time.sleep(2.0)
            if not pid_alive(supervisor_pid):
                # Nothing left to serve for: leave immediately, without
                # waiting for in-flight work the supervisor no longer tracks.
                os._exit(0)

    thread = threading.Thread(
        target=watch, name="agent_terminal_app.service-watchdog", daemon=True
    )
    thread.start()


def _resolve_project_profile(
    args: argparse.Namespace,
    project_dir: Path,
    *,
    user_projects_file: Path | None = None,
) -> ProjectProfile:
    """Resolve the project profile for *project_dir* from the CLI args.

    A configured port that is already in use is reported as a one-line
    error with exit code 2 instead of a traceback.
    """
    # No name is passed: each of automatic discovery and the bridge takes
    # its name from its own flag, otherwise from the profile, so that one
    # flag never names both.
    try:
        return resolve_project_profile(
            project_dir,
            cli_port=args.port,
            cli_bridge_server_id=args.bridge_server_id,
            cli_bridge_url=args.bridge_url,
            user_projects_file=user_projects_file,
        )
    except ProjectPortUnavailableError as exc:
        print(f"[crystal-lattice] {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


def _start_web_app(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
    host: str,
    port: int,
) -> None:
    """Serve the Web app when ``--web`` is given, and open it unless told not to."""
    launch = webapp.plan_launch(args.web, args.no_open, host, port)
    if launch is None:
        return
    import agent_terminal_app.server as server_mod  # type: ignore[import-not-found]

    try:
        server_mod.enable_web()
    except webapp.WebBundleError as exc:
        parser.error(str(exc))
    if launch.open_browser:
        print(
            f"[crystal-lattice] Web app: {launch.url} "
            "(opening in the browser; --no-open skips this)",
            flush=True,
        )
        webapp.open_when_ready(launch.url)
    else:
        print(f"[crystal-lattice] Web app: {launch.url}", flush=True)


def main() -> None:  # pragma: no cover - manual execution only
    parser = argparse.ArgumentParser(
        description="Agent Terminal App: FastAPI API + prompt_toolkit console",
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="run the interactive terminal client",
    )
    parser.add_argument(
        "--server",
        action="store_true",
        help="run the API server (default when no flags are given)",
    )
    add_server_arguments(parser)
    parser.add_argument(
        "--cloud-orchestrator-url",
        type=str,
        default=None,
        help=(
            "Cloud orchestrator HTTP base URL. Config files can reference this "
            "as ${env:CLOUD_ORCHESTRATOR_URL}."
        ),
    )
    parser.add_argument(
        "--cloud-orchestrator-token",
        type=str,
        default=None,
        help=(
            "Optional cloud orchestrator bearer token/secret. Config files can "
            "reference this as ${env:CLOUD_ORCHESTRATOR_TOKEN}."
        ),
    )
    parser.add_argument(
        "--cors-origins",
        default=None,
        help=(
            "comma-separated origins that browser pages may call the API server from, "
            'for example "http://127.0.0.1:5173,https://app.crystallattice.dev", or "*" '
            "for any origin; also read from the environment variable "
            f"{CORS_ORIGINS_ENV} when the flag is not given (default: none)"
        ),
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help=(
            "serve the Web app from the server's own origin and open it in the "
            "browser; the page connects to this server by itself "
            "(implies the server)"
        ),
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="do not open the Web app in the browser when --web is given",
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default=None,
        help=(
            "path of the application log, in addition to the console; rotated "
            "by size (default: .crystal/crystal.log in the workspace)"
        ),
    )
    parser.add_argument(
        "--no-log-file",
        action="store_true",
        help="write no application log; the console keeps showing warnings and errors",
    )
    parser.add_argument(
        "--no-tty",
        action="store_true",
        help=(
            "run --console in non-interactive mode using pipe input and dummy "
            "output (no TTY required). The full console code path runs (session "
            "creation, event polling); SIGTERM exits cleanly. Useful for CI "
            "and subprocess tests."
        ),
    )
    parser.add_argument(
        "--fastapi-log-file",
        type=str,
        default=None,
        help=(
            "optional path to a FastAPI/uvicorn log file. When provided, uvicorn "
            "and FastAPI logs are routed to this file (instead of stdout), which "
            "is useful when running --server and --console together."
        ),
    )
    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=None,
        help=(
            "log level for the console: application and core logs "
            "(default: WARNING; set by the LOG_LEVEL environment variable). "
            "A level below the log file's default lowers that too."
        ),
    )
    parser.add_argument(
        "--log-file-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=None,
        help=(
            "log level for the log file (default: INFO; set by the "
            "LOG_FILE_LEVEL environment variable)"
        ),
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="path to JSON config file (default search: ./.crystal/config.json, then ~/.crystal/config.json)",
    )
    parser.add_argument(
        "--config-local",
        action="store_true",
        help="force use of local ./.crystal/config.json, creating a default if missing",
    )
    parser.add_argument(
        "--sessions-dir",
        type=str,
        default=None,
        help="directory for session files (default: ./.crystal/sessions)",
    )
    parser.add_argument(
        "--app-name",
        type=str,
        default="crystal-lattice",
        help="optional name to set as the terminal title",
    )
    parser.add_argument(
        "--runtime-layout-json",
        action="store_true",
        help="print resolved Crystal Lattice runtime layout paths as JSON and exit",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"crystal-lattice {_cli_version()}",
        help="print the version of the command-line tool and exit",
    )

    parser.add_argument(
        "command",
        nargs="?",
        help=(
            "standalone command such as agents, models, run, history, bundle, "
            "service, config, or a configured plugin command (use --session ID "
            "for session commands)"
        ),
    )
    parser.add_argument(
        "command_args",
        nargs=argparse.REMAINDER,
        help=argparse.SUPPRESS,
    )

    args = parser.parse_args()
    runtime_layout = load_runtime_layout()

    if args.command == "bundle":
        _run_builtin_bundle_command(args, runtime_layout, parser)
        return

    if args.command == "version":
        raise SystemExit(_run_version_command(list(args.command_args or []), runtime_layout))

    if args.command == "service":
        if args.console or args.server:
            parser.error(
                "service is a standalone command and cannot be combined "
                "with --console or --server"
            )
        from .service.cli import run_service_command

        raise SystemExit(run_service_command(list(args.command_args or [])))

    if args.command in {"config", "bridge"}:
        if args.console or args.server:
            parser.error(
                f"{args.command} is a standalone command and cannot be combined "
                "with --console or --server"
            )
        if args.command == "config":
            from .cli_config import run_config_command

            raise SystemExit(run_config_command(list(args.command_args or [])))
        from .cli_bridge import run_bridge_command

        raise SystemExit(run_bridge_command(list(args.command_args or [])))

    if args.runtime_layout_json:
        print(json.dumps(runtime_layout.to_resolved_dict(), indent=2, sort_keys=True))
        return

    session_command = any(
        token == "--session" or token.startswith("--session=")
        for token in args.command_args
    )
    if args.command in _LOCAL_HEADLESS_COMMANDS or session_command:
        if args.console or args.server:
            parser.error(
                f"{args.command} is a standalone command and cannot be combined "
                "with --console or --server"
            )
        config_path, session_root = _resolve_config_and_session_paths(
            args,
            runtime_layout,
            parser,
        )
        log_file = _resolve_log_file(args)
        _configure_logging(
            log_file,
            log_level=args.log_level,
            log_file_level=args.log_file_level,
            disable_structlog_colors=False,
            structlog_output_stream=sys.stderr,
        )
        env_overrides = runtime_layout.env_overrides()
        if args.cloud_orchestrator_url:
            env_overrides["CLOUD_ORCHESTRATOR_URL"] = args.cloud_orchestrator_url
        if args.cloud_orchestrator_token:
            env_overrides["CLOUD_ORCHESTRATOR_TOKEN"] = args.cloud_orchestrator_token
        env_overrides = runtime_layout.application_env_overrides(
            config_path=config_path,
            session_root=session_root,
            env_overrides=env_overrides,
        )
        run_command = (
            _run_local_headless_command
            if args.command in _LOCAL_HEADLESS_COMMANDS
            else _run_session_plugin_command
        )
        run_command(
            args.command,
            list(args.command_args or []),
            config_path=config_path,
            session_root=session_root,
            runtime_layout=runtime_layout,
            env_overrides=env_overrides,
        )
        return

    run_server = args.server or not args.console
    run_console = args.console
    if args.web:
        # The Web app is served by the server; with --console both run.
        run_server = True

    # --- Resolve project profile (port, name, bridge-server-id, bridge-url) ---
    profile = _resolve_project_profile(args, Path.cwd())

    # --- Resolve effective host and port ---
    effective_host = _resolve_effective_host(args)
    effective_port = profile.port

    # --- Resolve log file ---
    log_file = _resolve_log_file(args)
    fastapi_log_file = _resolve_fastapi_log_file(args, log_file)

    # Configure logging before importing application modules so that
    # any module-level loggers created during import respect the
    # selected level (CLI or environment).
    # A command that prints JSON lines keeps stdout for them: the console
    # log goes to stderr, as it does for a person at a terminal.
    command_json = isinstance(args.command, str) and "--json" in (args.command_args or [])
    _configure_logging(
        log_file,
        log_level=args.log_level,
        log_file_level=args.log_file_level,
        disable_structlog_colors=False,
        structlog_output_stream=sys.stderr if command_json else None,
    )
    _configure_fastapi_logging(fastapi_log_file)

    # What the server is doing before it answers: written for ``service
    # status`` when it runs under a supervisor, and shown as one line per
    # plugin when a person is looking at a terminal. The application log
    # receives the same events from the plugin manager.
    from .startup_phase import (
        StartupProgress,
        console_for_progress,
        recorder_from_environment,
    )

    startup_progress = StartupProgress(
        recorder=recorder_from_environment(), console=console_for_progress()
    )
    atexit.register(startup_progress.finished)

    if args.app_name:
        _set_terminal_title(args.app_name)

    console_logger: Optional[logging.Logger] = None
    if log_file:
        console_logger = logging.getLogger("agent_terminal_app.console")

    # Delay imports that pull in agent_app / FastAPI wiring until
    # after logging is configured so that their loggers see the
    # correct level.
    from agent_app.application_future import AgentApplication
    from agent_app.command_ui import match_command_path
    from agent_app.application_notifications import (
        SQLiteApplicationNotificationStore,
        resolve_application_notification_store_path,
    )
    from agent_app.application_owner import AgentApplicationOwner, ApplicationControl
    from agent_app.config import load_resolved_config
    from agent_app.events import InMemoryEventStore
    from agent_app.sessions import FilesystemSnapshotSelectionStore
    from .terminal import TerminalApplication, run_terminal

    import agent_terminal_app.server as server_mod  # type: ignore[import-not-found]

    run_api = server_mod.run_api

    env_overrides = runtime_layout.env_overrides()
    if args.cloud_orchestrator_url:
        env_overrides["CLOUD_ORCHESTRATOR_URL"] = args.cloud_orchestrator_url
    if args.cloud_orchestrator_token:
        env_overrides["CLOUD_ORCHESTRATOR_TOKEN"] = args.cloud_orchestrator_token
    config_path, session_root = _resolve_config_and_session_paths(
        args,
        runtime_layout,
        parser,
    )
    env_overrides = runtime_layout.application_env_overrides(
        config_path=config_path,
        session_root=session_root,
        env_overrides=env_overrides,
    )

    config_env = _collect_additional_dotenv_values(config_path)
    resolved_runtime_config, _config_errors, _resolution_env = load_resolved_config(
        config_path,
        config_env=config_env,
        env_overrides=env_overrides,
    )
    application_notification_store_path = resolve_application_notification_store_path(
        config_path,
        resolved_runtime_config,
    )

    def build_application_owner(
        *,
        event_store: InMemoryEventStore,
        snapshot_selection_store: FilesystemSnapshotSelectionStore | None = None,
    ) -> tuple[AgentApplicationOwner, SQLiteApplicationNotificationStore]:
        first_application = True
        owner_epoch = f"owner_{uuid.uuid4().hex}"
        notification_store = SQLiteApplicationNotificationStore(
            application_notification_store_path,
            owner_epoch=owner_epoch,
        )
        application_config = resolved_runtime_config.get("application")
        notification_config = (
            application_config.get("notifications")
            if isinstance(application_config, dict)
            else None
        )
        raw_history_limit = (
            notification_config.get(
                "history_limit",
                notification_config.get("max_items", 500),
            )
            if isinstance(notification_config, dict)
            else 500
        )
        history_limit = (
            raw_history_limit
            if isinstance(raw_history_limit, int)
            and not isinstance(raw_history_limit, bool)
            and raw_history_limit > 0
            else 500
        )
        notification_store.recover_owner_lifetime(
            owner_epoch,
            history_limit=history_limit,
        )

        def factory(control: ApplicationControl) -> AgentApplication:
            nonlocal first_application
            application = AgentApplication(
                str(config_path),
                str(session_root),
                event_store=event_store,
                application_notification_store=notification_store,
                snapshot_selection_store=snapshot_selection_store,
                config_env=_collect_additional_dotenv_values(config_path),
                env_overrides=env_overrides,
                replay_server_settings_on_startup=first_application,
                application_control=control,
                notification_owner_epoch=owner_epoch,
                plugin_progress=startup_progress,
            )
            # The plugins are prepared; the server starts now.
            startup_progress.starting()
            first_application = False
            return application

        try:
            owner = AgentApplicationOwner(
                factory,
                event_store=event_store,
                owner_epoch=owner_epoch,
            )
        except Exception:
            notification_store.close()
            raise
        return owner, notification_store

    # --- Build integration config (after config is resolved) ---
    try:
        bridge_application = parse_bridge_application_settings(resolved_runtime_config)
    except ValueError as exc:
        parser.error(str(exc))
    integration_config = _build_server_integration_config(
        args,
        server_mod=server_mod,
        profile=profile,
        bridge_application=bridge_application,
        effective_host=effective_host,
        effective_port=effective_port,
    )
    server_mod.configure_integrations(integration_config)

    contributed_command = (
        args.command if isinstance(args.command, str) and args.command else ""
    )

    if contributed_command:
        # A program reading JSON lines reads stdout; the notes go to stderr.
        notes = sys.stderr if "--json" in (args.command_args or []) else sys.stdout
        print(f"[agent_terminal_app] Using config: {config_path}", file=notes)
        print(f"[agent_terminal_app] Using sessions dir: {session_root}", file=notes)

        command_app = AgentApplication(
            str(config_path),
            str(session_root),
            config_env=config_env,
            env_overrides=env_overrides,
            plugin_progress=startup_progress,
                )
        try:
            commands = command_app.get_application_command_ui_elements(
                "cli_command",
                reserved_paths=[
                    (name,)
                    for name in sorted(
                        {*_LOCAL_HEADLESS_COMMANDS, "bundle", "service", "config", "bridge"}
                    )
                ],
            )
            command_def, command_argv = match_command_path(
                commands,
                [contributed_command, *list(args.command_args or [])],
            )
            if command_def is None:
                parser.error(
                    f"unknown command: {contributed_command}. For session commands use "
                    f"{contributed_command} --session ID [--help]"
                )

            if args.console or args.server:
                parser.error(
                    f"{' '.join(command_def['path'])} is a standalone command and cannot be combined "
                    "with --console or --server"
                )

            action_id = command_def.get("action_id")
            plugin_id = command_def.get("plugin")
            if not isinstance(action_id, str) or not action_id:
                parser.error(f"command {contributed_command!r} is missing action_id")
            if not isinstance(plugin_id, str) or not plugin_id:
                parser.error(
                    f"command {contributed_command!r} is missing plugin binding"
                )

            action_def = _application_action_map(command_app).get(
                (plugin_id, action_id)
            )
            if action_def is None:
                parser.error(
                    f"command {contributed_command!r} references unknown action {plugin_id}.{action_id}"
                )

            params = _parse_command_ui_args(
                command_def,
                action_def,
                command_argv,
            )
            try:
                _run_standalone_command_element(command_app, command_def, params)
            except Exception as exc:
                if "--json" in command_argv:
                    print(json.dumps({"status": "error", "error": str(exc)}))
                print(str(exc), file=sys.stderr)
                raise SystemExit(1) from exc
            return
        finally:
            command_app.close()

    # --- Consolidated startup summary (server/console modes only) ---
    lan_ip = get_local_ip() if effective_host == "0.0.0.0" else None
    bonjour_name = (
        integration_config.bonjour.service_name
        if integration_config is not None and integration_config.bonjour is not None
        else None
    )
    bridge_url_for_summary = (
        integration_config.bridge.bridge_url
        if integration_config is not None and integration_config.bridge is not None
        else None
    )
    print(
        _format_startup_summary(
            project_name=profile.name,
            config_path=config_path,
            session_root=session_root,
            host=effective_host,
            port=effective_port,
            bonjour_service_name=bonjour_name,
            bridge_url=bridge_url_for_summary,
            lan_ip=lan_ip,
        )
    )

    # Modes:
    # - default (no flags): server only
    # - --console: console only
    # - --console --server: server in background + console in foreground
    if run_console and run_server:
        shared_events = InMemoryEventStore()
        application_owner, application_notification_store = build_application_owner(
            event_store=shared_events,
            snapshot_selection_store=FilesystemSnapshotSelectionStore(
                session_root / ".snapshots"
            ),
        )
        terminal_app = TerminalApplication(
            config_path=str(config_path),
            session_root=str(session_root),
            application_owner=application_owner,
        )

        try:
            import uvicorn  # type: ignore[import-not-found]
        except Exception as exc:  # pragma: no cover - optional dependency
            parser.error(
                f"Uvicorn is required for --server mode but could not be imported: {exc}"
            )

        server_mod.configure_application_owner(application_owner)

        from uvicorn.config import LOGGING_CONFIG  # type: ignore[import-not-found]

        server_mod.enable_cors(_publish_cors_origins(args))
        _start_web_app(args, parser, effective_host, effective_port)
        config = uvicorn.Config(
            "agent_terminal_app.server:app",
            host=effective_host,
            port=effective_port,
            reload=False,
            log_config=None if fastapi_log_file else LOGGING_CONFIG,
        )
        uvicorn_server = uvicorn.Server(config)

        def _run_uvicorn() -> None:
            import asyncio

            asyncio.run(uvicorn_server.serve())

        thread = threading.Thread(
            target=_run_uvicorn, name="agent_terminal_app.uvicorn"
        )
        thread.start()

        try:
            if args.no_tty:
                _run_terminal_headless(terminal_app, console_logger)
            else:
                run_terminal(logger=console_logger, app_instance=terminal_app)
        finally:
            uvicorn_server.should_exit = True
            thread.join()
            terminal_app.close()
            application_owner.close()
            application_notification_store.close()
    elif run_console:
        application_owner, application_notification_store = build_application_owner(
            event_store=InMemoryEventStore(),
        )
        terminal_app = TerminalApplication(
            config_path=str(config_path),
            session_root=str(session_root),
            application_owner=application_owner,
        )
        try:
            if args.no_tty:
                _run_terminal_headless(terminal_app, console_logger)
            else:
                run_terminal(logger=console_logger, app_instance=terminal_app)
        finally:
            terminal_app.close()
            application_owner.close()
            application_notification_store.close()
    else:
        application_owner, application_notification_store = build_application_owner(
            event_store=InMemoryEventStore(),
            snapshot_selection_store=FilesystemSnapshotSelectionStore(
                session_root / ".snapshots"
            ),
        )
        _start_supervisor_watchdog()
        try:
            _publish_cors_origins(args)
            _start_web_app(args, parser, effective_host, effective_port)
            run_api(
                host=effective_host,
                port=effective_port,
                app_owner=application_owner,
                log_config=None if fastapi_log_file else "default",
            )
        finally:
            application_notification_store.close()


if __name__ == "__main__":  # pragma: no cover - manual execution only
    main()
