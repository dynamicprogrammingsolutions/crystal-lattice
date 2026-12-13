from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import Any

import pytest

from anthropic_plugins.provider import AnthropicProvider
from anthropic_plugins.requests_transport import (
    RequestsAnthropicClient,
    RequestsTransportError,
)


class _Response:
    def __init__(
        self,
        payload: dict[str, Any],
        *,
        status_code: int = 200,
        lines: list[str] | None = None,
    ) -> None:
        self._payload = payload
        self.status_code = status_code
        self.headers = {"Content-Type": "application/json"}
        self.text = str(payload)
        self._lines = lines or []
        self.closed = False

    def json(self) -> dict[str, Any]:
        return self._payload

    def iter_lines(self, *, decode_unicode: bool):
        _ = decode_unicode
        yield from self._lines

    def close(self) -> None:
        self.closed = True


class _Session:
    def __init__(self, responses: list[_Response]) -> None:
        self.responses = list(responses)
        self.requests: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> _Response:
        self.requests.append({"method": method, "url": url, **kwargs})
        return self.responses.pop(0)

    def close(self) -> None:
        return None


def test_requests_transport_models_and_message_payloads() -> None:
    session = _Session(
        [
            _Response({"data": [{"id": "claude-test"}]}),
            _Response(
                {
                    "id": "msg_1",
                    "content": [{"type": "text", "text": "hello"}],
                    "usage": {},
                }
            ),
        ]
    )
    client = RequestsAnthropicClient(
        api_key="secret",
        base_url="https://api.test",
        timeout=30,
        default_headers={"anthropic-version": "2023-06-01"},
        session=session,
    )

    assert client.models.list(limit=25) == [{"id": "claude-test"}]
    response = client.messages.create(
        model="claude-test",
        max_tokens=100,
        messages=[{"role": "user", "content": "hello"}],
        stream=False,
    )
    assert isinstance(response, dict)
    assert response["id"] == "msg_1"
    assert session.requests[0]["url"] == "https://api.test/v1/models"
    assert session.requests[0]["params"] == {"limit": 25}
    assert session.requests[1]["url"] == "https://api.test/v1/messages"
    assert session.requests[1]["headers"]["x-api-key"] == "secret"


def test_requests_transport_stream_parses_anthropic_sse() -> None:
    response = _Response(
        {},
        lines=[
            "event: message_start",
            'data: {"message":{"content":[]}}',
            "",
            "event: message_stop",
            "data: {}",
            "",
        ],
    )
    client = RequestsAnthropicClient(
        api_key="secret",
        base_url="https://api.test",
        timeout=30,
        session=_Session([response]),
    )

    stream = client.messages.create(
        model="claude-test",
        max_tokens=100,
        messages=[],
        stream=True,
    )
    assert list(stream) == [
        {"type": "message_start", "message": {"content": []}},
        {"type": "message_stop"},
    ]


def test_requests_transport_stream_flushes_trailing_event_at_eof() -> None:
    response = _Response(
        {},
        lines=[
            "event: message_start",
            'data: {"message":{"content":[]}}',
            "",
            "event: message_stop",
            "data: {}",
        ],
    )
    client = RequestsAnthropicClient(
        api_key="secret",
        base_url="https://api.test",
        timeout=30,
        session=_Session([response]),
    )

    stream = client.messages.create(
        model="claude-test",
        max_tokens=100,
        messages=[],
        stream=True,
    )

    assert list(stream) == [
        {"type": "message_start", "message": {"content": []}},
        {"type": "message_stop"},
    ]


def test_requests_transport_stream_rejects_eof_before_message_stop() -> None:
    response = _Response(
        {},
        lines=[
            "event: message_start",
            'data: {"message":{"content":[]}}',
            "",
            "event: content_block_start",
            'data: {"index":0,"content_block":{"type":"text","text":""}}',
        ],
    )
    client = RequestsAnthropicClient(
        api_key="secret",
        base_url="https://api.test",
        timeout=30,
        session=_Session([response]),
    )

    stream = client.messages.create(
        model="claude-test",
        max_tokens=100,
        messages=[],
        stream=True,
    )

    with pytest.raises(
        RequestsTransportError,
        match="Anthropic stream ended before message_stop",
    ):
        list(stream)


def test_requests_transport_uses_mutually_exclusive_oauth_bearer() -> None:
    session = _Session([_Response({"data": []})])
    client = RequestsAnthropicClient(
        auth_token="oauth-token",
        base_url="https://api.test",
        timeout=30,
        default_headers={
            "user-agent": "custom-client/1.0",
            "x-app": "cli",
        },
        session=session,
    )

    client.models.list()

    headers = session.requests[0]["headers"]
    assert headers["Authorization"] == "Bearer oauth-token"
    assert "x-api-key" not in headers
    assert headers["user-agent"] == "custom-client/1.0"
    assert headers["x-app"] == "cli"


def test_requests_transport_rejects_ambiguous_or_missing_auth() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        RequestsAnthropicClient(
            api_key="api",
            auth_token="oauth",
            base_url="https://api.test",
            timeout=30,
        )
    with pytest.raises(ValueError, match="exactly one"):
        RequestsAnthropicClient(
            base_url="https://api.test",
            timeout=30,
        )


