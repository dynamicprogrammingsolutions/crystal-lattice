from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from openai_responses_plugins import openai_responses_request_debug_extension as mod
from openai_responses_plugins.openai_responses_request_debug_extension import (
    OpenAIResponsesRequestDebugExtension,
    summarize_request_debug_log,
)


@pytest.fixture(autouse=True)
def _clear_session_memory() -> None:
    mod._LAST_BY_SESSION.clear()
    mod._PENDING_BY_DEBUG_ID.clear()


def _config(log_path: Path, **overrides: Any) -> Dict[str, Any]:
    return {
        "model": "gpt-6.2-sol",
        "auth_mode": "chatgpt",
        "_openai_responses_effective_auth_mode": "chatgpt",
        "enable_request_debug_log": True,
        "request_debug_log_path": str(log_path),
        "working_directory": "/tmp/project",
        **overrides,
    }


def _state(
    config: Dict[str, Any], items: List[Dict[str, Any]], **request: Any
) -> Dict[str, Any]:
    payload = {"model": "gpt-6.2-sol", "tools": [{"type": "function", "name": "shell"}]}
    payload.update(request.pop("payload", {}))
    return {
        "config": config,
        "_request_context": {"session_id": "session-1"},
        "request": {
            "payload": payload,
            "instructions": "be brief",
            **request,
        },
        "native_messages": items,
    }


