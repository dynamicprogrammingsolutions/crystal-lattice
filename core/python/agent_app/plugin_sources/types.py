from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Protocol


@dataclass(frozen=True)
class PluginContext:
    cache_dir: Path
    policy: Mapping[str, Any]
    claim: Callable[[Path], None] | None = None
    # Receives progress events of plugin preparation and installation: the
    # event's name and its fields.
    progress: Callable[[str, Mapping[str, Any]], None] | None = None

    def report(self, event: str, **fields: Any) -> None:
        """Report a progress event, when someone is listening."""
        if self.progress is not None:
            self.progress(event, dict(fields))


@dataclass(frozen=True)
class PluginResolution:
    classes: List[type]
    errors: List[Dict[str, Any]]


class PluginSource(Protocol):
    def supports(self, spec: Any) -> bool:
        """Return True if this source can resolve the spec."""
        ...

    def resolve(self, spec: Any, ctx: PluginContext) -> PluginResolution:
        """Resolve the spec into plugin classes."""
        ...
