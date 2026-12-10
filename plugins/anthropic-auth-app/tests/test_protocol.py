from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from typing import Any, Iterator, Mapping
from urllib.parse import parse_qs, urlparse

import pytest

from anthropic_auth_app import (
    ANTHROPIC_AUTHORIZE_ENDPOINT,
    ANTHROPIC_CALLBACK_BIND_HOST,
    ANTHROPIC_CALLBACK_PORT,
    ANTHROPIC_CALLBACK_URI,
    ANTHROPIC_CLIENT_ID,
    ANTHROPIC_OAUTH_BETAS,
    ANTHROPIC_SCOPES,
    ANTHROPIC_SYSTEM_IDENTITY,
    ANTHROPIC_TOKEN_ENDPOINT,
    ANTHROPIC_USER_AGENT,
    ANTHROPIC_X_APP,
    CLAUDE_CODE_TOOL_NAMES,
    OAuthHttpResponse,
    OAuthProtocolClient,
    OAuthProtocolConfig,
    OAuthProtocolError,
    UrllibOAuthTransport,
    canonicalize_claude_code_tool_name,
    redact_sensitive_text,
)


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class RecordingTransport:
    def __init__(self, response: OAuthHttpResponse) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        *,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> OAuthHttpResponse:
        self.calls.append(
            {
                "url": url,
                "payload": dict(payload),
                "timeout_seconds": timeout_seconds,
                "max_response_bytes": max_response_bytes,
            }
        )
        return self.response


def token_response(
    *,
    access: str = "access-new",
    refresh: str = "refresh-new",
    expires_in: int = 3600,
    scope: str | None = None,
) -> OAuthHttpResponse:
    payload: dict[str, Any] = {
        "access_token": access,
        "refresh_token": refresh,
        "expires_in": expires_in,
    }
    if scope is not None:
        payload["scope"] = scope
    return OAuthHttpResponse(
        status=200,
        body=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        url=ANTHROPIC_TOKEN_ENDPOINT,
    )


def test_approved_constants_are_exact() -> None:
    assert ANTHROPIC_CLIENT_ID == "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
    assert ANTHROPIC_SCOPES == (
        "org:create_api_key",
        "user:profile",
        "user:inference",
        "user:sessions:claude_code",
        "user:mcp_servers",
        "user:file_upload",
    )
    assert ANTHROPIC_AUTHORIZE_ENDPOINT == "https://claude.ai/oauth/authorize"
    assert ANTHROPIC_TOKEN_ENDPOINT == "https://platform.claude.com/v1/oauth/token"
    assert ANTHROPIC_CALLBACK_BIND_HOST == "127.0.0.1"
    assert ANTHROPIC_CALLBACK_PORT == 53692
    assert ANTHROPIC_CALLBACK_URI == "http://localhost:53692/callback"
    assert ANTHROPIC_USER_AGENT == "claude-cli/2.1.251"
    assert ANTHROPIC_X_APP == "cli"
    assert ANTHROPIC_OAUTH_BETAS == (
        "claude-code-20250219",
        "oauth-2025-04-20",
    )
    assert (
        ANTHROPIC_SYSTEM_IDENTITY
        == "You are Claude Code, Anthropic's official CLI for Claude."
    )
    assert canonicalize_claude_code_tool_name("websearch") == "WebSearch"
    assert canonicalize_claude_code_tool_name("CustomTool") == "CustomTool"
    assert "AskUserQuestion" in CLAUDE_CODE_TOOL_NAMES


def test_authorize_url_matches_reference_with_independent_state() -> None:
    request = OAuthProtocolClient().create_authorization_request()
    parsed = urlparse(request.authorize_url)
    query = parse_qs(parsed.query, keep_blank_values=True)

    assert (
        f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        == ANTHROPIC_AUTHORIZE_ENDPOINT
    )
    assert query == {
        "code": ["true"],
        "client_id": [ANTHROPIC_CLIENT_ID],
        "response_type": ["code"],
        "redirect_uri": [ANTHROPIC_CALLBACK_URI],
        "scope": [" ".join(ANTHROPIC_SCOPES)],
        "code_challenge": [request.challenge],
        "code_challenge_method": ["S256"],
        "state": [request.state],
    }
    assert request.state != request.verifier
    assert request.state not in request.challenge
    assert request.verifier not in request.authorize_url


