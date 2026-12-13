from __future__ import annotations

import json
import threading
import uuid
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, List, Optional, Tuple

import pytest

from openai_responses_plugins.openai_responses_provider import OpenAIResponsesProvider
from openai_responses_plugins.openai_responses_provider import (
    _CHATGPT_RATE_LIMIT_SNAPSHOTS_STATE_KEY,
)
from openai_responses_plugins.chatgpt_rate_limits import parse_rate_limit_event
from openai_responses_plugins.openai_responses_runtime import (
    _SESSION_ID_NAMESPACE,
)
from openai_responses_plugins.openai_responses_runtime import (
    session_routing_headers,
)
from openai_responses_plugins.openai_responses_websocket import (
    POOL_STORE_KEY,
    ResponsesWebSocketError,
)
from openai_responses_websocket_fake import (
    FakeCodexWebSocketServer,
    completed_events,
    function_call_item,
    invalid_previous_response_events,
)


class _Store:
    def __init__(self) -> None:
        self.values: Dict[str, Any] = {}

    def get_or_create(self, key: str, factory: Any) -> Any:
        if key not in self.values:
            self.values[key] = factory()
        return self.values[key]


def _config(server: FakeCodexWebSocketServer, **extra: Any) -> Dict[str, Any]:
    config: Dict[str, Any] = {
        "model": "gpt-6.2-sol",
        "auth_mode": "chatgpt",
        "chatgpt_access_token": "test-access-token",
        "chatgpt_account_id": "acct-1",
        "chatgpt_base_url": server.base_url,
        "provider_transport": "websocket",
        "timeout": 5,
    }
    config.update(extra)
    return config


def _message(role: str, text: str) -> Dict[str, Any]:
    return {
        "type": "message",
        "role": role,
        "content": [{"type": "input_text", "text": text}],
    }


def _history(*turns: str, system: str = "You are precise.") -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = [_message("developer", system)]
    for turn in turns:
        items.append(_message("user", turn))
    return items


def _run(
    provider: OpenAIResponsesProvider,
    history: List[Dict[str, Any]],
    *,
    store: _Store,
    payload_extra: Optional[Dict[str, Any]] = None,
    **config_extra: Any,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]:
    state: Dict[str, Any] = {
        "config": _config(_server_of(store), **config_extra),
        "_request_context": {"runtime_store": store},
    }
    native, state = provider.initialize_request(history, state)
    if payload_extra:
        state["request"]["payload"].update(payload_extra)
    events = list(provider.stream_api(native, state))
    finals: List[Dict[str, Any]] = []
    stream_state = dict(state)
    for event in events:
        _, new_finals, _, stream_state = provider.process_chunk(
            event, history, stream_state
        )
        finals.extend(new_finals)
    return finals, state, stream_state


def _server_of(store: _Store) -> FakeCodexWebSocketServer:
    # Tests register the server on the store under a private key.
    server = getattr(store, "server", None)
    assert isinstance(server, FakeCodexWebSocketServer)
    return server


@pytest.fixture
def server() -> Any:
    fake = FakeCodexWebSocketServer().start()
    try:
        yield fake
    finally:
        fake.stop()


def _store(server: FakeCodexWebSocketServer) -> _Store:
    store = _Store()
    store.server = server  # type: ignore[attr-defined]
    return store


