"""WebSocket transport for the ChatGPT Codex Responses endpoint.

Codex talks to ``wss://chatgpt.com/backend-api/codex/responses`` with
``response.create`` frames. The HTTP endpoint rejects ``previous_response_id``
(``400 Unsupported parameter``), so response continuation - the mechanism that
keeps the prompt cache warm on gpt-5.6/6.x models - only exists on this
transport. Continuation state is bound to the connection: a new connection must
resend the full history (``400 Invalid ``previous_response_id``.`` otherwise).

Scope: connection + pool only. The provider builds frames and consumes the
event dicts, which are the same ``response.*`` events as the SSE stream plus
Codex-specific events (``codex.rate_limits``, ``codex.response.metadata``,
``response.metadata``, ``responsesapi.websocket_timing``) that are passed
through untouched. ``error`` frames are flattened so ``message``/``code`` sit
next to ``type`` like the SSE error events.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit

from agent_core.utils import get_logger

log = get_logger(__name__)

try:  # provided by the ``websockets`` dependency
    from websockets.sync.client import connect as ws_connect
except ImportError:  # pragma: no cover - only without the dependency
    ws_connect = None  # type: ignore[assignment]

RESPONSES_PATH = "/responses"
POOL_STORE_KEY = "openai_responses_websocket_pool"
TERMINAL_EVENT_TYPES = ("response.completed", "response.incomplete", "response.failed")
# The server keeps idle connections for 20+ minutes (measured) and caps a
# connection at 60 minutes of age; an idle connection older than that is
# dead anyway, so reap after an hour at most.
DEFAULT_IDLE_TIMEOUT_MS = 60 * 60 * 1000
DEFAULT_MAX_MESSAGE_BYTES = 64 * 1024 * 1024
# Server wordings for a continuation it cannot resolve (Codex handles the
# ``previous_response_not_found`` code the same way: retry the full request).
_PREVIOUS_RESPONSE_MARKERS = ("previous_response_id", "previous_response_not_found")


class ResponsesWebSocketError(RuntimeError):
    """Transport failure.

    ``status_code`` is the handshake status when known; ``phase`` says where it
    happened: ``busy``, ``closed``, ``handshake``, ``send`` or ``receive``. The
    provider reconnects once when nothing was received yet (``send``/``receive``).
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        phase: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.phase = phase


def websocket_responses_url(base_url: str) -> str:
    """``https://host/prefix`` (the provider base URL) -> ``wss://host/prefix/responses``."""
    raw = base_url if "://" in base_url else f"https://{base_url}"
    parts = urlsplit(raw)
    scheme = "ws" if parts.scheme == "http" else "wss"
    path = parts.path.rstrip("/") + RESPONSES_PATH
    return urlunsplit((scheme, parts.netloc, path, parts.query, ""))


