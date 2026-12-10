from __future__ import annotations

from typing import Any

from anthropic_plugins.provider import _enforce_cache_control_budget
from anthropic_plugins import AnthropicProvider


def _stamped_tool_result(marker: str) -> dict[str, Any]:
    return {
        "type": "tool_result",
        "tool_use_id": f"call_{marker}",
        "content": f"result {marker}",
        "cache_control": {"type": "ephemeral"},
    }


def _plain_text_block(marker: str) -> dict[str, Any]:
    return {"type": "text", "text": f"text {marker}"}


def test_budget_keeps_last_four_block_breakpoints_without_automatic_caching() -> None:
    payload: dict[str, Any] = {
        "model": "claude-sonnet-4-5",
        "tools": [
            {"name": "tool_with_stamp", "cache_control": {"type": "ephemeral"}},
            {"name": "tool_without_stamp"},
        ],
        "messages": [
            {
                "role": "user",
                "content": [
                    _stamped_tool_result("one"),
                    _plain_text_block("one"),
                    _stamped_tool_result("two"),
                    _stamped_tool_result("three"),
                    _stamped_tool_result("four"),
                    _stamped_tool_result("five"),
                ],
            }
        ],
    }

    cleaned = _enforce_cache_control_budget(payload)

    blocks = cleaned["messages"][0]["content"]
    assert [block.get("cache_control") for block in blocks] == [
        None,  # the tool stamp and the oldest message stamp exceed the budget
        None,
        {"type": "ephemeral"},
        {"type": "ephemeral"},
        {"type": "ephemeral"},
        {"type": "ephemeral"},
    ]
    assert "cache_control" not in cleaned["tools"][0]
    assert cleaned["tools"][1] == payload["tools"][1]
    assert blocks[1] == payload["messages"][0]["content"][1]
    # The input payload is not mutated.
    assert payload["tools"][0]["cache_control"] == {"type": "ephemeral"}
    assert all(
        "cache_control" in block
        for block in payload["messages"][0]["content"]
        if block["type"] == "tool_result"
    )


def test_automatic_caching_strips_all_block_breakpoints() -> None:
    payload: dict[str, Any] = {
        "model": "claude-sonnet-4-5",
        "cache_control": {"type": "ephemeral", "ttl": "5m"},
        "messages": [
            {
                "role": "user",
                "content": [
                    _stamped_tool_result("one"),
                    _stamped_tool_result("two"),
                    _stamped_tool_result("three"),
                    _stamped_tool_result("four"),
                    _stamped_tool_result("five"),
                ],
            }
        ],
    }

    cleaned = _enforce_cache_control_budget(payload)

    assert cleaned["cache_control"] == {"type": "ephemeral", "ttl": "5m"}
    assert all(
        "cache_control" not in block for block in cleaned["messages"][0]["content"]
    )


def test_payload_without_block_breakpoints_is_returned_unchanged() -> None:
    payload: dict[str, Any] = {
        "model": "claude-sonnet-4-5",
        "messages": [{"role": "user", "content": "hello"}],
    }

    assert _enforce_cache_control_budget(payload) is payload


def test_request_payload_trims_history_stamps_under_automatic_caching() -> None:
    provider = AnthropicProvider()
    state = provider.init({"model": "claude-sonnet-4-5", "auth_mode": "api"})
    native_messages = [
        {
            "role": "user",
            "content": [
                _stamped_tool_result(f"call_{index}")
                for index in range(5)
            ],
        }
    ]
    _messages, state = provider.initialize_request(native_messages, state)
    state["request"]["payload"]["cache_control"] = {"type": "ephemeral", "ttl": "5m"}

    payload = provider._request_payload(state)

    blocks = payload["messages"][0]["content"]
    assert len(blocks) == 5
    assert all("cache_control" not in block for block in blocks)
    assert payload["cache_control"] == {"type": "ephemeral", "ttl": "5m"}
    # Trimming is request-scoped: the retained native history and the
    # protected request fields keep their original stamps.
    assert all("cache_control" in block for block in native_messages[0]["content"])
    protected = state["anthropic_runtime"]["protected_request_fields"]["messages"]
    assert all("cache_control" in block for block in protected[0]["content"])


def test_request_payload_keeps_last_four_stamps_without_top_level_control() -> None:
    provider = AnthropicProvider()
    state = provider.init({"model": "claude-sonnet-4-5", "auth_mode": "api"})
    native_messages = [
        {
            "role": "user",
            "content": [
                _stamped_tool_result(f"call_{index}")
                for index in range(6)
            ],
        }
    ]
    _messages, state = provider.initialize_request(native_messages, state)

    payload = provider._request_payload(state)

    blocks = payload["messages"][0]["content"]
    assert [block.get("cache_control") for block in blocks] == [
        None,
        None,
        {"type": "ephemeral"},
        {"type": "ephemeral"},
        {"type": "ephemeral"},
        {"type": "ephemeral"},
    ]
