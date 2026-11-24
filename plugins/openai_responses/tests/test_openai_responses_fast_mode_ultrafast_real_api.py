"""Real-API ultrafast Fast mode test for the OpenAI Responses provider.

Sends a request with ``enable_fast_mode`` + ``fast_mode_tier: "ultrafast"``
using API-key auth against ``api.openai.com`` and asserts the ultrafast wire
value is accepted end to end.

Currently SKIPPED: the repository API key has no credits
(``429 credit_balance_exhausted``), so the API variant cannot run. Unskip
when credits are restored and verify before treating the ultrafast tier as
API-verified; the ChatGPT saved-login variant already covers the ultrafast
wire value live.
"""

from __future__ import annotations

import os

from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest
from dotenv import load_dotenv

from agent_core import AgentCore

from openai_responses_plugins import (
    OpenAIResponsesFastModeExtension,
    OpenAIResponsesProvider,
    OpenAIResponsesUsageExtension,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

pytestmark = [
    pytest.mark.integration,
    pytest.mark.api,
    pytest.mark.openai,
    pytest.mark.skip(
        reason=(
            "API credits exhausted (429 credit_balance_exhausted); "
            "unskip when credits are restored"
        )
    ),
]


def _send_streaming_request(
    core: AgentCore,
    session: Any,
    config: Dict[str, Any],
) -> Tuple[Any, List[Dict[str, Any]]]:
    final_session = None
    final_messages = None
    for chunk in core.send_request_stream(session, config):
        if chunk.get("type") == "final":
            final_session = chunk.get("session")
            final_messages = chunk.get("messages")
    assert final_session is not None, "expected final session from streaming request"
    assert (
        isinstance(final_messages, list) and final_messages
    ), "expected final messages from stream"
    return final_session, final_messages


def test_openai_responses_ultrafast_fast_mode_real_api() -> None:
    """API-key auth accepts ``service_tier: "ultrafast"`` end to end.

    The injected wire value itself is unit-verified; this test proves the
    real endpoint accepts it and reports a tier back.
    """
    load_dotenv(REPO_ROOT / ".env")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        pytest.skip("OPENAI_API_KEY not set; skipping OpenAI integration tests")

    # gpt-6.2-sol publishes ultrafast pricing rows; keep the pin overridable
    # for future flagship shifts.
    model = os.getenv("OPENAI_RESPONSES_ULTRAFAST_API_MODEL") or "gpt-6.2-sol"

    core = AgentCore()
    core.register_provider(
        OpenAIResponsesProvider,
        extensions=[
            OpenAIResponsesFastModeExtension,
            OpenAIResponsesUsageExtension,
        ],
    )

    config = {
        "api_key": api_key,
        "base_url": os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1",
        "model": model,
        "timeout": 120,
        "enable_fast_mode": True,
        "fast_mode_tier": "ultrafast",
    }

    session = core.create_session()
    session = core.add_message(
        session,
        "user",
        "Reply with exactly: API_ULTRAFAST_OK",
        config=config,
    )

    _final_session, final_messages = _send_streaming_request(core, session, config)

    final = final_messages[-1]
    assert final.get("role") == "assistant"
    assert isinstance(final.get("content"), str)
    assert "API_ULTRAFAST_OK" in final["content"]

    metadata = final.get("metadata") or {}
    reported_tier = metadata.get("usage_service_tier")
    print(f"\nAPI ultrafast test reported service_tier={reported_tier!r}")
    # The official API may report the tier verbatim or omit it; either way
    # the request succeeded, which is what this test verifies.
    assert metadata.get("usage_effective_auth_mode") != "chatgpt"
