"""Cross-origin access of the API server: which origins a browser page may
call the server from.

Off by default. With no origins given, the server answers as it always did
and sends no CORS headers.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping, Sequence
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    # Loaded when it is used: the command line loads this module at its
    # start, before the server and its dependencies are needed.
    from fastapi import FastAPI  # type: ignore[reportMissingImports]

#: The environment variable that carries the setting to the application.
CORS_ORIGINS_ENV = "CRYSTAL_LATTICE_CORS_ORIGINS"
#: The command-line flag that sets the variable.
CORS_ORIGINS_FLAG = "--cors-origins"
#: Admitted only written as such: any page can call the server.
WILDCARD = "*"

# What the shared frontend SDK sends. Nothing else is admitted, and cookies
# never are. A request that changes something carries an idempotency key.
ALLOWED_METHODS = ("DELETE", "GET", "PATCH", "POST", "PUT")
ALLOWED_HEADERS = ("Content-Type", "Idempotency-Key", "X-Trace")


class CorsOriginError(ValueError):
    """An entry of the setting is not an origin."""


def parse_cors_origins(value: str | None) -> list[str]:
    """Split the comma-separated list of origins, in the order given.

    A missing or empty value gives no origins. An entry that is not an origin
    (``scheme://host[:port]``, or the wildcard) raises :class:`CorsOriginError`.
    """
    if value is None:
        return []
    origins: list[str] = []
    for entry in value.split(","):
        entry = entry.strip()
        if not entry:
            continue
        if entry != WILDCARD and not _is_origin(entry):
            raise CorsOriginError(
                f'"{entry}" is not an origin; expected scheme://host[:port], or {WILDCARD}'
            )
        if entry not in origins:
            origins.append(entry)
    return origins


def _is_origin(text: str) -> bool:
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False
    if parts.path or parts.query or parts.fragment or "@" in parts.netloc:
        return False
    try:
        parts.port
    except ValueError:
        return False
    return True


def cors_origins_from_environment(
    environ: Mapping[str, str] | None = None,
) -> list[str]:
    """The setting as the application reads it when it is imported."""
    source = os.environ if environ is None else environ
    return parse_cors_origins(source.get(CORS_ORIGINS_ENV))


def trusted_origins(configured: Iterable[str], own: Iterable[str] = ()) -> list[str]:
    """The origins the server trusts: those configured, then the server's own.

    For a page that is served from the server's own origin and calls it under
    another address; the ``--web`` page calls it under its own, which a browser
    does not treat as cross-origin, so the flag needs no origin added.
    """
    origins = list(configured)
    for origin in own:
        if origin not in origins:
            origins.append(origin)
    return origins


def apply_cors(app: FastAPI, origins: Sequence[str]) -> None:
    """Let browser pages from ``origins`` call ``app``. No origins: nothing.

    Applying the same origins twice changes nothing, so a server that is
    configured at import and again before it serves gets one middleware.
    """
    if not origins:
        return
    if getattr(app.state, "cors_origins", None) == list(origins):
        return
    app.state.cors_origins = list(origins)
    from fastapi.middleware.cors import (  # type: ignore[reportMissingImports]
        CORSMiddleware,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(origins),
        allow_credentials=False,
        allow_methods=list(ALLOWED_METHODS),
        allow_headers=list(ALLOWED_HEADERS),
        # The browser's own question when a page calls a local address. Chrome
        # asks it even between two local addresses, and refuses the request
        # until the server answers yes. It matters for an admitted origin only.
        allow_private_network=True,
    )


def describe_cors_origins(origins: Sequence[str]) -> str:
    """The setting in one line, for the server to say when it starts."""
    if WILDCARD in origins:
        return f"any origin ({WILDCARD}): a page can send prompts, and prompts can run tools"
    return ", ".join(origins)
