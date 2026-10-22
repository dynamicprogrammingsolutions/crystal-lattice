"""Approved Anthropic OAuth protocol constants and deterministic client."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
import ssl
from typing import Any, Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    Request,
    build_opener,
)

import certifi


ANTHROPIC_CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
ANTHROPIC_SCOPES = (
    "org:create_api_key",
    "user:profile",
    "user:inference",
    "user:sessions:claude_code",
    "user:mcp_servers",
    "user:file_upload",
)
ANTHROPIC_AUTHORIZE_ENDPOINT = "https://claude.ai/oauth/authorize"
ANTHROPIC_TOKEN_ENDPOINT = "https://platform.claude.com/v1/oauth/token"
ANTHROPIC_CALLBACK_BIND_HOST = "127.0.0.1"
ANTHROPIC_CALLBACK_PORT = 53692
ANTHROPIC_CALLBACK_PATH = "/callback"
ANTHROPIC_CALLBACK_URI = (
    f"http://localhost:{ANTHROPIC_CALLBACK_PORT}{ANTHROPIC_CALLBACK_PATH}"
)
ANTHROPIC_USER_AGENT = "claude-cli/2.1.251"
ANTHROPIC_X_APP = "cli"
ANTHROPIC_OAUTH_BETAS = ("claude-code-20250219", "oauth-2025-04-20")
ANTHROPIC_SYSTEM_IDENTITY = "You are Claude Code, Anthropic's official CLI for Claude."
CLAUDE_CODE_TOOL_NAMES = (
    "Read",
    "Write",
    "Edit",
    "Bash",
    "Grep",
    "Glob",
    "AskUserQuestion",
    "EnterPlanMode",
    "ExitPlanMode",
    "KillShell",
    "NotebookEdit",
    "Skill",
    "Task",
    "TaskOutput",
    "TodoWrite",
    "WebFetch",
    "WebSearch",
)
_CLAUDE_CODE_TOOL_LOOKUP = {name.lower(): name for name in CLAUDE_CODE_TOOL_NAMES}
CRYSTAL_LATTICE_FREEFORM_IDENTITY = "crystal-lattice"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RESPONSE_BYTES = 64 * 1024
DEFAULT_REFRESH_MARGIN_SECONDS = 5 * 60


def redact_sensitive_text(
    text: str,
    sensitive_values: tuple[str, ...] | list[str],
) -> str:
    """Replace known non-empty sensitive values in bounded diagnostic text."""

    redacted = text
    for value in sensitive_values:
        if value:
            redacted = redacted.replace(value, "<redacted>")
    return redacted[:500]


def canonicalize_claude_code_tool_name(name: str) -> str:
    """Return Claude Code's canonical casing for a known tool name."""

    return _CLAUDE_CODE_TOOL_LOOKUP.get(name.lower(), name)


class OAuthProtocolError(RuntimeError):
    """A bounded protocol error that never includes provider bodies or secrets."""

    def __init__(
        self,
        stage: str,
        classification: str,
        *,
        http_status: int | None = None,
    ) -> None:
        self.stage = stage
        self.classification = classification
        self.http_status = http_status
        suffix = f" (HTTP {http_status})" if http_status is not None else ""
        super().__init__(f"Anthropic OAuth {stage} failed: {classification}{suffix}")


class _TransportFailure(Exception):
    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(classification)


@dataclass(frozen=True)
class OAuthHttpResponse:
    status: int
    body: bytes
    headers: Mapping[str, str]
    url: str


class OAuthHttpTransport(Protocol):
    def post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        *,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> OAuthHttpResponse:
        """POST JSON without following redirects."""

        ...


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(
        self,
        req: Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        _ = (req, fp, code, msg, headers, newurl)
        return None


def _verified_ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=certifi.where())


def _read_bounded(response: Any, max_response_bytes: int) -> bytes:
    content_length = response.headers.get("Content-Length")
    if isinstance(content_length, str):
        try:
            if int(content_length) > max_response_bytes:
                raise _TransportFailure("response_too_large")
        except ValueError:
            pass
    body = response.read(max_response_bytes + 1)
    if len(body) > max_response_bytes:
        raise _TransportFailure("response_too_large")
    return body


