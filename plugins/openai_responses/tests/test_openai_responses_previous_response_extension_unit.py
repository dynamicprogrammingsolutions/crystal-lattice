from __future__ import annotations

from typing import Any, Dict, List

from openai_responses_plugins.openai_responses_previous_response_extension import (
    history_digest,
    continuation_target,
    response_history_digest,
    OpenAIResponsesPreviousResponseExtension,
    continuation_enabled,
    continuation_point,
    prepare_previous_response_request,
    wire_transport,
)


def _config(**overrides: Any) -> Dict[str, Any]:
    return {"model": "gpt-6.2-sol", "auth_mode": "api_key", **overrides}


def _history() -> List[Dict[str, Any]]:
    history = [
        {
            "type": "message",
            "role": "developer",
            "content": [{"type": "input_text", "text": "d"}],
        },
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "u1"}],
        },
        {
            "type": "reasoning",
            "id": "rs_1",
            "encrypted_content": "enc",
            "summary": [],
        },
        {
            "type": "message",
            "role": "assistant",
            "phase": "final_answer",
            "content": [{"type": "output_text", "text": "a1"}],
            "_metadata": {"response_id": "resp_1", "id": "msg_1"},
        },
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "u2"}],
        },
    ]
    # A response records the digest of the context the server holds for it;
    # only then may a later request continue from it.
    history[3]["_metadata"]["history_digest"] = response_history_digest(
        history[:3], [history[3]]
    )
    return history


def _state(config: Dict[str, Any], messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "config": config,
        "request": {
            "payload": {"model": "gpt-6.2-sol", "store": False},
            "messages": messages,
        },
    }


def test_extension_name_tags_schema_and_required_tags() -> None:
    ext = OpenAIResponsesPreviousResponseExtension()
    assert ext.name == "openai_responses_previous_response"
    assert ext.version == "0.1.0"
    assert ext.get_tags({}, [{}]) == ["ext:openai_responses_previous_response"]
    assert ext.required_tags() == ["openai_responses"]
    schema = ext.get_config_schema()
    assert "websocket: true" in schema["enable_previous_response_id"]["default"]
    assert "http: false" in schema["enable_previous_response_id"]["default"]
    ui = ext.get_ui_elements(_config())
    assert ui == [
        {
            "type": "checkbox",
            "key": "enable_previous_response_id",
            "label": "Continue from the previous response",
            "default": False,
        }
    ]
    assert ext.get_ui_elements(_config(show_previous_response_ui=False)) == []


def test_continuation_point_is_the_last_assistant_message_with_a_response_id() -> None:
    history = _history()
    history.append(
        {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "no id"}],
        }
    )
    # An assistant message without a response id is never a continuation point.
    assert continuation_point(history) == (3, "resp_1")
    assert continuation_point([]) == (-1, None)


def test_continuation_point_accepts_a_function_call_anchor() -> None:
    history = [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "weather?"}],
        },
        {
            "type": "function_call",
            "call_id": "call_1",
            "name": "weather",
            "arguments": "{}",
            "_metadata": {"response_id": "resp_tools"},
        },
        {"type": "function_call_output", "call_id": "call_1", "output": "sunny"},
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "and tomorrow?"}],
        },
    ]
    assert continuation_point(history) == (1, "resp_tools")


def test_continuation_point_accepts_custom_and_other_tool_call_anchors() -> None:
    for call_type in ("custom_tool_call", "local_shell_call", "mcp_call"):
        history = [
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "patch"}],
            },
            {
                "type": call_type,
                "call_id": "call_9",
                "_metadata": {"response_id": f"resp_{call_type}"},
            },
            {"type": "custom_tool_call_output", "call_id": "call_9", "output": "done"},
        ]
        assert continuation_point(history) == (1, f"resp_{call_type}")


def test_continuation_point_ignores_tool_outputs_without_a_response_id() -> None:
    history = [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "hi"}],
        },
        {
            "type": "function_call_output",
            "call_id": "call_1",
            "output": "x",
            "_metadata": {"response_id": "resp_x"},
        },
    ]
    assert continuation_point(history) == (-1, None)


