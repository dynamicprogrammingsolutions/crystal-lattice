"""Bridge client for routing HTTP requests via the Elixir bridge.

This module implements the *server* side of the bridge protocol used by
the React Native client and the Elixir bridge service from the
``bonjour-example-1`` project. It is heavily inspired by the
``BridgeClient`` class in ``server-python/bonjour_server.py`` but
adapted to proxy requests to a local FastAPI server instead of an
in-memory :class:`DataStore`.

High-level behaviour
--------------------

* Connect to the bridge WebSocket (Phoenix protocol) as a ``type=server``
  client.
* Join the ``server:{server_id}`` channel and register this server with a
  human-readable display name and optional location.
* Receive ``http_request`` messages from paired clients, forward them to
  the local HTTP API (FastAPI) via :mod:`httpx`, and respond with
  ``http_response`` messages containing status, headers, and body.

The FastAPI application wires this client up from an explicit
``ServerIntegrationRuntimeConfig`` supplied before startup.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Optional
from urllib.parse import urlsplit, urlunsplit

import asyncio
import inspect
import json
import logging
import os
import signal
import sys
import time
import uuid

try:  # Optional import; the package is declared as a dependency.
    import websockets  # type: ignore[import-not-found]
except Exception:  # pragma: no cover - handled at runtime
    websockets = None  # type: ignore[assignment]

import httpx

from .bridge_auth_registry import (
    BridgeCredential,
    CredentialProvider,
    RevisionProvider,
    retry_delay,
)
from .log_repeats import RepeatingLog
from .server_integration_settings import (
    DEFAULT_BRIDGE_DEBUG,
    DEFAULT_BRIDGE_HTTP_CHUNK_SIZE_BYTES,
    DEFAULT_BRIDGE_HTTP_CHUNK_THRESHOLD_BYTES,
    DEFAULT_BRIDGE_HTTP_MAX_BODY_BYTES,
    DEFAULT_BRIDGE_HTTP_TIMEOUT_SECONDS,
    DEFAULT_BRIDGE_WS_MAX_SIZE_BYTES,
)


log = logging.getLogger(__name__)
# websockets logs frame payloads at DEBUG, including registration credentials.
# Limit only this transport, even when the application enables debug logging.
_transport_log = log.getChild("transport")
_transport_log.setLevel(logging.INFO)

# A failed request repeats while the bridge is unreachable. The first failure
# keeps its traceback; the repeats are counted.
_repeats = RepeatingLog(log)
_FAILED_REQUEST_KEYS = ("http_task_failed", "http_v2_task_failed", "http_v2_request_failed")

BridgeAccessTokenProvider = Callable[[], str | None | Awaitable[str | None]]


class BridgeConnectionError(RuntimeError):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"bridge_channel_join_failed:{reason}")


@dataclass
class BridgeConfig:
    """Configuration for :class:`BridgeClient`.

    ``local_http_base`` should be the base URL of the FastAPI server as
    seen from where this process is running, for example
    ``"http://127.0.0.1:8000"``.
    """

    bridge_url: str
    server_id: str
    display_name: str
    computer_name: str
    location: Optional[str]
    local_http_base: str
    bridge_http_base: Optional[str] = None
    access_token_provider: Optional[BridgeAccessTokenProvider] = None
    server_token: Optional[str] = None

    ws_max_size_bytes: Optional[int] = DEFAULT_BRIDGE_WS_MAX_SIZE_BYTES
    http_timeout_seconds: float = DEFAULT_BRIDGE_HTTP_TIMEOUT_SECONDS
    # Keep a safe headroom so the Phoenix envelope stays < ~1MiB.
    request_chunk_size_bytes: int = DEFAULT_BRIDGE_HTTP_CHUNK_SIZE_BYTES
    request_chunking_threshold_bytes: int = DEFAULT_BRIDGE_HTTP_CHUNK_THRESHOLD_BYTES
    response_chunking_threshold_bytes: int = DEFAULT_BRIDGE_HTTP_CHUNK_THRESHOLD_BYTES
    max_body_bytes: int = DEFAULT_BRIDGE_HTTP_MAX_BODY_BYTES

    debug: bool = DEFAULT_BRIDGE_DEBUG

    exit_on_superseded: bool = False
    local_guard: bool = False
    takeover_local: bool = False
    credential_provider: CredentialProvider | None = None
    credential_revision: RevisionProvider | None = None


class BridgeClient:
    """WebSocket client that proxies bridge HTTP requests to FastAPI.

    The lifecycle for normal use is::

        client = BridgeClient(config)
        asyncio.create_task(client.run())

    The :meth:`run` coroutine will connect once and then process
    messages until the WebSocket is closed or an error occurs. When the
    FastAPI server is shutting down, :meth:`stop` should be awaited to
    close the connection cleanly.
    """

    def __init__(self, config: BridgeConfig, *, test_mode: bool = False) -> None:
        self.config = config
        self.test_mode = test_mode

        self.on_login_state: Callable[[str], None] | None = None
        # Told how the connection is: connected, sign_in_required, error, or
        # disconnected. The server's connection record listens here.
        self.on_state: Callable[[str], None] | None = None

        self.instance_id = str(uuid.uuid4())

        self._ws: Optional[websockets.WebSocketClientProtocol] = None  # type: ignore[name-defined]
        self._connected: bool = False
        self._registered: bool = False
        self._ref_counter: int = 0
        self._stopped: bool = False
        self._stop_event = asyncio.Event()
        self._mode: str | None = None
        self._failure: str | None = None
        self._ever_registered = False
        self._credential_changed = False

        # For tests / observability
        self.pairing_code: Optional[str] = None
        self.session_id: Optional[str] = None

        # Chunked HTTP request buffering keyed by request_id.
        self._chunked_requests: Dict[str, Dict[str, Any]] = {}
        self._inflight_http_tasks: set[asyncio.Task[Any]] = set()
        self._inflight_v2_tasks: Dict[str, asyncio.Task[Any]] = {}
        self._ws_send_lock = asyncio.Lock()

        self._local_lock_path: Optional[Path] = None
        self._local_lock_fd: Optional[int] = None

    def _debug_print(self, message: str) -> None:
        if self.config.debug and not self.test_mode:
            print(f"[bridge][debug] {message}")

    # ------------------------------------------------------------------
    # Phoenix wire protocol helpers
    # ------------------------------------------------------------------

    def _next_ref(self) -> str:
        self._ref_counter += 1
        return str(self._ref_counter)

    def _phoenix_message(self, topic: str, event: str, payload: Dict[str, Any]) -> str:
        return json.dumps(
            {
                "topic": topic,
                "event": event,
                "payload": payload,
                "ref": self._next_ref(),
            }
        )

    # ------------------------------------------------------------------
    # Public lifecycle
    # ------------------------------------------------------------------

    async def run(self) -> None:
        """Connect to the bridge and process messages until closed.

        The method returns when the WebSocket is closed or an unrecoverable
        error occurs. It is designed to be used as a background task started
        from a FastAPI startup hook.
        """

        if websockets is None:  # pragma: no cover - environment issue
            log.warning("websockets is not installed; bridge client disabled")
            if not self.test_mode:
                print("[bridge] websockets is not installed; bridge client disabled")
            return

        ws_url = f"{self.config.bridge_url}?type=server"
        if self.config.local_guard:
            try:
                await self._acquire_local_lock()
            except Exception as exc:
                log.error("Bridge local guard prevented startup: %s", exc)
                if not self.test_mode:
                    print(f"[bridge] local guard prevented startup: {exc}")
                self._stopped = True
                return

        try:
            await self._connect_loop(ws_url)
        finally:
            await self._release_local_lock()

    async def _connect_loop(self, ws_url: str) -> None:
        assert websockets is not None
        failures = 0
        rejected_token = None
        forced_renewal = False
        while not self._stopped:
            renewal = None
            record = None
            revision = self.config.credential_revision
            previous_revision = revision() if revision else None
            delay = 0.0
            self._credential_changed = False
            try:
                credentials, record = await self._registration_credentials(
                    rejected_token
                )
                rejected_token = None
                if record and not record.token:
                    raise BridgeConnectionError(record.state)
                self._ws = await websockets.connect(
                    ws_url, max_size=self.config.ws_max_size_bytes, logger=_transport_log
                )
                if self._stopped:
                    break
                self._connected = True
                await self._join_channel(credentials)
                if not await self._register_server():
                    self._stopped = True
                    break
                if self._failure:
                    self._notice("Bridge reconnected", logging.INFO)
                _repeats.recovered_all(
                    _FAILED_REQUEST_KEYS, "Bridge requests are being served again"
                )
                if self.on_login_state:
                    self.on_login_state("authenticated")
                self._failure = None
                self._report_state("connected")
                self._ever_registered = True
                failures = 0
                forced_renewal = False
                if record:
                    renewal = asyncio.create_task(self._renew_while_connected(record))
                await self._handle_messages()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                if self._credential_changed:
                    # Locally requested reauthentication is an ordinary rejoin.
                    continue
                reason = (
                    error.reason
                    if isinstance(error, BridgeConnectionError)
                    else "bridge_unavailable"
                )
                if (
                    reason == "invalid_token"
                    and record
                    and not forced_renewal
                    and self.config.credential_provider
                ):
                    forced_renewal = True
                    rejected_token = record.token
                    continue
                if reason in ("sign_in_required", "authentication_required"):
                    # Watch only the local file until login or shutdown.
                    delay = float("inf") if revision else 2.0
                    self._mode = "oidc"
                elif (
                    record
                    and not record.token
                    and reason == "identity_provider_unavailable"
                ):
                    delay = record.check_after
                else:
                    failures += 1
                    delay = retry_delay(failures)
                self._report_failure(reason, delay)
            finally:
                if renewal:
                    renewal.cancel()
                    await asyncio.gather(renewal, return_exceptions=True)
                await self._close_ws()
                self._connected = False
            if delay > 0 and not self._stopped:
                await self._wait_for_retry(delay, previous_revision)

    async def _registration_credentials(
        self, rejected_token: str | None
    ) -> tuple[dict[str, str], BridgeCredential | None]:
        provider = self.config.credential_provider
        if provider and self._mode is None:
            self._mode = await self._auth_mode()
        if self._mode == "oidc" and provider:
            record = await asyncio.to_thread(provider, rejected_token)
            return ({"access_token": record.token} if record.token else {}), record
        if self._mode == "local_open":
            return {}, None
        if self._mode == "static_server_token":
            token = self.config.server_token
            return ({"server_token": token} if token else {}), None
        credentials = await self._join_credentials()
        if self._mode == "oidc" and "access_token" not in credentials:
            raise BridgeConnectionError("sign_in_required")
        return credentials, None

    async def _auth_mode(self) -> str:
        async with httpx.AsyncClient(
            timeout=10, verify=os.environ.get("REQUESTS_CA_BUNDLE") or True
        ) as client:
            response = await client.get(
                self._bridge_http_url("/bridge/v1/authentication")
            )
        if response.status_code == 404:
            return "legacy"
        response.raise_for_status()
        try:
            mode = response.json()["authentication"]["mode"]
        except (ValueError, KeyError, TypeError):
            mode = None
        if mode not in ("oidc", "local_open", "static_server_token"):
            raise BridgeConnectionError("invalid_response")
        return mode

    async def _renew_while_connected(self, record: BridgeCredential) -> None:
        provider = self.config.credential_provider
        assert provider is not None
        connected_token = record.token
        while record.state != "sign_in_required" and not self._stopped:
            revision = self.config.credential_revision
            previous_revision = revision() if revision else None
            await self._wait_for_retry(max(0.1, record.check_after), previous_revision)
            if self._stopped:
                return
            record = await asyncio.to_thread(provider, None)
            if record.state == "sign_in_required":
                self._report_failure(record.state, record.check_after)
            if record.state == "sign_in_required" or (record.token and record.token != connected_token):
                # A WebSocket keeps its joining identity. Rejoin promptly when
                # login or refresh replaces the credential, including a fast
                # logout/login that completes between renewal checks.
                if record.token and record.token != connected_token:
                    self._credential_changed = True
                if self._ws is not None:
                    await self._ws.close()
                return
            if record.state != "available":
                self._report_failure(record.state, record.check_after)

    def _notice(self, message: str, level: int) -> None:
        log.log(level, "%s", message)
        if not self.test_mode:
            print(f"[bridge] {message}")

    def _report_state(self, state: str) -> None:
        """Tell the observer, if any, how the connection is."""
        if self.on_state is not None:
            self.on_state(state)

    def _report_failure(self, reason: str, delay: float) -> None:
        if reason == self._failure:
            return
        self._failure = reason
        if reason in {"sign_in_required", "authentication_required"}:
            self._report_state("sign_in_required")
            if self.on_login_state:
                self.on_login_state("sign_in_required")
            message = "Bridge sign-in required. Run crystal-lattice auth login bridge in this server's project directory."
        else:
            self._report_state(
                "disconnected" if reason == "bridge_unavailable" else "error"
            )
            messages = {
                "identity_provider_unavailable": "Identity provider temporarily unavailable. Saved login retained.",
                "invalid_token": "Bridge rejected the renewed login. Check the bridge issuer, client ID and audience.",
                "invalid_server_token": "Bridge rejected the static server token. Check the configured server token.",
                "invalid_response": "Bridge returned an unrecognized protocol response. Check the bridge URL and version.",
            }
            message = (
                messages.get(reason, "Bridge connection unavailable.")
                + f" Retrying in {max(1, round(delay))} seconds."
            )
        self._notice(message, logging.WARNING)

    async def _wait_for_retry(
        self, delay: float, previous_revision: object = None
    ) -> None:
        revision = self.config.credential_revision
        deadline = time.monotonic() + delay
        while (remaining := deadline - time.monotonic()) > 0:
            if revision and revision() != previous_revision:
                return
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    min(remaining, 2.0) if revision else remaining,
                )
                return
            except asyncio.TimeoutError:
                continue

    async def stop(self) -> None:
        """Request graceful shutdown of the bridge connection."""

        self._stopped = True
        self._stop_event.set()
        await self._close_ws()
        await self._release_local_lock()
        self._report_state("disconnected")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _close_ws(self) -> None:
        await self._cancel_inflight_http_tasks()
        ws = self._ws
        self._ws = None
        self._registered = False
        if ws is None:
            return
        try:
            await ws.close()
        except Exception:  # pragma: no cover - defensive
            log.debug("Error while closing bridge WebSocket", exc_info=True)

    async def _cancel_inflight_http_tasks(self) -> None:
        self._chunked_requests.clear()
        current = asyncio.current_task()
        tasks = [task for task in self._inflight_http_tasks if task is not current]
        if not tasks:
            return

        for task in tasks:
            task.cancel()

        await asyncio.gather(*tasks, return_exceptions=True)
        self._inflight_http_tasks.difference_update(tasks)
        self._inflight_v2_tasks = {
            request_id: task
            for request_id, task in self._inflight_v2_tasks.items()
            if task not in tasks
        }

    def _track_http_task(
        self,
        coro: Any,
        *,
        event: str,
        request_id: Any,
    ) -> None:
        task = asyncio.create_task(coro)
        self._inflight_http_tasks.add(task)

        def _done(done_task: asyncio.Task[Any]) -> None:
            self._inflight_http_tasks.discard(done_task)
            try:
                done_task.result()
            except asyncio.CancelledError:
                return
            except Exception as exc:  # pragma: no cover - defensive logging
                _repeats.error(
                    "http_task_failed",
                    "Bridge HTTP task failed event=%s request_id=%s: %s",
                    event,
                    request_id,
                    exc,
                    exc_info=(type(exc), exc, exc.__traceback__),
                )

        task.add_done_callback(_done)

    def _track_v2_http_task(self, payload: Dict[str, Any]) -> None:
        request_id = payload.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            return

        existing = self._inflight_v2_tasks.pop(request_id, None)
        if existing is not None:
            existing.cancel()

        task = asyncio.create_task(self._handle_http_request_v2(payload))
        self._inflight_v2_tasks[request_id] = task
        self._inflight_http_tasks.add(task)

        def _done(done_task: asyncio.Task[Any]) -> None:
            self._inflight_http_tasks.discard(done_task)
            if self._inflight_v2_tasks.get(request_id) is done_task:
                self._inflight_v2_tasks.pop(request_id, None)
            try:
                done_task.result()
            except asyncio.CancelledError:
                return
            except Exception as exc:  # pragma: no cover - defensive logging
                _repeats.error(
                    "http_v2_task_failed",
                    "Bridge HTTP v2 task failed request_id=%s: %s",
                    request_id,
                    exc,
                    exc_info=(type(exc), exc, exc.__traceback__),
                )

        task.add_done_callback(_done)

    async def _join_channel(self, credentials: Dict[str, str] | None = None) -> None:
        assert self._ws is not None
        if credentials is None:
            credentials = await self._join_credentials()
        await self._ws.send(
            self._phoenix_message(
                f"server:{self.config.server_id}", "phx_join", credentials
            )
        )
        payload = await self._read_reply()
        if payload.get("status") == "ok":
            return
        response = payload.get("response")
        reason = response.get("reason") if isinstance(response, dict) else None
        if reason not in (
            "authentication_required",
            "invalid_token",
            "invalid_server_token",
            "identity_provider_unavailable",
        ):
            reason = "invalid_response"
        raise BridgeConnectionError(reason)

    async def _read_reply(self) -> dict:
        assert self._ws is not None
        try:
            data = json.loads(await self._ws.recv())
            if data["event"] == "phx_reply" and isinstance(data["payload"], dict):
                return data["payload"]
        except (ValueError, TypeError, KeyError):
            pass
        raise BridgeConnectionError("invalid_response")

    async def _join_credentials(self) -> Dict[str, str]:
        provider = self.config.access_token_provider
        if provider is not None:
            value = await asyncio.to_thread(provider)
            if inspect.isawaitable(value):
                value = await value
            if isinstance(value, str) and value:
                return {"access_token": value}

        if isinstance(self.config.server_token, str) and self.config.server_token:
            return {"server_token": self.config.server_token}

        return {}

    async def _register_server(self) -> bool:
        assert self._ws is not None
        payload = {
            "server_id": self.config.server_id,
            "display_name": self.config.display_name,
            "computer_name": self.config.computer_name,
            "location": self.config.location,
            "instance_id": self.instance_id,
        }
        msg = self._phoenix_message(
            f"server:{self.config.server_id}", "register", payload
        )
        await self._ws.send(msg)

        payload = await self._read_reply()
        if payload.get("status") == "ok":
            self._registered = True
            if not self._ever_registered and not self._failure:
                self._notice(
                    f"Registered server with bridge as '{self.config.display_name}'",
                    logging.INFO,
                )
            return True

        response = payload.get("response")
        reason = response.get("reason") if isinstance(response, dict) else None
        if reason == "already_registered":
            self._notice(
                "Server ID already registered. Check for another running server with this ID.",
                logging.WARNING,
            )
            return False
        raise BridgeConnectionError("invalid_response")

    async def _handle_messages(self) -> None:
        """Main message loop: handle events from the bridge."""

        assert self._ws is not None

        async for message in self._ws:
            data = json.loads(message)
            event = data.get("event")
            payload = data.get("payload") or {}

            if event == "pairing_requested":
                self._handle_pairing_requested(payload)
            elif event == "paired":
                self._handle_paired(payload)
            elif event == "http_request":
                self._track_http_task(
                    self._handle_http_request(payload),
                    event=event,
                    request_id=payload.get("request_id"),
                )
            elif event == "http_request_init":
                await self._handle_http_request_init(payload)
            elif event == "http_request_chunk":
                await self._handle_http_request_chunk(payload)
            elif event == "http_request_end":
                prepared = self._consume_chunked_request_end(payload)
                if prepared is not None:
                    self._track_http_task(
                        self._complete_chunked_request(prepared),
                        event=event,
                        request_id=prepared.get("request_id"),
                    )
            elif event == "http_request_v2":
                self._track_v2_http_task(payload)
            elif event == "http_request_v2_cancel":
                self._handle_http_request_v2_cancel(payload)
            elif event == "superseded":
                await self._handle_superseded(payload)
                break
            elif (
                event in ("phx_close", "phx_error")
                and data.get("topic") == f"server:{self.config.server_id}"
            ):
                # Phoenix can close the channel at token expiry and keep
                # the socket open. Reconnect with a fresh join credential.
                return
            elif event == "phx_reply":
                # Replies are handled synchronously where needed.
                continue

            if self._stopped:
                break
        if (
            not self._stopped
            and self._connected
            and self._failure != "sign_in_required"
        ):
            raise BridgeConnectionError("bridge_unavailable")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _handle_pairing_requested(self, payload: Dict[str, Any]) -> None:
        code = payload.get("code")
        self.pairing_code = code

        log.info("Bridge pairing requested")
        if self.test_mode:
            return

        # User-facing banner so the 6-digit code is always visible even
        # when logging is not configured for this module.
        print("\n" + "=" * 70)
        print("PAIRING CODE: " + str(code))
        print("=" * 70)
        print("A client is requesting to pair with this server.")
        print("\nEnter this 6-digit code in the client app:")
        print(f"\n    >>> {code} <<<")
        print("\nOnce paired, the client will be able to send HTTP requests ")
        print("through the bridge to this server.")
        print("=" * 70 + "\n")

    def _handle_paired(self, payload: Dict[str, Any]) -> None:
        session_id = payload.get("session_id")
        self.session_id = session_id

        log.info("Client paired successfully")
        if self.test_mode:
            return

        print("\n" + "=" * 70)
        print("✅ Client paired successfully")
        print("=" * 70)
        print("\nThe client can now make HTTP requests through the bridge.")
        print("Use the mobile app to issue requests to this server.")
        print("=" * 70 + "\n")

    async def _handle_superseded(self, payload: Dict[str, Any]) -> None:
        reason = payload.get("reason")
        log.warning(
            "Bridge client superseded: server_id=%s display_name=%s instance_id=%s reason=%s",
            self.config.server_id,
            self.config.display_name,
            self.instance_id,
            reason,
        )

        if not self.test_mode:
            print(
                f"[bridge] superseded by another server connection (server_id={self.config.server_id}, instance_id={self.instance_id})"
            )
            if reason:
                print(f"[bridge] superseded reason: {reason}")

        await self.stop()

        if self.config.exit_on_superseded and not self.test_mode:
            self._terminate_current_process()

    async def _handle_http_request(self, payload: Dict[str, Any]) -> None:
        """Handle ``http_request`` forwarded from the bridge."""

        if self._ws is None:  # pragma: no cover - defensive
            return

        request_id = payload.get("request_id")
        method = (payload.get("method") or "GET").upper()
        path = payload.get("path") or "/"
        body = payload.get("body")

        if self.test_mode:
            log.info("Bridge HTTP %s %s (request_id=%s)", method, path, request_id)
        else:
            self._debug_print(f"http_request request_id={request_id} {method} {path}")

        headers = payload.get("headers") or {}
        response = await self.execute_local_request(method, path, body, headers=headers)
        await self._send_http_response_maybe_chunked(
            str(request_id),
            int(response["status"]),
            response.get("headers") or {},
            response.get("body") or "",
        )

    def _handle_http_request_v2_cancel(self, payload: Dict[str, Any]) -> None:
        request_id = payload.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            return
        task = self._inflight_v2_tasks.get(request_id)
        if task is not None:
            task.cancel()

    async def _handle_http_request_v2(self, payload: Dict[str, Any]) -> None:
        """Execute a v2 bridge request without sending body bytes over WebSocket."""

        request_id = payload.get("request_id")
        method = (payload.get("method") or "GET").upper()
        path = payload.get("path") or "/"
        headers = payload.get("headers") or {}
        request_body_present = payload.get("request_body_present") is True

        if not isinstance(request_id, str) or not request_id:
            return

        request_body_path = payload.get("request_body_path")
        request_body_token = payload.get("request_body_token")
        response_body_path = payload.get("response_body_path")
        response_body_token = payload.get("response_body_token")

        if (
            not isinstance(response_body_path, str)
            or not isinstance(response_body_token, str)
            or (
                request_body_present
                and (
                    not isinstance(request_body_path, str)
                    or not isinstance(request_body_token, str)
                )
            )
        ):
            log.warning("Invalid bridge HTTP v2 metadata request_id=%s", request_id)
            return

        bridge_timeout = httpx.Timeout(self.config.http_timeout_seconds)

        try:
            async with httpx.AsyncClient(timeout=bridge_timeout) as bridge_http:
                if request_body_present:
                    assert isinstance(request_body_path, str)
                    assert isinstance(request_body_token, str)
                    async with bridge_http.stream(
                        "GET",
                        self._bridge_http_url(request_body_path),
                        headers={"Authorization": f"Bearer {request_body_token}"},
                    ) as request_body_response:
                        request_body_response.raise_for_status()
                        await self._proxy_http_v2_local_response(
                            bridge_http=bridge_http,
                            request_id=request_id,
                            method=method,
                            path=path,
                            headers=headers,
                            request_content=request_body_response.aiter_raw(),
                            response_body_path=response_body_path,
                            response_body_token=response_body_token,
                        )
                else:
                    await self._proxy_http_v2_local_response(
                        bridge_http=bridge_http,
                        request_id=request_id,
                        method=method,
                        path=path,
                        headers=headers,
                        request_content=None,
                        response_body_path=response_body_path,
                        response_body_token=response_body_token,
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            _repeats.error(
                "http_v2_request_failed",
                "Bridge HTTP v2 request failed request_id=%s method=%s path=%s",
                request_id,
                method,
                path,
            )
            await self._send_http_v2_error_response(
                request_id=request_id,
                response_body_path=response_body_path,
                response_body_token=response_body_token,
                error=exc,
            )

    async def _proxy_http_v2_local_response(
        self,
        *,
        bridge_http: httpx.AsyncClient,
        request_id: str,
        method: str,
        path: str,
        headers: Dict[str, Any],
        request_content: Any,
        response_body_path: str,
        response_body_token: str,
    ) -> None:
        outgoing_headers = self._http_v2_request_headers(headers)

        async with httpx.AsyncClient(
            timeout=self.config.http_timeout_seconds
        ) as local_http:
            async with local_http.stream(
                method,
                self._local_http_url(path),
                headers=outgoing_headers,
                content=request_content,
            ) as local_response:
                response_headers = self._http_v2_response_headers(
                    dict(local_response.headers)
                )
                await self._send_http_v2_response_init(
                    request_id,
                    local_response.status_code,
                    response_headers,
                )

                upload_response = await bridge_http.put(
                    self._bridge_http_url(response_body_path),
                    headers={"Authorization": f"Bearer {response_body_token}"},
                    content=local_response.aiter_raw(),
                )
                upload_response.raise_for_status()

    async def _send_http_v2_response_init(
        self,
        request_id: str,
        status: int,
        headers: Dict[str, str],
    ) -> None:
        async with self._ws_send_lock:
            if self._ws is None:
                raise RuntimeError("Bridge WebSocket is not connected")
            message = self._phoenix_message(
                f"server:{self.config.server_id}",
                "http_response_v2_init",
                {
                    "request_id": request_id,
                    "status": status,
                    "headers": headers,
                },
            )
            await self._ws.send(message)

    async def _send_http_v2_error_response(
        self,
        *,
        request_id: str,
        response_body_path: str,
        response_body_token: str,
        error: Exception,
    ) -> None:
        if self._ws is None:
            return

        body = json.dumps({"error": str(error)}).encode("utf-8")
        try:
            await self._send_http_v2_response_init(
                request_id,
                502,
                {"content-type": "application/json"},
            )
            async with httpx.AsyncClient(
                timeout=self.config.http_timeout_seconds
            ) as bridge_http:
                response = await bridge_http.put(
                    self._bridge_http_url(response_body_path),
                    headers={"Authorization": f"Bearer {response_body_token}"},
                    content=body,
                )
                response.raise_for_status()
        except Exception:
            log.debug(
                "Unable to upload bridge HTTP v2 error response request_id=%s",
                request_id,
                exc_info=True,
            )

    def _bridge_http_url(self, path: str) -> str:
        base = self.config.bridge_http_base or _derive_bridge_http_base(
            self.config.bridge_url
        )
        normalized_path = path if path.startswith("/") else f"/{path}"
        return base.rstrip("/") + normalized_path

    def _local_http_url(self, path: str) -> str:
        normalized_path = path if path.startswith("/") else f"/{path}"
        return self.config.local_http_base.rstrip("/") + normalized_path

    def _http_v2_request_headers(self, headers: Dict[str, Any]) -> Dict[str, str]:
        blocked = {
            "host",
            "content-length",
            "transfer-encoding",
            "connection",
            "keep-alive",
            "proxy-authenticate",
            "proxy-authorization",
            "te",
            "trailer",
            "upgrade",
            "accept-encoding",
        }
        outgoing: Dict[str, str] = {}
        if isinstance(headers, dict):
            for key, value in headers.items():
                if (
                    isinstance(key, str)
                    and isinstance(value, str)
                    and key.lower() not in blocked
                ):
                    outgoing[key] = value
        outgoing["Accept-Encoding"] = "identity"
        return outgoing

    def _http_v2_response_headers(self, headers: Dict[str, Any]) -> Dict[str, str]:
        blocked = {
            "content-length",
            "content-encoding",
            "transfer-encoding",
            "connection",
            "keep-alive",
            "proxy-authenticate",
            "proxy-authorization",
            "te",
            "trailer",
            "upgrade",
        }
        return {
            key: value
            for key, value in headers.items()
            if isinstance(key, str)
            and isinstance(value, str)
            and key.lower() not in blocked
        }

    async def _handle_http_request_init(self, payload: Dict[str, Any]) -> None:
        if self._ws is None:  # pragma: no cover - defensive
            return

        request_id = payload.get("request_id")
        method = (payload.get("method") or "GET").upper()
        path = payload.get("path") or "/"
        headers = payload.get("headers") or {}

        if not isinstance(request_id, str) or not request_id:
            return

        self._debug_print(
            f"http_request_init request_id={request_id} {method} {path} body_length_bytes={payload.get('body_length_bytes')}"
        )

        self._chunked_requests[request_id] = {
            "method": method,
            "path": path,
            "headers": headers,
            "chunks": [],
            "bytes_received": 0,
            "error": None,
        }

    async def _handle_http_request_chunk(self, payload: Dict[str, Any]) -> None:
        request_id = payload.get("request_id")
        seq = payload.get("seq")
        chunk = payload.get("chunk")

        if not isinstance(request_id, str) or not request_id:
            return

        state = self._chunked_requests.get(request_id)
        if state is None:
            return

        if state.get("error") is not None:
            return

        if not isinstance(seq, int) or seq != len(state["chunks"]):
            state["error"] = {
                "status": 400,
                "body": json.dumps({"error": "invalid_chunk_sequence"}),
            }
            # Stop buffering to avoid unbounded memory growth.
            state["chunks"] = []
            return

        if not isinstance(chunk, str):
            chunk = ""

        # Enforce a maximum total body size.
        chunk_size = len(chunk.encode("utf-8"))
        next_size = int(state.get("bytes_received") or 0) + chunk_size
        if next_size > self.config.max_body_bytes:
            state["error"] = {
                "status": 413,
                "body": json.dumps({"error": "payload_too_large"}),
            }
            state["chunks"] = []
            return

        state["chunks"].append(chunk)
        state["bytes_received"] = next_size

        self._debug_print(
            f"http_request_chunk request_id={request_id} seq={seq} bytes_received={next_size}"
        )

    async def _handle_http_request_end(self, payload: Dict[str, Any]) -> None:
        prepared = self._consume_chunked_request_end(payload)
        if prepared is not None:
            await self._complete_chunked_request(prepared)

    def _consume_chunked_request_end(
        self, payload: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        if self._ws is None:  # pragma: no cover - defensive
            return None

        request_id = payload.get("request_id")
        final_seq = payload.get("final_seq")

        if not isinstance(request_id, str) or not request_id:
            return None

        self._debug_print(
            f"http_request_end request_id={request_id} final_seq={final_seq}"
        )

        state = self._chunked_requests.pop(request_id, None)
        if state is None:
            return None

        error = state.get("error")
        chunks = state.get("chunks") or []

        if not isinstance(final_seq, int) or final_seq != len(chunks) - 1:
            error = {
                "status": 400,
                "body": json.dumps({"error": "invalid_final_seq"}),
            }

        if error is not None:
            return {
                "request_id": request_id,
                "error": error,
            }

        method = state.get("method") or "GET"
        path = state.get("path") or "/"
        headers = state.get("headers") or {}
        body = "".join(chunks)

        self._debug_print(
            f"http_request_reassembled request_id={request_id} body_bytes={len(body.encode('utf-8'))}"
        )

        return {
            "request_id": request_id,
            "method": method,
            "path": path,
            "headers": headers,
            "body": body,
        }

    async def _complete_chunked_request(self, prepared: Dict[str, Any]) -> None:
        request_id = prepared["request_id"]
        error = prepared.get("error")
        if error is not None:
            await self._send_http_response(
                request_id, error["status"], {}, error["body"]
            )
            return

        method = prepared.get("method") or "GET"
        path = prepared.get("path") or "/"
        headers = prepared.get("headers") or {}
        body = prepared.get("body") or ""

        response = await self.execute_local_request(method, path, body, headers=headers)
        await self._send_http_response_maybe_chunked(
            request_id,
            response["status"],
            response.get("headers") or {},
            response.get("body") or "",
        )

    async def _send_http_response(
        self, request_id: str, status: int, headers: Dict[str, Any], body: str
    ) -> None:
        async with self._ws_send_lock:
            await self._send_http_response_unlocked(request_id, status, headers, body)

    async def _send_http_response_unlocked(
        self, request_id: str, status: int, headers: Dict[str, Any], body: str
    ) -> None:
        assert self._ws is not None
        msg = self._phoenix_message(
            f"server:{self.config.server_id}",
            "http_response",
            {
                "request_id": request_id,
                "status": status,
                "headers": headers,
                "body": body,
            },
        )
        await self._ws.send(msg)

    async def _send_http_response_maybe_chunked(
        self,
        request_id: str,
        status: int,
        headers: Dict[str, Any],
        body: str,
    ) -> None:
        async with self._ws_send_lock:
            assert self._ws is not None

            body_bytes = len(body.encode("utf-8"))
            if body_bytes <= self.config.response_chunking_threshold_bytes:
                self._debug_print(
                    f"http_response request_id={request_id} status={status} body_bytes={body_bytes} threshold={self.config.response_chunking_threshold_bytes}"
                )
                await self._send_http_response_unlocked(
                    request_id, status, headers, body
                )
                return

            self._debug_print(
                f"http_response_chunked request_id={request_id} status={status} body_bytes={body_bytes} threshold={self.config.response_chunking_threshold_bytes} chunk_size_bytes={self.config.request_chunk_size_bytes}"
            )

            init_msg = self._phoenix_message(
                f"server:{self.config.server_id}",
                "http_response_init",
                {
                    "request_id": request_id,
                    "status": status,
                    "headers": headers,
                    "body_encoding": "utf8",
                    "body_length_bytes": body_bytes,
                    "chunk_size_bytes": self.config.request_chunk_size_bytes,
                },
            )
            await self._ws.send(init_msg)

            chunk_size = max(1, int(self.config.request_chunk_size_bytes - 2048))
            chunks = [body[i : i + chunk_size] for i in range(0, len(body), chunk_size)]
            for idx, chunk in enumerate(chunks):
                chunk_msg = self._phoenix_message(
                    f"server:{self.config.server_id}",
                    "http_response_chunk",
                    {
                        "request_id": request_id,
                        "seq": idx,
                        "chunk": chunk,
                    },
                )
                await self._ws.send(chunk_msg)

                self._debug_print(
                    f"http_response_chunk request_id={request_id} seq={idx}/{len(chunks) - 1}"
                )

            end_msg = self._phoenix_message(
                f"server:{self.config.server_id}",
                "http_response_end",
                {
                    "request_id": request_id,
                    "final_seq": len(chunks) - 1,
                },
            )
            await self._ws.send(end_msg)

    # ------------------------------------------------------------------
    # Local HTTP proxying
    # ------------------------------------------------------------------

    async def execute_local_request(
        self,
        method: str,
        path: str,
        body: Optional[str],
        *,
        headers: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute an HTTP request against the local FastAPI server.

        ``path`` is appended to the configured ``local_http_base``; it is
        expected to be an absolute path such as ``"/api/data"`` or
        ``"/sessions"``.
        """

        base = self.config.local_http_base.rstrip("/")
        if not path.startswith("/"):
            path = "/" + path
        url = base + path

        outgoing_headers: Dict[str, str] = {}
        if headers and isinstance(headers, dict):
            for key, value in headers.items():
                if not isinstance(key, str):
                    continue
                if isinstance(value, str):
                    outgoing_headers[key] = value
        content: Optional[bytes] = None

        if body is not None:
            # The bridge payload always represents JSON as a UTF-8 string.
            if not any(k.lower() == "content-type" for k in outgoing_headers.keys()):
                outgoing_headers["Content-Type"] = "application/json"
            content = body.encode("utf-8")

        try:
            async with httpx.AsyncClient(
                timeout=self.config.http_timeout_seconds
            ) as client:
                resp = await client.request(
                    method, url, headers=outgoing_headers, content=content
                )

            return {
                "status": resp.status_code,
                "headers": dict(resp.headers),
                "body": resp.text,
            }
        except Exception as exc:  # pragma: no cover - environment / connectivity
            log.exception("Error executing local HTTP request via bridge: %s", exc)
            return {
                "status": 500,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": str(exc)}),
            }

    # ------------------------------------------------------------------
    # Optional local single-instance guard
    # ------------------------------------------------------------------

    def _lockfile_path(self) -> Path:
        return (
            Path.home() / ".crystal" / "bridge_locks" / f"{self.config.server_id}.lock"
        )

    async def _acquire_local_lock(self) -> None:
        if self._local_lock_fd is not None:
            return

        path = self._lockfile_path()
        path.parent.mkdir(parents=True, exist_ok=True)

        def _write_lock(fd: int) -> None:
            payload = {
                "pid": os.getpid(),
                "started_at": time.time(),
                "argv": sys.argv,
                "local_http_base": self.config.local_http_base,
                "instance_id": self.instance_id,
            }
            os.write(fd, (json.dumps(payload) + "\n").encode("utf-8"))

        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            _write_lock(fd)
            self._local_lock_fd = fd
            self._local_lock_path = path
            return
        except FileExistsError:
            pass

        existing = self._read_lockfile(path)
        existing_pid = existing.get("pid")

        if isinstance(existing_pid, int) and self._pid_alive(existing_pid):
            if not self.config.takeover_local:
                raise RuntimeError(
                    f"bridge server_id={self.config.server_id} already running (pid={existing_pid}); "
                    "stop the other process or use --bridge-takeover-local"
                )

            log.warning(
                "Bridge local takeover: attempting to terminate pid=%s for server_id=%s",
                existing_pid,
                self.config.server_id,
            )
            self._terminate_pid(existing_pid)

            deadline = time.time() + 3.0
            while time.time() < deadline and self._pid_alive(existing_pid):
                await asyncio.sleep(0.1)

            if self._pid_alive(existing_pid):
                raise RuntimeError(
                    f"timed out waiting for pid={existing_pid} to exit for server_id={self.config.server_id}"
                )

        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass

        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        _write_lock(fd)
        self._local_lock_fd = fd
        self._local_lock_path = path

    async def _release_local_lock(self) -> None:
        fd = self._local_lock_fd
        path = self._local_lock_path
        self._local_lock_fd = None
        self._local_lock_path = None

        if fd is not None:
            try:
                os.close(fd)
            except Exception:
                pass

        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except Exception:
                pass

    def _read_lockfile(self, path: Path) -> Dict[str, Any]:
        try:
            raw = path.read_text(encoding="utf-8").strip()
            if not raw:
                return {}
            data = json.loads(raw)
            if not isinstance(data, dict):
                return {}
            pid = data.get("pid")
            if isinstance(pid, str) and pid.isdigit():
                data["pid"] = int(pid)
            return data
        except Exception:
            return {}

    def _pid_alive(self, pid: int) -> bool:
        if pid <= 0:
            return False

        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except Exception:
            return True
        else:
            return True

    def _terminate_pid(self, pid: int) -> None:
        os.kill(pid, signal.SIGTERM)

    def _terminate_current_process(self) -> None:
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            raise SystemExit(0)


def _derive_bridge_http_base(bridge_url: str) -> str:
    parsed = urlsplit(bridge_url)
    if parsed.scheme not in {"ws", "wss", "http", "https"}:
        raise ValueError(f"Unsupported bridge URL scheme: {parsed.scheme!r}")

    scheme = {
        "ws": "http",
        "wss": "https",
        "http": "http",
        "https": "https",
    }[parsed.scheme]
    path = parsed.path.rstrip("/")
    if path.endswith("/ws/websocket"):
        path = path[: -len("/ws/websocket")]
    elif path.endswith("/ws"):
        path = path[: -len("/ws")]

    return urlunsplit((scheme, parsed.netloc, path, "", "")).rstrip("/")