class UrllibOAuthTransport:
    """Verified HTTPS JSON transport with bounded bodies and no redirects."""

    def __init__(self, *, ssl_context: ssl.SSLContext | None = None) -> None:
        self._opener = build_opener(
            _NoRedirectHandler(),
            HTTPSHandler(context=ssl_context or _verified_ssl_context()),
        )

    def post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        *,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> OAuthHttpResponse:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = Request(
            url,
            data=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": CRYSTAL_LATTICE_FREEFORM_IDENTITY,
            },
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=timeout_seconds) as response:
                return OAuthHttpResponse(
                    status=int(response.status),
                    body=_read_bounded(response, max_response_bytes),
                    headers=dict(response.headers.items()),
                    url=str(response.geturl()),
                )
        except HTTPError as exc:
            if 300 <= exc.code < 400:
                response_body = b""
            else:
                try:
                    response_body = _read_bounded(exc, max_response_bytes)
                except _TransportFailure:
                    raise
            return OAuthHttpResponse(
                status=int(exc.code),
                body=response_body,
                headers=dict(exc.headers.items()) if exc.headers is not None else {},
                url=str(exc.geturl()),
            )
        except _TransportFailure:
            raise
        except (URLError, OSError, TimeoutError) as exc:
            raise _TransportFailure("transport_error") from exc


@dataclass(frozen=True)
class OAuthProtocolConfig:
    client_id: str = ANTHROPIC_CLIENT_ID
    scopes: tuple[str, ...] = ANTHROPIC_SCOPES
    authorize_endpoint: str = ANTHROPIC_AUTHORIZE_ENDPOINT
    token_endpoint: str = ANTHROPIC_TOKEN_ENDPOINT
    redirect_uri: str = ANTHROPIC_CALLBACK_URI
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES
    refresh_margin_seconds: int = DEFAULT_REFRESH_MARGIN_SECONDS

    def __post_init__(self) -> None:
        if not self.client_id:
            raise ValueError("client_id must be non-empty")
        if not self.scopes or any(not scope for scope in self.scopes):
            raise ValueError("scopes must contain non-empty values")
        if not self.authorize_endpoint or not self.token_endpoint:
            raise ValueError("OAuth endpoints must be non-empty")
        if not self.redirect_uri:
            raise ValueError("redirect_uri must be non-empty")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_response_bytes <= 0:
            raise ValueError("max_response_bytes must be positive")
        if self.refresh_margin_seconds < 0:
            raise ValueError("refresh_margin_seconds must be non-negative")

    @property
    def scope(self) -> str:
        return " ".join(self.scopes)


@dataclass(frozen=True, repr=False)
class AuthorizationRequest:
    authorize_url: str
    state: str
    verifier: str
    challenge: str
    redirect_uri: str

    def __repr__(self) -> str:
        return (
            "AuthorizationRequest("
            f"redirect_uri={self.redirect_uri!r}, secrets='<redacted>')"
        )


@dataclass(frozen=True, repr=False)
class OAuthTokenSet:
    access_token: str
    refresh_token: str
    token_type: str
    obtained_at: datetime
    expires_at: datetime
    scope: str | None = None

    def needs_refresh(
        self,
        *,
        now: datetime | None = None,
        margin_seconds: int = DEFAULT_REFRESH_MARGIN_SECONDS,
    ) -> bool:
        current = now or datetime.now(timezone.utc)
        return current + timedelta(seconds=margin_seconds) >= self.expires_at

    def __repr__(self) -> str:
        return (
            "OAuthTokenSet("
            f"token_type={self.token_type!r}, obtained_at={self.obtained_at!r}, "
            f"expires_at={self.expires_at!r}, scope={self.scope!r}, "
            "tokens='<redacted>')"
        )


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _utc(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)


