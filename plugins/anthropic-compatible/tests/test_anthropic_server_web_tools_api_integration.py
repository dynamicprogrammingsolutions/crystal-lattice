from __future__ import annotations

import os
from typing import Any

import pytest

from agent_core import AgentCore, Session

from anthropic_plugins import (
    AnthropicProvider,
    AnthropicUsageExtension,
    AnthropicWebFetchExtension,
    AnthropicWebSearchExtension,
)


pytestmark = [
    pytest.mark.integration,
    pytest.mark.api,
    pytest.mark.anthropic,
]


def _api_key() -> str:
    value = os.getenv("ANTHROPIC_API_KEY")
    if not value:
        pytest.skip("ANTHROPIC_API_KEY is required")
    return value


def _config() -> dict[str, Any]:
    config: dict[str, Any] = {
        "provider": "anthropic",
        "api_key": _api_key(),
        "base_url": os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com"),
        "model": os.getenv("ANTHROPIC_SERVER_WEB_TEST_MODEL", ""),
        "timeout": 180,
        "max_tokens": 512,
        "capabilities": {
            "anthropic_server_web_search": True,
            "anthropic_server_web_fetch": True,
        },
    }
    if config["model"]:
        return config
    models = AnthropicProvider().get_models(config)
    preferred = next(
        (
            model.get("id")
            for model in models
            if isinstance(model, dict) and "haiku" in str(model.get("id") or "").lower()
        ),
        None,
    )
    if not isinstance(preferred, str) or not preferred:
        pytest.skip("No Anthropic model is available for server web-tool tests")
    return {**config, "model": preferred}


def _core() -> AgentCore:
    core = AgentCore()
    core.register_provider(
        AnthropicProvider,
        extensions=[
            AnthropicWebSearchExtension,
            AnthropicWebFetchExtension,
            AnthropicUsageExtension,
        ],
    )
    return core


def _native_blocks(messages: Any) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    if not isinstance(messages, list):
        return output
    for message in messages:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if not isinstance(content, list):
            continue
        output.extend(block for block in content if isinstance(block, dict))
    return output


@pytest.mark.timeout(240)
def test_hosted_basic_server_search_streams_citations_and_reuses_history() -> None:
    config = {
        **_config(),
        "enable_anthropic_server_web_search": True,
        "anthropic_server_web_search_max_uses": 2,
    }
    core = _core()
    session = core.add_message(
        core.create_session(),
        "user",
        (
            "Use web search to find the official IANA Example Domains page. "
            "Answer with one sentence and cite the source."
        ),
        config=config,
    )

    final_event = None
    streamed_events: list[dict[str, Any]] = []
    for event in core.send_request_stream(session, config):
        if event.get("type") == "partial":
            metadata = (event.get("message") or {}).get("metadata") or {}
            streamed_events.extend(metadata.get("server_tool_events") or [])
        elif event.get("type") == "final":
            final_event = event

    assert final_event is not None
    final = final_event["messages"][-1]
    assert streamed_events
    assert final["metadata"]["web_search_sources"]
    assert final["metadata"]["url_citations"]
    assert final["metadata"]["anthropic_server_web_usage"]["web_search_requests"] > 0
    session_metadata = final_event["session"].metadata or {}
    native = session_metadata.get("native_messages")
    assert isinstance(native, list)
    assert any(
        block.get("type") == "web_search_tool_result"
        for block in _native_blocks(native)
    )

    reloaded = Session.from_dict(final_event["session"].to_dict())
    reloaded = core.add_message(
        reloaded,
        "user",
        "In one sentence, restate why that domain is reserved.",
        config=config,
    )
    _reloaded, follow_up = core.send_request(reloaded, config)
    assert follow_up[-1]["content"].strip()


@pytest.mark.timeout(240)
def test_hosted_basic_server_fetch_returns_citations_and_usage() -> None:
    config = {
        **_config(),
        "enable_anthropic_server_web_fetch": True,
        "anthropic_server_web_fetch_max_uses": 1,
        "anthropic_server_web_fetch_max_content_tokens": 2048,
        "anthropic_server_web_fetch_citations": True,
    }
    core = _core()
    session = core.add_message(
        core.create_session(),
        "user",
        (
            "Use web fetch on https://example.com and answer with the page title "
            "and purpose. Cite the fetched page."
        ),
        config=config,
    )

    session, finals = core.send_request(session, config)

    final = finals[-1]
    assert final["content"].strip()
    assert final["metadata"]["url_citations"]
    assert final["metadata"]["anthropic_server_web_usage"]["web_fetch_requests"] > 0
    assert "provider continuation body" not in repr(final["metadata"])
    session_metadata = session.metadata or {}
    native = session_metadata.get("native_messages")
    assert isinstance(native, list)
    assert any(
        block.get("type") == "web_fetch_tool_result" for block in _native_blocks(native)
    )
