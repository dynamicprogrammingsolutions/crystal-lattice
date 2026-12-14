"""Backend interface between the service core and an OS service manager.

One backend module per platform lives in ``agent_terminal_app.service.backends``
and exposes ``create_backend()``. The core never imports a backend directly;
:func:`backend_for_platform` resolves the module for the current platform and
falls back to :class:`UnsupportedBackend` when none exists, so the command
group works everywhere and reports clearly where supervision is unavailable.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from .definition import ServiceDefinition

_PLATFORM_BACKENDS = {
    "darwin": "launchd",
    "linux": "systemd",
    "win32": "task_scheduler",
}
_PLATFORM_NAMES = {
    "darwin": "macOS",
    "linux": "Linux",
    "win32": "Windows",
}
UNSUPPORTED_BACKEND = "unsupported"


@dataclass(frozen=True)
class BackendState:
    """The OS service manager's view of one service."""

    backend: str
    installed: bool
    unit_present: bool
    running: bool | None
    pid: int | None = None
    last_exit_status: int | None = None
    detail: str = ""


@runtime_checkable
class ServiceBackend(Protocol):
    """Operations an OS service manager provides for one service."""

    kind: str

    def install(self, definition: ServiceDefinition) -> None:
        """Create and register the unit, leaving the service loaded but not
        necessarily started."""
        ...

    def start(self, definition: ServiceDefinition) -> None: ...

    def stop(self, definition: ServiceDefinition) -> None: ...

    def restart(self, definition: ServiceDefinition) -> None: ...

    def uninstall(self, definition: ServiceDefinition) -> None:
        """Stop the service and remove the unit."""

    def inspect(self, definition: ServiceDefinition) -> BackendState: ...


class BackendOperationError(RuntimeError):
    """An OS service manager command failed; the message is shown to the user."""


class UnsupportedBackendError(RuntimeError):
    """The current platform has no service backend."""

    def __init__(self, platform: str, backend_name: str | None = None) -> None:
        self.platform = platform
        self.backend_name = backend_name
        platform_name = _PLATFORM_NAMES.get(platform, platform)
        if backend_name is None:
            detail = f"Service management is not available on {platform_name}."
        else:
            detail = (
                f"Service management is not yet available on {platform_name} "
                f"(the {backend_name} backend is not included in this build)."
            )
        super().__init__(detail)


class UnsupportedBackend:
    """Backend used when the platform has no service manager integration."""

    kind = UNSUPPORTED_BACKEND

    def __init__(self, platform: str = "", backend_name: str | None = None) -> None:
        self.platform = platform or sys.platform
        self.backend_name = backend_name

    def _unsupported(self) -> UnsupportedBackendError:
        return UnsupportedBackendError(self.platform, self.backend_name)

    def install(self, definition: ServiceDefinition) -> None:
        raise self._unsupported()

    def start(self, definition: ServiceDefinition) -> None:
        raise self._unsupported()

    def stop(self, definition: ServiceDefinition) -> None:
        raise self._unsupported()

    def restart(self, definition: ServiceDefinition) -> None:
        raise self._unsupported()

    def uninstall(self, definition: ServiceDefinition) -> None:
        # Nothing was ever registered with an OS manager for this definition.
        return None

    def inspect(self, definition: ServiceDefinition) -> BackendState:
        return BackendState(
            backend=self.kind,
            installed=False,
            unit_present=False,
            running=None,
            detail="no service manager integration on this platform",
        )


def backend_for_platform(platform: str | None = None) -> ServiceBackend:
    """Return the backend for *platform* (default: the current platform)."""
    key = platform or sys.platform
    module_name = _PLATFORM_BACKENDS.get(key)
    if module_name is None:
        return UnsupportedBackend(key)
    qualified = f"{__package__}.backends.{module_name}"
    try:
        available = importlib.util.find_spec(qualified) is not None  # type: ignore[arg-type]
    except (ImportError, ValueError):
        available = False
    if not available:
        return UnsupportedBackend(key, module_name)
    module = importlib.import_module(qualified)
    backend = module.create_backend()
    assert isinstance(backend, ServiceBackend)
    return backend


__all__ = [
    "BackendOperationError",
    "BackendState",
    "ServiceBackend",
    "UnsupportedBackend",
    "UnsupportedBackendError",
    "backend_for_platform",
]
