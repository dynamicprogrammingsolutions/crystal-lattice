from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from agent_core import AgentCore, Session
from plugins.request_options_feature import RequestOptionsFeature

from anthropic_plugins import (
    AnthropicCompactionExtension,
    AnthropicContextEditingExtension,
    AnthropicPromptCachingExtension,
    AnthropicProvider,
    AnthropicReasoningControlsExtension,
    AnthropicReasoningExtension,
    AnthropicToolsExtension,
    AnthropicUsageExtension,
    AnthropicWebFetchExtension,
    AnthropicWebSearchExtension,
)


class Dumpable:
    def __init__(self, value: dict[str, Any]):
        self.value = value

    def model_dump(self, **_: Any) -> dict[str, Any]:
        return self.value


class ScriptedMessages:
    responses: list[Any] = []
    calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        type(self).calls.append(kwargs)
        return type(self).responses.pop(0)


class ScriptedModels:
    def list(self, **_: Any) -> list[Dumpable]:
        return [Dumpable({"id": "scripted", "display_name": "Scripted"})]


class ScriptedClient:
    def __init__(self):
        self.messages = ScriptedMessages()
        self.beta = SimpleNamespace(messages=ScriptedMessages())
        self.models = ScriptedModels()

    def close(self) -> None:
        return None


class ScriptedAnthropicProvider(AnthropicProvider):
    def _client(
        self,
        config: dict[str, Any],
        oauth_runtime: Any | None = None,
    ) -> ScriptedClient:
        _ = oauth_runtime
        return ScriptedClient()


class EchoTool:
    name = "anthropic_compaction_echo"
    version = "0.1.0"

    def get_config_schema(self) -> dict[str, Any]:
        return {}

    def init(self, config: dict[str, Any]) -> dict[str, Any]:
        return {}

    def get_tool_schemas(
        self,
        state: dict[str, Any],
        *,
        prepared: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "echo",
                    "description": "Echo a value.",
                    "parameters": {
                        "type": "object",
                        "properties": {"value": {"type": "string"}},
                        "required": ["value"],
                    },
                },
            }
        ]

    def execute_tool(
        self,
        tool_name: str | None,
        payload: Any,
        state: dict[str, Any],
        **_: Any,
    ) -> dict[str, Any]:
        return {"success": True, "value": str(payload["value"])}

    def format_tool_result(
        self,
        result: dict[str, Any],
        state: dict[str, Any],
    ) -> str:
        return result["value"]


def _core(*, extensions: list[type] | None = None) -> AgentCore:
    core = AgentCore()
    core.register_feature(RequestOptionsFeature)
    core.register_provider(
        ScriptedAnthropicProvider,
        extensions=(
            extensions
            if extensions is not None
            else [
                AnthropicToolsExtension,
                AnthropicReasoningExtension,
                AnthropicUsageExtension,
            ]
        ),
    )
    return core


def _message(
    *,
    content: list[dict[str, Any]],
    usage: dict[str, Any],
    stop_reason: str = "end_turn",
) -> Dumpable:
    return Dumpable(
        {
            "id": "msg_scripted",
            "model": "scripted",
            "role": "assistant",
            "content": content,
            "stop_reason": stop_reason,
            "usage": usage,
        }
    )


def test_provider_operates_without_extensions() -> None:
    ScriptedMessages.responses = [
        _message(
            content=[{"type": "text", "text": "plain"}],
            usage={"input_tokens": 1, "output_tokens": 1},
        )
    ]
    core = _core(extensions=[])
    config = {"provider": "anthropic", "model": "scripted", "api_key": "test"}
    session = core.add_message(core.create_session(), "user", "hello", config=config)

    new_session, finals = core.send_request(session, config)

    assert finals == [
        {
            "role": "assistant",
            "content": "plain",
            "metadata": {
                "anthropic": {
                    "id": "msg_scripted",
                    "model": "scripted",
                    "stop_reason": "end_turn",
                },
                "anthropic_usage": {"input_tokens": 1, "output_tokens": 1},
                "native_indices": [1],
            },
        }
    ]
    assert len(new_session.metadata["native_messages"]) == 2


