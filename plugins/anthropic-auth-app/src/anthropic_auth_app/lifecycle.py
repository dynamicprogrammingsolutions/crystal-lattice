"""Anthropic OAuth login lifecycle and strict attempt-scoped callback listener."""

from __future__ import annotations

from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from typing import Any
from urllib.parse import parse_qs, urlparse
import weakref

from .attempts import (
    AttemptLifecycleError,
    AttemptRegistry,
    AttemptStatus,
    parse_manual_completion,
)
from .credentials import (
    CredentialStore,
    CredentialStoreError,
    OAuthCredential,
)
from .protocol import (
    ANTHROPIC_CALLBACK_BIND_HOST,
    ANTHROPIC_CALLBACK_PATH,
    ANTHROPIC_CALLBACK_PORT,
    OAuthProtocolClient,
    OAuthProtocolError,
)


_SUCCESS_BODY = b"Anthropic authentication completed. You can close this window."
_FAILURE_BODY = (
    b"Anthropic authentication could not be completed. " b"Return to Crystal Lattice."
)
_NOT_FOUND_BODY = b"Anthropic authentication callback route not found."
_METHOD_NOT_ALLOWED_BODY = b"Anthropic authentication callback requires GET."
_OWNERS_LOCK = threading.Lock()
_OWNERS: dict[str, weakref.ReferenceType[LoginLifecycle]] = {}


class LoginLifecycleError(RuntimeError):
    """Safe lifecycle failure with no protocol secrets."""

    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(f"Anthropic OAuth login failed: {classification}")


@dataclass(frozen=True)
class LoginLifecycleConfig:
    callback_bind_host: str = ANTHROPIC_CALLBACK_BIND_HOST
    callback_port: int = ANTHROPIC_CALLBACK_PORT
    callback_path: str = ANTHROPIC_CALLBACK_PATH
    advertised_host: str = "localhost"
    login_timeout_seconds: int = 10 * 60

    def __post_init__(self) -> None:
        if self.callback_bind_host != "127.0.0.1":
            raise ValueError("callback_bind_host must be 127.0.0.1")
        if not 0 < self.callback_port <= 65535:
            raise ValueError("callback_port must be between 1 and 65535")
        if not self.callback_path.startswith("/") or "?" in self.callback_path:
            raise ValueError("callback_path must be an absolute path")
        if not self.advertised_host:
            raise ValueError("advertised_host must be non-empty")
        if self.login_timeout_seconds <= 0:
            raise ValueError("login_timeout_seconds must be positive")

    @property
    def redirect_uri(self) -> str:
        return (
            f"http://{self.advertised_host}:{self.callback_port}"
            f"{self.callback_path}"
        )


@dataclass(frozen=True)
class LoginStart:
    status: AttemptStatus
    authorization_url: str


@dataclass
class _AttemptRuntime:
    login_id: str
    stop_event: threading.Event
    listener: ThreadingHTTPServer | None = None
    listener_thread: threading.Thread | None = None
    timeout_thread: threading.Thread | None = None


@dataclass(frozen=True, repr=False)
class _ParsedCallback:
    state: str
    code: str | None = None
    provider_error: str | None = None


