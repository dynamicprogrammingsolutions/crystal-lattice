from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from test_terminal_default_config_codex_gpt62_sol_system_instructions_chatgpt_saved_credentials import (  # noqa: E402
    _compiled_codex_developer_message,
    _credentials_path,
    _load_saved_credentials,
    _send_streaming_request,
)
from test_terminal_default_config_codex_gpt62_sol_system_instructions_chatgpt_saved_credentials import (  # noqa: E402,F401
    openai_responses_plugin as openai_responses_plugin,
)

from agent_core import AgentCore  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
GPT_6_DISTINCTIVE_SUBSTRING = "You are Codex, an agent based on GPT-6"
GPT_6_CONNECTOR_PLACEHOLDER = "app://{{connector_id}}"
GPT_63_PLUGIN_PLACEHOLDER = "plugin://{{plugin_id}}"
# Headings that exist only in the 20261211 gpt-6.3-astra template, not in the
# GPT-6.2 / GPT-6 / GPT-6.1 templates.
GPT_63_DISTINCTIVE_HEADINGS = (
    "# Completing the user's task",
    "## Writing for others",
)
GPT_63_MODEL = "gpt-6.3-astra"
EXPECTED_REPLY_MARKER = "CHATGPT_GPT63ASTRA_INSTRUCTIONS_OK"

pytestmark = pytest.mark.api


def _chatgpt_config(
    credentials_path: Path, model: str, compiled_system_message: str, log_path: Path
) -> dict[str, object]:
    """ChatGPT-auth config on the production default transport.

    The default wire for ChatGPT auth is the Responses WebSocket, so the
    outbound request is observed through the production request debug log
    (written from ``prepare_request`` before the send on either transport)
    rather than through an HTTP client recorder.
    """
    return {
        "model": model,
        "auth_mode": "chatgpt",
        "chatgpt_credentials_path": str(credentials_path),
        "chatgpt_base_url": os.getenv("OPENAI_CHATGPT_BASE_URL")
        or "https://chatgpt.com/backend-api/codex",
        "system_message_as_instructions": True,
        "system_message": compiled_system_message,
        "timeout": 240,
        "reasoning_effort": "low",
        "reasoning_summary": "concise",
        "show_openai_auth_mode": True,
        "enable_request_debug_log": True,
        "request_debug_log_path": str(log_path),
        "request_debug_log_keep_content": True,
    }


@pytest.mark.saved_credentials
@pytest.mark.integration
@pytest.mark.openai
@pytest.mark.usefixtures("openai_responses_plugin")
def test_openai_responses_chatgpt_gpt63_astra_system_instructions_round_trip(
    tmp_path: Path,
) -> None:
    """Live-verify that the 20261211 gpt-6.3-astra developer message is sent as
    request instructions to the ChatGPT backend and the model completes a turn."""
    from feature_system_message.system_message_feature import SystemMessageFeature
    from openai_responses_plugins import (
        OpenAIResponsesChatGPTAuthFeature,
        OpenAIResponsesProvider,
        OpenAIResponsesRequestDebugExtension,
        OpenAIResponsesUsageExtension,
    )
    from openai_responses_plugins.openai_responses_reasoning_extension import (
        OpenAIResponsesReasoningExtension,
    )
    from openai_responses_plugins.openai_responses_request_debug_extension import (
        iter_request_debug_rows,
    )
    from plugins.request_options_feature import RequestOptionsFeature

    core = AgentCore()
    core.register_provider(
        OpenAIResponsesProvider,
        extensions=[
            OpenAIResponsesReasoningExtension,
            OpenAIResponsesUsageExtension,
            OpenAIResponsesRequestDebugExtension,
        ],
    )
    core.register_feature(OpenAIResponsesChatGPTAuthFeature)
    core.register_feature(SystemMessageFeature)
    core.register_feature(RequestOptionsFeature)

    load_dotenv(ROOT / ".env")

    credentials_path = _credentials_path()
    _load_saved_credentials()

    model = os.getenv("OPENAI_RESPONSES_CHATGPT_GPT63_MODEL") or GPT_63_MODEL
    compiled_system_message = _compiled_codex_developer_message(model)
    assert (
        GPT_6_DISTINCTIVE_SUBSTRING in compiled_system_message
    ), "compiled system message should contain the GPT-6 distinctive substring"
    for heading in GPT_63_DISTINCTIVE_HEADINGS:
        assert heading in compiled_system_message, heading
    assert (
        GPT_6_CONNECTOR_PLACEHOLDER in compiled_system_message
    ), "the literal {{connector_id}} app-trigger syntax should be kept verbatim"
    assert (
        GPT_63_PLUGIN_PLACEHOLDER in compiled_system_message
    ), "the literal {{plugin_id}} plugin-trigger syntax should be kept verbatim"

    log_path = tmp_path / "openai_responses_requests.ndjson"
    config = _chatgpt_config(credentials_path, model, compiled_system_message, log_path)

    session = core.create_session()
    session = core.add_message(
        session,
        "user",
        f"Reply with exactly: {EXPECTED_REPLY_MARKER}",
        config=config,
    )

    _final_session, final_messages = _send_streaming_request(core, session, config)

    final = final_messages[-1]
    assert final.get("role") == "assistant"
    assert isinstance(final.get("content"), str)
    assert EXPECTED_REPLY_MARKER in final["content"]

    metadata = final.get("metadata") or {}
    assert isinstance(metadata, dict)
    assert metadata.get("usage_effective_auth_mode") == "chatgpt"

    assert log_path.exists(), "expected the request debug log to be written"
    request_rows = [row for row in iter_request_debug_rows(log_path)]
    assert request_rows, "expected at least one request record"
    record = request_rows[0]
    assert record.get("event") == "request"
    assert record.get("auth_mode") == "chatgpt"
    assert record.get("model") == model
    instructions = record.get("instructions")
    assert isinstance(instructions, dict)
    assert instructions.get("content") == compiled_system_message, (
        "the outbound request instructions should be the compiled gpt-6.3-astra "
        "developer message"
    )
    assert instructions.get("chars") == len(compiled_system_message)


@pytest.mark.saved_credentials
@pytest.mark.integration
@pytest.mark.openai
def test_openai_responses_chatgpt_gpt63_astra_selection_only() -> None:
    load_dotenv(ROOT / ".env")

    _credentials_path()
    _load_saved_credentials()

    compiled = _compiled_codex_developer_message(GPT_63_MODEL)
    assert GPT_6_DISTINCTIVE_SUBSTRING in compiled, (
        "compiled system message for gpt-6.3-astra should contain the GPT-6 "
        "distinctive substring"
    )
    # gpt-6.3-astra has its own template: distinct from every earlier family
    # member.
    for model in (
        "gpt-6.2-sol",
        "gpt-6.2-astra",
        "gpt-6.1-sol",
        "gpt-6.1-terra",
        "gpt-6-sol",
        "gpt-6-luna",
        "gpt-6-astra",
        "gpt-5.6-sol",
    ):
        family_compiled = _compiled_codex_developer_message(model)
        assert compiled != family_compiled, f"gpt-6.3-astra should differ from {model}"
