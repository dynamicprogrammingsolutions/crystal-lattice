"""Explicit prompt-cache breakpoints through the real application request path.

The breakpoints must land on the body the provider sends (on the *rendered*
developer message, which features produce after the extension chain) and must
never be stored in the session's native history, so a later request without
the option sends a clean prefix.
"""

from __future__ import annotations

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
import openai_responses_plugins.openai_responses_provider as provider_module  # noqa: E402
from openai_responses_plugins.openai_responses_provider import (  # noqa: E402
    OpenAIResponsesProvider,
)

pytestmark = [pytest.mark.integration, pytest.mark.openai]


class _FakeResponse:
    def __init__(self, payload: Dict[str, Any]) -> None:
        self._payload = payload

    def model_dump(self, mode: str = "python") -> Dict[str, Any]:
        _ = mode
        return self._payload


class _FakeResponsesResource:
    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    def create(self, **kwargs: Any) -> _FakeResponse:
        self.calls.append(kwargs)
        return _FakeResponse(
            {
                "id": "resp_cache_boundaries",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "content": [{"type": "output_text", "text": "BOUNDARIES_OK"}],
                    }
                ],
                "usage": {
                    "input_tokens": 20000,
                    "input_tokens_details": {"cached_tokens": 18000},
                    "output_tokens": 5,
                    "total_tokens": 20005,
                },
            }
        )


class _FakeClient:
    def __init__(self, responses: _FakeResponsesResource) -> None:
        self.responses = responses


def _build_app(
    tmp_path: Path, monkeypatch: Any, **provider: Any
) -> tuple[AgentApplication, _FakeResponsesResource]:
    responses = _FakeResponsesResource()
    fake_client = _FakeClient(responses)
    monkeypatch.setattr(provider_module, "OpenAI", lambda **kwargs: fake_client)
    monkeypatch.setattr(OpenAIResponsesProvider, "get_models", lambda self, config: [])
    monkeypatch.setattr(
        OpenAIResponsesProvider,
        "_create_sdk_client_with_options",
        lambda self, config, *, timeout, max_retries: fake_client,
    )
    cfg: Dict[str, Any] = {
        "plugin_cache_dir": str(tmp_path / ".plugin_cache"),
        "providers": {
            "openai": {
                "provider": "openai_responses",
                "model": "gpt-6.1-terra",
                "api_key": "test_key",
                "base_url": "https://api.openai.com/v1",
                "timeout": 60,
                "system_message": {
                    "template": "RENDERED SYSTEM {{NAME}}",
                    "variables": {"NAME": "PROMPT"},
                },
                **provider,
            }
        },
        "plugins": [
            "openai_responses_plugins.openai_responses_provider.OpenAIResponsesProvider",
            "openai_responses_plugins.openai_responses_prompt_caching_extension.OpenAIResponsesPromptCachingExtension",
            "openai_responses_plugins.openai_responses_request_debug_extension.OpenAIResponsesRequestDebugExtension",
            "feature_system_message.system_message_feature.SystemMessageFeature",
        ],
        "agents": {"default": {"provider": "openai"}},
    }
    config_path = tmp_path / "config_openai_responses_cache_boundaries.json"
    config_path.write_text(json.dumps(cfg), encoding="utf-8")
    app = AgentApplication(
        str(config_path),
        str(tmp_path / "sessions"),
        event_store=InMemoryEventStore(),
    )
    return app, responses


def _send(app: AgentApplication, session_id: str) -> Any:
    loaded = app.load_session(session_id)
    assert loaded is not None
    core, base_config, session = loaded
    session = core.add_message(session, "user", "hello", config=base_config)
    app.save_session(session)
    list(app.send_request(core, session, base_config, stream=False))
    reloaded = app.load_session(session.session_id)
    assert reloaded is not None
    return reloaded[2]


def _marked_wire_indexes(payload: Dict[str, Any]) -> List[int]:
    marked = []
    for index, item in enumerate(payload["input"]):
        content = item.get("content")
        if item.get("prompt_cache_breakpoint") or (
            isinstance(content, list)
            and any(
                isinstance(b, dict) and b.get("prompt_cache_breakpoint")
                for b in content
            )
        ):
            marked.append(index)
    return marked


def test_breakpoints_reach_the_wire_but_never_the_stored_history(
    tmp_path: Path, monkeypatch: Any
) -> None:
    app, responses = _build_app(
        tmp_path,
        monkeypatch,
        prompt_cache_ttl="12h",
        prompt_cache_breakpoints="auto",
    )
    core, _base, session = app.create_session("default")
    session_id = session.session_id

    first_session = _send(app, session_id)
    assert len(responses.calls) == 1
    sent = responses.calls[0]
    assert sent["prompt_cache_options"] == {"ttl": "12h"}
    assert sent["input"][0]["role"] == "system"
    assert "RENDERED SYSTEM PROMPT" in sent["input"][0]["content"][0]["text"]
    assert _marked_wire_indexes(sent) == [0, len(sent["input"]) - 1]
    assert sent["input"][0]["content"][-1]["prompt_cache_breakpoint"] == {
        "mode": "explicit",
        "ttl": "12h",
    }
    native_history = (first_session.metadata or {}).get("native_messages")
    assert isinstance(native_history, list) and native_history
    assert "prompt_cache_breakpoint" not in json.dumps(native_history)

    # A second turn on the same session: the stored history is clean, so the
    # markers are placed fresh and the prefix compares as append-only.
    second_session = _send(app, session_id)
    assert len(responses.calls) == 2
    second = responses.calls[1]
    assert _marked_wire_indexes(second) == [0, len(second["input"]) - 1]
    assert second["input"][0] == sent["input"][0]
    assert "prompt_cache_breakpoint" not in json.dumps(
        (second_session.metadata or {}).get("native_messages")
    )


def test_tool_loop_history_marks_only_tool_outputs_when_enabled(
    tmp_path: Path, monkeypatch: Any
) -> None:
    app, responses = _build_app(
        tmp_path,
        monkeypatch,
        prompt_cache_breakpoints="auto",
        prompt_cache_tool_output_breakpoint=True,
    )
    core, base_config, session = app.create_session("default")
    native_messages = [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "run the tool"}],
        },
        {
            "type": "function_call",
            "call_id": "call_1",
            "name": "shell",
            "arguments": "{}",
        },
        {"type": "function_call_output", "call_id": "call_1", "output": "tool result"},
    ]
    rebuilt_messages, rebuilt_native = core._rebuild_core_from_native(
        native_messages,
        base_config,
        context=app._context.build_core_handoff_context(base_config=base_config),
    )
    session = type(session)(
        session_id=session.session_id,
        messages=rebuilt_messages,
        metadata={
            **(session.metadata or {}),
            "native_messages": rebuilt_native,
            "native_messages_integrity": core._compute_native_integrity(
                rebuilt_messages
            ),
        },
    )
    app.save_session(session)
    list(app.send_request(core, session, base_config, stream=False))
    reloaded = app.load_session(session.session_id)
    assert reloaded is not None

    sent = responses.calls[-1]
    marked = _marked_wire_indexes(sent)
    # developer block (inserted first), the user message, the tool output.
    assert sent["input"][marked[-1]]["type"] == "function_call_output"
    assert sent["input"][marked[-1]]["prompt_cache_breakpoint"] == {"mode": "explicit"}
    assert len(marked) == 3
    assert "prompt_cache_breakpoint" not in json.dumps(
        (reloaded[2].metadata or {}).get("native_messages")
    )
