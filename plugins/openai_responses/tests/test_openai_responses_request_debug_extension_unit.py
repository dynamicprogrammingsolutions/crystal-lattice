from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from openai_responses_plugins import openai_responses_request_debug_extension as mod
from openai_responses_plugins.openai_responses_request_debug_extension import (
    OpenAIResponsesRequestDebugExtension,
    summarize_request_debug_log,
)


@pytest.fixture(autouse=True)
def _clear_session_memory() -> None:
    mod._LAST_BY_SESSION.clear()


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
    return {
        "config": config,
        "_request_context": {"session_id": "session-1"},
        "request": {
            "payload": {
                "model": "gpt-6.2-sol",
                "tools": [{"type": "function", "name": "shell"}],
            },
            "instructions": "be brief",
            **request,
        },
        "native_messages": items,
    }


def _lines(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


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
    config = _config(tmp_path / "log.ndjson", enable_request_debug_log=False)
    ext = OpenAIResponsesRequestDebugExtension()
    items = [{"role": "user", "content": "hello"}]

    _, state = ext.initialize_request(items, _state(config, items))
    ext.finalize([], [{"type": "message", "_metadata": {}}], state)

    assert not (tmp_path / "log.ndjson").exists()


def test_request_record_is_content_free_and_detects_append_only(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    ext = OpenAIResponsesRequestDebugExtension()
    first = [
        {"role": "developer", "content": "SECRET-INSTRUCTIONS"},
        {"role": "user", "content": "SECRET-USER"},
    ]

    _, state = ext.initialize_request(first, _state(config, first))
    second = [
        *first,
        {"role": "assistant", "content": "SECRET-ANSWER"},
        {"type": "function_call_output", "output": "SECRET-OUTPUT"},
    ]
    ext.initialize_request(second, _state(config, second))

    records = _lines(log)
    assert [record["event"] for record in records] == ["request", "request"]
    assert "SECRET" not in log.read_text()
    assert records[0]["prefix"]["kind"] == "first"
    assert records[0]["n_items"] == 2
    assert records[0]["instructions"]["sha"] and records[0]["instructions"][
        "chars"
    ] == len("be brief")
    assert records[0]["tools"]["names"] == ["shell"]
    assert records[0]["params"]["model"] == "gpt-6.2-sol"
    assert records[0]["params"]["tools"]["sha"] == records[0]["tools"]["sha"]
    second_prefix = records[1]["prefix"]
    assert second_prefix["kind"] == "append_only"
    assert second_prefix["matched_items"] == 2
    assert second_prefix["changed_at"] is None
    assert second_prefix["tools_changed"] is False
    assert second_prefix["instructions_changed"] is False
    assert second_prefix["params_changed"] == []
    assert second_prefix["prev_debug_id"] == records[0]["debug_id"]
    assert records[1]["items"][1] == records[0]["items"][1]


def test_request_record_localizes_modified_prefix_and_changed_parameters(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    ext = OpenAIResponsesRequestDebugExtension()
    base = [
        {"role": "developer", "content": "a"},
        {"role": "user", "content": "b"},
        {"role": "assistant", "content": "c"},
    ]
    ext.initialize_request(base, _state(config, base))

    changed = [
        {"role": "developer", "content": "a"},
        {"role": "user", "content": "b-CHANGED"},
        {"role": "assistant", "content": "c"},
    ]
    ext.initialize_request(
        changed,
        _state(
            config,
            changed,
            payload={
                "model": "gpt-6.2-sol",
                "tools": [{"type": "function", "name": "shell"}],
                "reasoning": {"effort": "high"},
            },
            instructions="be terse",
        ),
    )

    prefix = _lines(log)[1]["prefix"]
    assert prefix["kind"] == "modified"
    assert prefix["matched_items"] == 1
    assert prefix["changed_at"] == 1
    assert prefix["prev_sha_at_change"] != _lines(log)[1]["items"][1]["sha"]
    assert prefix["tools_changed"] is False
    assert prefix["instructions_changed"] is True
    assert prefix["params_changed"] == ["reasoning"]
    assert _lines(log)[1]["params"]["reasoning"] == {"effort": "high"}


def test_metadata_changes_do_not_count_as_prefix_changes(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    ext = OpenAIResponsesRequestDebugExtension()
    base = [
        {"role": "user", "content": "x", "_metadata": {"usage": {"input_tokens": 1}}}
    ]
    ext.initialize_request(base, _state(config, base))
    refreshed = [
        {"role": "user", "content": "x", "_metadata": {"usage": {"input_tokens": 999}}}
    ]
    ext.initialize_request(refreshed, _state(config, refreshed))

    assert _lines(log)[1]["prefix"]["kind"] == "append_only"


def test_finalize_writes_backend_cache_verdict_joined_by_debug_id(
    tmp_path: Path,
) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    ext = OpenAIResponsesRequestDebugExtension()
    items = [{"role": "user", "content": "x"}]
    _, state = ext.initialize_request(items, _state(config, items))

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
    assert "SECRET" not in log.read_text()


def test_finalize_without_usage_writes_nothing(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log)
    ext = OpenAIResponsesRequestDebugExtension()
    items = [{"role": "user", "content": "x"}]
    _, state = ext.initialize_request(items, _state(config, items))

    ext.finalize(
        [], [{"type": "message", "_metadata": {"response_id": "resp_2"}}], state
    )

    assert [record["event"] for record in _lines(log)] == ["request"]


def test_keep_content_flag_logs_clear_text_explicitly(tmp_path: Path) -> None:
    log = tmp_path / "log.ndjson"
    config = _config(log, request_debug_log_keep_content=True)
    ext = OpenAIResponsesRequestDebugExtension()
    items = [{"role": "user", "content": "PLAINTEXT"}]

    ext.initialize_request(items, _state(config, items))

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
    ]
    log.write_text("".join(json.dumps(row) + "\n" for row in rows))

    summary = summarize_request_debug_log(log)

    assert summary["requests"] == 5
    assert summary["joined"] == 4
    assert summary["per_model"]["gpt-6.2-sol"] == {
        "stable_miss": 1,
        "changed_miss": 1,
        "changed_hit": 1,
        "stable_hit": 1,
    }
