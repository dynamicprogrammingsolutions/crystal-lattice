from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict

import pytest

from openai_responses_plugins import openai_responses_websocket as ws
from openai_responses_websocket_fake import (
    CLOSE,
    FakeCodexWebSocketServer,
    invalid_previous_response_events,
)


class _Store:
    """Minimal runtime store with the ``get_or_create`` contract."""

    def __init__(self) -> None:
        self.values: Dict[str, Any] = {}

    def get_or_create(self, key: str, factory: Any) -> Any:
        if key not in self.values:
            self.values[key] = factory()
        return self.values[key]


def _connection(
    server: FakeCodexWebSocketServer, **overrides: Any
) -> ws.ResponsesWebSocketConnection:
    options: Dict[str, Any] = {
        "url": f"ws://127.0.0.1:{server.port}/codex/responses",
        "headers": {"Authorization": "Bearer token-1", "chatgpt-account-id": "acct-1"},
        "user_agent": "OpenAI/Python test",
        "open_timeout": 2.0,
        "recv_timeout": 2.0,
    }
    options.update(overrides)
    return ws.ResponsesWebSocketConnection(**options)


@pytest.fixture
def server() -> Any:
    fake = FakeCodexWebSocketServer().start()
    try:
        yield fake
    finally:
        fake.stop()


def test_websocket_responses_url_derives_scheme_and_path() -> None:
    assert (
        ws.websocket_responses_url("https://chatgpt.com/backend-api/codex")
        == "wss://chatgpt.com/backend-api/codex/responses"
    )
    assert ws.websocket_responses_url("http://127.0.0.1:3999/codex/") == (
        "ws://127.0.0.1:3999/codex/responses"
    )
    assert ws.websocket_responses_url("example.test/api?x=1") == (
        "wss://example.test/api/responses?x=1"
    )


def test_normalize_event_flattens_nested_error_frames() -> None:
    error = {
        "type": "error",
        "status": 400,
        "error": {"type": "invalid_request_error", "message": "bad"},
    }
    flattened = ws.normalize_event(error)
    assert flattened["type"] == "error"
    assert flattened["message"] == "bad"
    assert flattened["status"] == 400
    assert flattened["detail"] == {"type": "invalid_request_error", "message": "bad"}
    plain = {"type": "error", "message": "flat"}
    assert ws.normalize_event(plain) is plain
    assert ws.normalize_event({"type": "response.created"}) == {
        "type": "response.created"
    }


def test_is_previous_response_error_matches_code_or_message() -> None:
    assert ws.is_previous_response_error(
        ws.normalize_event(invalid_previous_response_events()[0])
    )
    assert ws.is_previous_response_error(
        {"type": "error", "code": "previous_response_not_found"}
    )
    assert not ws.is_previous_response_error({"type": "error", "message": "other"})
    assert not ws.is_previous_response_error({"type": "response.completed"})


def test_connection_sends_frame_and_yields_events(
    server: FakeCodexWebSocketServer,
) -> None:
    connection = _connection(server)
    frame = {
        "type": "response.create",
        "model": "gpt-6.2-sol",
        "input": [],
        "stream": True,
    }
    events = list(connection.stream(frame))

    assert [event["type"] for event in events] == [
        "response.created",
        "response.output_text.delta",
        "codex.response.metadata",
        "response.output_item.done",
        "response.completed",
    ]
    assert events[-1]["response"]["id"] == "resp_0001"
    assert connection.last_response_id == "resp_0001"
    assert connection.alive
    assert connection.requests == 1
    assert server.frames == [frame]
    assert server.request_paths == ["/codex/responses"]
    headers = server.handshake_headers[0]
    assert headers["authorization"] == "Bearer token-1"
    assert headers["chatgpt-account-id"] == "acct-1"
    assert headers["user-agent"] == "OpenAI/Python test"
    assert "originator" not in headers


def test_connection_reuses_socket_and_tracks_last_response_id(
    server: FakeCodexWebSocketServer,
) -> None:
    connection = _connection(server)
    list(connection.stream({"type": "response.create", "input": []}))
    list(connection.stream({"type": "response.create", "input": []}))
    assert server.connections == 1
    assert len(server.frames) == 2
    assert connection.last_response_id == "resp_0002"
    assert connection.requests == 2


def test_connection_yields_flattened_error_and_ends_stream(
    server: FakeCodexWebSocketServer,
) -> None:
    server.replies = [invalid_previous_response_events()]
    connection = _connection(server)
    events = list(connection.stream({"type": "response.create", "input": []}))
    assert len(events) == 1
    assert events[0]["type"] == "error"
    assert events[0]["message"] == "Invalid `previous_response_id`."
    assert connection.last_response_id is None
    assert connection.alive


def test_connection_closes_after_server_drop(server: FakeCodexWebSocketServer) -> None:
    server.replies = [CLOSE]
    connection = _connection(server)
    with pytest.raises(ws.ResponsesWebSocketError, match="websocket receive failed"):
        list(connection.stream({"type": "response.create", "input": []}))
    assert not connection.alive
    assert connection.closed
    # The failed connection is not reusable.
    with pytest.raises(ws.ResponsesWebSocketError):
        list(connection.stream({"type": "response.create", "input": []}))