def normalize_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten ``{"type":"error","status":400,"error":{...}}`` frames."""
    if event.get("type") != "error":
        return event
    inner = event.get("error")
    if not isinstance(inner, dict):
        return event
    flattened: Dict[str, Any] = {**inner, "type": "error"}
    if "status" in event:
        flattened["status"] = event["status"]
    flattened["detail"] = inner
    return flattened


def is_previous_response_error(event: Mapping[str, Any]) -> bool:
    if event.get("type") != "error":
        return False
    code = event.get("code")
    message = event.get("message")
    text = " ".join(
        part
        for part in (
            code if isinstance(code, str) else "",
            message if isinstance(message, str) else "",
        )
        if part
    )
    return any(marker in text for marker in _PREVIOUS_RESPONSE_MARKERS)


def _status_from_exception(exc: BaseException) -> Optional[int]:
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    if isinstance(status, int):
        return status
    code = getattr(exc, "code", None)
    return code if isinstance(code, int) else None


class ResponsesWebSocketConnection:
    """One socket with one in-flight request at a time.

    ``last_response_id`` is the id of the response this socket produced last;
    the provider chains from it only when it matches the session's latest
    assistant message. A stream that fails or is abandoned closes the socket so
    the pool never reuses a connection with unknown state.
    """

    def __init__(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        user_agent: Optional[str] = None,
        open_timeout: float = 60.0,
        recv_timeout: float = 120.0,
        ping_interval: float = 20.0,
        max_message_bytes: int = DEFAULT_MAX_MESSAGE_BYTES,
    ) -> None:
        self.url = url
        self.headers: Dict[str, str] = dict(headers)
        self.user_agent = user_agent
        self.open_timeout = open_timeout
        self.recv_timeout = recv_timeout
        self.ping_interval = ping_interval
        self.max_message_bytes = max_message_bytes
        self.last_response_id: Optional[str] = None
        self.requests = 0
        self.created_at = time.monotonic()
        self.last_used = self.created_at
        self.closed = False
        self._socket: Any = None  # websockets.sync.client.ClientConnection
        self._lock = threading.Lock()
        self._state_lock = threading.Lock()

    @property
    def alive(self) -> bool:
        return self._socket is not None and not self.closed

    def idle_seconds(self, now: Optional[float] = None) -> float:
        return max(0.0, (now if now is not None else time.monotonic()) - self.last_used)

    def connect(self) -> None:
        """Open the socket if needed. Raises ``ResponsesWebSocketError``."""
        if self._socket is not None:
            return
        if self.closed:
            raise ResponsesWebSocketError(
                "websocket connection is closed; acquire a new connection",
                phase="closed",
            )
        if ws_connect is None:
            raise ResponsesWebSocketError(
                "websocket transport needs the `websockets` package",
                phase="closed",
            )
        try:
            socket = ws_connect(
                self.url,
                additional_headers=self.headers or None,
                user_agent_header=self.user_agent,
                open_timeout=self.open_timeout,
                close_timeout=min(self.open_timeout, 10.0),
                ping_interval=self.ping_interval,
                max_size=self.max_message_bytes,
            )
        except (
            Exception
        ) as exc:  # noqa: BLE001 - InvalidStatus, ConnectionClosed, OSError, ...
            with self._state_lock:
                self.closed = True
            raise ResponsesWebSocketError(
                f"websocket handshake failed: {exc}",
                status_code=_status_from_exception(exc),
                phase="handshake",
            ) from exc
        with self._state_lock:
            self._socket = socket
        log.info("openai_responses_websocket_connected", url=self.url)

    def stream(self, frame: Mapping[str, Any]) -> Iterator[Dict[str, Any]]:
        """Send one ``response.create`` frame and yield its events.

        Ends after the terminal ``response.*`` event or an ``error`` frame
        (the consumer decides what an error means). Any transport failure or
        an abandoned stream closes the socket before the error propagates.
        """
        if not self._lock.acquire(timeout=self.recv_timeout):
            self.close()
            raise ResponsesWebSocketError(
                "websocket connection stayed busy with another request", phase="busy"
            )
        try:
            self.connect()
            self.requests += 1
            self.last_used = time.monotonic()
            try:
                self._send(frame)
                yield from self._receive()
            except GeneratorExit:
                # The consumer stopped early; the socket may hold unread frames.
                self.close()
                raise
            except ResponsesWebSocketError:
                self.close()
                raise
            except (
                Exception
            ) as exc:  # noqa: BLE001 - ConnectionClosed, TimeoutError, ...
                self.close()
                raise ResponsesWebSocketError(
                    f"websocket stream failed: {type(exc).__name__}: {exc}",
                    status_code=_status_from_exception(exc),
                ) from exc
        finally:
            self.last_used = time.monotonic()
            self._lock.release()

    def _send(self, frame: Mapping[str, Any]) -> None:
        socket = self._require_socket()
        try:
            socket.send(json.dumps(frame, separators=(",", ":")))
        except Exception as exc:  # noqa: BLE001
            raise ResponsesWebSocketError(
                f"websocket send failed: {type(exc).__name__}: {exc}",
                status_code=_status_from_exception(exc),
                phase="send",
            ) from exc

    def _receive(self) -> Iterator[Dict[str, Any]]:
        while True:
            socket = self._require_socket()
            try:
                raw = socket.recv(timeout=self.recv_timeout)
            except Exception as exc:  # noqa: BLE001 - TimeoutError, ConnectionClosed
                raise ResponsesWebSocketError(
                    f"websocket receive failed: {type(exc).__name__}: {exc}",
                    status_code=_status_from_exception(exc),
                    phase="receive",
                ) from exc
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            if not isinstance(raw, str) or not raw:
                continue
            try:
                parsed = json.loads(raw)
            except ValueError:
                log.warning(
                    "openai_responses_websocket_non_json_frame", length=len(raw)
                )
                continue
            if not isinstance(parsed, dict):
                continue
            event = normalize_event(parsed)
            yield event
            if event.get("type") in TERMINAL_EVENT_TYPES:
                response = event.get("response")
                response_id = response.get("id") if isinstance(response, dict) else None
                if isinstance(response_id, str) and response_id:
                    self.last_response_id = response_id
                return
            if event.get("type") == "error":
                return

    def _require_socket(self) -> Any:
        socket = self._socket
        if socket is None:
            self.close()
            raise ResponsesWebSocketError(
                "websocket connection is closed", phase="closed"
            )
        return socket

    def close(self) -> None:
        """Close the socket; the connection object is unusable afterwards."""
        with self._state_lock:
            socket, self._socket = self._socket, None
            self.closed = True
        if socket is None:
            return
        try:
            socket.close()
        except Exception:  # noqa: BLE001
            pass
        log.info("openai_responses_websocket_closed", url=self.url)


class ResponsesWebSocketPool:
    """Application-owned pool: one connection per session key."""

    def __init__(
        self, *, idle_timeout: float = DEFAULT_IDLE_TIMEOUT_MS / 1000.0
    ) -> None:
        self.idle_timeout = idle_timeout
        self._lock = threading.RLock()
        self._connections: Dict[str, ResponsesWebSocketConnection] = {}

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._connections)

    def keys(self) -> List[str]:
        with self._lock:
            return list(self._connections)

    def acquire(
        self,
        key: str,
        factory: Callable[[], ResponsesWebSocketConnection],
    ) -> Tuple[ResponsesWebSocketConnection, bool]:
        """Return ``(connection, reused)``; idle or closed entries are reaped."""
        with self._lock:
            existing = self._connections.get(key)
            if existing is not None and (
                existing.closed or existing.idle_seconds() > self.idle_timeout
            ):
                self._close_locked(key, existing)
                existing = None
            if existing is not None:
                return existing, True
            connection = factory()
            self._connections[key] = connection
            return connection, False

    def drop(self, key: str, connection: ResponsesWebSocketConnection) -> None:
        with self._lock:
            if self._connections.get(key) is connection:
                self._close_locked(key, connection)
                return
        connection.close()

    def reap(self, now: Optional[float] = None) -> int:
        """Close idle connections; returns how many were closed."""
        with self._lock:
            stale = [
                key
                for key, connection in self._connections.items()
                if connection.closed or connection.idle_seconds(now) > self.idle_timeout
            ]
            for key in stale:
                self._close_locked(key, self._connections[key])
        return len(stale)

    def close(self) -> None:
        with self._lock:
            keys = list(self._connections)
            for key in keys:
                self._close_locked(key, self._connections[key])

    def _close_locked(self, key: str, connection: ResponsesWebSocketConnection) -> None:
        self._connections.pop(key, None)
        connection.close()


_fallback_pool: Optional[ResponsesWebSocketPool] = None
_fallback_pool_lock = threading.Lock()


def pool_from_context(context: Optional[Mapping[str, Any]]) -> ResponsesWebSocketPool:
    """The pool lives in the application runtime store when there is one.

    Plugins are short-lived, so without a store (core-only usage) a
    process-wide fallback pool is used; it has no shutdown hook.
    """
    store = None
    if isinstance(context, Mapping):
        store = context.get("runtime_store") or context.get("tool_runtime")
    get_or_create = getattr(store, "get_or_create", None)
    if callable(get_or_create):
        return get_or_create(POOL_STORE_KEY, ResponsesWebSocketPool)  # type: ignore[arg-type, return-value]
    global _fallback_pool
    with _fallback_pool_lock:
        if _fallback_pool is None:
            _fallback_pool = ResponsesWebSocketPool()
        return _fallback_pool
