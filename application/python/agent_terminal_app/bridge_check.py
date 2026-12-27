"""Check a bridge address.

A person types a bridge as a host (``bridgedemo.crystallattice.dev``); the
server needs the WebSocket URL the bridge listens on. :func:`normalize_bridge_url`
turns one into the other, and :func:`check_bridge` asks the bridge how it
signs people in. Nothing here is written anywhere: the result is for the
person or the application to act on with ``crystal-lattice config set``.
"""

from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from .bridge_client import _derive_bridge_http_base

SOCKET_PATH = "/ws/websocket"
AUTHENTICATION_PATH = "/bridge/v1/authentication"
CHECK_TIMEOUT_SECONDS = 10.0
DEFAULT_BRIDGE_HOST = "bridgedemo.crystallattice.dev"
#: The project's demonstration bridge, as ``bridge check --default`` names it.
DEFAULT_BRIDGE_URL = f"wss://{DEFAULT_BRIDGE_HOST}{SOCKET_PATH}"
_SCHEMES = {"wss": "wss", "ws": "ws", "https": "wss", "http": "ws"}


class BridgeAddressError(ValueError):
    """The text is not a bridge address."""


def normalize_bridge_url(address: str) -> str:
    """Return the WebSocket URL of a bridge given as *address*.

    A bare host gets ``wss://`` and the socket path. ``http://`` becomes
    ``ws://`` and ``https://`` becomes ``wss://``. A path other than the
    socket path is kept. Credentials, a query, or a fragment are refused:
    a bridge address is a public thing.
    """
    text = address.strip()
    if not text:
        raise BridgeAddressError(
            "a bridge address is needed, such as bridgedemo.crystallattice.dev"
        )
    if "://" not in text:
        text = f"wss://{text}"
    parsed = urlsplit(text)
    scheme = parsed.scheme.lower()
    if scheme not in _SCHEMES:
        raise BridgeAddressError(
            f"{address!r} has the scheme {scheme!r}; a bridge address starts "
            "with a host, or with wss://, ws://, https://, or http://"
        )
    if not parsed.hostname:
        raise BridgeAddressError(f"{address!r} has no host")
    if parsed.username or parsed.password:
        raise BridgeAddressError(
            f"{address!r} contains a user name or password; a bridge address is a public thing"
        )
    if parsed.query or parsed.fragment:
        raise BridgeAddressError(
            f"{address!r} contains a query or a fragment, which a bridge address does not have"
        )
    try:
        port = parsed.port
    except ValueError as exc:
        raise BridgeAddressError(f"{address!r} has an invalid port: {exc}") from exc
    netloc = parsed.hostname if port is None else f"{parsed.hostname}:{port}"
    path = parsed.path.rstrip("/")
    if not path:
        path = SOCKET_PATH
    return urlunsplit((_SCHEMES[scheme], netloc, path, "", ""))


def _ssl_context() -> ssl.SSLContext:
    bundle = os.environ.get("REQUESTS_CA_BUNDLE") or None
    return ssl.create_default_context(cafile=bundle)


def check_bridge(url: str, *, timeout: float = CHECK_TIMEOUT_SECONDS) -> dict[str, Any]:
    """Ask the bridge at *url* how it signs people in.

    ``reachable`` is whether it answered. Nothing raises for a bridge that
    does not answer: the reason is in ``error``.
    """
    result: dict[str, Any] = {
        "url": url,
        "http_base": None,
        "reachable": False,
        "error": None,
        "authentication": None,
    }
    try:
        http_base = _derive_bridge_http_base(url)
    except ValueError as exc:
        result["error"] = str(exc)
        return result
    result["http_base"] = http_base
    request = urllib.request.Request(  # noqa: S310 - the user's bridge, by design
        http_base.rstrip("/") + AUTHENTICATION_PATH,
        headers={"Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(
            request, timeout=timeout, context=_ssl_context()
        ) as response:
            status = response.status
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        # The bridge answered with an error status; only "not found" is a
        # bridge of an older kind.
        status = exc.code
        body = ""
        if status != 404:
            result["error"] = f"the bridge at {http_base} answered with status {status}"
            return result
    except (OSError, urllib.error.URLError, ValueError) as exc:
        result["error"] = f"no bridge answered at {http_base}: {exc}"
        return result
    try:
        document = json.loads(body) if body else {}
    except ValueError:
        document = {}
    if status == 404:
        result["reachable"] = True
        result["authentication"] = {"mode": "legacy"}
        return result
    authentication = (
        document.get("authentication") if isinstance(document, dict) else None
    )
    if not isinstance(authentication, dict):
        result["reachable"] = True
        result["error"] = (
            f"{http_base} answered, but not with a bridge's authentication settings"
        )
        return result
    result["reachable"] = True
    result["authentication"] = authentication
    return result


def sign_in_words(authentication: dict[str, Any] | None) -> str:
    """How a bridge signs people in, in a few words."""
    mode = (authentication or {}).get("mode")
    if mode == "oidc":
        return "an account"
    if mode == "local_open":
        return "nothing; the bridge is open"
    if mode == "static_server_token":
        return "a server token"
    return "an unknown method"


__all__ = [
    "AUTHENTICATION_PATH",
    "BridgeAddressError",
    "DEFAULT_BRIDGE_HOST",
    "DEFAULT_BRIDGE_URL",
    "SOCKET_PATH",
    "check_bridge",
    "normalize_bridge_url",
    "sign_in_words",
]
