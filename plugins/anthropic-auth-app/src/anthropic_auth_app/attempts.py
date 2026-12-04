"""Private in-memory Anthropic OAuth attempt lifecycle primitives."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
import hmac
import threading
import uuid
from urllib.parse import parse_qs, urlparse

from .protocol import AuthorizationRequest


class AttemptLifecycleError(RuntimeError):
    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(f"Anthropic OAuth attempt failed: {classification}")


class _AttemptState(str, Enum):
    PENDING_CALLBACK = "pending_callback"
    MANUAL_INPUT_REQUIRED = "manual_input_required"
    AUTHENTICATED = "authenticated"
    FAILED = "failed"
    CANCELED = "canceled"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


_TERMINAL_STATES = {
    _AttemptState.AUTHENTICATED,
    _AttemptState.FAILED,
    _AttemptState.CANCELED,
    _AttemptState.EXPIRED,
    _AttemptState.SUPERSEDED,
}


def _utc(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)


@dataclass(frozen=True)
class AttemptStatus:
    state: str
    login_id: str
    method: str
    started_at: datetime
    expires_at: datetime
    safe_error_code: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "state": self.state,
            "login_id": self.login_id,
            "method": self.method,
            "started_at": self.started_at.isoformat().replace("+00:00", "Z"),
            "expires_at": self.expires_at.isoformat().replace("+00:00", "Z"),
            "safe_error_code": self.safe_error_code,
        }


@dataclass(frozen=True, repr=False)
class ExchangeContext:
    login_id: str
    verifier: str
    state: str
    redirect_uri: str

    def __repr__(self) -> str:
        return f"ExchangeContext(login_id={self.login_id!r}, secrets='<redacted>')"


@dataclass(frozen=True, repr=False)
class ManualCompletion:
    code: str
    state: str

    def __repr__(self) -> str:
        return "ManualCompletion(secrets='<redacted>')"


def parse_manual_completion(
    value: str,
    *,
    expected_redirect_uri: str,
) -> ManualCompletion:
    """Parse an exact callback URL, ``code#state``, or state-bearing query."""

    text = value.strip()
    if not text:
        raise AttemptLifecycleError("manual_input_empty")

    parsed = urlparse(text)
    if parsed.scheme or parsed.netloc:
        expected = urlparse(expected_redirect_uri)
        if (
            parsed.scheme != expected.scheme
            or parsed.netloc != expected.netloc
            or parsed.path != expected.path
            or parsed.params != expected.params
            or parsed.fragment
        ):
            raise AttemptLifecycleError("callback_target_mismatch")
        return _manual_completion_from_query(parsed.query)

    if "#" in text:
        if text.count("#") != 1:
            raise AttemptLifecycleError("manual_input_malformed")
        code, state = text.split("#", 1)
        if not code or not state:
            raise AttemptLifecycleError("manual_input_missing_state")
        return ManualCompletion(code=code, state=state)

    if "=" not in text:
        raise AttemptLifecycleError("bare_code_rejected")
    return _manual_completion_from_query(text)


def _manual_completion_from_query(query: str) -> ManualCompletion:
    values = parse_qs(query, keep_blank_values=True)
    code_values = values.get("code") or []
    state_values = values.get("state") or []
    error_values = values.get("error") or []
    if error_values and code_values:
        raise AttemptLifecycleError("callback_conflicting_results")
    if error_values:
        raise AttemptLifecycleError("authorization_denied")
    if len(code_values) != 1 or len(state_values) != 1:
        raise AttemptLifecycleError("manual_input_malformed")
    code = code_values[0]
    state = state_values[0]
    if not code or not state:
        raise AttemptLifecycleError("manual_input_missing_state")
    return ManualCompletion(code=code, state=state)


@dataclass(repr=False)
class _LoginAttempt:
    login_id: str
    method: str
    state: _AttemptState
    started_at: datetime
    expires_at: datetime
    oauth_state: str
    verifier: str
    redirect_uri: str
    authorization_url: str
    callback_claimed: bool = False
    safe_error_code: str | None = None


