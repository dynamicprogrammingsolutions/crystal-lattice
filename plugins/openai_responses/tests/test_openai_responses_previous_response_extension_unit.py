from __future__ import annotations

from typing import Any, Dict, List

from openai_responses_plugins.openai_responses_previous_response_extension import (
    OpenAIResponsesPreviousResponseExtension,
    continuation_enabled,
    continuation_point,
    prepare_previous_response_request,
    wire_transport,
)


def _config(**overrides: Any) -> Dict[str, Any]:
    return {"model": "gpt-6.2-sol", "auth_mode": "api_key", **overrides}


def _history() -> List[Dict[str, Any]]:
    return [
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
