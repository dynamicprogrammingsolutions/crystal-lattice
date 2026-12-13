"""History changes over the Responses WebSocket, against the saved ChatGPT login.

``previous_response_id`` lets the server rebuild a request's context from the
response's own input and output, so a continuation is only valid while the
client's history up to that response is exactly what the server holds for it.
These tests drive the real socket (``gpt-6-luna``) and read the request debug
log to assert that an unchanged history keeps chaining while a changed one —
prefix deletion, a modified message, manual or automatic compaction, a
cancelled request — starts a new chain with the full history.

Markers: ``api``, ``integration``, ``openai``, ``saved_credentials``; needs
``CHATGPT_TEST_STATE_DIR`` pointing at a state directory with
``auth/chatgpt-auth.json``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest
from agent_core import AgentCore
from feature_system_message.system_message_feature import SystemMessageFeature
from plugins.request_options_feature import RequestOptionsFeature

from openai_responses_plugins.openai_responses_native_compaction_extension import (
    OpenAIResponsesNativeCompactionExtension,
)
from openai_responses_plugins.openai_responses_previous_response_extension import (
    OpenAIResponsesPreviousResponseExtension,
)
from openai_responses_plugins.openai_responses_prompt_caching_extension import (
    OpenAIResponsesPromptCachingExtension,
)
from openai_responses_plugins.openai_responses_provider import OpenAIResponsesProvider
from openai_responses_plugins.openai_responses_request_debug_extension import (
    OpenAIResponsesRequestDebugExtension,
)

pytestmark = [
    pytest.mark.api,
    pytest.mark.integration,
    pytest.mark.openai,
    pytest.mark.saved_credentials,
]

_NOTES = "\n".join(
    f"{i}. Reference note {i}: the lattice gateway reconciles session handles, "
    "cache keys and routing hints before a response frame is created; this "
    "line pads the context so compaction has something to compact."
    for i in range(1, 300)
)
_SYSTEM = "You are a precise assistant. Reply exactly with the requested text and nothing else."


def _state_dir() -> Path:
    raw = os.getenv("CHATGPT_TEST_STATE_DIR")
    if isinstance(raw, str) and raw.strip():
        return Path(raw).expanduser()
    pytest.skip("CHATGPT_TEST_STATE_DIR is not set")
    raise AssertionError("unreachable")


def _credentials() -> Tuple[Path, Dict[str, Any]]:
    path = _state_dir() / "auth" / "chatgpt-auth.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        pytest.skip(f"saved ChatGPT login not found at {path}")
    if not isinstance(payload, dict) or not isinstance(
        payload.get("access_token"), str
    ):
        pytest.skip(f"saved ChatGPT login at {path} has no access token")
    return path, payload


def _config(
    credentials: Dict[str, Any], credentials_path: Path, log_path: Path
) -> Dict[str, Any]:
    config: Dict[str, Any] = {
        "provider": "openai_responses",
        "model": os.getenv("OPENAI_RESPONSES_CHATGPT_MODEL") or "gpt-6-luna",
        "auth_mode": "chatgpt",
        "chatgpt_credentials_path": str(credentials_path),
        "chatgpt_access_token": credentials["access_token"],
        "chatgpt_base_url": os.getenv("OPENAI_CHATGPT_BASE_URL")
        or "https://chatgpt.com/backend-api/codex",
        "timeout": 180,
        "provider_transport": "websocket",
        "enable_previous_response_id": True,
        "use_chatgpt_auth_for_compaction": True,
        "system_message_as_instructions": True,
        "strip_leading_system_or_developer_message": True,
        "system_message": _SYSTEM,
        "enable_request_debug_log": True,
        "request_debug_log_path": str(log_path),
    }
    account_id = credentials.get("account_id")
    if isinstance(account_id, str) and account_id:
        config["chatgpt_account_id"] = account_id
    return config


def _build_core() -> AgentCore:
    core = AgentCore()
    core.register_provider(
        OpenAIResponsesProvider,
        [
            OpenAIResponsesNativeCompactionExtension,
            OpenAIResponsesPreviousResponseExtension,
            OpenAIResponsesPromptCachingExtension,
            OpenAIResponsesRequestDebugExtension,
        ],
    )
    core.register_feature(SystemMessageFeature)
    core.register_feature(RequestOptionsFeature)
    return core


def _turn(
    core: AgentCore, session: Any, config: Dict[str, Any], text: str
) -> Tuple[Any, str]:
    session = core.add_message(session, "user", text, config=config)
    final = None
    for chunk in core.send_request_stream(session, config):
        if chunk.get("type") == "final":
            final = chunk
    assert final is not None
    return final["session"], str(final["messages"][-1].get("content")).strip()


def _log(
    log_path: Path, session_id: str
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    rows = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rows = [row for row in rows if row.get("session_id") == session_id]
    connections = [
        row
        for row in rows
        if row.get("event") == "transport" and row.get("kind") == "connection"
    ]
    responses = [row for row in rows if row.get("event") == "response"]
    return connections, responses


def _native(session: Any) -> List[Dict[str, Any]]:
    native = (session.metadata or {}).get("native_messages")
    assert isinstance(native, list)
    return native


def _input_tokens(response: Dict[str, Any]) -> int:
    usage = response.get("usage") or {}
    value = usage.get("input_tokens")
    assert isinstance(value, int), response
    return value


def _two_turns(core: AgentCore, config: Dict[str, Any], first_prompt: str) -> Any:
    session = core.create_session()
    session, first = _turn(core, session, config, first_prompt)
    assert first == "R1", first
    session, second = _turn(core, session, config, "Reply with exactly R2")
    assert second == "R2", second
    return session


def _sent_item_count(session: Any) -> int:
    """Items the next request sends: the native history plus the user message."""

    return len(_native(session)) + 1


def _assert_new_chain(connection: Dict[str, Any], expected_items: int) -> None:
    assert connection["continuation"] is False
    assert connection["previous_response_id"] is None
    # Everything the session holds goes out as the new chain.
    assert connection["input_items"] == expected_items


def test_unchanged_history_chains_and_prefix_deletion_starts_a_new_chain(
    tmp_path: Path,
) -> None:
    credentials_path, credentials = _credentials()
    log_path = tmp_path / "requests.ndjson"
    config = _config(credentials, credentials_path, log_path)
    core = _build_core()
    session = _two_turns(
        core, config, "The secret code is ALPHA-51. Reply with exactly R1"
    )
    session_id = session.session_id
    connections, _ = _log(log_path, session_id)
    assert connections[0]["continuation"] is False
    assert connections[1]["continuation"] is True
    # Delete the turn that carried the secret.
    # Visible messages are [user, assistant, user, assistant]: drop the
    # first turn, which carried the secret.
    session = core.slice_session(session, config, remove_indices=[0, 1])
    expected_items = _sent_item_count(session)
    session, answer = _turn(
        core,
        session,
        config,
        "Question: which secret code appears in the conversation above this "
        "question? Reply with only the code, or with NONE when no code appears "
        "above.",
    )
    connections, _ = _log(log_path, session_id)
    _assert_new_chain(connections[2], expected_items)
    assert "ALPHA" not in answer, answer


def test_modified_older_message_starts_a_new_chain_and_the_model_sees_the_edit(
    tmp_path: Path,
) -> None:
    credentials_path, credentials = _credentials()
    log_path = tmp_path / "requests.ndjson"
    config = _config(credentials, credentials_path, log_path)
    core = _build_core()
    session = _two_turns(
        core, config, "The secret code is ALPHA-51. Reply with exactly R1"
    )
    session_id = session.session_id
    session = core.modify_message(
        session, 0, "The secret code is BRAVO-72. Reply with exactly R1", config
    )
    expected_items = _sent_item_count(session)
    session, answer = _turn(
        core, session, config, "What is the secret code? Reply with exactly the code."
    )
    connections, _ = _log(log_path, session_id)
    _assert_new_chain(connections[2], expected_items)
    assert answer == "BRAVO-72", answer


def test_manual_partial_compaction_starts_a_new_chain(tmp_path: Path) -> None:
    credentials_path, credentials = _credentials()
    log_path = tmp_path / "requests.ndjson"
    config = _config(credentials, credentials_path, log_path)
    core = _build_core()
    session = _two_turns(
        core,
        config,
        f"Reference material:\n{_NOTES}\n\nThe secret code is ALPHA-51. Reply with exactly R1",
    )
    session_id = session.session_id
    # Compact everything before the last assistant turn; the suffix keeps its
    # old response id, which must not be continued from.
    session, result = core.execute_session_action(
        session,
        config,
        plugin_id="openai_responses_native_compaction",
        action_id="compact_native_history_sync",
        # Visible messages are [user, assistant, user, assistant]; the end is
        # exclusive, so this compacts everything before the last assistant turn.
        params={"end_index": 3},
    )
    assert result["message"] == "Compacted visible messages [:3]", result
    expected_items = _sent_item_count(session)
    session, answer = _turn(core, session, config, "Reply with exactly R3")
    connections, _ = _log(log_path, session_id)
    _assert_new_chain(connections[2], expected_items)
    assert answer == "R3", answer
    # The compacted prefix is what went out: retained user messages, a
    # compaction item standing in for the compacted turns, then the suffix
    # with its old response id. (The billed size is not smaller: the server
    # expands the item to the context it carries.)
    native = _native(session)
    compaction_index = next(
        index
        for index, item in enumerate(native)
        if item.get("type") in {"compaction", "compaction_summary"}
    )
    suffix_anchor = next(
        index
        for index, item in enumerate(native)
        if (item.get("_metadata") or {}).get("response_id")
    )
    assert compaction_index < suffix_anchor


def test_automatic_compaction_shrinks_the_context_and_keeps_chaining(
    tmp_path: Path,
) -> None:
    credentials_path, credentials = _credentials()
    log_path = tmp_path / "requests.ndjson"
    config = _config(credentials, credentials_path, log_path)
    config["enable_openai_automatic_compaction"] = True
    config["openai_compaction_trigger_tokens"] = 6000
    core = _build_core()
    session = core.create_session()
    session = core.add_message(
        session, "user", "Write down the reference notes.", config=config
    )
    session = core.add_message(
        session, "assistant", f"Notes A:\n{_NOTES}", config=config
    )
    session = core.add_message(session, "user", "Reply with exactly R1", config=config)
    session_id = session.session_id
    final = None
    for chunk in core.send_request_stream(session, config):
        if chunk.get("type") == "final":
            final = chunk
    assert (
        final is not None and str(final["messages"][-1].get("content")).strip() == "R1"
    )
    session = final["session"]
    assert any(item.get("type") == "compaction" for item in _native(session))
    session, second = _turn(core, session, config, "Reply with exactly R2")
    assert second == "R2", second
    session, third = _turn(core, session, config, "Reply with exactly R3")
    assert third == "R3", third
    connections, responses = _log(log_path, session_id)
    # The history did not change, so the turns after the compaction chain.
    for connection in connections[1:]:
        assert connection["continuation"] is True
        assert connection["input_items"] == 1
    # ... and the server serves the compacted context, not the old one.
    assert _input_tokens(responses[1]) < _input_tokens(responses[0]) * 0.7, [
        _input_tokens(response) for response in responses
    ]
    assert _input_tokens(responses[2]) <= _input_tokens(responses[1]) + 200


def test_cancelled_request_restarts_with_the_full_history(tmp_path: Path) -> None:
    credentials_path, credentials = _credentials()
    log_path = tmp_path / "requests.ndjson"
    config = _config(credentials, credentials_path, log_path)
    provider = OpenAIResponsesProvider()

    class _Store:
        def __init__(self) -> None:
            self.values: Dict[str, Any] = {}

        def get_or_create(self, key: str, factory: Any) -> Any:
            if key not in self.values:
                self.values[key] = factory()
            return self.values[key]

    session_id = "ws-history-cancel"
    store = _Store()
    state: Dict[str, Any] = {
        "config": config,
        "_request_context": {"runtime_store": store, "session_id": session_id},
    }
    prompt = "Write a detailed 1500-word essay about the history of gateways."
    history: List[Dict[str, Any]] = [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": prompt}],
        }
    ]
    native, state = provider.initialize_request(history, state)
    stream = provider.stream_api(native, state, request_id="req-cancel")
    deltas = 0
    for event in stream:
        if event.get("type") == "response.output_text.delta":
            deltas += 1
            if deltas >= 3:
                break
    assert deltas >= 3, "the model finished before the request could be cancelled"
    assert provider.cancel_request("req-cancel") is True
    try:
        list(stream)
    except Exception:  # noqa: BLE001 - the cancelled stream raises
        pass
    for variant in ("same", "edited", "partial kept"):
        restart: List[Dict[str, Any]] = []
        if variant == "partial kept":
            # What a cancelled stream can leave behind: output with the
            # response id but no recorded digest.
            restart.append(
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "Gateways have..."}],
                    "_metadata": {"response_id": "resp_cancelled"},
                }
            )
        text = (
            prompt if variant != "edited" else "Write a detailed essay about bridges."
        )
        restart.append(
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": text}],
            }
        )
        native, state = provider.initialize_request([*history[:-1], *restart], state)
        finals: List[Dict[str, Any]] = []
        stream_state = dict(state)
        for event in provider.stream_api(native, state):
            _, new_finals, _, stream_state = provider.process_chunk(
                event, history, stream_state
            )
            finals.extend(new_finals)
        assert finals, variant
        events = state["request"]["transport_events"]
        connection = next(
            event for event in events if event.get("kind") == "connection"
        )
        assert connection["continuation"] is False, variant
        assert connection["input_items"] == len(restart), variant
        # Never continue from a cancelled response either.
        assert all(
            event.get("previous_response_id") != "resp_cancelled" for event in events
        )