def test_reasoning_controls_and_prompt_caching_run_through_core_stack() -> None:
    ScriptedMessages.calls = []
    ScriptedMessages.responses = [
        _message(
            content=[{"type": "text", "text": "configured"}],
            usage={"input_tokens": 1, "output_tokens": 1},
        )
    ]
    core = _core(
        extensions=[
            AnthropicReasoningControlsExtension,
            AnthropicPromptCachingExtension,
            AnthropicUsageExtension,
        ]
    )
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
        "capabilities": {
            "anthropic_reasoning_controls": True,
            "prompt_caching": True,
        },
        "anthropic_reasoning_capabilities": {
            "thinking_types": ["adaptive"],
            "effort_levels": ["low", "high"],
        },
        "anthropic_reasoning_mode": "adaptive",
        "anthropic_reasoning_effort": "high",
        "anthropic_reasoning_display": "summarized",
        "prompt_cache_ttl": "1h",
    }
    session = core.add_message(
        core.create_session(),
        "user",
        "hello",
        config=config,
    )

    _session, finals = core.send_request(session, config)

    assert finals[-1]["content"] == "configured"
    request = ScriptedMessages.calls[-1]
    assert request["thinking"] == {
        "type": "adaptive",
        "display": "summarized",
    }
    assert request["output_config"] == {"effort": "high"}
    assert request["cache_control"] == {"type": "ephemeral", "ttl": "1h"}


def test_reasoning_controls_auto_enable_from_selected_model_fallback() -> None:
    ScriptedMessages.calls = []
    ScriptedMessages.responses = [
        _message(
            content=[{"type": "text", "text": "configured"}],
            usage={"input_tokens": 1, "output_tokens": 1},
        )
    ]
    core = _core(extensions=[AnthropicReasoningControlsExtension])
    config = {
        "provider": "anthropic",
        "model": "claude-sonnet-5",
        "api_key": "test",
        "anthropic_reasoning_mode": "adaptive",
        "anthropic_reasoning_effort": "xhigh",
    }
    session = core.add_message(
        core.create_session(),
        "user",
        "hello",
        config=config,
    )

    core.send_request(session, config)

    request = ScriptedMessages.calls[-1]
    assert request["thinking"] == {"type": "adaptive"}
    assert request["output_config"] == {"effort": "xhigh"}


def test_prompt_caching_extension_is_inactive_without_capability_tag() -> None:
    ScriptedMessages.calls = []
    ScriptedMessages.responses = [
        _message(
            content=[{"type": "text", "text": "plain"}],
            usage={"input_tokens": 1, "output_tokens": 1},
        )
    ]
    core = _core(extensions=[AnthropicPromptCachingExtension])
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
    }
    session = core.add_message(
        core.create_session(),
        "user",
        "hello",
        config=config,
    )

    core.send_request(session, config)

    assert "cache_control" not in ScriptedMessages.calls[-1]


def test_full_stack_persists_reasoning_usage_and_native_history() -> None:
    ScriptedMessages.responses = [
        _message(
            content=[
                {"type": "thinking", "thinking": "inspect", "signature": "sig"},
                {"type": "text", "text": "answer"},
            ],
            usage={
                "input_tokens": 5,
                "output_tokens": 3,
                "output_tokens_details": {"thinking_tokens": 2},
            },
        ),
        _message(
            content=[{"type": "text", "text": "follow-up"}],
            usage={"input_tokens": 8, "output_tokens": 2},
        ),
    ]
    core = _core()
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
        "request_options": {"thinking": {"type": "enabled", "budget_tokens": 128}},
    }
    session = core.add_message(core.create_session(), "user", "question", config=config)

    session, finals = core.send_request(session, config)
    metadata = finals[0]["metadata"]

    assert metadata["reasoning"] == "inspect"
    assert metadata["anthropic_reasoning_blocks"][0]["signature"] == "sig"
    assert metadata["usage_prompt_tokens"] == 5
    assert metadata["usage_reasoning_tokens"] == 2

    reloaded = Session.from_dict(session.to_dict())
    reloaded = core.add_message(reloaded, "user", "again", config=config)
    reloaded, follow_up = core.send_request(reloaded, config)

    assert follow_up[0]["content"] == "follow-up"
    native = reloaded.metadata["native_messages"]
    first_assistant = native[1]
    assert first_assistant["content"][0] == {
        "type": "thinking",
        "thinking": "inspect",
        "signature": "sig",
    }
    assert native[-1]["_metadata"]["usage_input_tokens_cumulative"] == 13


