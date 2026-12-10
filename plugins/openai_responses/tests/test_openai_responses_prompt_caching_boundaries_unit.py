from __future__ import annotations

import copy
import json
from typing import Any, Dict, List

import pytest
from openai_responses_plugins.openai_responses_prompt_caching_extension import (
    OpenAIResponsesPromptCachingExtension,
    model_supports_explicit_cache,
    place_prompt_cache_breakpoints,
    prepare_prompt_cache_request,
)


def _state(config: Dict[str, Any], model: str = "gpt-6.2-sol") -> Dict[str, Any]:
    return {
        "config": {"model": model, "auth_mode": "api_key", **config},
        "request": {
            "payload": {
                "model": model,
                "tools": [{"type": "function", "name": "shell"}],
            }
        },
    }


def _payload(model: str = "gpt-6.2-sol") -> Dict[str, Any]:
    return {
        "model": model,
        "input": [
            {
                "type": "message",
                "role": "developer",
                "content": [
                    {"type": "input_text", "text": "shared"},
                    {"type": "input_text", "text": "instructions"},
                ],
            },
            {"type": "message", "role": "user", "content": "first question"},
            {
                "type": "function_call",
                "call_id": "call_1",
                "name": "shell",
                "arguments": "{}",
            },
            {"type": "function_call_output", "call_id": "call_1", "output": "result"},
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "second question"}],
            },
        ],
        "tools": [{"type": "function", "name": "shell"}],
    }


def _marked_indexes(payload: Dict[str, Any]) -> List[int]:
    marked = []
    for index, item in enumerate(payload["input"]):
        if item.get("prompt_cache_breakpoint"):
            marked.append(index)
            continue
        for block in (
            item.get("content") if isinstance(item.get("content"), list) else []
        ):
            if block.get("prompt_cache_breakpoint"):
                marked.append(index)
                break
    return marked


@pytest.mark.parametrize(
    "model, expected",
    [
        ("gpt-6.2-sol", True),
        ("gpt-5.6-luna", True),
        ("gpt-5.5-sol", False),
        ("gpt-5-mini", False),
        ("o3", False),
        ("", False),
        (None, False),
    ],
)
def test_model_supports_explicit_cache_gates_on_gpt_5_6(
    model: Any, expected: bool
) -> None:
    assert model_supports_explicit_cache(model) is expected


def test_default_configuration_leaves_the_payload_untouched() -> None:
    payload = _payload()

    state = _state({})
    items, next_state = prepare_prompt_cache_request(payload["input"], state)

    assert items is payload["input"]
    assert next_state is state
    assert OpenAIResponsesPromptCachingExtension().init({}, {}) == {}


def test_ttl_only_adds_prompt_cache_options_without_breakpoints() -> None:
    payload = _payload()

    state = _state({"prompt_cache_ttl": "12h"})
    items, next_state = prepare_prompt_cache_request(payload["input"], state)

    assert next_state["request"]["payload"]["prompt_cache_options"] == {"ttl": "12h"}
    assert items is payload["input"]
    assert _marked_indexes({"input": items}) == []
    assert "prompt_cache_options" not in state["request"]["payload"]


def test_explicit_mode_sets_the_mode_and_preserves_existing_options() -> None:
    payload = _payload()
    state = _state({"prompt_cache_mode": "explicit"})
    state["request"]["payload"]["prompt_cache_options"] = {"ttl": "30m"}

    _items, next_state = prepare_prompt_cache_request(payload["input"], state)

    assert next_state["request"]["payload"]["prompt_cache_options"] == {
        "ttl": "30m",
        "mode": "explicit",
    }
    assert state["request"]["payload"]["prompt_cache_options"] == {"ttl": "30m"}


def test_invalid_values_fall_back_to_defaults() -> None:
    payload = _payload()

    state = _state(
        {
            "prompt_cache_mode": "bogus",
            "prompt_cache_ttl": "24h",
            "prompt_cache_breakpoints": "everywhere",
        }
    )
    items, next_state = prepare_prompt_cache_request(payload["input"], state)

    assert items is payload["input"]
    assert next_state is state


