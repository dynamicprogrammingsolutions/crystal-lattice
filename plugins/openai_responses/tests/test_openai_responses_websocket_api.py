"""Live WebSocket transport check against the public API with an API key.

Gated: ``integration`` + ``api`` + ``openai`` and ``OPENAI_API_KEY``. The
public endpoint (``wss://api.openai.com/v1/responses``) speaks the same
``response.create`` protocol as the ChatGPT Codex socket.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest
from dotenv import load_dotenv

from openai_responses_plugins.openai_responses_provider import OpenAIResponsesProvider

pytestmark = [pytest.mark.integration, pytest.mark.api, pytest.mark.openai]

_REFERENCE_NOTES = "\n".join(
    f"{i}. Reference note {i}: the lattice gateway reconciles session handles, cache "
    f"keys and routing hints before a response frame is created; this line pads the "
    f"stable prefix past the 1024-token prompt-cache minimum for turn {i}."
    for i in range(1, 90)
)


@pytest.fixture(scope="module")
def api_key() -> str:
    repo_root = Path(__file__).resolve().parents[3]
    load_dotenv(repo_root / ".env")
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        pytest.skip(
            "OPENAI_API_KEY not set; skipping OpenAI WebSocket integration test"
        )
    return key


class _Store:
    def __init__(self) -> None:
        self.values: Dict[str, Any] = {}

    def get_or_create(self, key: str, factory: Any) -> Any:
        if key not in self.values:
            self.values[key] = factory()
        return self.values[key]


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


def test_public_api_websocket_continuation_caches_turns(api_key: str) -> None:
    provider = OpenAIResponsesProvider()
    store = _Store()
    state = {
        "config": {
            "model": os.getenv("OPENAI_RESPONSES_API_WS_MODEL", "gpt-6.2-sol"),
            "auth_mode": "api",
            "api_key": api_key,
            "base_url": os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1",
            "timeout": 120,
            "provider_transport": "websocket",
            "enable_previous_response_id": True,
        },
        "_request_context": {"runtime_store": store},
    }
    history = [
        _message(
            "developer",
            "You are a precise assistant. Reply exactly with the requested text.\n\n"
            + _REFERENCE_NOTES,
        )
    ]
    cached_per_turn: List[Optional[int]] = []
    connections: List[Dict[str, Any]] = []

    for turn in range(3):
        history.append(_message("user", f"Turn {turn}: reply with exactly OK{turn}"))
        finals, state = _turn(provider, history, state)
        assert finals and finals[0]["content"][0]["text"].strip() == f"OK{turn}"
        usage = (finals[0]["_metadata"] or {}).get("_openai_responses_usage_raw") or {}
        cached_per_turn.append(
            ((usage.get("input_tokens_details") or {}).get("cached_tokens"))
        )
        events = state["request"].get("transport_events") or []
        connections.append(
            next(event for event in events if event.get("kind") == "connection")
        )
        history.append(finals[0])

    assert state["request"]["transport"] == "websocket"
    assert connections[0]["continuation"] is False
    for event in connections[1:]:
        assert event["continuation"] is True and event["reused"] is True
    # The public endpoint serves the prefix on continuation turns.
    assert any(
        isinstance(c, int) and c >= 1024 for c in cached_per_turn[1:]
    ), cached_per_turn