def _lines(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def _wire(
    config: Dict[str, Any],
    items: List[Dict[str, Any]],
    *,
    context: Optional[Dict[str, Any]] = None,
    wire_items: Optional[List[Dict[str, Any]]] = None,
    **request: Any,
) -> Dict[str, Any]:
    """Drive the extension the way the core does.

    ``initialize_request`` allocates the debug id; ``prepare_request`` (the
    request-only hook) sees the final inputs, ``wire_items`` by default the
    native items. Returns the state handed to ``finalize``.
    """
    ext = OpenAIResponsesRequestDebugExtension()
    state = _state(config, items, **request)
    _, state = ext.initialize_request(items, state, context=context)
    _, state = ext.prepare_request(
        wire_items if wire_items is not None else items, state, context=context
    )
    return state


def test_extension_metadata_schema_and_tags() -> None:
    ext = OpenAIResponsesRequestDebugExtension()

    assert ext.name == "openai_responses_request_debug"
    assert ext.required_tags() == ["openai_responses"]
    assert ext.get_tags({}, []) == ["ext:openai_responses_request_debug"]
    schema = ext.get_config_schema()
    assert schema["enable_request_debug_log"]["default"] is False
    assert schema["request_debug_log_keep_content"]["default"] is False
    keys = [element["key"] for element in ext.get_ui_elements(config={})]
    assert keys == ["enable_request_debug_log", "request_debug_log_path"]


def test_disabled_by_default_writes_nothing(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log, enable_request_debug_log=False)
    ext = OpenAIResponsesRequestDebugExtension()
    items = [{"role": "user", "content": "hello"}]

    state = _state(config, items)
    _, state = ext.initialize_request(items, state)
    assert mod._DEBUG_ID_KEY not in state
    _, state = ext.prepare_request(items, state)
    ext.finalize([], [{"type": "message", "_metadata": {}}], state)

    assert not log.exists()


def test_request_record_is_content_free_and_detects_append_only(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    first = [
        {"role": "developer", "content": "SECRET-INSTRUCTIONS"},
        {"role": "user", "content": "SECRET-USER"},
    ]

    _wire(config, first)
    second = [
        *first,
        {"role": "assistant", "content": "SECRET-ANSWER"},
        {"type": "function_call_output", "output": "SECRET-OUTPUT"},
    ]
    _wire(config, second)

    records = _lines(log)
    assert [record["event"] for record in records] == ["request", "request"]
    assert "SECRET" not in log.read_text()
    assert records[0]["prefix"]["kind"] == "first"
    assert records[0]["session_id"] == "session-1"
    assert records[0]["n_items"] == 2
    assert records[0]["instructions"]["sha"] and records[0]["instructions"][
        "chars"
    ] == len("be brief")
    assert records[0]["tools"]["names"] == ["shell"]
    assert records[0]["params"]["model"] == "gpt-6.2-sol"
    assert "tools" not in records[0]["params"]
    second_prefix = records[1]["prefix"]
    assert second_prefix["kind"] == "append_only"
    assert second_prefix["matched_items"] == 2
    assert second_prefix["changed_at"] is None
    assert second_prefix["tools_changed"] is False
    assert second_prefix["instructions_changed"] is False
    assert second_prefix["params_changed"] == []
    assert second_prefix["prev_debug_id"] == records[0]["debug_id"]
    assert records[1]["items"][1] == records[0]["items"][1]


def test_request_record_fingerprints_the_final_inputs_not_the_stored_history(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    template = [
        {"role": "system", "content": "{{SYSTEM_TEMPLATE}}"},
        {"role": "user", "content": "hi"},
    ]
    rendered = [
        {"role": "system", "content": "RENDERED " * 50},
        {"role": "user", "content": "hi"},
    ]

    _wire(config, template, wire_items=rendered)

    record = _lines(log)[0]
    assert record["items"][0]["chars"] == len(json.dumps(rendered[0]))
    assert "{{SYSTEM_TEMPLATE}}" not in log.read_text()


def test_response_only_fields_and_metadata_are_ignored_in_item_digests(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    base = [{"type": "message", "role": "user", "content": "x"}]
    _wire(config, base)
    with_extras = [
        {
            "type": "message",
            "role": "user",
            "content": "x",
            "id": "msg_1",
            "status": "completed",
            "_metadata": {"usage": {"input_tokens": 1}},
        }
    ]
    _wire(config, with_extras)

    prefix = _lines(log)[1]["prefix"]
    assert prefix["kind"] == "append_only"


def test_session_id_comes_from_the_hook_context(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)

    _wire(config, [], context={"session_id": "ctx-session"})

    assert _lines(log)[0]["session_id"] == "ctx-session"


def test_request_record_localizes_modified_prefix_and_changed_parameters(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    base = [
        {"role": "developer", "content": "a"},
        {"role": "user", "content": "b"},
        {"role": "assistant", "content": "c"},
    ]
    _wire(config, base)

    changed = [
        {"role": "developer", "content": "a"},
        {"role": "user", "content": "b-CHANGED"},
        {"role": "assistant", "content": "c"},
    ]
    _wire(
        config,
        changed,
        payload={
            "model": "gpt-6.2-sol",
            "tools": [{"type": "function", "name": "shell"}],
            "reasoning": {"effort": "high"},
            "prompt_cache_options": {"mode": "explicit", "ttl": "12h"},
        },
        instructions="be terse",
    )

    records = _lines(log)
    prefix = records[1]["prefix"]
    assert prefix["kind"] == "modified"
    assert prefix["matched_items"] == 1
    assert prefix["changed_at"] == 1
    assert prefix["prev_sha_at_change"] != records[1]["items"][1]["sha"]
    assert prefix["tools_changed"] is False
    assert prefix["instructions_changed"] is True
    assert prefix["params_changed"] == ["prompt_cache_options", "reasoning"]
    assert records[1]["params"]["reasoning"] == {"effort": "high"}
    assert records[1]["params"]["prompt_cache_options"] == {
        "mode": "explicit",
        "ttl": "12h",
    }


def test_finalize_writes_backend_cache_verdict_joined_by_debug_id(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    items = [{"role": "user", "content": "x"}]
    state = _wire(config, items)

    native = [
        {
            "type": "message",
            "role": "assistant",
            "_metadata": {
                "response_id": "resp_1",
                "_openai_responses_usage_raw": {
                    "input_tokens": 100000,
                    "input_tokens_details": {
                        "cached_tokens": 3840,
                        "cache_write_tokens": 0,
                    },
                    "output_tokens": 500,
                    "output_tokens_details": {"reasoning_tokens": 100},
                },
            },
        }
    ]
    ext = OpenAIResponsesRequestDebugExtension()
    ext.finalize([], native, state)

    records = _lines(log)
    assert [record["event"] for record in records] == ["request", "response"]
    response = records[1]
    assert response["debug_id"] == records[0]["debug_id"]
    assert response["response_id"] == "resp_1"
    assert response["usage"]["cached_tokens_backend"] == 3840
    assert response["usage"]["reasoning_tokens"] == 100
    assert response["hit_ratio"] == pytest.approx(0.0384)
    assert response["verdict"] == "miss"
    assert response["prefix"]["kind"] == "first"
    assert response["attempts"] == 1
    assert "SECRET" not in log.read_text()
    # The core finalizes more than once per request; nothing more is written.
    ext.finalize([], native, state)
    assert len(_lines(log)) == 2


def test_transport_events_from_request_state_are_recorded_before_the_response(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    items = [{"role": "user", "content": "x"}]
    state = _wire(config, items)
    request = dict(state["request"])
    request["transport_events"] = [
        {"kind": "retry", "reason": "terminal_error", "attempt": 1, "error": "boom"}
    ]
    state = {**state, "request": request}

    ext = OpenAIResponsesRequestDebugExtension()
    ext.finalize(
        [],
        [
            {
                "type": "message",
                "role": "assistant",
                "_metadata": {
                    "response_id": "resp_retry",
                    "_openai_responses_usage_raw": {
                        "input_tokens": 50000,
                        "input_tokens_details": {
                            "cached_tokens": 40000,
                            "cache_write_tokens": 1000,
                            "cache_write_tokens_details": {
                                "ttl_30m_tokens": 0,
                                "ttl_12h_tokens": 1000,
                            },
                        },
                    },
                },
            }
        ],
        state,
    )

    records = _lines(log)
    assert [record["event"] for record in records] == [
        "request",
        "transport",
        "response",
    ]
    assert {record["debug_id"] for record in records} == {records[0]["debug_id"]}
    assert records[1]["reason"] == "terminal_error"
    assert records[1]["error"] == "boom"
    assert records[1]["session_id"] == "session-1"
    response = records[2]
    assert response["response_id"] == "resp_retry"
    assert response["attempts"] == 2
    assert response["usage"]["cache_write_tokens_backend"] == 1000
    assert response["usage"]["cache_write_tokens_details"] == {
        "ttl_30m_tokens": 0,
        "ttl_12h_tokens": 1000,
    }
    assert response["verdict"] == "hit"


def test_finalize_falls_back_to_the_persisted_public_usage(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    items = [{"role": "user", "content": "x"}]
    state = _wire(config, items)

    ext = OpenAIResponsesRequestDebugExtension()
    ext.finalize(
        [],
        [
            {
                "type": "message",
                "role": "assistant",
                "_metadata": {
                    "response_id": "resp_public",
                    "usage": {
                        "input_tokens": 2000,
                        "input_tokens_details": {"cached_tokens": 1500},
                    },
                },
            }
        ],
        state,
    )

    response = _lines(log)[1]
    assert response["event"] == "response"
    assert response["response_id"] == "resp_public"
    assert response["usage"]["cached_tokens_backend"] == 1500
    assert response["verdict"] == "hit"


def test_finalize_without_usage_writes_nothing(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    items = [{"role": "user", "content": "x"}]
    state = _wire(config, items)

    ext = OpenAIResponsesRequestDebugExtension()
    ext.finalize(
        [], [{"type": "message", "_metadata": {"response_id": "resp_2"}}], state
    )

    assert [record["event"] for record in _lines(log)] == ["request"]


def test_keep_content_flag_logs_clear_text_explicitly(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log, request_debug_log_keep_content=True)
    items = [{"role": "user", "content": "PLAINTEXT"}]

    _wire(config, items)

    assert "PLAINTEXT" in log.read_text()
    assert _lines(log)[0]["items"][0]["content"] == {
        "role": "user",
        "content": "PLAINTEXT",
    }


def test_summary_splits_cache_verdicts_by_client_prefix_stability(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    rows = [
        {
            "event": "request",
            "debug_id": "a",
            "model": "gpt-6.2-sol",
            "prefix": {
                "kind": "append_only",
                "tools_changed": False,
                "instructions_changed": False,
                "params_changed": [],
            },
        },
        {"event": "transport", "debug_id": "a", "kind": "retry"},
        {"event": "response", "debug_id": "a", "verdict": "miss"},
        {
            "event": "request",
            "debug_id": "b",
            "model": "gpt-6.2-sol",
            "prefix": {
                "kind": "modified",
                "tools_changed": False,
                "instructions_changed": False,
                "params_changed": [],
            },
        },
        {"event": "response", "debug_id": "b", "verdict": "miss"},
        {
            "event": "request",
            "debug_id": "c",
            "model": "gpt-6.2-sol",
            "prefix": {
                "kind": "append_only",
                "tools_changed": True,
                "instructions_changed": False,
                "params_changed": [],
            },
        },
        {"event": "response", "debug_id": "c", "verdict": "hit"},
        {
            "event": "request",
            "debug_id": "d",
            "model": "gpt-6.2-sol",
            "prefix": {
                "kind": "append_only",
                "tools_changed": False,
                "instructions_changed": False,
                "params_changed": [],
            },
        },
        {"event": "response", "debug_id": "d", "verdict": "hit"},
        {
            "event": "request",
            "debug_id": "e",
            "model": "gpt-6.2-sol",
            "prefix": {"kind": "first"},
        },
        {"event": "response", "debug_id": "e", "verdict": "partial"},
    ]
    log.write_text("".join(json.dumps(row) + "\n" for row in rows))

    summary = summarize_request_debug_log(log)

    assert summary["requests"] == 5
    assert summary["joined"] == 5
    assert summary["per_model"]["gpt-6.2-sol"] == {
        "stable_miss": 1,
        "changed_miss": 1,
        "changed_hit": 1,
        "stable_hit": 1,
        "first_partial": 1,
    }
