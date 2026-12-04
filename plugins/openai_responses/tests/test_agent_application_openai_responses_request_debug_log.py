"""Request debug log through the real application request path.

These tests drive ``AgentApplication.send_request`` with a fake SDK client so
the debug log is exercised across the core pipeline, the provider wrapper, the
system-message feature (which renders the prompt after the extension chain)
and the provider's wire assembly. They guard the properties the log exists
for: it fingerprints the body that is actually sent, it joins every response
to its request, and it records retries.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest


ROOT = Path(__file__).resolve().parents[3]
for _path in (
    ROOT / "application/python",
    ROOT / "core/python",
    ROOT / "plugins/openai_responses/src",
    ROOT / "plugins/feature-system-message/src",
):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from agent_app.application_future import AgentApplication  # noqa: E402
from agent_app.events import InMemoryEventStore  # noqa: E402

# The system-message feature is loaded through its plugin path below; make sure
# its package is importable even when it is not installed in this environment.
feature_system_message = __import__("feature_system_message")  # noqa: E402
import openai_responses_plugins.openai_responses_provider as provider_module  # noqa: E402
from openai_responses_plugins.openai_responses_provider import (  # noqa: E402
    OpenAIResponsesProvider,
)
from openai_responses_plugins.openai_responses_request_debug_extension import (  # noqa: E402
    summarize_request_debug_log,
)

pytestmark = [pytest.mark.integration, pytest.mark.openai]


_USAGE = {
    "input_tokens": 20000,
    "input_tokens_details": {"cached_tokens": 18000, "cache_write_tokens": 0},
    "output_tokens": 12,
    "output_tokens_details": {"reasoning_tokens": 0},
    "total_tokens": 20012,
}


class _FakeStreamEvent:
    def __init__(self, payload: Dict[str, Any]) -> None:
        self._payload = payload

    def model_dump(self, mode: str = "python") -> Dict[str, Any]:
        _ = mode
        return self._payload


class _FakeStream:
    def __init__(self, events: List[Dict[str, Any]]) -> None:
        self._events = events

    def __enter__(self) -> "_FakeStream":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        _ = (exc_type, exc, tb)

    def __iter__(self):
        for index, event in enumerate(self._events):
            if index % 2 == 0:
                yield _FakeStreamEvent(event)
            else:
                yield event


def _completed_events(text: str = "DEBUG_OK") -> List[Dict[str, Any]]:
    return [
        {"type": "response.output_text.delta", "delta": text},
        {"type": "response.completed", "response": _completed_response(text)},
    ]


class _FakeResponse:
    def __init__(self, payload: Dict[str, Any]) -> None:
        self._payload = payload

    def model_dump(self, mode: str = "python") -> Dict[str, Any]:
        _ = mode
        return self._payload


def _completed_response(text: str = "DEBUG_OK") -> Dict[str, Any]:
    return {
        "id": "resp_debug_log",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": text}],
            }
        ],
        "usage": dict(_USAGE),
    }


class _FakeResponsesResource:
    """Streams the given event lists in order, one per streaming ``create``."""

    def __init__(self, streams: List[List[Dict[str, Any]]]) -> None:
        self._streams = list(streams)
        self.calls: List[Dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if not kwargs.get("stream"):
            return _FakeResponse(_completed_response())
        events = self._streams.pop(0) if self._streams else _completed_events()
        return _FakeStream(events)


class _FakeClient:
    def __init__(self, responses: _FakeResponsesResource) -> None:
        self.responses = responses


def _write_config(tmp_path: Path, log_path: Path, **provider: Any) -> Path:
    cfg: Dict[str, Any] = {
        "plugin_cache_dir": str(tmp_path / ".plugin_cache"),
        "providers": {
            "openai": {
                "provider": "openai_responses",
                "model": "gpt-5-mini",
                "api_key": "test_key",
                "base_url": "https://api.openai.com/v1",
                "timeout": 60,
                "enable_request_debug_log": True,
                "request_debug_log_path": str(log_path),
                "system_message": {
                    "template": "RENDERED SYSTEM {{NAME}}",
                    "variables": {"NAME": "PROMPT"},
                },
                **provider,
            }
        },
        "plugins": [
            "openai_responses_plugins.openai_responses_provider.OpenAIResponsesProvider",
            "openai_responses_plugins.openai_responses_usage_extension.OpenAIResponsesUsageExtension",
            "openai_responses_plugins.openai_responses_request_debug_extension.OpenAIResponsesRequestDebugExtension",
            "feature_system_message.system_message_feature.SystemMessageFeature",
        ],
        "agents": {"default": {"provider": "openai"}},
    }
    path = tmp_path / "config_openai_responses_request_debug.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def _build_app(
    tmp_path: Path,
    monkeypatch: Any,
    streams: List[List[Dict[str, Any]]],
    **provider: Any,
) -> tuple[AgentApplication, _FakeResponsesResource, Path]:
    log_path = tmp_path / "requests.ndjson"
    responses = _FakeResponsesResource(streams)
    fake_client = _FakeClient(responses)
    monkeypatch.setattr(provider_module, "OpenAI", lambda **kwargs: fake_client)
    monkeypatch.setattr(OpenAIResponsesProvider, "get_models", lambda self, config: [])
    monkeypatch.setattr(
        OpenAIResponsesProvider,
        "_create_sdk_client_with_options",
        lambda self, config, *, timeout, max_retries: fake_client,
    )

    config_path = _write_config(tmp_path, log_path, **provider)
    app = AgentApplication(
        str(config_path),
        str(tmp_path / "sessions"),
        event_store=InMemoryEventStore(),
    )
    return app, responses, log_path


def _lines(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def _digest(item: Any) -> Dict[str, Any]:
    clean = {k: v for k, v in item.items() if k != "_metadata"}
    canonical = json.dumps(clean, sort_keys=True, ensure_ascii=False, default=str)
    return {
        "role": clean.get("role", ""),
        "type": clean.get("type", ""),
        "sha": hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16],
        "chars": len(canonical),
    }


def test_debug_log_fingerprints_the_sent_body_with_the_rendered_system_prompt(
    tmp_path: Path, monkeypatch: Any
) -> None:
    app, responses, log_path = _build_app(tmp_path, monkeypatch, [])

    core, base_config, session = app.create_session("default")
    session = core.add_message(session, "user", "hello", config=base_config)
    app.save_session(session)
    events = list(app.send_request(core, session, base_config, stream=False))

    assert any(ev.get("type") == "session_checkpoint" for ev in events)
    sent = responses.calls[-1]
    records = _lines(log_path)

    # Exactly one request record for one sent request: the history rebuild
    # chain must not produce a second, pre-render fingerprint.
    assert [record["event"] for record in records] == ["request", "response"]
    request = records[0]
    assert request["session_id"] == session.session_id
    assert request["n_items"] == len(sent["input"])
    assert request["params"]["model"] == "gpt-5-mini"
    assert request["items"] == [_digest(item) for item in sent["input"]]
    # The feature rendered the template after the extension chain; the log
    # must show the rendered prompt, not the stored template.
    assert sent["input"][0]["role"] == "system"
    assert "RENDERED SYSTEM PROMPT" in sent["input"][0]["content"][0]["text"]
    assert request["items"][0] == _digest(sent["input"][0])
    assert "{{NAME}}" not in log_path.read_text()

    response = records[1]
    assert response["debug_id"] == request["debug_id"]
    assert response["session_id"] == session.session_id
    assert response["response_id"] == "resp_debug_log"
    assert response["usage"]["cached_tokens_backend"] == 18000
    assert response["usage"]["input_tokens"] == 20000
    assert response["verdict"] == "hit"
    assert response["attempts"] == 1

    summary = summarize_request_debug_log(log_path)
    assert summary["requests"] == 1
    assert summary["joined"] == 1
    assert summary["per_model"]["gpt-5-mini"] == {"first_hit": 1}


def test_debug_log_follows_append_only_turns_on_the_same_session(
    tmp_path: Path, monkeypatch: Any
) -> None:
    app, _responses, log_path = _build_app(tmp_path, monkeypatch, [])

    core, base_config, session = app.create_session("default")
    session = core.add_message(session, "user", "first", config=base_config)
    app.save_session(session)
    list(app.send_request(core, session, base_config, stream=False))
    loaded = app.load_session(session.session_id)
    assert loaded is not None
    core, base_config, session = loaded
    session = core.add_message(session, "user", "second", config=base_config)
    app.save_session(session)
    list(app.send_request(core, session, base_config, stream=False))

    requests = [record for record in _lines(log_path) if record["event"] == "request"]
    responses = [record for record in _lines(log_path) if record["event"] == "response"]
    assert len(requests) == 2
    assert len(responses) == 2
    assert requests[1]["prefix"]["kind"] == "append_only"
    assert requests[1]["prefix"]["prev_debug_id"] == requests[0]["debug_id"]
    assert requests[1]["n_items"] > requests[0]["n_items"]
    assert {record["session_id"] for record in requests} == {session.session_id}


def test_debug_log_records_terminal_stream_error_retries(
    tmp_path: Path, monkeypatch: Any
) -> None:
    failing = [{"type": "error", "code": "server_error", "message": "temporary"}]
    app, responses, log_path = _build_app(
        tmp_path,
        monkeypatch,
        [failing],
        enable_terminal_error_retries=True,
        terminal_error_max_retries=2,
    )

    core, base_config, session = app.create_session("default")
    session = core.add_message(session, "user", "hello", config=base_config)
    app.save_session(session)
    events = list(app.send_request(core, session, base_config, stream=True))

    assert any(ev.get("type") == "request_completed" for ev in events)
    reloaded_tuple = app.load_session(session.session_id)
    assert reloaded_tuple is not None
    _core, _base, reloaded = reloaded_tuple
    assistant_texts = [
        message.content for message in reloaded.messages if message.role == "assistant"
    ]
    assert assistant_texts == ["DEBUG_OK"]
    assert len(responses.calls) == 2

    records = _lines(log_path)
    assert [record["event"] for record in records] == [
        "request",
        "transport",
        "response",
    ]
    assert {record["debug_id"] for record in records} == {records[0]["debug_id"]}
    assert records[0]["session_id"] == session.session_id
    assert records[1]["kind"] == "retry"
    assert records[1]["reason"] == "terminal_error"
    assert records[1]["attempt"] == 1
    assert "temporary" in records[1]["error"]
    assert records[1]["session_id"] == session.session_id
    assert records[2]["attempts"] == 2
    assert records[2]["verdict"] == "hit"
    assert records[2]["prefix"]["kind"] == "first"
