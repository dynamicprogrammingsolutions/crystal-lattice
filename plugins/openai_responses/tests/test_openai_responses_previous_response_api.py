"""Public-API proof for previous-response continuation (API key, HTTP).

Gated: ``integration`` + ``api`` + ``openai`` and ``OPENAI_API_KEY``. The
request shape is observed by wrapping the provider's ``stream_api`` so the
assertions cover what the extension actually sent, not an internal helper.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, ClassVar, Dict, Iterator, List

import pytest
from dotenv import load_dotenv

from agent_core import AgentCore
from openai_responses_plugins import OpenAIResponsesProvider
from openai_responses_plugins.openai_responses_previous_response_extension import (
    OpenAIResponsesPreviousResponseExtension,
)

pytestmark = [pytest.mark.integration, pytest.mark.api, pytest.mark.openai]


@pytest.fixture(scope="module")
def ensure_openai_api_key() -> str:
    repo_root = Path(__file__).resolve().parents[3]
    load_dotenv(repo_root / ".env")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        pytest.skip(
            "OPENAI_API_KEY not set; skipping OpenAI continuation integration test"
        )
    return api_key


class _CapturingProvider(OpenAIResponsesProvider):
    """Records the request shape each ``stream_api`` call receives.

    Provider instances are short-lived, so the record lives on the class.
    """

    calls: ClassVar[List[Dict[str, Any]]] = []

    def stream_api(  # type: ignore[override]
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        request_id: str | None = None,
    ) -> Iterator[Dict[str, Any]]:
        request = state.get("request") or {}
        payload = dict(request.get("payload") or {})
        wire_messages = request.get("messages")
        self.calls.append(
            {
                "previous_response_id": payload.get("previous_response_id"),
                "native_items": len(native_messages),
                "wire_items": (
                    len(wire_messages) if isinstance(wire_messages, list) else None
                ),
                "store": payload.get("store"),
            }
        )
        return super().stream_api(native_messages, state, request_id=request_id)


def _stream_turn(core: AgentCore, session: Any, config: Dict[str, Any]) -> Any:
    for chunk in core.send_request_stream(session, config):
        if chunk.get("type") == "final":
            return chunk
    raise AssertionError("no final chunk")


def test_api_key_continuation_sends_previous_response_id_with_trailing_items(
    ensure_openai_api_key: str,
) -> None:
    # ``send_request`` uses the non-streaming ``call_api``; continuation is a
    # streaming-path feature (``prepare_request``), so stream both turns.
    _CapturingProvider.calls = []
    core = AgentCore()
    core.register_provider(
        _CapturingProvider,
        extensions=[OpenAIResponsesPreviousResponseExtension],
    )
    config = {
        "model": os.getenv("OPENAI_RESPONSES_API_MODEL", "gpt-6.2-sol"),
        "api_key": ensure_openai_api_key,
        "base_url": os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1",
        "timeout": 120,
        "enable_previous_response_id": True,
    }

    session = core.create_session()
    session = core.add_message(
        session, "user", "Reply with exactly: TURN_ONE_OK", config=config
    )
    final = _stream_turn(core, session, config)
    first = final["messages"]
    assert "TURN_ONE_OK" in str(first[-1].get("content"))
    # The provider copies the response id onto the assistant message's metadata;
    # the native history carries it in the item's internal metadata.
    first_response_id = (first[-1].get("metadata") or {}).get("response_id")
    assert isinstance(first_response_id, str) and first_response_id

    # A session with provider-native history converts the new message through
    # the provider, which needs the request config.
    session = core.add_message(
        final["session"], "user", "Reply with exactly: TURN_TWO_OK", config=config
    )
    second = _stream_turn(core, session, config)["messages"]
    assert "TURN_TWO_OK" in str(second[-1].get("content"))

    assert len(_CapturingProvider.calls) == 2
    first_call, second_call = _CapturingProvider.calls
    assert first_call["previous_response_id"] is None
    assert second_call["previous_response_id"] == first_response_id
    assert second_call["wire_items"] == 1  # only the new user message
    assert second_call["native_items"] > second_call["wire_items"]
    # ``store`` keeps the public API default so the id resolves server-side.
    assert second_call["store"] is None