def test_server_web_tools_persist_and_reuse_native_history() -> None:
    ScriptedMessages.calls = []
    search_use = {
        "type": "server_tool_use",
        "id": "search_1",
        "name": "web_search",
        "input": {"query": "example domain"},
    }
    search_result = {
        "type": "web_search_tool_result",
        "tool_use_id": "search_1",
        "content": [
            {
                "type": "web_search_result",
                "url": "https://example.com",
                "title": "Example Domain",
                "encrypted_content": "opaque-search-continuation",
            }
        ],
    }
    fetch_use = {
        "type": "server_tool_use",
        "id": "fetch_1",
        "name": "web_fetch",
        "input": {"url": "https://example.com"},
    }
    fetch_result = {
        "type": "web_fetch_tool_result",
        "tool_use_id": "fetch_1",
        "content": {
            "type": "web_fetch_result",
            "url": "https://example.com",
            "retrieved_at": "2026-08-24T12:00:00Z",
            "content": {
                "type": "document",
                "title": "Example Domain",
                "source": {
                    "type": "text",
                    "media_type": "text/plain",
                    "data": "provider continuation body",
                },
            },
        },
    }
    text = {
        "type": "text",
        "text": "Example is reserved.",
        "citations": [
            {
                "type": "web_search_result_location",
                "url": "https://example.com",
                "title": "Example Domain",
                "cited_text": "reserved",
                "encrypted_index": "opaque-index",
            }
        ],
    }
    ScriptedMessages.responses = [
        _message(
            content=[search_use, search_result, fetch_use, fetch_result, text],
            usage={
                "input_tokens": 5,
                "output_tokens": 4,
                "server_tool_use": {
                    "web_search_requests": 1,
                    "web_fetch_requests": 1,
                },
            },
        ),
        _message(
            content=[{"type": "text", "text": "follow-up"}],
            usage={"input_tokens": 8, "output_tokens": 2},
        ),
    ]
    core = _core(
        extensions=[
            AnthropicWebSearchExtension,
            AnthropicWebFetchExtension,
            AnthropicUsageExtension,
        ]
    )
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
        "capabilities": {
            "anthropic_server_web_search": True,
            "anthropic_server_web_fetch": True,
        },
        "enable_anthropic_server_web_search": True,
        "enable_anthropic_server_web_fetch": True,
    }
    session = core.add_message(core.create_session(), "user", "research", config=config)

    session, finals = core.send_request(session, config)

    request_tools = ScriptedMessages.calls[0]["tools"]
    assert [tool["type"] for tool in request_tools] == [
        "web_search_20250305",
        "web_fetch_20250910",
    ]
    metadata = finals[-1]["metadata"]
    assert metadata["web_search_sources"] == [
        {"url": "https://example.com", "title": "Example Domain"}
    ]
    assert metadata["url_citations"][0]["url"] == "https://example.com"
    assert metadata["anthropic_server_web_usage"] == {
        "web_search_requests": 1,
        "web_fetch_requests": 1,
    }
    assert "tool_calls" not in metadata
    assert "opaque-search-continuation" not in repr(metadata)
    assert "provider continuation body" not in repr(metadata)
    assert session.metadata["native_messages"][-1]["content"] == [
        search_use,
        search_result,
        fetch_use,
        fetch_result,
        text,
    ]

    reloaded = Session.from_dict(session.to_dict())
    reloaded = core.add_message(reloaded, "user", "continue", config=config)
    reloaded, follow_up = core.send_request(reloaded, config)

    assert follow_up[-1]["content"] == "follow-up"
    replayed_blocks = [
        block
        for message in ScriptedMessages.calls[-1]["messages"]
        if message.get("role") == "assistant"
        for block in (
            message.get("content") if isinstance(message.get("content"), list) else []
        )
        if isinstance(block, dict)
    ]
    assert search_use in replayed_blocks
    assert search_result in replayed_blocks
    assert fetch_use in replayed_blocks
    assert fetch_result in replayed_blocks