def test_disabled_or_first_request_leaves_everything_unchanged() -> None:
    history = _history()
    for config in (_config(), _config(enable_previous_response_id=False)):
        state = _state(config, history)
        assert prepare_previous_response_request(history, state) == (history, state)
    first = history[:2]
    state = _state(_config(enable_previous_response_id=True), first)
    assert prepare_previous_response_request(first, state) == (first, state)
    # Nothing new after the last response: nothing to send.
    state = _state(_config(enable_previous_response_id=True), history[:4])
    assert prepare_previous_response_request(history[:4], state) == (history[:4], state)


def test_enabled_sends_the_response_id_and_only_the_trailing_items() -> None:
    history = _history()
    state = _state(_config(enable_previous_response_id=True), history)
    trailing, new_state = prepare_previous_response_request(history, state)
    assert trailing == [history[4]]
    payload = new_state["request"]["payload"]
    assert payload["previous_response_id"] == "resp_1"
    assert payload["store"] is False and payload["model"] == "gpt-6.2-sol"
    # The session history (the declared request channel) is untouched by the helper.
    assert (
        state["request"]["messages"] == history
        and "previous_response_id" not in state["request"]["payload"]
    )


def test_chatgpt_auth_never_sends_the_rejected_parameter() -> None:
    # The ChatGPT endpoint answers 400 "Unsupported parameter: previous_response_id".
    # The extension leaves the continuation to the provider's socket, and never
    # adds the parameter for ChatGPT auth over HTTP (explicit sdk transport).
    for config in (
        _config(auth_mode="chatgpt", enable_previous_response_id=True),
        _config(
            _openai_responses_effective_auth_mode="chatgpt",
            enable_previous_response_id=True,
        ),
        _config(
            auth_mode="chatgpt",
            enable_previous_response_id=True,
            provider_transport="sdk",
        ),
    ):
        history = _history()
        state = _state(config, history)
        assert prepare_previous_response_request(history, state) == (history, state)
    # Effective on the default socket: offered, on by default; not offered for
    # ChatGPT over HTTP where it cannot work.
    socket_elements = OpenAIResponsesPreviousResponseExtension().get_ui_elements(
        _config(auth_mode="chatgpt")
    )
    assert socket_elements == [
        {
            "type": "checkbox",
            "key": "enable_previous_response_id",
            "label": "Continue from the previous response",
            "default": True,
        }
    ]
    assert (
        OpenAIResponsesPreviousResponseExtension().get_ui_elements(
            _config(auth_mode="chatgpt", provider_transport="sdk")
        )
        == []
    )


def test_defaults_follow_the_wire_transport() -> None:
    # Unset: the socket for ChatGPT auth, HTTP for API keys; explicit values win.
    assert wire_transport(_config(auth_mode="chatgpt")) == "websocket"
    assert (
        wire_transport(_config(auth_mode="chatgpt", provider_transport="sdk")) == "http"
    )
    assert wire_transport(_config(auth_mode="api_key")) == "http"
    assert (
        wire_transport(_config(auth_mode="api_key", provider_transport="websocket"))
        == "websocket"
    )
    assert continuation_enabled(_config(auth_mode="chatgpt")) is True
    assert continuation_enabled(_config(auth_mode="api_key")) is False
    assert (
        continuation_enabled(
            _config(auth_mode="api_key", provider_transport="websocket")
        )
        is True
    )
    assert (
        continuation_enabled(
            _config(auth_mode="chatgpt", enable_previous_response_id=False)
        )
        is False
    )
    assert (
        continuation_enabled(
            _config(auth_mode="api_key", enable_previous_response_id=True)
        )
        is True
    )