def test_connection_closes_when_stream_is_abandoned(
    server: FakeCodexWebSocketServer,
) -> None:
    connection = _connection(server)
    stream = connection.stream({"type": "response.create", "input": []})
    assert next(stream)["type"] == "response.created"
    stream.close()  # type: ignore[attr-defined]
    assert connection.closed
    assert not connection.alive


def test_connection_skips_non_json_and_non_dict_frames(
    server: FakeCodexWebSocketServer,
) -> None:
    server.replies = [
        {"raw_prefix": ["not json", json.dumps([1, 2]), ""], "events": None}
    ]
    connection = _connection(server)
    events = list(connection.stream({"type": "response.create", "input": []}))
    assert events[0]["type"] == "response.created"
    assert events[-1]["type"] == "response.completed"
    assert connection.last_response_id == "resp_0001"


def test_connection_rejects_second_in_flight_request(
    server: FakeCodexWebSocketServer,
) -> None:
    connection = _connection(server, recv_timeout=0.2)
    connection._lock.acquire()  # noqa: SLF001 - simulate an in-flight request
    with pytest.raises(ws.ResponsesWebSocketError, match="stayed busy"):
        list(connection.stream({"type": "response.create", "input": []}))


def test_connection_handshake_failure_reports_status() -> None:
    class _Unauthorized(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:  # noqa: N802
            self.send_response(401)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002, D102
            return

    httpd = HTTPServer(("127.0.0.1", 0), _Unauthorized)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        port = httpd.server_address[1]
        connection = ws.ResponsesWebSocketConnection(
            url=f"ws://127.0.0.1:{port}/codex/responses",
            headers={"Authorization": "Bearer token-1"},
            open_timeout=2.0,
            recv_timeout=2.0,
        )
        with pytest.raises(
            ws.ResponsesWebSocketError, match="handshake failed"
        ) as info:
            list(connection.stream({"type": "response.create", "input": []}))
        assert info.value.status_code == 401
        assert connection.closed
    finally:
        httpd.shutdown()
        thread.join(timeout=2.0)


def test_connection_handshake_failure_without_server() -> None:
    connection = ws.ResponsesWebSocketConnection(
        url="ws://127.0.0.1:1/codex/responses",
        headers={},
        open_timeout=0.5,
        recv_timeout=0.5,
    )
    with pytest.raises(ws.ResponsesWebSocketError, match="handshake failed") as info:
        list(connection.stream({"type": "response.create", "input": []}))
    assert info.value.status_code is None


def test_pool_reuses_reaps_and_closes(server: FakeCodexWebSocketServer) -> None:
    pool = ws.ResponsesWebSocketPool(idle_timeout=60.0)
    first, reused = pool.acquire("session-a", lambda: _connection(server))
    assert reused is False
    again, reused = pool.acquire("session-a", lambda: _connection(server))
    assert again is first and reused is True
    other, reused = pool.acquire("session-b", lambda: _connection(server))
    assert other is not first and reused is False
    assert pool.keys() == ["session-a", "session-b"]

    pool.idle_timeout = 0.01
    time.sleep(0.02)
    fresh, reused = pool.acquire("session-a", lambda: _connection(server))
    assert fresh is not first and reused is False
    assert first.closed

    assert pool.reap() == 1  # session-b went idle meanwhile
    assert pool.keys() == ["session-a"]

    pool.drop("session-a", fresh)
    assert fresh.closed and pool.keys() == []

    pool.acquire("session-c", lambda: _connection(server))
    pool.close()
    assert pool.keys() == []


def test_pool_from_context_prefers_runtime_store() -> None:
    store = _Store()
    context = {"runtime_store": store}
    pool = ws.pool_from_context(context)
    assert pool is store.values[ws.POOL_STORE_KEY]
    assert ws.pool_from_context(context) is pool

    class _Empty:
        pass

    assert isinstance(
        ws.pool_from_context({"runtime_store": _Empty()}), ws.ResponsesWebSocketPool
    )
    assert isinstance(ws.pool_from_context(None), ws.ResponsesWebSocketPool)


def test_pool_from_context_fallback_is_process_wide(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ws, "_fallback_pool", None)
    first = ws.pool_from_context(None)
    assert ws.pool_from_context({}) is first
    monkeypatch.setattr(ws, "_fallback_pool", None)


def test_connection_thread_safety_of_close(server: FakeCodexWebSocketServer) -> None:
    connection = _connection(server)
    list(connection.stream({"type": "response.create", "input": []}))
    threads = [threading.Thread(target=connection.close) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=2.0)
    assert connection.closed
    assert not connection.alive


def test_frame_is_sent_as_compact_json(server: FakeCodexWebSocketServer) -> None:
    connection = _connection(server)
    frame = {
        "type": "response.create",
        "model": "m",
        "input": [{"role": "user", "content": []}],
        "stream": True,
    }
    list(connection.stream(frame))
    assert server.frames == [frame]
    assert json.dumps(server.frames[0])  # the server parsed a complete JSON document
