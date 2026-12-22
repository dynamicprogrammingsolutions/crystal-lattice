"""Where a server records how it can be reached, for ``crystal-lattice service status``.

The supervisor asks the server for a startup record through
``CRYSTAL_SERVICE_STARTUP_RECORD``. This module writes ``connection.json``
next to it: where the server listens, whether it advertises itself on the
network, and the state of its bridge connection. The file is rewritten when
the bridge state changes, and removed when the server stops. A server that
does not run under a supervisor writes nothing.

A record is only trusted while its ``pid`` is the running server, so a
record left behind by a crash says nothing.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Mapping

from .service.definition import STARTUP_RECORD_ENV
from .startup_phase import process_identity

RECORD_NAME = "connection.json"

# The states of a server's bridge connection.
BRIDGE_CONNECTING = "connecting"
BRIDGE_CONNECTED = "connected"
BRIDGE_SIGN_IN_REQUIRED = "sign_in_required"
BRIDGE_ERROR = "error"
BRIDGE_DISCONNECTED = "disconnected"


class ConnectionRecorder:
    """Writes the connection record of one server."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._facts: dict[str, Any] = {}
        self._bridge_state: str | None = None
        self._written = False

    @classmethod
    def from_environment(
        cls, environ: Mapping[str, str] | None = None
    ) -> "ConnectionRecorder | None":
        """The recorder the supervisor asked for, when the server runs under one."""
        source = os.environ if environ is None else environ
        startup = source.get(STARTUP_RECORD_ENV)
        if not startup:
            return None
        return cls(Path(startup).with_name(RECORD_NAME))

    @property
    def path(self) -> Path:
        return self._path

    def write(
        self,
        facts: Mapping[str, Any],
        *,
        bridge_state: str | None = None,
        discovery_registered: bool | None = None,
    ) -> None:
        """Record *facts* (see :func:`connection_facts`) and the bridge state."""
        self._facts = dict(facts)
        self._bridge_state = bridge_state
        if discovery_registered is not None:
            discovery = dict(self._facts.get("discovery") or {})
            discovery["registered"] = discovery_registered
            self._facts["discovery"] = discovery
        self._flush()

    def update_bridge_state(self, state: str) -> None:
        """Record a new state of the bridge connection."""
        self._bridge_state = state
        if self._written:
            self._flush()

    def clear(self) -> None:
        try:
            self._path.unlink(missing_ok=True)
        except OSError:
            pass
        self._written = False

    def _flush(self) -> None:
        record: dict[str, Any] = dict(self._facts)
        bridge = dict(record.get("bridge") or {})
        bridge["state"] = self._bridge_state
        record["bridge"] = bridge
        record.update(process_identity())
        record["updated_at"] = time.time()
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._path.with_name(self._path.name + ".tmp")
            temporary.write_text(json.dumps(record) + "\n", encoding="utf-8")
            os.replace(temporary, self._path)
        except OSError:
            # A record that cannot be written is skipped: it must never keep
            # a server from running.
            return
        self._written = True


__all__ = [
    "BRIDGE_CONNECTED",
    "BRIDGE_CONNECTING",
    "BRIDGE_DISCONNECTED",
    "BRIDGE_ERROR",
    "BRIDGE_SIGN_IN_REQUIRED",
    "RECORD_NAME",
    "ConnectionRecorder",
]