def test_fixture_protocol_overrides_are_configurable() -> None:
    config = OAuthProtocolConfig(
        client_id="fixture-client",
        scopes=("profile", "inference"),
        authorize_endpoint="http://127.0.0.1:9999/authorize",
        token_endpoint="http://127.0.0.1:9999/token",
        redirect_uri="http://localhost:1234/callback",
        timeout_seconds=1.25,
        max_response_bytes=1234,
        refresh_margin_seconds=12,
    )
    request = OAuthProtocolClient(config).create_authorization_request()
    query = parse_qs(urlparse(request.authorize_url).query)

    assert query["client_id"] == ["fixture-client"]
    assert query["scope"] == ["profile inference"]
    assert query["redirect_uri"] == ["http://localhost:1234/callback"]
    assert request.authorize_url.startswith("http://127.0.0.1:9999/authorize?")


def test_exchange_json_body_and_token_expiry_are_exact() -> None:
    transport = RecordingTransport(token_response(scope="user:inference"))
    client = OAuthProtocolClient(transport=transport)

    tokens = client.exchange_authorization_code(
        code="authorization-code",
        state="oauth-state",
        verifier="pkce-verifier",
        now=NOW,
    )

    assert transport.calls == [
        {
            "url": ANTHROPIC_TOKEN_ENDPOINT,
            "payload": {
                "grant_type": "authorization_code",
                "client_id": ANTHROPIC_CLIENT_ID,
                "code": "authorization-code",
                "state": "oauth-state",
                "redirect_uri": ANTHROPIC_CALLBACK_URI,
                "code_verifier": "pkce-verifier",
            },
            "timeout_seconds": 30.0,
            "max_response_bytes": 64 * 1024,
        }
    ]
    assert tokens.access_token == "access-new"
    assert tokens.refresh_token == "refresh-new"
    assert tokens.token_type == "Bearer"
    assert tokens.obtained_at == NOW
    assert tokens.expires_at == NOW + timedelta(hours=1)
    assert tokens.scope == "user:inference"
    assert not tokens.needs_refresh(now=NOW + timedelta(seconds=3299))
    assert tokens.needs_refresh(now=NOW + timedelta(seconds=3300))


def test_refresh_json_body_rotates_both_tokens_without_scope() -> None:
    transport = RecordingTransport(
        token_response(access="access-2", refresh="refresh-2")
    )
    client = OAuthProtocolClient(transport=transport)

    tokens = client.refresh("refresh-1", now=NOW)

    assert transport.calls[0]["payload"] == {
        "grant_type": "refresh_token",
        "client_id": ANTHROPIC_CLIENT_ID,
        "refresh_token": "refresh-1",
    }
    assert "scope" not in transport.calls[0]["payload"]
    assert tokens.access_token == "access-2"
    assert tokens.refresh_token == "refresh-2"


@pytest.mark.parametrize(
    "body",
    [
        b"not-json",
        b"[]",
        b"{}",
        b'{"access_token":"a","refresh_token":"r","expires_in":0}',
        b'{"access_token":"a","expires_in":3600}',
        b'{"refresh_token":"r","expires_in":3600}',
        b'{"access_token":"a","refresh_token":"r","expires_in":true}',
        b'{"access_token":"a","access_token":"b","refresh_token":"r","expires_in":3600}',
        b'{"access_token":"a","refresh_token":"r","expires_in":3600,"token_type":"secret-scheme"}',
    ],
)
def test_malformed_token_responses_are_bounded_and_redacted(body: bytes) -> None:
    canary = "secret-provider-body"
    transport = RecordingTransport(
        OAuthHttpResponse(
            status=200,
            body=body + canary.encode(),
            headers={},
            url=ANTHROPIC_TOKEN_ENDPOINT,
        )
    )

    with pytest.raises(OAuthProtocolError) as error:
        OAuthProtocolClient(transport=transport).refresh("refresh-secret", now=NOW)

    assert error.value.classification in {"malformed_json", "malformed_token_response"}
    assert canary not in str(error.value)
    assert "refresh-secret" not in str(error.value)