def test_streamed_server_web_events_citations_and_sources_are_chunk_local() -> None:
    ScriptedMessages.calls = []
    ScriptedMessages.responses = [
        [
            Dumpable(
                {
                    "type": "message_start",
                    "message": {
                        "id": "msg_stream",
                        "model": "scripted",
                        "content": [],
                        "usage": {"input_tokens": 5, "output_tokens": 0},
                    },
                }
            ),
            Dumpable(
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {
                        "type": "server_tool_use",
                        "id": "search_stream",
                        "name": "web_search",
                        "input": {},
                    },
                }
            ),
            Dumpable(
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {
                        "type": "input_json_delta",
                        "partial_json": '{"query":"streamed query"}',
                    },
                }
            ),
            Dumpable({"type": "content_block_stop", "index": 0}),
            Dumpable(
                {
                    "type": "content_block_start",
                    "index": 1,
                    "content_block": {
                        "type": "web_search_tool_result",
                        "tool_use_id": "search_stream",
                        "content": [
                            {
                                "type": "web_search_result",
                                "url": "https://example.com/stream",
                                "title": "Stream source",
                                "encrypted_content": "opaque",
                            }
                        ],
                    },
                }
            ),
            Dumpable({"type": "content_block_stop", "index": 1}),
            Dumpable(
                {
                    "type": "content_block_start",
                    "index": 2,
                    "content_block": {"type": "text", "text": ""},
                }
            ),
            Dumpable(
                {
                    "type": "content_block_delta",
                    "index": 2,
                    "delta": {"type": "text_delta", "text": "Streamed answer."},
                }
            ),
            Dumpable(
                {
                    "type": "content_block_delta",
                    "index": 2,
                    "delta": {
                        "type": "citations_delta",
                        "citation": {
                            "type": "web_search_result_location",
                            "url": "https://example.com/stream",
                            "title": "Stream source",
                            "cited_text": "Streamed",
                            "encrypted_index": "opaque-index",
                        },
                    },
                }
            ),
            Dumpable({"type": "content_block_stop", "index": 2}),
            Dumpable(
                {
                    "type": "message_delta",
                    "delta": {"stop_reason": "end_turn"},
                    "usage": {
                        "output_tokens": 4,
                        "server_tool_use": {
                            "web_search_requests": 1,
                            "web_fetch_requests": 0,
                        },
                    },
                }
            ),
            Dumpable({"type": "message_stop"}),
        ]
    ]
    core = _core(
        extensions=[
            AnthropicWebSearchExtension,
            AnthropicWebFetchExtension,
            AnthropicUsageExtension,
        ]
    )
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
        "capabilities": {"anthropic_server_web_search": True},
        "enable_anthropic_server_web_search": True,
    }
    session = core.add_message(core.create_session(), "user", "research", config=config)

    server_events: list[dict[str, Any]] = []
    final_event = None
    for event in core.send_request_stream(session, config):
        if event.get("type") == "partial":
            metadata = (event.get("message") or {}).get("metadata") or {}
            server_events.extend(metadata.get("server_tool_events") or [])
        elif event.get("type") == "final":
            final_event = event

    assert [event["phase"] for event in server_events] == [
        "started",
        "completed",
    ]
    assert server_events[0]["input"] == {"query": "streamed query"}
    assert final_event is not None
    final = final_event["messages"][-1]
    assert final["content"] == "Streamed answer."
    assert final["metadata"]["web_search_sources"] == [
        {
            "url": "https://example.com/stream",
            "title": "Stream source",
        }
    ]
    assert final["metadata"]["url_citations"][0]["url"] == (
        "https://example.com/stream"
    )
    assert final["metadata"]["anthropic_server_web_usage"] == {"web_search_requests": 1}
    native = final_event["session"].metadata["native_messages"][-1]
    assert native["content"][2]["citations"][0]["encrypted_index"] == "opaque-index"


def test_compaction_stack_persists_and_reuses_complete_native_block() -> None:
    ScriptedMessages.calls = []
    compaction_block = {
        "type": "compaction",
        "content": "Remember the durable decision.",
        "encrypted_content": "opaque-continuation",
    }
    ScriptedMessages.responses = [
        _message(
            content=[compaction_block, {"type": "text", "text": "first"}],
            usage={
                "input_tokens": 3,
                "output_tokens": 2,
                "iterations": [
                    {
                        "type": "compaction",
                        "input_tokens": 50,
                        "output_tokens": 5,
                        "cache_read_input_tokens": 0,
                        "cache_creation_input_tokens": 0,
                    },
                    {
                        "type": "message",
                        "input_tokens": 3,
                        "output_tokens": 2,
                        "cache_read_input_tokens": 0,
                        "cache_creation_input_tokens": 0,
                    },
                ],
            },
        ),
        _message(
            content=[{"type": "text", "text": "follow-up"}],
            usage={"input_tokens": 4, "output_tokens": 1},
        ),
    ]
    core = _core(
        extensions=[
            AnthropicContextEditingExtension,
            AnthropicCompactionExtension,
            AnthropicUsageExtension,
        ]
    )
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
        "capabilities": {
            "anthropic_context_editing": True,
            "anthropic_compaction": True,
        },
        "anthropic_thinking_retention": "all",
        "enable_anthropic_compaction": True,
        "anthropic_compaction_trigger_tokens": 50000,
    }
    session = core.add_message(core.create_session(), "user", "question", config=config)

    session, finals = core.send_request(session, config)

    assert finals[0]["content"] == "first"
    assert finals[0]["metadata"]["anthropic_compaction"]["occurred"] is True
    assert "opaque-continuation" not in repr(finals[0]["metadata"])
    assert finals[0]["metadata"]["usage_compaction_input_tokens"] == 50
    assert session.metadata["native_messages"][-1]["content"][0] == compaction_block

    reloaded = Session.from_dict(session.to_dict())
    reloaded = core.add_message(reloaded, "user", "continue", config=config)
    reloaded, follow_up = core.send_request(reloaded, config)

    assert follow_up[0]["content"] == "follow-up"
    second_request_messages = ScriptedMessages.calls[-1]["messages"]
    replayed = [
        block
        for message in second_request_messages
        if message.get("role") == "assistant"
        for block in (
            message.get("content") if isinstance(message.get("content"), list) else []
        )
        if isinstance(block, dict) and block.get("type") == "compaction"
    ]
    assert replayed == [compaction_block]
    assert reloaded.metadata["native_messages"][-1]["content"] == [
        {"type": "text", "text": "follow-up"}
    ]


