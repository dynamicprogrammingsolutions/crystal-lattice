from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from openai_responses_plugins.chatgpt_usage_journal import iter_journal_records
from openai_responses_plugins.openai_responses_usage_extension import (
    OpenAIResponsesUsageExtension,
)

RAW_USAGE_KEY = "_openai_responses_usage_raw"


@pytest.fixture(autouse=True)
def _isolate_usage_journal_writes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Keep best-effort ChatGPT journal writes inside tmp.

    ChatGPT-mode tests in this file configure no credentials path, so journal
    resolution falls back to the Crystal data directory; without this fixture
    the fallback would be the process working directory.
    """

    monkeypatch.setenv("CRYSTAL_DATA_DIR", str(tmp_path))


def test_usage_config_schema_exposes_footer_visibility_controls() -> None:
    schema = OpenAIResponsesUsageExtension().get_config_schema()

    assert schema["show_usage"]["default"] is True
    assert schema["cost_bucket"]["default"] == "openai-responses"
    assert "show_usage_status_total" not in schema
    assert schema["usage_message_footer_fields"]["items"]["enum"] == [
        "input",
        "cached",
        "uncached",
        "cache_write",
        "estimated_cached",
        "completion",
        "auth",
        "tier",
        "mode",
        "cost",
        "turn_cost",
        "turn_reasoning",
        "turn_input",
        "turn_cached",
        "turn_output",
    ]


def _assistant_output_item(
    text: str,
    *,
    response_id: str = "resp",
    extra_metadata: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    metadata = {"response_id": response_id}
    if isinstance(extra_metadata, dict):
        metadata.update(extra_metadata)
    return {
        "type": "message",
        "role": "assistant",
        "content": [{"type": "output_text", "text": text}],
        "_metadata": metadata,
    }


def _user_item(text: str) -> Dict[str, Any]:
    return {
        "type": "message",
        "role": "user",
        "content": [{"type": "input_text", "text": text}],
    }


def _assistant_usage_item(
    text: str,
    *,
    input_tokens: int,
    output_tokens: int = 1,
    response_id: str = "resp",
) -> Dict[str, Any]:
    return _assistant_output_item(
        text,
        response_id=response_id,
        extra_metadata={
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            }
        },
    )


def _tool_result_item(call_id: str = "call_1", output: str = "ok") -> Dict[str, Any]:
    return {
        "type": "function_call_output",
        "call_id": call_id,
        "output": output,
    }


def test_streaming_usage_attaches_openrouter_compatible_fields() -> None:
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 1234,
        "input_tokens_details": {"cached_tokens": 12},
        "output_tokens": 56,
        "output_tokens_details": {"reasoning_tokens": 7},
        "total_tokens": 1290,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_1", "usage": usage},
    }

    _partials, finals, new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage") == usage
    assert md.get("usage_bucket") == "openai-responses-api"
    assert md.get("usage_prompt_tokens_formatted") == "1,234"
    assert md.get("usage_cached_tokens_formatted") == "12"
    assert md.get("usage_completion_tokens_formatted") == "56"
    assert md.get("usage_total_cost") == pytest.approx(0.0004178, rel=1e-9)
    assert md.get("usage_total_cost_formatted") == "$0.000418"
    breakdown = md.get("usage_cost_breakdown")
    assert isinstance(breakdown, dict) and breakdown
    assert set(breakdown) <= {"input", "cached", "cache_write", "output"}
    assert "cached" in breakdown
    assert sum(breakdown.values()) == pytest.approx(
        md.get("usage_total_cost"), rel=1e-6
    )
    assert md.get("usage_total_cost_cumulative") == pytest.approx(0.0004178, rel=1e-9)
    assert md.get("usage_total_cost_cumulative_formatted") == "$0.000418"
    assert md.get("usage_turn_cost_cumulative") == pytest.approx(0.0004178, rel=1e-9)
    assert md.get("usage_turn_cost_cumulative_formatted") == "$0.000418"
    assert md.get("usage_turn_input_tokens_cumulative") == 1234
    assert md.get("usage_turn_input_tokens_cumulative_formatted") == "1,234"
    assert md.get("usage_turn_cached_tokens_cumulative") == 12
    assert md.get("usage_turn_cached_tokens_cumulative_formatted") == "12"
    assert md.get("usage_turn_output_tokens_cumulative") == 56
    assert md.get("usage_turn_output_tokens_cumulative_formatted") == "56"
    assert md.get("usage_turn_reasoning_tokens_cumulative") == 7
    assert md.get("usage_turn_reasoning_tokens_cumulative_formatted") == "7"
    assert md.get("turn") == {"id": 1, "has_tool_calls": False, "is_terminal": True}
    assert md.get("has_tool_calls") is False
    assert "usage_estimated_cost" not in md
    assert "usage_cost_source" not in md
    assert "usage_pricing_model" not in md

    native_md = new_native[0].get("_metadata") or {}
    assert native_md.get("usage") == usage
    assert RAW_USAGE_KEY not in native_md
    assert md.get("usage_effective_auth_mode") == "api"
    assert md.get("usage_effective_auth_mode_label") == "API"


def test_usage_persistence_projects_supported_field_paths() -> None:
    ext = OpenAIResponsesUsageExtension()
    usage = {
        "input_tokens": 120,
        "input_tokens_details": {
            "cached_tokens": 20,
            "cache_write_tokens": 3,
            "future_nested_detail": "discarded",
        },
        "output_tokens": 30,
        "output_tokens_details": {
            "reasoning_tokens": 5,
            "future_output_detail": "discarded",
        },
        "completion_tokens_details": {
            "reasoning_tokens": 6,
            "future_completion_detail": "discarded",
        },
        "total_tokens": 150,
        "future_scalar": "discarded",
        "future_object": {"payload": "discarded"},
        "attribution": {
            "request_fields": {"model": "gpt-test"},
            "items": [
                {
                    "input_tokens": 120,
                    "output_tokens": 30,
                    "content": "repeated provider attribution",
                }
            ],
        },
    }
    final_messages = [_assistant_output_item("done", response_id="resp_attr")]

    _partials, finals, new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_attr", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=list(final_messages),
        state={"config": {"model": "gpt-5-mini"}},
    )

    expected_usage = {
        "input_tokens": 120,
        "input_tokens_details": {
            "cached_tokens": 20,
            "cache_write_tokens": 3,
        },
        "output_tokens": 30,
        "output_tokens_details": {"reasoning_tokens": 5},
        "completion_tokens_details": {"reasoning_tokens": 6},
        "total_tokens": 150,
    }
    persisted_metadata = finals[0]["_metadata"]
    assert persisted_metadata["usage"] == expected_usage
    assert new_native[0]["_metadata"]["usage"] == expected_usage
    assert persisted_metadata["usage_prompt_tokens_formatted"] == "120"
    assert persisted_metadata["usage_completion_tokens_formatted"] == "30"
    assert persisted_metadata["usage_turn_reasoning_tokens_cumulative"] == 5
    assert (
        "future_nested_detail"
        not in persisted_metadata["usage"]["input_tokens_details"]
    )
    assert (
        "future_output_detail"
        not in persisted_metadata["usage"]["output_tokens_details"]
    )
    assert (
        "future_completion_detail"
        not in persisted_metadata["usage"]["completion_tokens_details"]
    )
    assert "future_scalar" not in persisted_metadata["usage"]
    assert "future_object" not in persisted_metadata["usage"]
    assert "attribution" not in persisted_metadata["usage"]

    rebuilt = ext.from_native_messages(
        new_native,
        [
            {
                "role": "assistant",
                "content": "done",
                "metadata": {
                    "native_indices": [0],
                    "phase_messages": [
                        {
                            "phase": "final_answer",
                            "content": "done",
                            "metadata": {"usage": usage},
                        }
                    ],
                },
            }
        ],
    )
    rebuilt_metadata = rebuilt[0]["metadata"]
    assert rebuilt_metadata["usage"] == expected_usage
    assert rebuilt_metadata["phase_messages"][0]["metadata"]["usage"] == expected_usage


def test_streaming_usage_surfaces_flex_tier_and_uses_tier_pricing(
    tmp_path: Path,
) -> None:
    ext = OpenAIResponsesUsageExtension()

    snapshot_path = tmp_path / "pricing.json"
    snapshot_path.write_text(
        """
{
  "version": 2,
  "fetched_at": "2026-03-14T00:00:00+00:00",
  "source_base_url": "https://developers.openai.com/api/docs/pricing",
  "models": {
    "gpt-5-mini": {
      "model": "gpt-5-mini",
      "pricing": {
        "input_per_1m": 0.25,
        "cached_input_per_1m": 0.025,
        "output_per_1m": 2.0
      },
      "service_tiers": {
        "flex": {
          "input_per_1m": 0.125,
          "cached_input_per_1m": 0.0125,
          "output_per_1m": 1.0
        }
      }
    }
  }
}
""".strip(),
        encoding="utf-8",
    )

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 200},
        "output_tokens": 100,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item(
            "hi",
            response_id="resp_flex",
            extra_metadata={"_openai_responses_service_tier": "flex"},
        )
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_flex", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "pricing_snapshot_path": str(snapshot_path),
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_service_tier") == "flex"
    assert md.get("usage_total_cost") == pytest.approx(0.0002025, rel=1e-9)
    assert md.get("usage_total_cost_formatted") == "$0.000202"


def test_streaming_usage_uses_manual_model_pricing_when_snapshot_is_missing_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = OpenAIResponsesUsageExtension()

    # Use an empty snapshot and a synthetic manual fallback so the manual
    # pricing path is exercised without depending on the checked-in manual
    # models file (which no longer publishes any model).
    empty_snapshot_path = tmp_path / "empty_pricing.json"
    empty_snapshot_path.write_text(
        json.dumps(
            {
                "version": 2,
                "fetched_at": "2026-07-13T00:00:00+00:00",
                "source_base_url": "https://developers.openai.com/api/docs/pricing",
                "models": {},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "openai_responses_plugins.openai_responses_usage_extension"
        "._load_manual_chatgpt_model_pricing_shared",
        lambda path=None: {
            "gpt-5.5": {
                "model": "gpt-5.5",
                "pricing": {
                    "input_per_1m": 5.0,
                    "cached_input_per_1m": 0.5,
                    "output_per_1m": 30.0,
                },
            },
        },
    )

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 200},
        "output_tokens": 100,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_manual")
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_manual", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5.5",
                "pricing_snapshot_path": str(empty_snapshot_path),
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_total_cost") == pytest.approx(0.0071, rel=1e-9)
    assert md.get("usage_total_cost_formatted") == "$0.007100"


def test_streaming_usage_uses_manual_fast_tier_pricing_when_snapshot_is_missing_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = OpenAIResponsesUsageExtension()

    # Use an empty snapshot and a synthetic manual fallback so the manual
    # fast-tier pricing path is exercised without depending on the checked-in
    # manual models file.
    empty_snapshot_path = tmp_path / "empty_pricing.json"
    empty_snapshot_path.write_text(
        json.dumps(
            {
                "version": 2,
                "fetched_at": "2026-07-13T00:00:00+00:00",
                "source_base_url": "https://developers.openai.com/api/docs/pricing",
                "models": {},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "openai_responses_plugins.openai_responses_usage_extension"
        "._load_manual_chatgpt_model_pricing_shared",
        lambda path=None: {
            "gpt-5.5": {
                "model": "gpt-5.5",
                "pricing": {
                    "input_per_1m": 5.0,
                    "cached_input_per_1m": 0.5,
                    "output_per_1m": 30.0,
                },
                "service_tiers": {
                    "fast": {
                        "input_per_1m": 5.0,
                        "cached_input_per_1m": 0.5,
                        "output_per_1m": 30.0,
                    }
                },
            },
        },
    )

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 200},
        "output_tokens": 100,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item(
            "hi",
            response_id="resp_manual_fast",
            extra_metadata={"_openai_responses_service_tier": "fast"},
        )
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_manual_fast", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5.5",
                "pricing_snapshot_path": str(empty_snapshot_path),
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_service_tier") == "fast"
    assert md.get("usage_total_cost") == pytest.approx(0.0071, rel=1e-9)
    assert md.get("usage_total_cost_formatted") == "$0.007100"


def test_streaming_usage_surfaces_reasoning_mode_pro() -> None:
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 200},
        "output_tokens": 100,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item(
            "hi",
            response_id="resp_pro_mode",
            extra_metadata={"_openai_responses_reasoning_mode": "pro"},
        )
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_pro_mode", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5.6-sol"}},
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_reasoning_mode") == "pro"


def test_streaming_usage_omits_reasoning_mode_when_absent() -> None:
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 200},
        "output_tokens": 100,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_no_mode")
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_no_mode", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5.6-sol"}},
    )

    md = finals[0].get("_metadata") or {}
    assert "usage_reasoning_mode" not in md


def test_streaming_usage_surfaces_service_tier_priority_and_reasoning_mode_pro() -> (
    None
):
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 200},
        "output_tokens": 100,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item(
            "hi",
            response_id="resp_both",
            extra_metadata={
                "_openai_responses_service_tier": "priority",
                "_openai_responses_reasoning_mode": "pro",
            },
        )
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_both", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5.6-sol"}},
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_service_tier") == "priority"
    assert md.get("usage_reasoning_mode") == "pro"


def test_streaming_usage_marks_tool_call_turns_and_attaches_to_assistant_item() -> None:
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 20,
        "output_tokens": 10,
        "output_tokens_details": {"reasoning_tokens": 2},
    }
    final_messages: List[Dict[str, Any]] = [
        {
            "type": "function_call",
            "call_id": "call_1",
            "name": "lookup",
            "arguments": "{}",
            "_metadata": {"response_id": "resp_2"},
        },
        _assistant_output_item("calling tool", response_id="resp_2"),
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_2", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    assert "usage" not in ((finals[0].get("_metadata") or {}))
    assistant_md = finals[1].get("_metadata") or {}
    assert assistant_md.get("usage") == usage
    assert assistant_md.get("has_tool_calls") is True
    assert assistant_md.get("usage_total_cost") == pytest.approx(0.000025, rel=1e-9)
    assert assistant_md.get("usage_total_cost_formatted") == "$0.000025"
    assert assistant_md.get("usage_turn_cost_cumulative_formatted") == "$0.000025"
    assert assistant_md.get("usage_turn_input_tokens_cumulative_formatted") == "20"
    assert assistant_md.get("usage_turn_cached_tokens_cumulative_formatted") == "0"
    assert assistant_md.get("usage_turn_output_tokens_cumulative_formatted") == "10"
    assert assistant_md.get("usage_turn_reasoning_tokens_cumulative_formatted") == "2"
    assert assistant_md.get("turn") == {
        "id": 1,
        "has_tool_calls": True,
        "is_terminal": False,
    }


def test_streaming_usage_marks_custom_tool_call_turns_correctly() -> None:
    """Ensure custom_tool_call items set has_tool_calls=True, not False.

    This prevents the turn separator logic from incorrectly resetting turn cost
    when responses contain custom_tool_call items (e.g., apply_patch tool).
    """
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 30,
        "output_tokens": 15,
        "output_tokens_details": {"reasoning_tokens": 3},
    }
    final_messages: List[Dict[str, Any]] = [
        {
            "type": "custom_tool_call",
            "call_id": "call_custom_1",
            "name": "apply_patch",
            "arguments": "{}",
            "_metadata": {"response_id": "resp_custom"},
        },
        _assistant_output_item("applying patch", response_id="resp_custom"),
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_custom", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    assistant_md = finals[1].get("_metadata") or {}
    assert assistant_md.get("usage") == usage
    assert (
        assistant_md.get("has_tool_calls") is True
    )  # Should be True for custom_tool_call
    assert assistant_md.get("usage_total_cost") == pytest.approx(0.0000375, rel=1e-9)


def test_streaming_usage_keeps_open_turn_id_when_preceding_history_is_retained() -> (
    None
):
    """A resumed tool turn keeps its ID when its preceding turns remain intact."""
    ext = OpenAIResponsesUsageExtension()

    usage = {"input_tokens": 30, "output_tokens": 10}
    final_messages = [_assistant_output_item("turn 3 complete", response_id="resp_3b")]
    native_messages = [
        _user_item("turn 1"),
        _assistant_output_item(
            "turn 1 complete",
            response_id="resp_1",
            extra_metadata={
                "usage": {"input_tokens": 10, "output_tokens": 2},
                "turn": {"id": 1, "has_tool_calls": False, "is_terminal": True},
            },
        ),
        _user_item("turn 2"),
        _assistant_output_item(
            "turn 2 complete",
            response_id="resp_2",
            extra_metadata={
                "usage": {"input_tokens": 20, "output_tokens": 4},
                "turn": {"id": 2, "has_tool_calls": False, "is_terminal": True},
            },
        ),
        _user_item("turn 3"),
        _assistant_output_item(
            "turn 3 requested tools",
            response_id="resp_3a",
            extra_metadata={
                "usage": {"input_tokens": 25, "output_tokens": 6},
                "turn": {"id": 3, "has_tool_calls": True, "is_terminal": False},
                "duration_ms": 170_257,
            },
        ),
        {"type": "function_call_output", "call_id": "call_3", "output": "ok"},
        *final_messages,
    ]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_3b", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    assert (finals[0].get("_metadata") or {}).get("turn") == {
        "id": 3,
        "has_tool_calls": False,
        "is_terminal": True,
    }


def test_streaming_usage_preserves_open_turn_id_after_partial_compaction() -> None:
    """Regression for turn 1 compacted, turn 2 retained, and turn 3 restarted.

    This mirrors the affected session shape:

    - turn 1 (messages 0-9) is replaced by compacted native history;
    - turn 2 (messages 10-19) remains a completed turn with ID 2;
    - turn 3 is suspended after a tool-call response with ID 3;
    - the restarted request must finish turn 3, retaining ID 3.

    The duration feature groups history solely by ``_metadata.turn.id``. If
    this continuation is stamped as ID 2, it loses turn 3's prior duration and
    can include duration from the retained completed turn 2 instead.
    """
    ext = OpenAIResponsesUsageExtension()

    continuation_usage = {"input_tokens": 30, "output_tokens": 10}
    final_messages = [_assistant_output_item("turn 3 complete", response_id="resp_3b")]
    native_messages = [
        {"type": "compaction_summary", "encrypted_content": "turn-1-summary"},
        _user_item("turn 2"),
        _assistant_output_item(
            "turn 2 complete",
            response_id="resp_2",
            extra_metadata={
                "usage": {"input_tokens": 20, "output_tokens": 4},
                "turn": {"id": 2, "has_tool_calls": False, "is_terminal": True},
                "duration_ms": 35_139,
            },
        ),
        _user_item("turn 3"),
        _assistant_output_item(
            "turn 3 requested tools",
            response_id="resp_3a",
            extra_metadata={
                "usage": {"input_tokens": 25, "output_tokens": 6},
                "turn": {"id": 3, "has_tool_calls": True, "is_terminal": False},
                "duration_ms": 170_257,
            },
        ),
        {"type": "function_call_output", "call_id": "call_3", "output": "ok"},
        *final_messages,
    ]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_3b", "usage": continuation_usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    assert (finals[0].get("_metadata") or {}).get("turn") == {
        "id": 3,
        "has_tool_calls": False,
        "is_terminal": True,
    }


def test_nonstreaming_finalize_extracts_raw_usage_and_computes_cumulative_totals() -> (
    None
):
    ext = OpenAIResponsesUsageExtension()

    native_messages: List[Dict[str, Any]] = [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "hi"}],
        },
        {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "tool reply"}],
            "_metadata": {
                "usage": {"completion_tokens_details": {"reasoning_tokens": 5}},
                "usage_total_cost": 0.0002,
                "has_tool_calls": True,
            },
        },
        {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "reply"}],
            "_metadata": {
                "usage": {"completion_tokens_details": {"reasoning_tokens": 10}},
                "usage_total_cost": 0.0003,
                "has_tool_calls": False,
            },
        },
        _assistant_output_item(
            "new",
            response_id="resp_3",
            extra_metadata={
                RAW_USAGE_KEY: {
                    "input_tokens": 99,
                    "input_tokens_details": {"cached_tokens": 4},
                    "output_tokens": 15,
                    "output_tokens_details": {"reasoning_tokens": 3},
                }
            },
        ),
    ]

    finals, updated_native, _state = ext.finalize(
        [],
        native_messages,
        {"config": {"model": "gpt-5-mini"}},
    )

    assert finals == []
    md = updated_native[-1].get("_metadata") or {}
    assert md.get("usage") == {
        "input_tokens": 99,
        "input_tokens_details": {"cached_tokens": 4},
        "output_tokens": 15,
        "output_tokens_details": {"reasoning_tokens": 3},
    }
    assert md.get("usage_prompt_tokens_formatted") == "99"
    assert md.get("usage_cached_tokens_formatted") == "4"
    assert md.get("usage_completion_tokens_formatted") == "15"
    assert md.get("usage_total_cost") == pytest.approx(0.00005385, rel=1e-9)
    assert md.get("usage_total_cost_formatted") == "$0.000054"
    assert md.get("usage_total_cost_cumulative") == pytest.approx(0.00055385, rel=1e-9)
    assert md.get("usage_total_cost_cumulative_formatted") == "$0.000554"
    assert md.get("usage_turn_cost_cumulative") == pytest.approx(0.00005385, rel=1e-9)
    assert md.get("usage_turn_cost_cumulative_formatted") == "$0.000054"
    assert md.get("usage_turn_reasoning_tokens_cumulative") == 3
    assert md.get("usage_turn_reasoning_tokens_cumulative_formatted") == "3"
    assert md.get("has_tool_calls") is False
    assert md.get("usage_effective_auth_mode") == "api"
    assert md.get("usage_effective_auth_mode_label") == "API"
    assert "usage_estimated_cost" not in md
    assert "usage_cost_source" not in md
    assert RAW_USAGE_KEY not in md


def test_from_native_messages_lifts_usage_from_tool_call_item_to_assistant_message() -> (
    None
):
    ext = OpenAIResponsesUsageExtension()

    native_messages: List[Dict[str, Any]] = [
        {
            "type": "reasoning",
            "id": "rs_1",
            "summary": [],
            "_metadata": {"response_id": "resp_1"},
        },
        {
            "type": "function_call",
            "call_id": "call_1",
            "name": "lookup",
            "arguments": "{}",
            "_metadata": {
                "response_id": "resp_1",
                "usage": {
                    "input_tokens": 20,
                    "output_tokens": 10,
                    "output_tokens_details": {"reasoning_tokens": 2},
                },
                "has_tool_calls": True,
                "usage_total_cost": 0.000025,
                "usage_total_cost_formatted": "$0.000025",
                "usage_total_cost_cumulative": 0.000025,
                "usage_total_cost_cumulative_formatted": "$0.000025",
                "usage_turn_cost_cumulative": 0.000025,
                "usage_turn_cost_cumulative_formatted": "$0.000025",
                "usage_turn_reasoning_tokens_cumulative": 2,
                "usage_turn_reasoning_tokens_cumulative_formatted": "2",
                "usage_prompt_tokens_formatted": "20",
                "usage_completion_tokens_formatted": "10",
                "usage_service_tier": "default",
            },
        },
    ]
    messages = [
        {
            "role": "assistant",
            "content": "",
            "metadata": {
                "response_id": "resp_1",
                "native_indices": [0, 1],
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "lookup", "arguments": "{}"},
                    }
                ],
                "reasoning": "Reasoning present but not exposed by model.",
            },
        }
    ]

    out = ext.from_native_messages(native_messages, messages)

    md = out[0].get("metadata") or {}
    assert md.get("usage") == {
        "input_tokens": 20,
        "output_tokens": 10,
        "output_tokens_details": {"reasoning_tokens": 2},
    }
    assert md.get("has_tool_calls") is True
    assert md.get("usage_total_cost") == pytest.approx(0.000025, rel=1e-9)
    assert md.get("usage_total_cost_formatted") == "$0.000025"
    assert md.get("usage_turn_cost_cumulative_formatted") == "$0.000025"
    assert md.get("usage_turn_reasoning_tokens_cumulative_formatted") == "2"


def test_usage_ui_elements_match_openrouter_usage_fields() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(config={}, tags=["openai_responses"], models=[])
    data_paths = [element.get("data") for element in elements]

    assert data_paths == [
        "metadata.usage_prompt_tokens_formatted",
        "metadata.usage_cached_tokens_formatted",
        "metadata.usage_uncached_tokens_formatted",
        "metadata.usage_cache_write_effective_formatted",
        "metadata.usage_completion_tokens_formatted",
        "metadata.usage_service_tier",
        "metadata.usage_reasoning_mode",
        "metadata.usage_total_cost_formatted",
        "metadata.usage_total_cost_formatted",
        "metadata.usage_turn_cost_cumulative_formatted",
        "metadata.usage_turn_cost_cumulative_formatted",
        "metadata.usage_turn_reasoning_tokens_cumulative_formatted",
        "metadata.usage_turn_input_tokens_cumulative_formatted",
        "metadata.usage_turn_cached_tokens_cumulative_formatted",
        "metadata.usage_turn_output_tokens_cumulative_formatted",
    ]
    # The backend-reported cached count is shown in every auth mode.
    assert "condition" not in elements[1]
    assert elements[2]["condition"] == {
        "path": "metadata.usage_uncached_tokens_formatted",
        "exists": True,
    }
    assert elements[3]["template"] == "cache write: {{data}}"
    assert elements[3]["condition"] == {
        "path": "metadata.usage_cache_write_effective_formatted",
        "exists": True,
    }
    assert elements[5]["condition"] == {
        "any": [
            {"path": "metadata.usage_service_tier", "eq": "flex"},
            {"path": "metadata.usage_service_tier", "eq": "fast"},
            # ``priority`` is the obsolete tier name; some backends may
            # still report it.
            {"path": "metadata.usage_service_tier", "eq": "priority"},
            {"path": "metadata.usage_service_tier", "eq": "ultrafast"},
        ]
    }
    assert elements[6]["condition"] == {
        "path": "metadata.usage_reasoning_mode",
        "eq": "pro",
    }
    assert [
        (element["template"], element["condition"])
        for element in elements
        if element.get("data") == "metadata.usage_total_cost_formatted"
    ] == [
        (
            "estimated cost: {{data}}",
            {
                "path": "metadata.usage_effective_auth_mode",
                "eq": "chatgpt",
            },
        ),
        (
            "cost: {{data}}",
            {
                "not": {
                    "path": "metadata.usage_effective_auth_mode",
                    "eq": "chatgpt",
                }
            },
        ),
    ]
    assert [
        (element["template"], element["condition"])
        for element in elements
        if element.get("data") == "metadata.usage_turn_cost_cumulative_formatted"
    ] == [
        (
            "estimated turn: {{data}}",
            {
                "path": "metadata.usage_effective_auth_mode",
                "eq": "chatgpt",
            },
        ),
        (
            "turn: {{data}}",
            {
                "not": {
                    "path": "metadata.usage_effective_auth_mode",
                    "eq": "chatgpt",
                }
            },
        ),
    ]


def test_chatgpt_estimated_cached_tokens_follow_turn_algorithm() -> None:
    ext = OpenAIResponsesUsageExtension()

    history = [
        _user_item("u1"),
        _assistant_usage_item("a2", input_tokens=20, response_id="resp_2"),
        _assistant_usage_item("a3", input_tokens=30, response_id="resp_3"),
        _user_item("u4"),
    ]

    assert (
        ext._estimated_cached_tokens_for_current(history[:1], {"input_tokens": 20}) == 0
    )
    assert (
        ext._estimated_cached_tokens_for_current(history[:2], {"input_tokens": 30})
        == 20
    )
    assert ext._estimated_cached_tokens_for_current(history, {"input_tokens": 40}) == 30
    assert ext._estimated_cached_tokens_for_current(history, {"input_tokens": 30}) == 20
    assert ext._estimated_cached_tokens_for_current(history, {"input_tokens": 25}) == 20
    assert ext._estimated_cached_tokens_for_current(history, {"input_tokens": 19}) == 0


def test_chatgpt_estimated_cached_tokens_detect_same_turn_prefix_invalidation() -> None:
    ext = OpenAIResponsesUsageExtension()
    history = [
        _user_item("u1"),
        _assistant_usage_item("a2", input_tokens=371_326, response_id="resp_previous"),
    ]

    assert (
        ext._estimated_cached_tokens_for_current(history, {"input_tokens": 371_326})
        == 371_326
    )
    assert (
        ext._estimated_cached_tokens_for_current(history, {"input_tokens": 400_000})
        == 371_326
    )
    assert (
        ext._estimated_cached_tokens_for_current(history, {"input_tokens": 278_176})
        == 0
    )


def test_chatgpt_estimated_cached_tokens_ignore_tool_results() -> None:
    ext = OpenAIResponsesUsageExtension()

    history = [
        _user_item("u1"),
        _assistant_usage_item("a2", input_tokens=20, response_id="resp_2"),
        _tool_result_item("call_1"),
        _assistant_usage_item("a3", input_tokens=30, response_id="resp_3"),
        _user_item("u4"),
        _tool_result_item("call_2"),
    ]

    assert (
        ext._estimated_cached_tokens_for_current(history[:2], {"input_tokens": 30})
        == 20
    )
    assert ext._estimated_cached_tokens_for_current(history, {"input_tokens": 50}) == 30

    history.extend([_user_item("u5"), _user_item("u6")])
    assert ext._estimated_cached_tokens_for_current(history, {"input_tokens": 50}) == 30


def test_chatgpt_compaction_invalidation_flows_into_usage_cost_and_totals() -> None:
    ext = OpenAIResponsesUsageExtension()
    previous = {
        "type": "function_call",
        "call_id": "call_1",
        "name": "lookup",
        "arguments": "{}",
        "_metadata": {
            "usage": {"input_tokens": 371_326, "output_tokens": 10},
            "usage_estimated_cached_tokens": 100,
            "usage_total_cost": 0.1,
            "turn": {"id": 1, "has_tool_calls": True, "is_terminal": False},
        },
    }
    base_native = [_user_item("u1"), previous]
    final_messages = [_assistant_output_item("done", response_id="resp_current")]
    native_messages = [*base_native, *final_messages]
    usage = {"input_tokens": 278_176, "output_tokens": 190}

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_current", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    expected_current_cost = ((278_176 * 0.25) + (190 * 2.0)) / 1_000_000
    assert md.get("usage") == usage
    assert md.get("usage_estimated_cached_tokens") == 0
    assert md.get("usage_estimated_cached_tokens_formatted") == "0"
    assert md.get("usage_total_cost") == pytest.approx(expected_current_cost)
    assert md.get("usage_turn_cached_tokens_cumulative") == 100
    assert md.get("usage_turn_cached_tokens_cumulative_formatted") == "100"


def test_chatgpt_streaming_usage_keeps_raw_usage_separate_and_estimates_cost() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a4", response_id="resp_4")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]
    usage = {
        "input_tokens": 50,
        "output_tokens": 10,
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_4", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage") == usage
    assert md.get("usage_estimated_cached_tokens") == 20
    assert md.get("usage_estimated_cached_tokens_formatted") == "20"
    assert "usage_cached_tokens_formatted" not in md
    assert md.get("usage_effective_auth_mode") == "chatgpt"
    assert md.get("usage_effective_auth_mode_label") == "ChatGPT"
    assert md.get("usage_total_cost") == pytest.approx(0.000028, rel=1e-9)
    # ChatGPT per-item costs come from usage + the estimated cached tokens.
    chatgpt_breakdown = md.get("usage_cost_breakdown")
    assert isinstance(chatgpt_breakdown, dict) and chatgpt_breakdown
    assert set(chatgpt_breakdown) <= {"input", "cached", "cache_write", "output"}
    assert "cached" in chatgpt_breakdown
    assert sum(chatgpt_breakdown.values()) == pytest.approx(
        md.get("usage_total_cost"), rel=1e-6
    )


def test_chatgpt_usage_reports_modeled_cache_write_for_footer() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    usage = {
        "input_tokens": 250_000,
        "input_tokens_details": {"cached_tokens": 3_712, "cache_write_tokens": 0},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    # The ChatGPT backend never reports writes; the non-cached input of an
    # eligible request is the modeled API-equivalent cache write.
    assert md.get("usage_cache_write_tokens_modeled") == 250_000 - 3_712
    assert md.get("usage_cache_write_tokens_modeled_formatted") == "246,288"
    assert "usage_cache_write_tokens_formatted" not in md
    assert md.get("usage_turn_cache_write_tokens_cumulative") == 250_000 - 3_712
    # The modeled figure is a reporting aid only; the cost is unchanged.
    assert "cache_write" not in (md.get("usage_cost_breakdown") or {})


def test_chatgpt_usage_skips_modeled_cache_write_below_threshold() -> None:
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 100,
        "input_tokens_details": {"cached_tokens": 12, "cache_write_tokens": 0},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=[_user_item("u1"), *final_messages],
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert "usage_cache_write_tokens_modeled" not in md
    assert "usage_cache_write_tokens_modeled_formatted" not in md


def test_usage_ui_elements_show_cache_accounting_fields() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(config={}, tags=["openai_responses"], models=[])
    by_template = {element.get("template"): element for element in elements if element}

    assert "cached: {{data}}" in by_template
    assert "cache write≈: {{data}}" not in by_template
    assert "write billed: {{data}}" not in by_template
    uncached = by_template["uncached: {{data}}"]
    assert uncached["data"] == "metadata.usage_uncached_tokens_formatted"
    assert uncached["condition"] == {
        "path": "metadata.usage_uncached_tokens_formatted",
        "exists": True,
    }
    # One ``cache write`` element: the backend write when reported, otherwise
    # the new tokens of the request (``usage_cache_write_effective``).
    cache_write = by_template["cache write: {{data}}"]
    assert cache_write["data"] == "metadata.usage_cache_write_effective_formatted"
    assert cache_write["condition"] == {
        "path": "metadata.usage_cache_write_effective_formatted",
        "exists": True,
    }


def test_usage_ui_elements_accept_the_former_estimated_cache_write_field() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(
        config={
            "usage_message_footer_fields": [
                "input",
                "estimated_cache_write",
                "new_tokens",
            ]
        },
        tags=["openai_responses"],
        models=[],
    )
    templates = [element.get("template") for element in elements if element]

    assert templates == [
        "input: {{data}}",
        "uncached: {{data}}",
        "cache write: {{data}}",
    ]


def test_usage_metadata_reports_cache_accounting_against_previous_request(
    tmp_path,
) -> None:
    ext = OpenAIResponsesUsageExtension()
    journal_path = tmp_path / "journal.ndjson"

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a1",
            input_tokens=100_000,
            output_tokens=50,
            response_id="resp_prev",
        ),
    ]
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a2", response_id="resp_2")
    ]
    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {
                "id": "resp_2",
                "usage": {
                    "input_tokens": 103_000,
                    "input_tokens_details": {"cached_tokens": 3_712},
                    "output_tokens": 20,
                },
            },
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=[*base_native, _user_item("u2"), *final_messages],
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
                "chatgpt_usage_journal_path": str(journal_path),
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    # 99,288 uncached = 3,000 new tokens + 96,288 re-sent (waste).
    assert md["usage_uncached_tokens"] == 103_000 - 3_712
    assert md["usage_uncached_tokens_formatted"] == "99,288"
    assert md["usage_new_tokens"] == 3_000
    assert md["usage_new_tokens_formatted"] == "3,000"
    assert md["usage_cacheable_tokens"] == 100_000
    assert md["usage_waste_tokens"] == 100_000 - 3_712
    assert md["usage_cache_efficiency"] == 3_000 / 99_288
    assert md["usage_cache_efficiency_formatted"] == "3%"
    assert md["usage_model"] == "gpt-5-mini"
    # No backend write charge: the displayed cache write is the new tokens.
    assert md["usage_cache_write_effective"] == 3_000
    assert md["usage_cache_write_effective_formatted"] == "3,000"
    assert md["usage_cache_write_effective_source"] == "new_tokens"

    # The public projection keeps the terms (the cost-tracking session totals
    # and the footer read them) and the journal record carries them too.
    public = OpenAIResponsesUsageExtension._public_usage_metadata_from_internal(md)
    assert public["usage_new_tokens"] == 3_000
    assert public["usage_waste_tokens"] == 96_288
    assert public["usage_uncached_tokens"] == 99_288
    assert public["usage_new_tokens_formatted"] == "3,000"
    records = [record for record in iter_journal_records(journal_path)]
    assert len(records) == 1 and records[0]["type"] == "request_usage"
    assert records[0]["uncached_tokens"] == 99_288
    assert records[0]["new_tokens"] == 3_000
    assert records[0]["cacheable_tokens"] == 100_000
    assert records[0]["waste_tokens"] == 96_288
    assert records[0]["cache_efficiency"] == 3_000 / 99_288


def test_usage_metadata_prefers_the_backend_cache_write_for_display() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item("a1", input_tokens=100_000, response_id="resp_prev"),
    ]
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a2", response_id="resp_2")
    ]
    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {
                "id": "resp_2",
                "usage": {
                    "input_tokens": 103_000,
                    "input_tokens_details": {
                        "cached_tokens": 3_712,
                        "cache_write_tokens": 5_000,
                    },
                    "output_tokens": 20,
                },
            },
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=[*base_native, _user_item("u2"), *final_messages],
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "api_key",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    # The backend write is displayed as ``cache write``; the formulas keep
    # the computed new tokens.
    assert md["usage_cache_write_effective"] == 5_000
    assert md["usage_cache_write_effective_source"] == "backend"
    assert md["usage_new_tokens"] == 3_000
    assert md["usage_waste_tokens"] == 100_000 - 3_712
    assert md["usage_cache_efficiency"] == 3_000 / 99_288


def test_usage_metadata_applies_the_cache_ttl_rule(tmp_path) -> None:
    ext = OpenAIResponsesUsageExtension()
    import datetime as dt

    stale = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=45)).isoformat()
    previous = _assistant_usage_item(
        "a1", input_tokens=100_000, response_id="resp_prev"
    )
    previous["_metadata"]["usage_timestamp"] = stale
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a2", response_id="resp_2")
    ]
    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {
                "id": "resp_2",
                "usage": {
                    "input_tokens": 103_000,
                    "input_tokens_details": {"cached_tokens": 3_712},
                    "output_tokens": 20,
                },
            },
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=[_user_item("u1"), previous, _user_item("u2"), *final_messages],
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
                "chatgpt_usage_journal_path": str(tmp_path / "journal.ndjson"),
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert "usage_timestamp" in md
    # The 100k prefix was last sent 45 minutes ago: new input, not waste.
    assert md["usage_new_tokens"] == 103_000 - 3_712
    assert md["usage_waste_tokens"] == 0
    assert "usage_cacheable_tokens" not in md
    assert md["usage_cache_efficiency"] == 1.0


def test_usage_metadata_first_request_counts_uncached_as_cache_write() -> None:
    ext = OpenAIResponsesUsageExtension()

    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a1", response_id="resp_1")
    ]
    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {
                "id": "resp_1",
                "usage": {
                    "input_tokens": 8_000,
                    "input_tokens_details": {"cached_tokens": 3_712},
                    "output_tokens": 20,
                },
            },
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=[_user_item("u1"), *final_messages],
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md["usage_uncached_tokens"] == 8_000 - 3_712
    assert md["usage_new_tokens"] == 8_000 - 3_712
    assert "usage_cacheable_tokens" not in md
    assert md["usage_waste_tokens"] == 0
    assert md["usage_cache_efficiency"] == 1.0


def test_chatgpt_usage_uses_reported_cached_tokens_for_cost() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    usage = {
        "input_tokens": 100,
        "input_tokens_details": {"cached_tokens": 12},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    # The backend only served 12 cached tokens; the turn-aware estimate (20,
    # the previous request's input) must not lower the cost.
    expected_cost = ((12 * 0.025) + (88 * 0.25) + (10 * 2.0)) / 1_000_000.0
    assert md.get("usage_total_cost") == pytest.approx(expected_cost, rel=1e-9)
    assert md.get("usage_cached_tokens_formatted") == "12"
    assert md.get("usage") == usage
    assert "usage_estimated_cached_tokens" not in md
    assert "usage_estimated_cached_tokens_formatted" not in md
    assert md.get("usage_turn_cached_tokens_cumulative") == 12
    assert md.get("usage_turn_cached_tokens_cumulative_formatted") == "12"


def test_chatgpt_usage_falls_back_to_estimate_without_reported_cached_tokens() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    # Oldest ChatGPT-mode responses carried no cache counter at all.
    usage = {"input_tokens": 100, "output_tokens": 10}
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    expected_cost = ((20 * 0.025) + (80 * 0.25) + (10 * 2.0)) / 1_000_000.0
    assert md.get("usage_total_cost") == pytest.approx(expected_cost, rel=1e-9)
    assert "usage_cached_tokens_formatted" not in md
    assert md.get("usage") == usage
    assert md.get("usage_estimated_cached_tokens") == 20
    assert md.get("usage_estimated_cached_tokens_formatted") == "20"
    assert md.get("usage_turn_cached_tokens_cumulative") == 20


def test_turn_cached_cumulative_prefers_reported_cached_tokens_over_estimate() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_output_item(
            "a2",
            response_id="resp_prev",
            extra_metadata={
                "usage": {
                    "input_tokens": 20,
                    "input_tokens_details": {"cached_tokens": 4},
                    "output_tokens": 3,
                },
                "usage_estimated_cached_tokens": 18,
                "turn": {"id": 1, "has_tool_calls": True, "is_terminal": False},
                "usage_total_cost": 0.00001,
            },
        ),
    ]
    usage = {
        "input_tokens": 100,
        "input_tokens_details": {"cached_tokens": 12},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert "usage_estimated_cached_tokens" not in md
    assert md.get("usage_turn_cached_tokens_cumulative") == 16
    assert md.get("usage_turn_cached_tokens_cumulative_formatted") == "16"


def test_turn_cached_cumulative_uses_estimate_for_messages_without_reported_cache() -> (
    None
):
    ext = OpenAIResponsesUsageExtension()
    # Messages persisted before the backend reported cache hits only carry the
    # estimate; they still contribute to the turn total.
    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_output_item(
            "a2",
            response_id="resp_prev",
            extra_metadata={
                "usage": {"input_tokens": 20, "output_tokens": 3},
                "usage_estimated_cached_tokens": 18,
                "turn": {"id": 1, "has_tool_calls": True, "is_terminal": False},
                "usage_total_cost": 0.00001,
            },
        ),
    ]
    usage = {
        "input_tokens": 100,
        "input_tokens_details": {"cached_tokens": 12},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_turn_cached_tokens_cumulative") == 30
    assert md.get("usage_turn_cached_tokens_cumulative_formatted") == "30"


def test_chatgpt_estimated_cached_tokens_are_shown_as_zero_for_first_turn_message() -> (
    None
):
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 40,
        "output_tokens": 8,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_messages: List[Dict[str, Any]] = [
        _user_item("u1"),
        *final_messages,
    ]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_1", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_estimated_cached_tokens") == 0
    assert md.get("usage_estimated_cached_tokens_formatted") == "0"


def test_usage_ui_elements_can_show_estimated_cached_tokens_and_auth_mode() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(
        config={"show_estimated_cached_tokens": True, "show_openai_auth_mode": True},
        tags=["openai_responses"],
        models=[],
    )
    data_paths = [element.get("data") for element in elements]

    assert "metadata.usage_estimated_cached_tokens_formatted" in data_paths
    assert "metadata.usage_effective_auth_mode_label" in data_paths


def test_usage_ui_elements_hide_optional_chatgpt_footers_by_default() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(config={}, tags=["openai_responses"], models=[])
    data_paths = [element.get("data") for element in elements]

    assert "metadata.usage_estimated_cached_tokens_formatted" not in data_paths
    assert "metadata.usage_effective_auth_mode_label" not in data_paths


def test_usage_ui_elements_can_select_compact_turn_footer() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(
        config={
            "usage_message_footer_fields": [
                "turn_input",
                "turn_output",
                "turn_cost",
            ]
        },
        tags=["openai_responses"],
        models=[],
    )
    footers = [
        element for element in elements if element.get("ui_type") == "message_footer"
    ]

    assert [element["template"] for element in footers] == [
        "estimated turn: {{data}}",
        "turn: {{data}}",
        "turn input: {{data}}",
        "turn output: {{data}}",
    ]
    # The stateless status-bar total was retired; the session total in the
    # chat status bar is now contributed by the generic cost tracking plugin.
    assert [
        element for element in elements if element.get("ui_type") == "status_bar"
    ] == []


def test_usage_tier_footer_accepts_ultrafast_reports() -> None:
    """The tier footer renders every speed tier the backends can report,
    including ``ultrafast`` and the legacy ``priority`` fast-tier name."""
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(
        config={"usage_message_footer_fields": ["tier"]},
        tags=["openai_responses"],
        models=[],
    )
    tier_footer = next(
        element for element in elements if element.get("template") == "tier: {{data}}"
    )

    condition_values = [item.get("eq") for item in tier_footer["condition"]["any"]]
    assert set(condition_values) == {"flex", "fast", "priority", "ultrafast"}


def test_usage_ui_elements_contribute_no_status_bar_elements() -> None:
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(
        config={"usage_message_footer_fields": []},
        tags=["openai_responses"],
        models=[],
    )

    assert all(element.get("ui_type") == "message_footer" for element in elements)
    assert (
        ext.get_ui_elements(
            config={"show_usage": False},
            tags=["openai_responses"],
            models=[],
        )
        == []
    )


def test_api_mode_does_not_synthesize_estimated_cached_tokens() -> None:
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a4", response_id="resp_4")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]
    usage = {
        "input_tokens": 50,
        "output_tokens": 10,
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_4", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "api",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_effective_auth_mode") == "api"
    assert "usage_estimated_cached_tokens" not in md
    expected_cost = ((50 * 0.25) + (10 * 2.0)) / 1_000_000.0
    assert md.get("usage_total_cost") == pytest.approx(expected_cost, rel=1e-9)


# ---------------------------------------------------------------------------
# Cache-write token accounting tests (GPT-5.6 support).
# ---------------------------------------------------------------------------


def test_streaming_usage_exposes_cache_write_tokens_formatted() -> None:
    """API mode usage with cache_write_tokens emits the formatted footer."""
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 100, "cache_write_tokens": 42},
        "output_tokens": 50,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_cw")
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_cw", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_cache_write_tokens_formatted") == "42"
    assert md.get("usage_turn_cache_write_tokens_cumulative") == 42
    assert md.get("usage_turn_cache_write_tokens_cumulative_formatted") == "42"


def test_streaming_usage_includes_cache_write_in_cumulative_turn_totals() -> None:
    """Two assistant items in the same turn sum cache-write tokens."""
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_output_item(
            "a2",
            response_id="resp_prev",
            extra_metadata={
                "usage": {
                    "input_tokens": 100,
                    "input_tokens_details": {"cache_write_tokens": 30},
                    "output_tokens": 5,
                },
                "turn": {"id": 1, "has_tool_calls": True, "is_terminal": False},
                "usage_total_cost": 0.0001,
            },
        ),
    ]
    usage = {
        "input_tokens": 200,
        "input_tokens_details": {"cache_write_tokens": 25},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("a3", response_id="resp_3")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_3", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_turn_cache_write_tokens_cumulative") == 55
    assert md.get("usage_turn_cache_write_tokens_cumulative_formatted") == "55"


def test_streaming_usage_preserves_cache_write_in_provider_native_metadata() -> None:
    """metadata.usage.input_tokens_details.cache_write_tokens is preserved."""
    ext = OpenAIResponsesUsageExtension()

    usage = {
        "input_tokens": 500,
        "input_tokens_details": {"cached_tokens": 50, "cache_write_tokens": 75},
        "output_tokens": 20,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_preserve")
    ]
    native_messages: List[Dict[str, Any]] = list(final_messages)
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_preserve", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={"config": {"model": "gpt-5-mini"}},
    )

    md = finals[0].get("_metadata") or {}
    public_usage = md.get("usage")
    assert isinstance(public_usage, dict)
    details = public_usage.get("input_tokens_details")
    assert isinstance(details, dict)
    assert details.get("cache_write_tokens") == 75


def test_chatgpt_usage_preserves_backend_reported_cache_write_tokens() -> None:
    """ChatGPT mode with backend-reported cache_write_tokens keeps it in effective_usage
    and the estimator prices it at the cache-write rate."""
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    usage = {
        "input_tokens": 100,
        "input_tokens_details": {"cache_write_tokens": 15},
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_cw_chatgpt")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_cw_chatgpt", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    # The backend-reported cache_write_tokens should be preserved in the public usage
    public_usage = md.get("usage")
    assert isinstance(public_usage, dict)
    details = public_usage.get("input_tokens_details")
    assert isinstance(details, dict)
    assert details.get("cache_write_tokens") == 15
    # The formatted footer should be present
    assert md.get("usage_cache_write_tokens_formatted") == "15"
    # The cumulative should include the write tokens
    assert md.get("usage_turn_cache_write_tokens_cumulative") == 15
    # The estimated cached tokens should still be produced (estimate preserved)
    assert md.get("usage_estimated_cached_tokens") == 20


def test_chatgpt_usage_does_not_synthesize_cache_write_tokens_when_omitted() -> None:
    """ChatGPT mode with no cache_write_tokens field → write bucket is 0;
    no synthesis from the cached-read estimate."""
    ext = OpenAIResponsesUsageExtension()

    base_native: List[Dict[str, Any]] = [
        _user_item("u1"),
        _assistant_usage_item(
            "a2", input_tokens=20, output_tokens=4, response_id="resp_prev"
        ),
        _user_item("u3"),
    ]
    usage = {
        "input_tokens": 100,
        "output_tokens": 10,
    }
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_no_cw")
    ]
    native_messages: List[Dict[str, Any]] = [*base_native, *final_messages]

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk={
            "type": "response.completed",
            "response": {"id": "resp_no_cw", "usage": usage},
        },
        partial_messages=[],
        final_messages=final_messages,
        native_messages=native_messages,
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    # No cache_write_tokens_formatted footer should be emitted
    assert "usage_cache_write_tokens_formatted" not in md
    # Cumulative cache-write should be 0
    assert md.get("usage_turn_cache_write_tokens_cumulative") == 0
    # The estimated cached tokens should still be produced (estimate preserved)
    assert md.get("usage_estimated_cached_tokens") == 20
    # The public usage should not have cache_write_tokens synthesized
    public_usage = md.get("usage")
    assert isinstance(public_usage, dict)
    details = public_usage.get("input_tokens_details")
    if isinstance(details, dict):
        assert "cache_write_tokens" not in details or details.get(
            "cache_write_tokens"
        ) in (None, 0)


def test_usage_ui_elements_include_cache_write_footer_when_present() -> None:
    """UI element list includes one ``cache write`` footer with the right condition."""
    ext = OpenAIResponsesUsageExtension()

    elements = ext.get_ui_elements(config={}, tags=["openai_responses"], models=[])
    cache_write_elements = [
        el for el in elements if el.get("template") == "cache write: {{data}}"
    ]
    assert len(cache_write_elements) == 1
    assert cache_write_elements[0]["data"] == (
        "metadata.usage_cache_write_effective_formatted"
    )
    assert cache_write_elements[0]["condition"] == {
        "path": "metadata.usage_cache_write_effective_formatted",
        "exists": True,
    }


def test_streaming_usage_stamps_provider_defined_bucket_for_chatgpt() -> None:
    ext = OpenAIResponsesUsageExtension()

    usage = {"input_tokens": 10, "output_tokens": 2}
    final_messages: List[Dict[str, Any]] = [
        _assistant_output_item("hi", response_id="resp_1")
    ]
    native_chunk = {
        "type": "response.completed",
        "response": {"id": "resp_1", "usage": usage},
    }

    _partials, finals, _new_native, _state = ext.process_chunk(
        native_chunk=native_chunk,
        partial_messages=[],
        final_messages=final_messages,
        native_messages=list(final_messages),
        state={
            "config": {
                "model": "gpt-5-mini",
                "_openai_responses_effective_auth_mode": "chatgpt",
                "cost_bucket": "openai",
            }
        },
    )

    md = finals[0].get("_metadata") or {}
    assert md.get("usage_bucket") == "openai-chatgpt"
    assert md.get("usage_effective_auth_mode") == "chatgpt"
