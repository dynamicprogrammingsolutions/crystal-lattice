from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Literal


SessionReadSource = Literal["selected", "live", "snapshot"]
ResolvedSessionReadSource = Literal[
    "live",
    "selected_snapshot",
    "explicit_snapshot",
]


@dataclass(frozen=True)
class SessionReadView:
    """Resolved source and mutability of one session read."""

    kind: ResolvedSessionReadSource
    snapshot_id: str | None
    readonly: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "snapshot_id": self.snapshot_id,
            "readonly": self.readonly,
        }


__all__ = [
    "ResolvedSessionReadSource",
    "SessionReadSource",
    "SessionReadView",
]