def test_compaction_composes_with_reasoning_tools_caching_and_usage() -> None:
    ScriptedMessages.calls = []
    ScriptedMessages.responses = [
        _message(
            content=[
                {"type": "compaction", "content": "Earlier context"},
                {"type": "thinking", "thinking": "Use echo.", "signature": "sig"},
                {
                    "type": "tool_use",
                    "id": "tool_1",
                    "name": "echo",
                    "input": {"value": "kept"},
                },
            ],
            usage={
                "input_tokens": 2,
                "output_tokens": 1,
                "iterations": [
                    {
                        "type": "compaction",
                        "input_tokens": 20,
                        "output_tokens": 3,
                        "cache_read_input_tokens": 0,
                        "cache_creation_input_tokens": 0,
                    },
                    {
                        "type": "message",
                        "input_tokens": 2,
                        "output_tokens": 1,
                        "cache_read_input_tokens": 0,
                        "cache_creation_input_tokens": 0,
                    },
                ],
            },
            stop_reason="tool_use",
        ),
        _message(
            content=[{"type": "text", "text": "kept"}],
            usage={"input_tokens": 5, "output_tokens": 1},
        ),
    ]
    core = _core(
        extensions=[
            AnthropicToolsExtension,
            AnthropicReasoningExtension,
            AnthropicContextEditingExtension,
            AnthropicCompactionExtension,
            AnthropicPromptCachingExtension,
            AnthropicUsageExtension,
        ]
    )
    core.register_tool(EchoTool)
    config = {
        "provider": "anthropic",
        "model": "scripted",
        "api_key": "test",
        "capabilities": {
            "anthropic_context_editing": True,
            "anthropic_compaction": True,
            "prompt_caching": True,
        },
        "anthropic_thinking_retention": "all",
        "enable_anthropic_compaction": True,
        "anthropic_compaction_trigger_tokens": 50000,
        "request_options": {"thinking": {"type": "enabled", "budget_tokens": 128}},
    }
    session = core.add_message(
        core.create_session(),
        "user",
        "Echo kept.",
        config=config,
    )

    session, first = core.send_request(session, config)
    calls = first[-1]["metadata"]["tool_calls"]
    assert calls[0]["name"] == "echo"
    assert first[-1]["metadata"]["reasoning"] == "Use echo."
    assert first[-1]["metadata"]["anthropic_compaction"]["occurred"] is True
    assert first[-1]["metadata"]["usage_compaction_input_tokens"] == 20

    for message in core.execute_tool_calls(calls, config):
        session = core.add_message(
            session,
            message["role"],
            message["content"],
            metadata=message.get("metadata"),
            tool_result=message.get("toolResult"),
            config=config,
        )

    session, second = core.send_request(session, config)

    assert second[-1]["content"] == "kept"
    first_request = ScriptedMessages.calls[-2]
    assert first_request["cache_control"] == {"type": "ephemeral", "ttl": "5m"}
    assert [edit["type"] for edit in first_request["context_management"]["edits"]] == [
        "clear_thinking_20251015",
        "compact_20260112",
    ]
    second_request_blocks = [
        block
        for message in ScriptedMessages.calls[-1]["messages"]
        for content in [message.get("content")]
        if isinstance(content, list)
        for block in content
        if isinstance(block, dict)
    ]
    assert any(block.get("type") == "compaction" for block in second_request_blocks)
    assert any(block.get("type") == "thinking" for block in second_request_blocks)
    assert any(block.get("type") == "tool_use" for block in second_request_blocks)
    assert any(block.get("type") == "tool_result" for block in second_request_blocks)
    assert session.metadata["native_messages"][-1]["content"] == [
        {"type": "text", "text": "kept"}
    ]