class AttemptRegistry:
    """One active attempt per credential target with redacted public status."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._active_id: str | None = None
        self._attempts: dict[str, _LoginAttempt] = {}

    def start(
        self,
        authorization: AuthorizationRequest,
        *,
        method: str,
        now: datetime | None = None,
        ttl_seconds: int = 10 * 60,
    ) -> AttemptStatus:
        if method not in {"browser", "manual"}:
            raise AttemptLifecycleError("invalid_method")
        if ttl_seconds <= 0:
            raise AttemptLifecycleError("invalid_ttl")
        started_at = _utc(now)
        with self._lock:
            self._supersede_active()
            login_id = str(uuid.uuid4())
            attempt = _LoginAttempt(
                login_id=login_id,
                method=method,
                state=(
                    _AttemptState.PENDING_CALLBACK
                    if method == "browser"
                    else _AttemptState.MANUAL_INPUT_REQUIRED
                ),
                started_at=started_at,
                expires_at=started_at + timedelta(seconds=ttl_seconds),
                oauth_state=authorization.state,
                verifier=authorization.verifier,
                redirect_uri=authorization.redirect_uri,
                authorization_url=authorization.authorize_url,
            )
            self._attempts[login_id] = attempt
            self._active_id = login_id
            return self._status(attempt)

    def authorization_url(self, login_id: str) -> str:
        with self._lock:
            return self._attempt(login_id).authorization_url

    def active_status(
        self,
        *,
        now: datetime | None = None,
    ) -> AttemptStatus | None:
        with self._lock:
            if self._active_id is None:
                return None
            attempt = self._attempt(self._active_id)
            self._expire_if_due(attempt, _utc(now))
            return (
                self._status(attempt) if attempt.state not in _TERMINAL_STATES else None
            )

    def latest_status(
        self,
        *,
        now: datetime | None = None,
    ) -> AttemptStatus | None:
        with self._lock:
            if not self._attempts:
                return None
            attempt = self._attempts[next(reversed(self._attempts))]
            self._expire_if_due(attempt, _utc(now))
            return self._status(attempt)

    def status(
        self,
        login_id: str,
        *,
        now: datetime | None = None,
    ) -> AttemptStatus:
        with self._lock:
            attempt = self._attempt(login_id)
            self._expire_if_due(attempt, _utc(now))
            return self._status(attempt)

    def claim_callback(
        self,
        login_id: str,
        *,
        callback_state: str,
        now: datetime | None = None,
    ) -> ExchangeContext:
        with self._lock:
            attempt = self._attempt(login_id)
            self._expire_if_due(attempt, _utc(now))
            if self._active_id != login_id:
                raise AttemptLifecycleError("stale_attempt")
            if attempt.state not in {
                _AttemptState.PENDING_CALLBACK,
                _AttemptState.MANUAL_INPUT_REQUIRED,
            }:
                raise AttemptLifecycleError("attempt_not_pending")
            if not hmac.compare_digest(attempt.oauth_state, callback_state):
                raise AttemptLifecycleError("state_mismatch")
            if attempt.callback_claimed:
                raise AttemptLifecycleError("callback_already_claimed")
            attempt.callback_claimed = True
            return ExchangeContext(
                login_id=attempt.login_id,
                verifier=attempt.verifier,
                state=attempt.oauth_state,
                redirect_uri=attempt.redirect_uri,
            )

    def ensure_committable(self, login_id: str) -> None:
        with self._lock:
            attempt = self._attempt(login_id)
            if self._active_id != login_id:
                raise AttemptLifecycleError("stale_attempt")
            if attempt.state not in {
                _AttemptState.PENDING_CALLBACK,
                _AttemptState.MANUAL_INPUT_REQUIRED,
            }:
                raise AttemptLifecycleError("attempt_not_pending")
            if not attempt.callback_claimed:
                raise AttemptLifecycleError("callback_not_claimed")

    def supersede_active(self) -> AttemptStatus | None:
        with self._lock:
            if self._active_id is None:
                return None
            attempt = self._attempt(self._active_id)
            if attempt.state not in _TERMINAL_STATES:
                attempt.state = _AttemptState.SUPERSEDED
            self._active_id = None
            return self._status(attempt)

    def clear(self) -> None:
        with self._lock:
            self._active_id = None
            self._attempts.clear()

    def complete(self, login_id: str) -> AttemptStatus:
        return self._transition(login_id, _AttemptState.AUTHENTICATED)

    def fail(self, login_id: str, safe_error_code: str) -> AttemptStatus:
        if not safe_error_code:
            raise AttemptLifecycleError("invalid_error_code")
        return self._transition(
            login_id,
            _AttemptState.FAILED,
            safe_error_code=safe_error_code,
        )

    def cancel(self, login_id: str) -> AttemptStatus:
        return self._transition(login_id, _AttemptState.CANCELED)

    def expire(self, login_id: str) -> AttemptStatus:
        return self._transition(login_id, _AttemptState.EXPIRED)

    def _transition(
        self,
        login_id: str,
        next_state: _AttemptState,
        *,
        safe_error_code: str | None = None,
    ) -> AttemptStatus:
        with self._lock:
            attempt = self._attempt(login_id)
            if self._active_id != login_id:
                raise AttemptLifecycleError("stale_attempt")
            if attempt.state in _TERMINAL_STATES:
                raise AttemptLifecycleError("attempt_terminal")
            attempt.state = next_state
            attempt.safe_error_code = safe_error_code
            self._active_id = None
            return self._status(attempt)

    def _attempt(self, login_id: str) -> _LoginAttempt:
        attempt = self._attempts.get(login_id)
        if attempt is None:
            raise AttemptLifecycleError("attempt_not_found")
        return attempt

    def _supersede_active(self) -> None:
        if self._active_id is None:
            return
        attempt = self._attempts.get(self._active_id)
        if attempt is not None and attempt.state not in _TERMINAL_STATES:
            attempt.state = _AttemptState.SUPERSEDED
        self._active_id = None

    def _expire_if_due(self, attempt: _LoginAttempt, now: datetime) -> None:
        if attempt.state not in _TERMINAL_STATES and now >= attempt.expires_at:
            attempt.state = _AttemptState.EXPIRED
            if self._active_id == attempt.login_id:
                self._active_id = None

    @staticmethod
    def _status(attempt: _LoginAttempt) -> AttemptStatus:
        return AttemptStatus(
            state=attempt.state.value,
            login_id=attempt.login_id,
            method=attempt.method,
            started_at=attempt.started_at,
            expires_at=attempt.expires_at,
            safe_error_code=attempt.safe_error_code,
        )

    def __repr__(self) -> str:
        with self._lock:
            return (
                "AttemptRegistry("
                f"attempt_count={len(self._attempts)}, "
                f"active={self._active_id is not None})"
            )