def test_unsupported_models_are_left_untouched() -> None:
    payload = _payload(model="gpt-5-mini")
    original = copy.deepcopy(payload)

    items, next_state = prepare_prompt_cache_request(
        payload["input"],
        _state(
            {
                "prompt_cache_mode": "explicit",
                "prompt_cache_ttl": "12h",
                "prompt_cache_breakpoints": "auto",
            },
            model="gpt-5-mini",
        ),
    )

    assert items is payload["input"]
    assert next_state["request"]["payload"] == {
        "model": "gpt-5-mini",
        "tools": [{"type": "function", "name": "shell"}],
    }
    assert payload == original


def test_auto_marks_rendered_developer_block_and_last_user_message_only() -> None:
    payload = _payload()
    original = copy.deepcopy(payload)

    items, next_state = prepare_prompt_cache_request(
        payload["input"],
        _state({"prompt_cache_ttl": "12h", "prompt_cache_breakpoints": "auto"}),
    )
    result = {"input": items}

    assert _marked_indexes(result) == [0, 4]
    assert result["input"][0]["content"][-1]["prompt_cache_breakpoint"] == {
        "mode": "explicit",
        "ttl": "12h",
    }
    assert result["input"][0]["content"][0] == original["input"][0]["content"][0]
    assert result["input"][4]["content"][-1]["prompt_cache_breakpoint"] == {
        "mode": "explicit",
        "ttl": "12h",
    }
    assert next_state["request"]["payload"]["prompt_cache_options"] == {"ttl": "12h"}
    # Untouched items are shared, the stored history is unchanged.
    assert result["input"][1] is payload["input"][1]
    assert result["input"][3] is payload["input"][3]
    assert payload == original
    assert "prompt_cache_breakpoint" not in json.dumps(payload)


def test_string_content_is_converted_to_a_marked_text_block() -> None:
    items = [{"type": "message", "role": "developer", "content": "plain"}]

    result = place_prompt_cache_breakpoints(items, mode="implicit")

    assert result[0]["content"] == [
        {
            "type": "input_text",
            "text": "plain",
            "prompt_cache_breakpoint": {"mode": "explicit"},
        }
    ]
    assert items[0]["content"] == "plain"


def test_tool_output_breakpoint_is_opt_in() -> None:
    items = _payload()["input"]

    without = place_prompt_cache_breakpoints(items, mode="implicit")
    with_tool = place_prompt_cache_breakpoints(
        items, mode="implicit", include_tool_output=True
    )

    assert [
        item.get("prompt_cache_breakpoint")
        for item in without
        if item.get("type") == "function_call_output"
    ] == [None]
    assert with_tool[3]["prompt_cache_breakpoint"] == {"mode": "explicit"}
    assert "prompt_cache_breakpoint" not in items[3]


def test_explicit_mode_spends_four_writes_and_respects_the_budget() -> None:
    items = [
        {"type": "message", "role": "developer", "content": "a"},
        {"type": "message", "role": "user", "content": "b"},
        {"type": "function_call", "call_id": "c", "name": "shell", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "c", "output": "d"},
    ] * 3

    result = place_prompt_cache_breakpoints(
        items, mode="explicit", ttl="30m", include_tool_output=True
    )

    # One developer block, the last user message and the last tool output:
    # auto never needs more than three, in either mode.
    marked = [
        index
        for index, item in enumerate(result)
        if item.get("prompt_cache_breakpoint")
        or any(
            isinstance(block, dict) and block.get("prompt_cache_breakpoint")
            for block in (
                item.get("content") if isinstance(item.get("content"), list) else []
            )
        )
    ]
    assert len(marked) <= 4
    assert marked[0] == 0
    assert marked[-1] == len(result) - 1


def test_items_without_text_blocks_are_skipped() -> None:
    items = [
        {"type": "message", "role": "developer", "content": []},
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_image", "image_url": "x"}],
        },
    ]

    result = place_prompt_cache_breakpoints(items, mode="implicit")

    assert result == items
    assert result is not items


def test_chatgpt_mode_never_sends_the_explicit_fields(tmp_path: None = None) -> None:
    payload = _payload()
    original = copy.deepcopy(payload)

    items, next_state = prepare_prompt_cache_request(
        payload["input"],
        _state(
            {
                "auth_mode": "chatgpt",
                "_openai_responses_effective_auth_mode": "chatgpt",
                "prompt_cache_mode": "explicit",
                "prompt_cache_ttl": "12h",
                "prompt_cache_breakpoints": "auto",
            }
        ),
    )

    assert items is payload["input"]
    assert "prompt_cache_options" not in next_state["request"]["payload"]
    assert payload == original