class OAuthProtocolClient:
    """Anthropic OAuth request builder and token exchange/refresh client."""

    def __init__(
        self,
        config: OAuthProtocolConfig | None = None,
        *,
        transport: OAuthHttpTransport | None = None,
    ) -> None:
        self.config = config or OAuthProtocolConfig()
        self._transport = transport or UrllibOAuthTransport()

    def create_authorization_request(self) -> AuthorizationRequest:
        verifier = secrets.token_urlsafe(64)
        state = secrets.token_urlsafe(32)
        while state == verifier:
            state = secrets.token_urlsafe(32)
        challenge = _base64url(hashlib.sha256(verifier.encode("ascii")).digest())
        query = urlencode(
            {
                "code": "true",
                "client_id": self.config.client_id,
                "response_type": "code",
                "redirect_uri": self.config.redirect_uri,
                "scope": self.config.scope,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "state": state,
            }
        )
        return AuthorizationRequest(
            authorize_url=f"{self.config.authorize_endpoint}?{query}",
            state=state,
            verifier=verifier,
            challenge=challenge,
            redirect_uri=self.config.redirect_uri,
        )

    def exchange_authorization_code(
        self,
        *,
        code: str,
        state: str,
        verifier: str,
        redirect_uri: str | None = None,
        now: datetime | None = None,
    ) -> OAuthTokenSet:
        if not code or not state or not verifier:
            raise OAuthProtocolError("authorization_code_exchange", "invalid_input")
        payload = {
            "grant_type": "authorization_code",
            "client_id": self.config.client_id,
            "code": code,
            "state": state,
            "redirect_uri": redirect_uri or self.config.redirect_uri,
            "code_verifier": verifier,
        }
        response = self._post(
            "authorization_code_exchange",
            self.config.token_endpoint,
            payload,
        )
        return self._parse_token_response(
            response,
            stage="authorization_code_exchange",
            now=now,
        )

    def refresh(
        self,
        refresh_token: str,
        *,
        now: datetime | None = None,
    ) -> OAuthTokenSet:
        if not refresh_token:
            raise OAuthProtocolError("refresh", "invalid_input")
        payload = {
            "grant_type": "refresh_token",
            "client_id": self.config.client_id,
            "refresh_token": refresh_token,
        }
        response = self._post("refresh", self.config.token_endpoint, payload)
        return self._parse_token_response(response, stage="refresh", now=now)

    def _post(
        self,
        stage: str,
        url: str,
        payload: Mapping[str, Any],
    ) -> OAuthHttpResponse:
        try:
            response = self._transport.post_json(
                url,
                payload,
                timeout_seconds=self.config.timeout_seconds,
                max_response_bytes=self.config.max_response_bytes,
            )
        except _TransportFailure as exc:
            raise OAuthProtocolError(stage, exc.classification) from exc
        if len(response.body) > self.config.max_response_bytes:
            raise OAuthProtocolError(stage, "response_too_large")
        if 300 <= response.status < 400:
            raise OAuthProtocolError(
                stage,
                "redirect_rejected",
                http_status=response.status,
            )
        if response.url and response.url != url:
            raise OAuthProtocolError(stage, "redirect_rejected")
        if not 200 <= response.status < 300:
            if response.status == 429:
                classification = "rate_limited"
            elif 400 <= response.status < 500:
                classification = "provider_rejected"
            elif response.status >= 500:
                classification = "provider_unavailable"
            else:
                classification = "http_error"
            raise OAuthProtocolError(
                stage,
                classification,
                http_status=response.status,
            )
        return response

    def _parse_token_response(
        self,
        response: OAuthHttpResponse,
        *,
        stage: str,
        now: datetime | None,
    ) -> OAuthTokenSet:
        try:
            payload = json.loads(
                response.body.decode("utf-8"),
                object_pairs_hook=_strict_json_object,
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OAuthProtocolError(stage, "malformed_json") from exc
        if not isinstance(payload, dict):
            raise OAuthProtocolError(stage, "malformed_token_response")
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token")
        expires_in = payload.get("expires_in")
        if (
            not isinstance(access_token, str)
            or not access_token
            or not isinstance(refresh_token, str)
            or not refresh_token
            or isinstance(expires_in, bool)
            or not isinstance(expires_in, (int, float))
            or expires_in <= 0
        ):
            raise OAuthProtocolError(stage, "malformed_token_response")
        token_type = payload.get("token_type")
        if not isinstance(token_type, str) or not token_type:
            token_type = "Bearer"
        elif token_type.lower() != "bearer":
            raise OAuthProtocolError(stage, "malformed_token_response")
        else:
            token_type = "Bearer"
        scope = payload.get("scope")
        obtained_at = _utc(now)
        return OAuthTokenSet(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type=token_type,
            obtained_at=obtained_at,
            expires_at=obtained_at + timedelta(seconds=float(expires_in)),
            scope=scope if isinstance(scope, str) and scope else None,
        )


def _strict_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise json.JSONDecodeError("duplicate object key", key, 0)
        result[key] = value
    return result