class _OAuthHTTPHandler(BaseHTTPRequestHandler):
    requests: list[dict[str, Any]] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).requests.append(
            {"method": "GET", "path": self.path, "headers": dict(self.headers)}
        )
        self._respond({"data": [{"id": "claude-local"}]})

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or "0")
        payload = json.loads(self.rfile.read(length).decode())
        type(self).requests.append(
            {
                "method": "POST",
                "path": self.path,
                "headers": dict(self.headers),
                "payload": payload,
            }
        )
        if payload.get("stream"):
            body = (
                'event: message_start\ndata: {"type":"message_start",'
                '"message":{"id":"msg_local","type":"message","role":"assistant",'
                '"model":"claude-local","content":[],"usage":'
                '{"input_tokens":1,"output_tokens":0}}}\n\n'
                'event: message_stop\ndata: {"type":"message_stop"}\n\n'
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._respond(
            {
                "id": "msg_local",
                "content": [{"type": "text", "text": "local"}],
                "usage": {},
            }
        )

    def _respond(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        _ = (format, args)


def test_oauth_requests_transport_crosses_local_http_boundary() -> None:
    _OAuthHTTPHandler.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OAuthHTTPHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = RequestsAnthropicClient(
        auth_token="oauth-local-token",
        base_url=f"http://127.0.0.1:{server.server_port}",
        timeout=5,
        default_headers={
            "user-agent": "custom-client/1.0",
            "x-app": "cli",
        },
    )
    try:
        assert client.models.list() == [{"id": "claude-local"}]
        response = client.messages.create(
            model="claude-local",
            max_tokens=8,
            messages=[{"role": "user", "content": "hello"}],
            betas=["claude-code-20250219", "oauth-2025-04-20"],
            stream=False,
        )
        assert isinstance(response, dict)
    finally:
        client.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert response["id"] == "msg_local"
    for request in _OAuthHTTPHandler.requests:
        assert request["headers"]["Authorization"] == "Bearer oauth-local-token"
        assert "x-api-key" not in request["headers"]
    assert _OAuthHTTPHandler.requests[1]["headers"]["anthropic-beta"] == (
        "claude-code-20250219,oauth-2025-04-20"
    )


@pytest.mark.integration
@pytest.mark.parametrize("transport", ["sdk", "requests"])
@pytest.mark.parametrize("auth_mode", ["api", "oauth"])
@pytest.mark.parametrize(
    ("config", "expected_user_agent"),
    [
        ({}, None),
        ({"user_agent": ""}, None),
        (
            {"user_agent": "", "headers": {"User-Agent": "header-client/1.0"}},
            None,
        ),
        ({"user_agent": "custom-client/1.0"}, "custom-client/1.0"),
        ({"headers": {"User-Agent": "header-client/1.0"}}, "header-client/1.0"),
        ({"headers": {"user-agent": "header-client/1.0"}}, "header-client/1.0"),
        (
            {
                "user_agent": "custom-client/1.0",
                "headers": {"User-Agent": "header-client/1.0"},
            },
            "custom-client/1.0",
        ),
    ],
)
def test_provider_user_agent_on_actual_http_requests(
    transport: str,
    auth_mode: str,
    config: dict[str, Any],
    expected_user_agent: str | None,
) -> None:
    _OAuthHTTPHandler.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OAuthHTTPHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    runtime = (
        SimpleNamespace(effective_mode="oauth", access_token="oauth-local-token")
        if auth_mode == "oauth"
        else None
    )
    client = AnthropicProvider()._client(
        {
            **config,
            "provider_transport": transport,
            "api_key": "local-api-key",
            "base_url": f"http://127.0.0.1:{server.server_port}",
            "timeout": 5,
            "max_retries": 0,
        },
        runtime,
    )
    try:
        client.models.list()
        client.messages.create(
            model="claude-local",
            max_tokens=8,
            messages=[{"role": "user", "content": "hello"}],
            stream=False,
        )
        stream = client.messages.create(
            model="claude-local",
            max_tokens=8,
            messages=[{"role": "user", "content": "hello"}],
            stream=True,
        )
        try:
            assert len(list(stream)) == 2
        finally:
            stream.close()
    finally:
        client.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert len(_OAuthHTTPHandler.requests) == 3
    for request in _OAuthHTTPHandler.requests:
        headers = {key.lower(): value for key, value in request["headers"].items()}
        assert headers.get("user-agent") == expected_user_agent
        if expected_user_agent is None:
            assert "user-agent" not in headers
        if auth_mode == "oauth":
            assert headers["authorization"] == "Bearer oauth-local-token"
            assert headers["x-app"] == "cli"
            assert "x-api-key" not in headers
        else:
            assert headers["x-api-key"] == "local-api-key"
            assert "x-app" not in headers


def test_provider_requests_transport_imports_without_anthropic_sdk() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    script = """
import builtins
real_import = builtins.__import__
def blocked(name, *args, **kwargs):
    if name == "anthropic" or name.startswith("anthropic."):
        raise ImportError("blocked for transport test")
    return real_import(name, *args, **kwargs)
builtins.__import__ = blocked
from anthropic_plugins.provider import AnthropicProvider
provider = AnthropicProvider()
client = provider._client({
    "provider_transport": "requests",
    "api_key": "test-key",
    "base_url": "https://api.test",
})
assert client.__class__.__name__ == "RequestsAnthropicClient"
client.close()
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [
            str(repo_root / "core/python"),
            str(repo_root / "plugins/anthropic-compatible/src"),
        ]
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert completed.returncode == 0, completed.stderr