def test_extension_prepare_request_matches_the_helper() -> None:
    ext = OpenAIResponsesPreviousResponseExtension()
    history = _history()
    config = _config(enable_previous_response_id=True)
    trailing, state = ext.prepare_request(history, _state(config, history))
    assert trailing == [history[4]]
    assert state["request"]["payload"]["previous_response_id"] == "resp_1"
    assert ext.to_native_messages([], history) == history
    assert ext.from_native_messages(history, []) == []
    assert ext.init(config, {"x": 1}) == {"x": 1}


# --- the protocol precondition over HTTP ---------------------------------------


def _edited(item: Dict[str, Any], text: str) -> Dict[str, Any]:
    return {**item, "content": [{"type": "input_text", "text": text}]}


def _compaction(item_id: str) -> Dict[str, Any]:
    return {"type": "compaction", "id": item_id, "encrypted_content": f"enc-{item_id}"}


def test_history_change_drops_the_continuation_over_http() -> None:
    history = _history()
    config = _config(enable_previous_response_id=True)
    _, new_state = prepare_previous_response_request(history, _state(config, history))
    assert new_state["request"]["payload"]["previous_response_id"] == "resp_1"
    for mutated in (
        [_edited(history[1], "u1 edited"), *history[2:]],
        history[2:],
        [*history[:2], *history[4:]],
        [history[0], _edited(history[1], "u1"), _compaction("cmp_1"), *history[4:]],
        [_edited(history[0], "other"), *history[1:]],
    ):
        trailing, new_state = prepare_previous_response_request(
            mutated, _state(config, mutated)
        )
        assert "previous_response_id" not in new_state["request"]["payload"]
        assert "continuation_prefix_digest" not in new_state["request"]
        assert trailing == mutated


def test_appends_and_metadata_changes_keep_the_continuation_over_http() -> None:
    history = _history()
    config = _config(enable_previous_response_id=True)
    appended = [
        *history,
        {"type": "function_call_output", "call_id": "c", "output": "o"},
        _edited(history[4], "u2 edited"),
    ]
    touched = [
        {**item, "_metadata": {**item.get("_metadata", {}), "touched": index}}
        for index, item in enumerate(history)
    ]
    for candidate in (appended, touched):
        trailing, new_state = prepare_previous_response_request(
            candidate, _state(config, candidate)
        )
        assert new_state["request"]["payload"]["previous_response_id"] == "resp_1"
        assert trailing == candidate[4:]
        assert new_state["request"]["continuation_prefix_digest"] == history_digest(
            candidate[:4]
        )


def test_anchor_without_a_digest_is_not_continued() -> None:
    # Responses recorded before the digest existed, or left behind by a
    # cancelled stream, cannot be proven to match the history.
    history = _history()
    del history[3]["_metadata"]["history_digest"]
    state = _state(_config(enable_previous_response_id=True), history)
    assert prepare_previous_response_request(history, state) == (history, state)
    assert continuation_target(history) is None


def test_compaction_items_after_the_anchor_are_not_replayed() -> None:
    history = [*_history()[:4], _compaction("cmp_2"), *_history()[4:]]
    # Both output items of resp_1 carry its digest, which covers all of its
    # output, the trailing compaction item included.
    digest = history_digest(history[:5])
    history[3]["_metadata"]["history_digest"] = digest
    history[4]["_metadata"] = {"response_id": "resp_1", "history_digest": digest}
    config = _config(enable_previous_response_id=True)
    trailing, new_state = prepare_previous_response_request(
        history, _state(config, history)
    )
    assert trailing == [history[5]]
    # The digest still covers the whole response output, compaction item included.
    assert new_state["request"]["continuation_prefix_digest"] == history_digest(
        history[:5]
    )


def test_recorded_digest_makes_the_next_request_continue() -> None:
    prefix = _history()[:3]
    output = [_history()[3]]
    anchor = {
        **output[0],
        "_metadata": {
            "response_id": "resp_9",
            "history_digest": response_history_digest(prefix, output),
        },
    }
    history = [*prefix, anchor, _edited(_history()[4], "next")]
    target = continuation_target(history)
    assert target is not None and target.response_id == "resp_9"
    assert continuation_target([_edited(prefix[1], "x"), *history[1:]]) is None