def test_websocket_transport_sends_response_create_frames(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    history = _history("Turn 0")

    finals, state, _ = _run(provider, history, store=store)

    assert server.request_paths == ["/codex/responses"]
    headers = server.handshake_headers[0]
    assert headers["authorization"] == "Bearer test-access-token"
    assert headers["chatgpt-account-id"] == "acct-1"
    assert headers["user-agent"].startswith("OpenAI/Python ")
    assert "originator" not in headers
    assert "openai-beta" not in headers

    frame = server.frames[0]
    assert frame["type"] == "response.create"
    assert frame["stream"] is True
    assert frame["store"] is False
    assert frame["model"] == "gpt-6.2-sol"
    assert "previous_response_id" not in frame
    assert "generate" not in frame
    assert [item["role"] for item in frame["input"]] == ["developer", "user"]

    assert len(finals) == 1
    assert finals[0]["role"] == "assistant"
    assert finals[0]["content"][0]["text"] == "Turn 0"
    assert finals[0]["_metadata"]["response_id"] == "resp_0001"
    assert state["request"]["transport"] == "websocket"
    connection_event = state["request"]["transport_events"][0]
    assert connection_event["kind"] == "connection"
    assert connection_event["continuation"] is False
    assert connection_event["reused"] is False
    assert connection_event["input_items"] == 2
    assert store.values[POOL_STORE_KEY].size == 1


def test_websocket_continuation_sends_only_new_items_over_the_same_connection(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    first_finals, _, _ = _run(
        provider, _history("Turn 0"), store=store, enable_previous_response_id=True
    )
    history = [*_history("Turn 0"), first_finals[0], _message("user", "Turn 1")]

    second_finals, state, _ = _run(
        provider, history, store=store, enable_previous_response_id=True
    )

    assert server.connections == 1
    chained = server.frames[1]
    assert chained["previous_response_id"] == "resp_0001"
    assert [item["role"] for item in chained["input"]] == ["user"]
    assert chained["input"][0]["content"][0]["text"] == "Turn 1"
    assert "instructions" not in chained
    assert "store" in chained and chained["store"] is False
    connection_event = state["request"]["transport_events"][0]
    assert connection_event["continuation"] is True
    assert connection_event["reused"] is True
    assert connection_event["input_items"] == 1
    assert second_finals[0]["_metadata"]["response_id"] == "resp_0002"


def test_websocket_opt_out_sends_full_history_every_time(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    first_finals, _, _ = _run(
        provider, _history("Turn 0"), store=store, enable_previous_response_id=False
    )
    history = [*_history("Turn 0"), first_finals[0], _message("user", "Turn 1")]

    _run(provider, history, store=store, enable_previous_response_id=False)

    second = server.frames[1]
    assert "previous_response_id" not in second
    assert [item["role"] for item in second["input"]] == [
        "developer",
        "user",
        "assistant",
        "user",
    ]


def test_websocket_continuation_retries_full_history_when_the_server_rejects_the_id(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    first_finals, _, _ = _run(
        provider, _history("Turn 0"), store=store, enable_previous_response_id=True
    )
    server.replies = [invalid_previous_response_events()]
    history = [*_history("Turn 0"), first_finals[0], _message("user", "Turn 1")]

    second_finals, state, _ = _run(
        provider, history, store=store, enable_previous_response_id=True
    )

    rejected, retried = server.frames[1], server.frames[2]
    assert rejected["previous_response_id"] == "resp_0001"
    assert "previous_response_id" not in retried
    assert [item["role"] for item in retried["input"]] == [
        "developer",
        "user",
        "assistant",
        "user",
    ]
    assert len(second_finals) == 1
    assert second_finals[0]["_metadata"]["response_id"] == "resp_0002"
    events = state["request"]["transport_events"]
    assert [event["kind"] for event in events] == ["connection", "retry", "connection"]
    assert events[1]["reason"] == "previous_response_not_found"
    assert "Invalid `previous_response_id`" in events[1]["error"]
    assert events[2]["attempt"] == 2
    assert events[2]["continuation"] is False
    assert server.connections == 2


def test_websocket_continuation_is_bound_to_the_pool(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    first_store = _store(server)
    first_finals, _, _ = _run(
        provider,
        _history("Turn 0"),
        store=first_store,
        enable_previous_response_id=True,
    )
    history = [*_history("Turn 0"), first_finals[0], _message("user", "Turn 1")]

    # A new pool (new application) has no connection that produced resp_0001.
    _run(provider, history, store=_store(server), enable_previous_response_id=True)

    assert "previous_response_id" not in server.frames[1]
    assert len(server.frames[1]["input"]) == 4
    assert server.connections == 2


def test_websocket_idle_connections_are_reaped(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    first_finals, _, _ = _run(
        provider,
        _history("Turn 0"),
        store=store,
        enable_previous_response_id=True,
        websocket_idle_timeout_ms=1,
    )
    time.sleep(0.02)
    history = [*_history("Turn 0"), first_finals[0], _message("user", "Turn 1")]

    _run(
        provider,
        history,
        store=store,
        enable_previous_response_id=True,
        websocket_idle_timeout_ms=1,
    )

    assert server.connections == 2
    assert "previous_response_id" not in server.frames[1]


def test_websocket_warmup_ingests_the_prefix_first(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    history = _history("Turn 0")

    finals, state, _ = _run(
        provider,
        history,
        store=store,
        enable_previous_response_id=True,
        websocket_warmup=True,
    )

    warm, real = server.frames[0], server.frames[1]
    assert warm["generate"] is False
    assert [item["role"] for item in warm["input"]] == ["developer"]
    assert "previous_response_id" not in warm
    assert real["previous_response_id"] == "resp_0001"
    assert [item["role"] for item in real["input"]] == ["user"]
    assert "generate" not in real
    assert finals[0]["_metadata"]["response_id"] == "resp_0002"
    kinds = [event["kind"] for event in state["request"]["transport_events"]]
    assert kinds == ["connection", "warmup"]
    warm_event = state["request"]["transport_events"][1]
    assert warm_event["failed"] is False
    assert warm_event["response_id"] == "resp_0001"
    assert warm_event["usage"]["input_tokens"] == 100
    assert state["request"]["transport_events"][0]["warmup"] is True

    # The warm connection is reused for the next turn: no second warm-up.
    second_history = [*history, finals[0], _message("user", "Turn 1")]
    _run(
        provider,
        second_history,
        store=store,
        enable_previous_response_id=True,
        websocket_warmup=True,
    )
    assert len(server.frames) == 3
    assert server.frames[2]["previous_response_id"] == "resp_0002"


def test_websocket_warmup_failure_does_not_fail_the_request(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    server.replies = [
        [
            {
                "type": "error",
                "status": 500,
                "error": {"type": "server_error", "message": "warmup boom"},
            }
        ],
        None,
    ]

    finals, state, _ = _run(
        provider,
        _history("Turn 0"),
        store=store,
        enable_previous_response_id=True,
        websocket_warmup=True,
    )

    assert finals[0]["content"][0]["text"] == "Turn 0"
    kinds = [event["kind"] for event in state["request"]["transport_events"]]
    assert kinds == ["connection", "warmup", "connection"]
    assert state["request"]["transport_events"][1]["failed"] is True
    assert state["request"]["transport_events"][2]["warmup"] is False
    assert "generate" not in server.frames[1]
    assert [item["role"] for item in server.frames[1]["input"]] == ["developer", "user"]
    assert server.connections == 2


def test_websocket_tool_calls_continue_with_function_call_outputs(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    tools = [
        {
            "type": "function",
            "name": "get_round",
            "description": "Return the current round.",
            "parameters": {"type": "object", "properties": {}, "required": []},
            "strict": True,
        }
    ]
    server.replies = [
        completed_events(
            "",
            response_id="resp_tools",
            output_items=[function_call_item("call_1", "get_round", "{}")],
        )
    ]
    history = _history("Turn 0")

    first_finals, state, _ = _run(
        provider,
        history,
        store=store,
        enable_previous_response_id=True,
        payload_extra={"tools": tools},
    )

    assert server.frames[0]["tools"] == tools
    assert first_finals[0]["type"] == "function_call"
    assert first_finals[0]["call_id"] == "call_1"
    assert first_finals[0]["_metadata"]["response_id"] == "resp_tools"

    follow_up = [
        *history,
        first_finals[0],
        {
            "type": "function_call_output",
            "call_id": "call_1",
            "output": json.dumps({"round": 0}),
        },
    ]
    second_finals, state, _ = _run(
        provider,
        follow_up,
        store=store,
        enable_previous_response_id=True,
        payload_extra={"tools": tools},
    )

    frame = server.frames[1]
    assert frame["previous_response_id"] == "resp_tools"
    assert frame["tools"] == tools
    assert [item["type"] for item in frame["input"]] == ["function_call_output"]
    assert frame["input"][0]["call_id"] == "call_1"
    assert second_finals[0]["_metadata"]["response_id"] == "resp_0001"


def test_websocket_transport_never_falls_back_to_http(
    server: FakeCodexWebSocketServer,
) -> None:
    http_requests: List[str] = []

    class _SseStub(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self) -> None:  # noqa: N802
            http_requests.append(self.path)
            body = json.dumps(
                {
                    "type": "response.completed",
                    "response": {"id": "resp_http", "output": []},
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    httpd = HTTPServer(("127.0.0.1", 0), _SseStub)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        port = httpd.server_address[1]
        provider = OpenAIResponsesProvider()
        store = _store(server)
        history = _history("Turn 0")
        state = {
            "config": _config(
                server, chatgpt_base_url=f"http://127.0.0.1:{port}/codex"
            ),
            "_request_context": {"runtime_store": store},
        }
        native, state = provider.initialize_request(history, state)
        with pytest.raises(RuntimeError, match="websocket handshake failed"):
            list(provider.stream_api(native, state))
        assert http_requests == []
        assert server.frames == []
    finally:
        httpd.shutdown()
        thread.join(timeout=2.0)


def test_websocket_transport_surfaces_server_drop_as_a_request_error(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    # Events start streaming, then the server drops the socket: the request
    # has visible output in flight, so it is not retried internally.
    server.replies = [
        {
            "events": completed_events("Turn 0", response_id="resp_0001"),
            "close_after": True,
            "limit": 2,
        }
    ]
    history = _history("Turn 0")
    pool = None

    def _attempt() -> None:
        nonlocal pool
        state = {
            "config": _config(server),
            "_request_context": {"runtime_store": store},
        }
        native, state = provider.initialize_request(history, state)
        with pytest.raises(RuntimeError, match="websocket receive failed"):
            list(provider.stream_api(native, state))
        assert state["request"]["transport_events"][-1]["kind"] == "failed"
        pool = store.values[POOL_STORE_KEY]

    # Stream recovery is opt-in; by default the drop is a request error and
    # nothing is sent over HTTP.
    _attempt()
    assert pool is not None and pool.size == 0
    assert len(server.frames) == 1  # the dropped frame; nothing was retried over HTTP

    # The next request starts from a fresh connection and succeeds.
    server.replies = []
    finals, state, _ = _run(provider, history, store=store)
    assert finals[0]["content"][0]["text"] == "Turn 0"
    assert server.connections == 2
    assert len(server.frames) == 2
    assert state["request"]["transport_events"][0]["reused"] is False


def test_websocket_drop_recovers_on_a_fresh_connection_when_enabled(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    server.replies = [
        {
            "events": completed_events("Turn 0", response_id="resp_0001"),
            "close_after": True,
            "limit": 1,
        },
        None,
    ]
    history = _history("Turn 0")
    state = {
        "config": _config(server),
        "_request_context": {"runtime_store": store},
    }
    native, state = provider.initialize_request(history, state)
    state["request"]["stream_recovery_mode"] = "early_only"
    state["request"]["stream_recovery_retries"] = 1

    events = list(provider.stream_api(native, state))

    assert events[-1]["type"] == "response.completed"
    assert server.connections == 2
    assert len(server.frames) == 2
    reasons = [
        event.get("reason")
        for event in state["request"]["transport_events"]
        if event.get("kind") == "retry"
    ]
    assert reasons == ["stream_recovery"]


def test_websocket_transport_accepts_api_key_auth(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    finals, state, _ = _run(
        provider,
        _history("Turn 0"),
        store=store,
        auth_mode="api_key",
        api_key="sk-test",
        base_url=f"http://127.0.0.1:{server.port}/v1",
    )
    headers = server.handshake_headers[0]
    assert headers["authorization"] == "Bearer sk-test"
    assert "chatgpt-account-id" not in headers
    assert server.request_paths == ["/v1/responses"]
    # API-key requests keep the public API's ``store`` default (no explicit store).
    assert "store" not in server.frames[0]
    assert finals[0]["content"][0]["text"] == "Turn 0"
    assert state["request"]["transport"] == "websocket"


def test_websocket_transport_resolves_auto_auth_to_the_effective_mode(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    # ``auto`` resolves to whichever auth is available; the socket is allowed
    # for both effective modes.
    finals, state, _ = _run(
        provider,
        _history("Turn 0"),
        store=store,
        auth_mode="auto",
        base_url=f"http://127.0.0.1:{server.port}/v1",
    )
    assert finals and finals[0]["role"] == "assistant"
    assert state["request"]["transport"] == "websocket"
    assert len(server.handshake_headers) == 1


def test_websocket_transport_is_streaming_only_for_api_key_auth(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    state = {
        "config": _config(
            server,
            auth_mode="api_key",
            api_key="sk-test",
            base_url=f"http://127.0.0.1:{server.port}/v1",
        ),
        "request": {},
    }
    with pytest.raises(
        RuntimeError, match="provider_transport=websocket requires streaming"
    ):
        provider.call_api(_history("Turn 0"), state)
    assert server.frames == []


def test_transport_defaults_follow_the_auth_mode(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    resolve = provider._resolve_wire_transport  # noqa: SLF001
    # API keys keep HTTP; ChatGPT auth defaults to the socket; explicit wins.
    assert resolve({"auth_mode": "api", "api_key": "k"}) == "http"
    assert resolve({"auth_mode": "chatgpt", "chatgpt_access_token": "t"}) == "websocket"
    assert resolve({"provider_transport": "requests"}) == "http"
    assert resolve({"provider_transport": "sdk", "auth_mode": "chatgpt"}) == "http"
    assert (
        resolve(
            {
                "provider_transport": "websocket",
                "auth_mode": "chatgpt",
                "chatgpt_access_token": "t",
            }
        )
        == "websocket"
    )
    with pytest.raises(ValueError, match="unsupported provider_transport"):
        resolve({"provider_transport": "carrier-pigeon"})
    schema = provider.get_config_schema()
    assert "default" not in schema["provider_transport"]
    assert (
        "Unset: websocket for ChatGPT auth"
        in schema["provider_transport"]["description"]
    )
    assert schema["websocket_warmup"]["default"] is False
    assert schema["websocket_idle_timeout_ms"]["default"] == 60 * 60 * 1000
    assert "websocket_extra_headers" in schema and "websocket_client_metadata" in schema


def test_websocket_extra_headers_and_client_metadata_are_opt_in(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    _run(
        provider,
        _history("Turn 0"),
        store=store,
        websocket_extra_headers={
            "originator": "codex_cli_rs",
            "session_id": "s-1",
            "bad": 1,
        },
        websocket_client_metadata={"thread_id": "t-1", "ignored": 2},
    )
    headers = server.handshake_headers[0]
    assert headers["originator"] == "codex_cli_rs"
    assert headers["session_id"] == "s-1"
    assert "bad" not in headers
    assert server.frames[0]["client_metadata"] == {"thread_id": "t-1"}


def test_websocket_401_handshake_uses_chatgpt_auth_recovery_once(
    server: FakeCodexWebSocketServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    from openai_responses_plugins import openai_responses_websocket as ws_module

    provider = OpenAIResponsesProvider()
    store = _store(server)
    attempts = {"count": 0}
    original_connect = ws_module.ResponsesWebSocketConnection.connect

    def flaky_connect(self: Any) -> None:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise ResponsesWebSocketError(
                "websocket handshake failed: 401", status_code=401
            )
        original_connect(self)

    monkeypatch.setattr(
        ws_module.ResponsesWebSocketConnection, "connect", flaky_connect
    )
    monkeypatch.setattr(
        provider, "_reload_chatgpt_credentials_if_changed", lambda cfg: None
    )
    refreshed: List[str] = []

    def fake_refresh(cfg: Dict[str, Any], *, timeout: float) -> Dict[str, Any]:
        refreshed.append(str(cfg["chatgpt_access_token"]))
        return {**cfg, "chatgpt_access_token": "refreshed-token"}

    monkeypatch.setattr(provider, "_refresh_chatgpt_config", fake_refresh)

    finals, state, _ = _run(provider, _history("Turn 0"), store=store)

    # The rejected attempt never reached the server; the retry carried the
    # refreshed token on its handshake.
    assert attempts["count"] == 2
    assert refreshed == ["test-access-token"]
    assert len(server.handshake_headers) == 1
    assert server.handshake_headers[0]["authorization"] == "Bearer refreshed-token"
    assert finals[0]["content"][0]["text"] == "Turn 0"
    reasons = [
        event.get("reason")
        for event in state["request"]["transport_events"]
        if event.get("kind") == "retry"
    ]
    assert reasons == ["chatgpt_auth_recovery"]


def test_websocket_server_closed_idle_connection_is_replaced_and_retried(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    server.replies = [
        {
            "events": completed_events("Turn 0", response_id="resp_0001"),
            "close_after": True,
        }
    ]
    first_finals, _, _ = _run(
        provider, _history("Turn 0"), store=store, enable_previous_response_id=True
    )
    history = [*_history("Turn 0"), first_finals[0], _message("user", "Turn 1")]

    second_finals, state, _ = _run(
        provider, history, store=store, enable_previous_response_id=True
    )

    assert second_finals[0]["content"][0]["text"] == "Turn 1"
    assert server.connections == 2
    assert len(server.frames) == 2  # nothing reached the stale socket
    retried = server.frames[1]
    assert "previous_response_id" not in retried
    assert [item["role"] for item in retried["input"]] == [
        "developer",
        "user",
        "assistant",
        "user",
    ]
    events = state["request"]["transport_events"]
    assert [event["kind"] for event in events] == ["connection", "retry", "connection"]
    assert events[0]["continuation"] is True and events[0]["reused"] is True
    assert events[1]["reason"] == "websocket_reconnect"
    assert events[2]["attempt"] == 2 and events[2]["continuation"] is False


def test_websocket_idle_closed_socket_reconnects_only_once_per_request(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    server.replies = [
        {
            "events": completed_events("Turn 0", response_id="resp_0001"),
            "close_after": True,
        },
        {
            "events": completed_events("Turn 1", response_id="resp_0002"),
            "close_after": True,
        },
    ]
    _run(provider, _history("Turn 0"), store=store, enable_previous_response_id=True)
    finals, state, _ = _run(
        provider,
        [*_history("Turn 0"), _message("user", "Turn 1")],
        store=store,
        enable_previous_response_id=True,
    )
    assert finals[0]["content"][0]["text"] == "Turn 1"
    # The stale socket was replaced once; the retry's reply closed the new
    # socket again, which only affects the next request.
    assert server.connections == 2
    reasons = [
        event["reason"]
        for event in state["request"]["transport_events"]
        if event["kind"] == "retry"
    ]
    assert reasons == ["websocket_reconnect"]


def test_websocket_handshake_carries_session_routing_ids(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    _run(provider, _history("Turn 0"), store=store)
    headers = server.handshake_headers[0]
    expected = str(uuid.uuid5(_SESSION_ID_NAMESPACE, "default"))
    assert headers["session_id"] == expected
    # The other two Codex ids add nothing over session_id and are not sent.
    assert "conversation_id" not in headers and "x-client-request-id" not in headers
    assert "originator" not in headers


def test_websocket_session_routing_ids_follow_the_session_cache_key(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    state = {
        "config": _config(server),
        "_request_context": {"runtime_store": store},
    }
    native, state = provider.initialize_request(_history("Turn 0"), state)
    state["request"]["payload"]["prompt_cache_key"] = "opcache_abc"
    list(provider.stream_api(native, state))
    expected = str(uuid.uuid5(_SESSION_ID_NAMESPACE, "opcache_abc"))
    assert server.handshake_headers[0]["session_id"] == expected
    # Deterministic: a restart derives the same ids from the persisted key.
    assert session_routing_headers("opcache_abc") == {"session_id": expected}
    assert session_routing_headers("") == {}


def test_websocket_session_routing_ids_can_be_disabled(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    _run(provider, _history("Turn 0"), store=store, chatgpt_session_headers=False)
    headers = server.handshake_headers[0]
    assert not {"session_id", "conversation_id", "x-client-request-id"} & set(headers)


def test_http_chatgpt_requests_carry_the_routing_ids_as_a_hint(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    config = _config(server, provider_transport="sdk")
    assert provider._session_routing_headers(  # noqa: SLF001
        config, {"prompt_cache_key": "opcache_k"}, {"session_id": "sess-1"}
    ) == session_routing_headers("opcache_k")
    # Falls back to the session id; nothing without a session, in API mode, or opted out.
    assert provider._session_routing_headers(
        config, {}, {"session_id": "sess-1"}
    ) == session_routing_headers(
        "sess-1"
    )  # noqa: SLF001
    assert provider._session_routing_headers(config, {}, None) == {}  # noqa: SLF001
    assert (
        provider._session_routing_headers(  # noqa: SLF001
            _config(server, auth_mode="api_key", api_key="k"),
            {"prompt_cache_key": "opcache_k"},
            None,
        )
        == {}
    )
    assert (
        provider._session_routing_headers(  # noqa: SLF001
            _config(server, chatgpt_session_headers=False),
            {"prompt_cache_key": "opcache_k"},
            None,
        )
        == {}
    )
    schema = provider.get_config_schema()
    assert schema["chatgpt_session_headers"]["default"] is True


# --- rate limits on the socket -------------------------------------------------


def _rate_limit_event() -> Dict[str, Any]:
    """What the server sends instead of the x-codex-* headers."""
    return {
        "type": "codex.rate_limits",
        "plan_type": "pro",
        "rate_limits": {
            "allowed": True,
            "limit_reached": False,
            "primary": {
                "used_percent": 62,
                "window_minutes": 10080,
                "reset_after_seconds": 80551,
                "reset_at": 1796888596,
            },
            "secondary": None,
        },
        "code_review_rate_limits": None,
        "additional_rate_limits": None,
        "credits": {"has_credits": False, "unlimited": False, "balance": "0"},
        "promo": None,
    }


def test_websocket_rate_limits_come_from_the_codex_event(
    server: FakeCodexWebSocketServer, tmp_path
) -> None:
    server.replies = [
        {
            "events": [
                _rate_limit_event(),
                *completed_events("ok", response_id="resp_0001"),
            ]
        }
    ]
    provider = OpenAIResponsesProvider()
    store = _store(server)
    _, state, _ = _run(
        provider,
        _history("Turn 0"),
        store=store,
        chatgpt_credentials_path=str(tmp_path / "auth" / "chatgpt-auth.json"),
        chatgpt_usage_journal_path=str(tmp_path / "usage.ndjson"),
    )
    saved = json.loads((tmp_path / "auth" / "chatgpt-rate-limits.json").read_text())
    assert saved["source"] == "codex.rate_limits"
    assert saved["plan_type"] == "pro"
    [snapshot] = saved["snapshots"]
    assert snapshot["limit_id"] == "codex"
    assert snapshot["primary"] == {
        "used_percent": 62,
        "window_minutes": 10080,
        "resets_at": 1796888596,
        "reset_after_seconds": 80551,
    }
    assert snapshot["credits"] == {
        "has_credits": False,
        "unlimited": False,
        "balance": "0",
    }
    shared = state[_CHATGPT_RATE_LIMIT_SNAPSHOTS_STATE_KEY]
    assert shared["source"] == "codex.rate_limits"
    assert shared["plan_type"] == "pro"
    assert shared["snapshots"][0]["primary"]["used_percent"] == 62
    records = [
        json.loads(line)
        for line in (tmp_path / "usage.ndjson").read_text().splitlines()
        if line.strip()
    ]
    journal = next(r for r in records if r.get("type") == "rate_limit_snapshot")
    assert journal["source"] == "codex.rate_limits"
    assert journal["snapshots"][0]["primary"]["used_percent"] == 62
    assert journal["plan_type"] == "pro"


def test_rate_limit_event_parser_covers_every_limit() -> None:
    snapshots = parse_rate_limit_event(
        {
            "type": "codex.rate_limits",
            "rate_limits": {"primary": {"used_percent": 3}},
            "code_review_rate_limits": {
                "primary": {"used_percent": 40, "window_minutes": 60}
            },
            "additional_rate_limits": {"beta_tools": {"primary": {"used_percent": 9}}},
            "credits": {"has_credits": True, "unlimited": True, "balance": " 12 "},
        }
    )
    assert [s["limit_id"] for s in snapshots] == ["codex", "code_review", "beta_tools"]
    assert snapshots[0]["credits"] == {
        "has_credits": True,
        "unlimited": True,
        "balance": "12",
    }
    assert snapshots[1]["limit_name"] == "code_review"
    assert snapshots[2]["primary"] == {"used_percent": 9}
    assert parse_rate_limit_event({"type": "codex.rate_limits"}) == []


# --- automatic compaction: never replay the server's compaction items ----------


def _assistant_item(text: str, item_id: str) -> Dict[str, Any]:
    return {
        "type": "message",
        "id": item_id,
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }


def _compaction_item(item_id: str) -> Dict[str, Any]:
    return {"type": "compaction", "id": item_id, "encrypted_content": f"enc-{item_id}"}


def test_websocket_continuation_does_not_replay_compaction_items(
    server: FakeCodexWebSocketServer,
) -> None:
    server.replies = [
        {
            "events": completed_events(
                "a1",
                response_id="resp_0001",
                output_items=[
                    _compaction_item("cmp_1"),
                    _assistant_item("a1", "msg_1"),
                    _compaction_item("cmp_2"),
                ],
            )
        },
        None,
    ]
    provider = OpenAIResponsesProvider()
    store = _store(server)
    finals, _, _ = _run(provider, _history("Turn 0"), store=store)
    assert [item["type"] for item in finals] == ["compaction", "message", "compaction"]
    history = [*_history("Turn 0"), *finals, _message("user", "Turn 1")]
    _run(provider, history, store=store)
    chained = server.frames[1]
    assert chained["previous_response_id"] == "resp_0001"
    # The trailing compaction item is the server's own output; only the new
    # user message is input.
    assert [item.get("type") for item in chained["input"]] == ["message"]
    assert chained["input"][0]["content"][0]["text"] == "Turn 1"


# --- the protocol precondition: history unchanged since the anchor response ----


def _two_turn_history(provider: OpenAIResponsesProvider, store: _Store):
    first, _, _ = _run(provider, _history("Turn 0"), store=store)
    history = [*_history("Turn 0"), first[0], _message("user", "Turn 1")]
    second, _, _ = _run(provider, history, store=store)
    assert server_frames_last(store)["previous_response_id"] == "resp_0001"
    return [
        *_history("Turn 0"),
        first[0],
        _message("user", "Turn 1"),
        second[0],
        _message("user", "Turn 2"),
    ]


def server_frames_last(store: _Store) -> Dict[str, Any]:
    return _server_of(store).frames[-1]


def _edited(item: Dict[str, Any], text: str) -> Dict[str, Any]:
    return {**item, "content": [{"type": "input_text", "text": text}]}


def _mutate(history: List[Dict[str, Any]], mutation: str) -> List[Dict[str, Any]]:
    if mutation == "modify_older_user_message":
        return [_edited(history[1], "Turn 0 (edited)"), *history[2:]]
    if mutation == "delete_prefix":
        return history[2:]
    if mutation == "delete_middle_turn":
        return [*history[:2], *history[4:]]
    if mutation == "manual_compaction_with_suffix":
        # What a partial compaction commit leaves: retained items, the
        # compaction item, then the untouched suffix with its old response id.
        return [
            history[0],
            _edited(history[1], "Turn 0"),
            _compaction_item("cmp_9"),
            *history[4:],
        ]
    if mutation == "restore_other_content":
        return [_edited(history[0], "Other instructions."), *history[1:]]
    raise AssertionError(mutation)


@pytest.mark.parametrize(
    "mutation",
    [
        "modify_older_user_message",
        "delete_prefix",
        "delete_middle_turn",
        "manual_compaction_with_suffix",
        "restore_other_content",
    ],
)
def test_websocket_history_change_starts_a_new_chain_on_the_same_connection(
    server: FakeCodexWebSocketServer, mutation: str
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    history = _mutate(_two_turn_history(provider, store), mutation)
    _, state, _ = _run(provider, history, store=store)
    frame = server.frames[2]
    assert "previous_response_id" not in frame
    # The full, edited history goes out as a new chain on the pooled socket.
    assert len(frame["input"]) == len(history)
    assert server.connections == 1
    event = state["request"]["transport_events"][0]
    assert event["continuation"] is False
    assert event["reused"] is True
    # The new response records the digest of the edited history, so the
    # session chains again from here.
    assert event["input_items"] == len(history)


@pytest.mark.parametrize(
    "mutation", ["append_user_message", "metadata_only", "edit_last_user_message"]
)
def test_websocket_unchanged_prefix_keeps_chaining(
    server: FakeCodexWebSocketServer, mutation: str
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    history = _two_turn_history(provider, store)
    if mutation == "append_user_message":
        history = [*history, _message("user", "Turn 3")]
    elif mutation == "metadata_only":
        history[0] = {**history[0], "_metadata": {"touched": True}}
        history[2] = {**history[2], "_metadata": {**history[2]["_metadata"], "x": 1}}
    else:
        history[-1] = _edited(history[-1], "Turn 2 (edited)")
    _, state, _ = _run(provider, history, store=store)
    frame = server.frames[2]
    assert frame["previous_response_id"] == "resp_0002"
    sent = [
        item["content"][0]["text"]
        for item in frame["input"]
        if item.get("type") == "message"
    ]
    assert sent == (
        ["Turn 2 (edited)"]
        if mutation == "edit_last_user_message"
        else ["Turn 2", "Turn 3"][: len(sent)]
    )
    assert state["request"]["transport_events"][0]["continuation"] is True


def test_websocket_cancelled_stream_restarts_with_full_history_on_a_new_connection(
    server: FakeCodexWebSocketServer,
) -> None:
    provider = OpenAIResponsesProvider()
    store = _store(server)
    server.replies = [
        {
            "events": completed_events("slow", response_id="resp_0001"),
            "delay_after_first": 0.3,
        },
        None,
        None,
    ]
    state: Dict[str, Any] = {
        "config": _config(server),
        "_request_context": {"runtime_store": store},
    }
    native, state = provider.initialize_request(_history("Turn 0"), state)
    stream = provider.stream_api(native, state, request_id="req-cancel")
    assert next(stream)["type"] == "response.created"
    assert provider.cancel_request("req-cancel") is True
    with pytest.raises(Exception, match="cancel"):
        list(stream)
    time.sleep(0.1)
    # The cancelled request dropped its socket: the server may still be
    # generating on it, so it cannot be continued from.
    assert store.values[POOL_STORE_KEY].size == 0
    for restart_edit in (None, "Turn 0 (edited)"):
        history = _history("Turn 0")
        if restart_edit is not None:
            history[-1] = _edited(history[-1], restart_edit)
        _, state, _ = _run(provider, history, store=store)
        frame = server.frames[-1]
        assert "previous_response_id" not in frame
        texts = [item["content"][0]["text"] for item in frame["input"]]
        assert texts == ["You are precise.", restart_edit or "Turn 0"]
        event = state["request"]["transport_events"][0]
        assert event["continuation"] is False
    # The first restart opened a new connection; the second one reused it for
    # its own new chain (a cancelled response is never continued).
    assert server.connections == 2


def test_websocket_partial_output_without_digest_is_not_continued(
    server: FakeCodexWebSocketServer,
) -> None:
    # A cancelled stream can leave a partial assistant item that carries the
    # response id but no recorded digest; the next request must not chain.
    provider = OpenAIResponsesProvider()
    store = _store(server)
    partial = {
        **_assistant_item("partial ans", "msg_p"),
        "_metadata": {"response_id": "resp_partial"},
    }
    history = [*_history("Turn 0"), partial, _message("user", "again")]
    _, state, _ = _run(provider, history, store=store)
    assert "previous_response_id" not in server.frames[0]
    assert state["request"]["transport_events"][0]["continuation"] is False
