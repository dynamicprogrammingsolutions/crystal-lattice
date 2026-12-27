"""Service management for the Crystal Lattice server.

A *service* is one registered project directory whose HTTP server is started
and supervised by the operating system's service manager (launchd, systemd,
or Task Scheduler). This package stores the service definitions, runs the
supervisor process the OS manager executes, talks to the OS-specific backend,
and implements the ``crystal-lattice service`` command group.

Public surface::

    from agent_terminal_app.service import (
        BackendState,
        ServiceBackend,
        ServiceDefinition,
        ServiceNameError,
        ServiceNotFoundError,
        UnsupportedBackendError,
        backend_for_platform,
        capture_environment,
        services_root,
    )
"""

from .args import ReinstallChanges, ReinstallError, apply_changes
from .backend import (
    BackendState,
    ServiceBackend,
    UnsupportedBackend,
    UnsupportedBackendError,
    backend_for_platform,
)
from .definition import (
    ServiceDefinition,
    ServiceDefinitionError,
    ServiceNameError,
    ServiceNotFoundError,
    label_for,
    list_definitions,
    load_definition,
    save_definition,
    service_dir,
    services_root,
    slugify_name,
    validate_name,
)
from .env import capture_environment

__all__ = [
    "BackendState",
    "ServiceBackend",
    "ServiceDefinition",
    "ServiceDefinitionError",
    "ServiceNameError",
    "ReinstallChanges",
    "ReinstallError",
    "ServiceNotFoundError",
    "UnsupportedBackend",
    "UnsupportedBackendError",
    "apply_changes",
    "backend_for_platform",
    "capture_environment",
    "label_for",
    "list_definitions",
    "load_definition",
    "save_definition",
    "service_dir",
    "services_root",
    "slugify_name",
    "validate_name",
]
