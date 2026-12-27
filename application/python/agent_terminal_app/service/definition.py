"""Service definition store.

Definitions live under the services root, one directory per service::

    ~/.crystal/services/<name>/definition.json
    ~/.crystal/services/<name>/run.json        (while running)
    ~/.crystal/services/<name>/service.log     (supervisor and server output)

The services root defaults to ``~/.crystal/services`` and can be overridden
with the ``CRYSTAL_SERVICES_DIR`` environment variable, which is how tests
and remote verification harnesses isolate service state.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

SERVICES_DIR_ENV = "CRYSTAL_SERVICES_DIR"
SCHEMA_VERSION = 1
MAX_NAME_LENGTH = 64

_DEFINITION_FILE = "definition.json"
_RUN_STATE_FILE = "run.json"
_LOG_FILE = "service.log"
_STARTUP_RECORD_FILE = "startup.json"
# Written by the server next to the startup record: how it can be reached.
_CONNECTION_RECORD_FILE = "connection.json"

# The log level a service passes to its server as ``LOG_LEVEL``.
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
# The environment variable through which the supervisor tells the server
# where to write what it is doing before it answers.
STARTUP_RECORD_ENV = "CRYSTAL_SERVICE_STARTUP_RECORD"
# The environment variable through which the supervisor names itself to the
# server: the server exits when that process is gone, and names it in the
# records it writes.
SUPERVISOR_PID_ENV = "CRYSTAL_SERVICE_SUPERVISOR_PID"

# Letters, digits, dots and hyphens; must start and end with a letter or digit.
_NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
_NON_SLUG_RUNS = re.compile(r"[^a-z0-9.-]+")


class ServiceDefinitionError(RuntimeError):
    """A service definition is missing, unreadable, or invalid."""


class ServiceNameError(ValueError):
    """A service name is not a valid slug."""


class ServiceNotFoundError(ServiceDefinitionError):
    """No definition exists for the requested service name."""


def services_root() -> Path:
    """Return the directory that holds service directories."""
    override = os.environ.get(SERVICES_DIR_ENV)
    raw = override if override else os.path.join("~", ".crystal", "services")
    return Path(raw).expanduser().absolute()


def slugify_name(raw: str) -> str:
    """Turn a project profile name into a service name slug.

    Lowercase; every run of characters other than letters, digits, ``.``
    and ``-`` becomes ``-``; leading and trailing ``-`` are removed.
    """
    slug = _NON_SLUG_RUNS.sub("-", raw.strip().lower()).strip("-.")
    slug = slug[:MAX_NAME_LENGTH].rstrip("-.")
    return slug if re.search(r"[a-z0-9]", slug) else "project"


def validate_name(name: str) -> str:
    """Return *name* when it is a valid service name, else raise."""
    if (
        not isinstance(name, str)
        or not name
        or len(name) > MAX_NAME_LENGTH
        or not _NAME_RE.match(name)
    ):
        raise ServiceNameError(
            f"Invalid service name {name!r}: use 1-{MAX_NAME_LENGTH} lowercase "
            "letters, digits, dots or hyphens, starting and ending with a letter "
            "or digit."
        )
    return name


def supervisor_command(
    definition: "ServiceDefinition", *, restart_on_failure: bool = False
) -> list[str]:
    """The argument list an OS unit runs: the supervisor for *definition*.

    The services root is passed explicitly because a service manager may
    start the supervisor without the environment of the installing command.
    *restart_on_failure* makes the supervisor restart the server itself and
    is for service managers that do not restart a failed action (Task
    Scheduler); launchd and systemd restart it and leave it off.
    """
    command = [
        *definition.launch_command,
        "service",
        "run",
        "--name",
        definition.name,
        "--services-dir",
        str(service_dir(definition.name).parent),
    ]
    if restart_on_failure:
        command.append("--restart-on-failure")
    return command


def label_for(name: str) -> str:
    """Stable cross-backend identifier derived from the service name."""
    return f"dev.crystallattice.server.{name}"


def service_dir(name: str) -> Path:
    return services_root() / name


def definition_path(name: str) -> Path:
    return service_dir(name) / "definition.json"


def connection_record_path(name: str) -> Path:
    return service_dir(name) / _CONNECTION_RECORD_FILE


def run_state_path(name: str) -> Path:
    return service_dir(name) / _RUN_STATE_FILE


def log_path(name: str) -> Path:
    return service_dir(name) / _LOG_FILE


def startup_record_path(name: str) -> Path:
    return service_dir(name) / _STARTUP_RECORD_FILE


def validate_log_level(value: Any) -> str | None:
    """Return *value* as a log level, or ``None`` for none.

    Raises :class:`ServiceDefinitionError` for anything else.
    """
    if value is None:
        return None
    if isinstance(value, str) and value.strip().upper() in LOG_LEVELS:
        return value.strip().upper()
    raise ServiceDefinitionError(
        f"invalid log level {value!r}; choose one of {', '.join(LOG_LEVELS)} or none"
    )


@dataclass(frozen=True)
class ServiceDefinition:
    """Persisted record of one service."""

    name: str
    project_dir: Path
    launch_command: tuple[str, ...]
    server_args: tuple[str, ...]
    port: int
    backend: str
    created_at: float
    environment: Mapping[str, str] = field(default_factory=dict)
    # The level the server logs at: ``LOG_LEVEL`` in its environment. None
    # leaves the server's default.
    log_level: str | None = None

    @property
    def log_file(self) -> Path:
        return log_path(self.name)

    @property
    def startup_record_file(self) -> Path:
        return startup_record_path(self.name)

    @property
    def run_state_file(self) -> Path:
        return run_state_path(self.name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "name": self.name,
            "project_dir": str(self.project_dir),
            "launch_command": list(self.launch_command),
            "server_args": list(self.server_args),
            "port": self.port,
            "backend": self.backend,
            "created_at": self.created_at,
            "environment": dict(self.environment),
            "log_level": validate_log_level(self.log_level),
        }

    @classmethod
    def from_dict(
        cls, data: Mapping[str, Any], *, name: str | None = None
    ) -> "ServiceDefinition":
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise ServiceDefinitionError(
                f"Unsupported service definition schema version {version!r} "
                f"(expected {SCHEMA_VERSION})"
            )
        stored_name = data.get("name")
        if name is not None and stored_name != name:
            raise ServiceDefinitionError(
                f"Service definition for {name!r} declares name {stored_name!r}"
            )
        project_dir = data.get("project_dir")
        launch_command = data.get("launch_command")
        server_args = data.get("server_args")
        port = data.get("port")
        backend = data.get("backend")
        environment = data.get("environment", {})
        log_level = validate_log_level(data.get("log_level"))
        if not isinstance(stored_name, str) or not stored_name:
            raise ServiceDefinitionError("Service definition is missing a name")
        if not isinstance(project_dir, str) or not project_dir:
            raise ServiceDefinitionError(
                f"Service {stored_name!r} is missing its project directory"
            )
        if (
            not isinstance(launch_command, list)
            or not launch_command
            or not all(isinstance(part, str) and part for part in launch_command)
        ):
            raise ServiceDefinitionError(
                f"Service {stored_name!r} has no launch command"
            )
        if not isinstance(server_args, list) or not all(
            isinstance(part, str) for part in server_args
        ):
            raise ServiceDefinitionError(
                f"Service {stored_name!r} has invalid server arguments"
            )
        if isinstance(port, bool) or not isinstance(port, int) or port <= 0:
            raise ServiceDefinitionError(
                f"Service {stored_name!r} has an invalid port {port!r}"
            )
        if not isinstance(backend, str) or not backend:
            raise ServiceDefinitionError(
                f"Service {stored_name!r} is missing its backend"
            )
        if not isinstance(environment, Mapping) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in environment.items()
        ):
            raise ServiceDefinitionError(
                f"Service {stored_name!r} has an invalid environment"
            )
        return cls(
            name=stored_name,
            project_dir=Path(project_dir),
            launch_command=tuple(launch_command),
            server_args=tuple(server_args),
            port=port,
            backend=backend,
            created_at=float(data.get("created_at", 0.0) or 0.0),
            environment=dict(environment),
            log_level=log_level,
        )


def load_definition(name: str) -> ServiceDefinition:
    """Load the definition for *name*; raise :class:`ServiceNotFoundError`."""
    path = definition_path(name)
    if not path.is_file():
        raise ServiceNotFoundError(
            f"No service named {name!r} is installed (expected {path})."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ServiceDefinitionError(
            f"Could not read service definition {path}: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise ServiceDefinitionError(
            f"Service definition {path} must contain a JSON object"
        )
    return ServiceDefinition.from_dict(data, name=name)


def save_definition(definition: ServiceDefinition) -> Path:
    """Write *definition* to ``<services root>/<name>/definition.json``."""
    validate_name(definition.name)
    path = definition_path(definition.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(definition.to_dict(), indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def set_log_level(name: str, level: str | None) -> ServiceDefinition:
    """Store the log level of the service *name* and return the definition.

    The level reaches the server at its next start.
    """
    definition = load_definition(name)
    updated = dataclasses.replace(definition, log_level=validate_log_level(level))
    save_definition(updated)
    return updated


def list_definitions() -> list[ServiceDefinition]:
    """Return every readable definition, sorted by name.

    Unreadable entries are skipped so one damaged file does not hide the
    other services; ``status`` reports them individually.
    """
    root = services_root()
    if not root.is_dir():
        return []
    definitions: list[ServiceDefinition] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or not (entry / _DEFINITION_FILE).is_file():
            continue
        try:
            definitions.append(load_definition(entry.name))
        except ServiceDefinitionError:
            continue
    return definitions


DELETE_TIMEOUT_SECONDS = 10.0


def delete_definition(name: str, *, timeout: float = DELETE_TIMEOUT_SECONDS) -> None:
    """Remove the service directory with the definition and service-owned files.

    Waits up to *timeout* for files to be released: on Windows a server that
    was just stopped still holds the service log open for a moment, and an
    open file cannot be deleted. Fails when the directory survives.
    """
    directory = service_dir(name)
    if not directory.is_dir():
        return
    deadline = time.monotonic() + timeout
    while True:
        try:
            shutil.rmtree(directory)
            return
        except OSError:
            if time.monotonic() >= deadline:
                shutil.rmtree(directory, ignore_errors=True)
                if directory.exists():
                    raise ServiceDefinitionError(
                        f"could not remove {directory}: a file is still in use"
                    )
                return
            time.sleep(0.25)


def find_name_conflict(name: str, project_dir: Path) -> ServiceDefinition | None:
    """Return the existing definition that already uses *name* for another directory."""
    try:
        existing = load_definition(name)
    except ServiceDefinitionError:
        return None
    if Path(existing.project_dir) == Path(project_dir):
        return None
    return existing


def write_run_state(
    name: str,
    *,
    supervisor_pid: int,
    server_pid: int,
) -> Path:
    path = run_state_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": name,
        "supervisor_pid": supervisor_pid,
        "server_pid": server_pid,
        "started_at": time.time(),
    }
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    return path


def read_run_state(name: str) -> dict[str, Any] | None:
    """Return the run state for *name*, or ``None`` when absent or unreadable."""
    path = run_state_path(name)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def remove_run_state(name: str) -> None:
    try:
        run_state_path(name).unlink(missing_ok=True)
    except OSError:
        pass