class LoginLifecycle:
    """One active login attempt for one resolved credential path."""

    def __init__(
        self,
        credential_path: str | Path,
        *,
        protocol: OAuthProtocolClient | None = None,
        config: LoginLifecycleConfig | None = None,
    ) -> None:
        self.store = CredentialStore(credential_path)
        self._owner_key = str(self.store.path)
        self.protocol = protocol or OAuthProtocolClient()
        self.config = config or LoginLifecycleConfig()
        if self.protocol.config.redirect_uri != self.config.redirect_uri:
            raise ValueError(
                "OAuth redirect_uri must match the loopback listener declaration"
            )
        self.attempts = AttemptRegistry()
        self._lock = threading.RLock()
        self._runtime: _AttemptRuntime | None = None
        self._closed = False

    def start(
        self,
        method: str,
        *,
        redirect_uri: str | None = None,
    ) -> LoginStart:
        if method not in {"browser", "manual"}:
            raise LoginLifecycleError("invalid_method")
        if redirect_uri is not None:
            if method != "browser":
                raise LoginLifecycleError("redirect_uri_requires_browser")
            if redirect_uri != self.config.redirect_uri:
                raise LoginLifecycleError("redirect_uri_not_allowed")
        self._claim_path_ownership()
        with self._lock:
            if self._closed:
                self._release_path_ownership()
                raise LoginLifecycleError("plugin_closed")
            self._close_runtime_locked()
            authorization = self.protocol.create_authorization_request()
            status = self.attempts.start(
                authorization,
                method=method,
                ttl_seconds=self.config.login_timeout_seconds,
            )
            runtime = _AttemptRuntime(
                login_id=status.login_id,
                stop_event=threading.Event(),
            )
            self._runtime = runtime
            if method == "browser" and redirect_uri is None:
                try:
                    self._start_listener_locked(runtime)
                except OSError:
                    status = self.attempts.fail(
                        status.login_id,
                        "callback_bind_failed",
                    )
                    self._close_runtime_locked()
                    self._release_path_ownership()
                    return LoginStart(status, authorization.authorize_url)
            self._start_timeout_monitor_locked(runtime)
            return LoginStart(status, authorization.authorize_url)

    def complete_manual(self, login_id: str, manual_input: str) -> AttemptStatus:
        try:
            completion = parse_manual_completion(
                manual_input,
                expected_redirect_uri=self.config.redirect_uri,
            )
            return self._exchange(
                login_id,
                code=completion.code,
                callback_state=completion.state,
            )
        except AttemptLifecycleError as exc:
            with self._lock:
                status = self._fail_if_current_locked(
                    login_id,
                    f"manual_{exc.classification}",
                )
                self._close_runtime_if_locked(login_id)
                self._release_path_ownership()
                return status

    def complete_callback_url(
        self,
        redirect_url: str,
        *,
        login_id: str | None = None,
    ) -> AttemptStatus:
        parsed = self._parse_callback_url(redirect_url)
        with self._lock:
            target_id = login_id or self._active_login_id_locked()
        if parsed.provider_error is not None:
            with self._lock:
                self.attempts.claim_callback(
                    target_id,
                    callback_state=parsed.state,
                )
                status = self.attempts.fail(
                    target_id,
                    "authorization_denied",
                )
                self._close_runtime_if_locked(target_id)
                self._release_path_ownership()
                return status
        if parsed.code is None:
            raise LoginLifecycleError("callback_missing_code")
        return self._exchange(
            target_id,
            code=parsed.code,
            callback_state=parsed.state,
        )

    def check_status(self, login_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if login_id is not None:
                status = self.attempts.status(login_id)
            else:
                status = self.attempts.active_status() or self.attempts.latest_status()
            if status is not None:
                if status.state == "expired":
                    self._close_runtime_if_locked(status.login_id)
                    self._release_path_ownership()
                return status.to_dict()
        credential = self.store.read()
        if credential is not None:
            return self._credential_status(credential)
        return {
            "state": "logged_out",
            "login_id": None,
            "method": None,
            "started_at": None,
            "expires_at": None,
            "safe_error_code": None,
        }

    def cancel(self, login_id: str | None = None) -> AttemptStatus:
        with self._lock:
            target_id = login_id or self._active_login_id_locked()
            current = self.attempts.status(target_id)
            if current.state in {
                "authenticated",
                "failed",
                "canceled",
                "expired",
                "superseded",
            }:
                return current
            status = self.attempts.cancel(target_id)
            self._close_runtime_if_locked(target_id)
            self._release_path_ownership()
            return status

    def refresh(self) -> dict[str, Any]:
        try:
            result = self.store.refresh(
                lambda current: self.protocol.refresh(current.refresh_token),
                invalidate_on_error=lambda exc: (
                    isinstance(exc, OAuthProtocolError)
                    and exc.http_status in {400, 401}
                ),
            )
        except CredentialStoreError as exc:
            if exc.classification == "credential_missing":
                return {
                    "state": "logged_out",
                    "login_id": None,
                    "method": None,
                    "started_at": None,
                    "expires_at": None,
                    "safe_error_code": "credential_missing",
                }
            raise LoginLifecycleError(exc.classification) from exc
        except OAuthProtocolError as exc:
            permanent = exc.http_status in {400, 401}
            return {
                "state": "failed",
                "login_id": None,
                "method": None,
                "started_at": None,
                "expires_at": None,
                "safe_error_code": (
                    "refresh_reauthentication_required"
                    if permanent
                    else f"refresh_{exc.classification}"
                ),
            }
        return self._credential_status(result.credential)

    def logout(self) -> dict[str, Any]:
        with self._lock:
            active = self.attempts.active_status()
            if active is not None:
                self.attempts.cancel(active.login_id)
            self.attempts.clear()
            self._close_runtime_locked()
            self._release_path_ownership()
        self.store.logout()
        return {
            "state": "logged_out",
            "login_id": None,
            "method": None,
            "started_at": None,
            "expires_at": None,
            "safe_error_code": None,
        }

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            active = self.attempts.active_status()
            if active is not None:
                self.attempts.cancel(active.login_id)
            self._close_runtime_locked()
            self._release_path_ownership()

    def listener_address(self, login_id: str) -> tuple[str, int] | None:
        with self._lock:
            runtime = self._runtime
            if runtime is None or runtime.login_id != login_id:
                return None
            listener = runtime.listener
            if listener is None:
                return None
            host, port = listener.server_address[:2]
            return str(host), int(port)

    def _exchange(
        self,
        login_id: str,
        *,
        code: str,
        callback_state: str,
    ) -> AttemptStatus:
        with self._lock:
            if not self._owns_path():
                current = self.attempts.status(login_id)
                return current
            exchange = self.attempts.claim_callback(
                login_id,
                callback_state=callback_state,
            )
        try:
            tokens = self.protocol.exchange_authorization_code(
                code=code,
                state=exchange.state,
                verifier=exchange.verifier,
                redirect_uri=exchange.redirect_uri,
            )
        except OAuthProtocolError as exc:
            with self._lock:
                status = self._fail_if_current_locked(
                    login_id,
                    f"exchange_{exc.classification}",
                )
                self._close_runtime_if_locked(login_id)
                self._release_path_ownership()
                return status

        with self._lock:
            if not self._owns_path():
                return self.attempts.status(login_id)
            self.attempts.ensure_committable(login_id)
            try:
                self.store.save_login(
                    OAuthCredential.from_token_set(tokens, revision=1)
                )
            except CredentialStoreError as exc:
                status = self._fail_if_current_locked(
                    login_id,
                    f"credential_{exc.classification}",
                )
                self._close_runtime_if_locked(login_id)
                self._release_path_ownership()
                return status
            status = self.attempts.complete(login_id)
            self._close_runtime_if_locked(login_id)
            self._release_path_ownership()
            return status

    def _fail_if_current_locked(
        self,
        login_id: str,
        error_code: str,
    ) -> AttemptStatus:
        current = self.attempts.status(login_id)
        if current.state in {
            "authenticated",
            "failed",
            "canceled",
            "expired",
            "superseded",
        }:
            return current
        return self.attempts.fail(login_id, error_code)

    def _active_login_id_locked(self) -> str:
        active = self.attempts.active_status()
        if active is None:
            raise LoginLifecycleError("no_active_attempt")
        return active.login_id

    def _start_listener_locked(self, runtime: _AttemptRuntime) -> None:
        owner = self

        class CallbackServer(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True
            block_on_close = False

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                expected_host = (
                    f"{owner.config.advertised_host}:" f"{owner.config.callback_port}"
                )
                if self.headers.get("Host") != expected_host:
                    self._respond(400, _FAILURE_BODY)
                    return
                if parsed.path != owner.config.callback_path:
                    self._respond(404, _NOT_FOUND_BODY)
                    return
                if parsed.params or parsed.fragment:
                    self._respond(400, _FAILURE_BODY)
                    return
                redirect_url = f"{owner.config.redirect_uri}?{parsed.query}"
                try:
                    status = owner.complete_callback_url(
                        redirect_url,
                        login_id=runtime.login_id,
                    )
                except (AttemptLifecycleError, LoginLifecycleError):
                    self._respond(400, _FAILURE_BODY)
                    return
                if status.state == "authenticated":
                    self._respond(200, _SUCCESS_BODY)
                else:
                    self._respond(400, _FAILURE_BODY)

            def do_POST(self) -> None:  # noqa: N802
                self._respond(405, _METHOD_NOT_ALLOWED_BODY)

            def do_HEAD(self) -> None:  # noqa: N802
                self._respond(405, _METHOD_NOT_ALLOWED_BODY)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
                _ = (format, args)

            def _respond(self, status: int, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Pragma", "no-cache")
                self.send_header("Content-Security-Policy", "default-src 'none'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

        listener = CallbackServer(
            (self.config.callback_bind_host, self.config.callback_port),
            CallbackHandler,
        )
        runtime.listener = listener
        listener_thread = threading.Thread(
            target=listener.serve_forever,
            kwargs={"poll_interval": 0.05},
            name=f"anthropic-oauth-listener-{runtime.login_id}",
            daemon=True,
        )
        runtime.listener_thread = listener_thread
        listener_thread.start()

    def _start_timeout_monitor_locked(self, runtime: _AttemptRuntime) -> None:
        timeout_thread = threading.Thread(
            target=self._monitor_timeout,
            args=(runtime,),
            name=f"anthropic-oauth-timeout-{runtime.login_id}",
            daemon=True,
        )
        runtime.timeout_thread = timeout_thread
        timeout_thread.start()

    def _monitor_timeout(self, runtime: _AttemptRuntime) -> None:
        if runtime.stop_event.wait(self.config.login_timeout_seconds):
            return
        with self._lock:
            if self._runtime is not runtime:
                return
            current = self.attempts.status(runtime.login_id)
            if current.state not in {
                "authenticated",
                "failed",
                "canceled",
                "expired",
                "superseded",
            }:
                self.attempts.expire(runtime.login_id)
            self._close_runtime_locked()
            self._release_path_ownership()

    def _close_runtime_if_locked(self, login_id: str) -> None:
        if self._runtime is not None and self._runtime.login_id == login_id:
            self._close_runtime_locked()

    def _close_runtime_locked(self) -> None:
        runtime = self._runtime
        self._runtime = None
        if runtime is None:
            return
        runtime.stop_event.set()
        listener = runtime.listener
        if listener is not None:
            try:
                listener.shutdown()
            except OSError:
                pass
            try:
                listener.server_close()
            except OSError:
                pass
        current_thread = threading.current_thread()
        for thread in (runtime.listener_thread, runtime.timeout_thread):
            if (
                thread is not None
                and thread is not current_thread
                and thread.is_alive()
            ):
                thread.join(timeout=1)

    def _parse_callback_url(self, redirect_url: str) -> _ParsedCallback:
        parsed = urlparse(redirect_url)
        expected = urlparse(self.config.redirect_uri)
        if (
            parsed.scheme != expected.scheme
            or parsed.netloc != expected.netloc
            or parsed.path != expected.path
            or parsed.params
            or parsed.fragment
        ):
            raise LoginLifecycleError("callback_target_mismatch")
        values = parse_qs(parsed.query, keep_blank_values=True)
        unknown = set(values) - {
            "code",
            "state",
            "error",
            "error_description",
        }
        if unknown:
            raise LoginLifecycleError("callback_unknown_query")
        state_values = values.get("state") or []
        code_values = values.get("code") or []
        error_values = values.get("error") or []
        descriptions = values.get("error_description") or []
        if (
            len(state_values) != 1
            or len(code_values) > 1
            or len(error_values) > 1
            or len(descriptions) > 1
            or bool(code_values) == bool(error_values)
        ):
            raise LoginLifecycleError("callback_malformed")
        state = state_values[0]
        if not state:
            raise LoginLifecycleError("callback_missing_state")
        if code_values:
            code = code_values[0]
            if not code:
                raise LoginLifecycleError("callback_missing_code")
            return _ParsedCallback(state=state, code=code)
        provider_error = error_values[0]
        if not provider_error:
            raise LoginLifecycleError("callback_missing_error")
        return _ParsedCallback(state=state, provider_error=provider_error)

    def _claim_path_ownership(self) -> None:
        previous: LoginLifecycle | None = None
        with _OWNERS_LOCK:
            existing = _OWNERS.get(self._owner_key)
            previous = existing() if existing is not None else None
            _OWNERS[self._owner_key] = weakref.ref(self)
        if previous is not None and previous is not self:
            previous._supersede_for_new_owner()

    def _release_path_ownership(self) -> None:
        with _OWNERS_LOCK:
            existing = _OWNERS.get(self._owner_key)
            if existing is not None and existing() is self:
                _OWNERS.pop(self._owner_key, None)

    def _owns_path(self) -> bool:
        with _OWNERS_LOCK:
            existing = _OWNERS.get(self._owner_key)
            return existing is not None and existing() is self

    def _supersede_for_new_owner(self) -> None:
        with self._lock:
            self.attempts.supersede_active()
            self._close_runtime_locked()

    @staticmethod
    def _credential_status(credential: OAuthCredential) -> dict[str, Any]:
        return {
            "state": "authenticated",
            "login_id": None,
            "method": None,
            "started_at": credential.obtained_at.isoformat().replace(
                "+00:00",
                "Z",
            ),
            "expires_at": credential.expires_at.isoformat().replace(
                "+00:00",
                "Z",
            ),
            "safe_error_code": None,
            "credential_revision": credential.revision,
        }


__all__ = [
    "LoginLifecycle",
    "LoginLifecycleConfig",
    "LoginLifecycleError",
    "LoginStart",
]
