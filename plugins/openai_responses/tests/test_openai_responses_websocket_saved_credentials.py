"""Live WebSocket transport check against the ChatGPT Codex endpoint.

Gated like the other saved-credential tests: ``pytest.mark.api`` and a saved
login under ``CHATGPT_TEST_STATE_DIR`` (default: the manual state dir of the
chatgpt-auth plugin tests). Never reads the daily ``~/.crystal`` login.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest
from default_test_model import default_chatgpt_test_model

from openai_responses_plugins.openai_responses_provider import OpenAIResponsesProvider

pytestmark = [pytest.mark.api, pytest.mark.saved_credentials]

REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_STATE_DIR = (
    REPO_ROOT / "plugins" / "chatgpt-auth-app" / "tests" / ".manual-state"
)

_REFERENCE_NOTES = "\n".join(
    f"{i}. Reference note {i}: the lattice gateway reconciles session handles, cache "
    f"keys and routing hints before a response frame is created; this line pads the "
    f"stable prefix past the 1024-token prompt-cache minimum for turn {i}."
    for i in range(1, 90)
)


def _state_dir() -> Path:
    raw = os.getenv("CHATGPT_TEST_STATE_DIR")
    if isinstance(raw, str) and raw.strip():
        return Path(raw).expanduser()
    return _DEFAULT_STATE_DIR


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


def _config(credentials: Dict[str, Any], credentials_path: Path) -> Dict[str, Any]:
    config: Dict[str, Any] = {
        "model": os.getenv("OPENAI_RESPONSES_CHATGPT_MODEL")
        or default_chatgpt_test_model(),
        "auth_mode": "chatgpt",
        "chatgpt_credentials_path": str(credentials_path),
        "chatgpt_access_token": credentials["access_token"],
        "chatgpt_base_url": os.getenv("OPENAI_CHATGPT_BASE_URL")
        or "https://chatgpt.com/backend-api/codex",
        "timeout": 120,
        "provider_transport": "websocket",
        "enable_previous_response_id": True,
    }
    account_id = credentials.get("account_id")
    if isinstance(account_id, str) and account_id:
        config["chatgpt_account_id"] = account_id
    return config


def _message(role: str, text: str) -> Dict[str, Any]:
    return {
        "type": "message",
        "role": role,
        "content": [{"type": "input_text", "text": text}],
    }


def _turn(
    provider: OpenAIResponsesProvider,
    history: List[Dict[str, Any]],
    state: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    native, state = provider.initialize_request(history, state)
    finals: List[Dict[str, Any]] = []
    stream_state = dict(state)
    for event in provider.stream_api(native, state):
        _, new_finals, _, stream_state = provider.process_chunk(
            event, history, stream_state
        )
        finals.extend(new_finals)
    return finals, state


def test_websocket_continuation_serves_cached_turns_over_one_connection() -> None:
    credentials_path, credentials = _credentials()
    provider = OpenAIResponsesProvider()
    store = _Store()
    state = {
        "config": _config(credentials, credentials_path),
        "_request_context": {"runtime_store": store},
    }
    history: List[Dict[str, Any]] = [
        _message(
            "developer",
            "You are a precise assistant. Reply exactly with the requested text.\n\n"
            + _REFERENCE_NOTES,
        )
    ]
    connection_events: List[Dict[str, Any]] = []
    cached_per_turn: List[Optional[int]] = []

    for turn in range(4):
        history.append(_message("user", f"Turn {turn}: reply with exactly OK{turn}"))
        finals, state = _turn(provider, history, state)
        assert len(finals) == 1, finals
        assert finals[0]["content"][0]["text"].strip() == f"OK{turn}"
        assert isinstance(finals[0]["_metadata"].get("response_id"), str)
        usage = finals[0]["_metadata"].get("_openai_responses_usage_raw") or {}
        details = usage.get("input_tokens_details") or {}
        cached_per_turn.append(details.get("cached_tokens"))
        events = state["request"].get("transport_events") or []
        connection_events.append(
            next(event for event in events if event.get("kind") == "connection")
        )
        history.append(finals[0])

    assert state["request"]["transport"] == "websocket"
    assert connection_events[0]["continuation"] is False
    assert connection_events[0]["reused"] is False
    for event in connection_events[1:]:
        assert event["continuation"] is True
        assert event["reused"] is True
        assert event["input_items"] == 1
    # The backend serves the prefix on continuation turns; a stray miss is
    # possible, so require most turns to hit rather than all of them.
    hits = sum(
        1
        for cached in cached_per_turn[1:]
        if isinstance(cached, int) and cached >= 1024
    )
    assert hits >= 2, cached_per_turn


class _Store:
    def __init__(self) -> None:
        self.values: Dict[str, Any] = {}

    def get_or_create(self, key: str, factory: Any) -> Any:
        if key not in self.values:
            self.values[key] = factory()
        return self.values[key]