@pytest.mark.parametrize(
    ("status", "classification"),
    [
        (400, "provider_rejected"),
        (401, "provider_rejected"),
        (429, "rate_limited"),
        (500, "provider_unavailable"),
    ],
)
def test_http_errors_do_not_expose_provider_body(
    status: int,
    classification: str,
) -> None:
    canary = "access-token-canary"
    transport = RecordingTransport(
        OAuthHttpResponse(
            status=status,
            body=json.dumps({"error": canary}).encode(),
            headers={},
            url=ANTHROPIC_TOKEN_ENDPOINT,
        )
    )

    with pytest.raises(OAuthProtocolError) as error:
        OAuthProtocolClient(transport=transport).refresh("refresh-canary")

    assert error.value.classification == classification
    assert error.value.http_status == status
    assert canary not in str(error.value)
    assert "refresh-canary" not in str(error.value)


def test_redirect_and_changed_final_url_are_rejected() -> None:
    for response in (
        OAuthHttpResponse(
            status=302,
            body=b"",
            headers={"Location": "https://attacker.test/token"},
            url=ANTHROPIC_TOKEN_ENDPOINT,
        ),
        OAuthHttpResponse(
            status=200,
            body=token_response().body,
            headers={},
            url="https://attacker.test/token",
        ),
    ):
        with pytest.raises(OAuthProtocolError, match="redirect_rejected"):
            OAuthProtocolClient(transport=RecordingTransport(response)).refresh(
                "refresh-secret"
            )


def test_oversized_response_is_rejected_without_parsing() -> None:
    config = OAuthProtocolConfig(max_response_bytes=32)
    response = OAuthHttpResponse(
        status=200,
        body=b"x" * 33,
        headers={},
        url=ANTHROPIC_TOKEN_ENDPOINT,
    )

    with pytest.raises(OAuthProtocolError, match="response_too_large"):
        OAuthProtocolClient(config, transport=RecordingTransport(response)).refresh(
            "refresh-secret"
        )


def test_sensitive_reprs_and_redaction_hide_values() -> None:
    transport = RecordingTransport(
        token_response(access="access-canary", refresh="refresh-canary")
    )
    tokens = OAuthProtocolClient(transport=transport).refresh("old-refresh", now=NOW)
    authorization = OAuthProtocolClient().create_authorization_request()

    assert "access-canary" not in repr(tokens)
    assert "refresh-canary" not in repr(tokens)
    assert authorization.state not in repr(authorization)
    assert authorization.verifier not in repr(authorization)
    assert (
        redact_sensitive_text(
            "code-canary access-canary safe",
            ["code-canary", "access-canary"],
        )
        == "<redacted> <redacted> safe"
    )


class _FixtureHandler(BaseHTTPRequestHandler):
    token_hits = 0

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/token")
            self.end_headers()
            return
        if self.path == "/large":
            body = b"x" * 128
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/token":
            type(self).token_hits += 1
            body = token_response().body
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        _ = (format, args)


@contextmanager
def local_fixture_server() -> Iterator[str]:
    _FixtureHandler.token_hits = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FixtureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_default_transport_does_not_follow_local_fixture_redirect() -> None:
    with local_fixture_server() as base_url:
        config = OAuthProtocolConfig(token_endpoint=f"{base_url}/redirect")
        with pytest.raises(OAuthProtocolError, match="redirect_rejected"):
            OAuthProtocolClient(
                config,
                transport=UrllibOAuthTransport(),
            ).refresh("refresh-secret")

    assert _FixtureHandler.token_hits == 0


def test_default_transport_bounds_local_fixture_response() -> None:
    with local_fixture_server() as base_url:
        config = OAuthProtocolConfig(
            token_endpoint=f"{base_url}/large",
            max_response_bytes=32,
        )
        with pytest.raises(OAuthProtocolError, match="response_too_large"):
            OAuthProtocolClient(
                config,
                transport=UrllibOAuthTransport(),
            ).refresh("refresh-secret")
