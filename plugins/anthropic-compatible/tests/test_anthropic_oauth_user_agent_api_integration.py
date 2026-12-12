from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterator

import pytest

from agent_core import AgentCore
from anthropic_auth_app import AnthropicOAuthFeature, CredentialStore
from anthropic_plugins import (
    AnthropicProvider,
    AnthropicReasoningExtension,
    AnthropicUsageExtension,
)
from plugins.request_options_feature import RequestOptionsFeature


pytestmark = [
    pytest.mark.integration,
    pytest.mark.api,
    pytest.mark.anthropic,
    pytest.mark.saved_credentials,
]


@pytest.fixture(scope="module")
def saved_oauth_config() -> Iterator[dict[str, Any]]:
    if os.getenv("RUN_ANTHROPIC_SAVED_CREDENTIALS_TESTS") != "1":
        pytest.skip("Set RUN_ANTHROPIC_SAVED_CREDENTIALS_TESTS=1 to use saved login")
    source = os.getenv("ANTHROPIC_TEST_CREDENTIALS_PATH")
    if not source:
        pytest.fail("ANTHROPIC_TEST_CREDENTIALS_PATH is required")
    credential = CredentialStore(Path(source).expanduser()).read()
    assert credential is not None, "Saved Anthropic OAuth login is missing"
    assert credential.expires_at > datetime.now(timezone.utc) + timedelta(
        minutes=10
    ), "Refresh the saved login before copying it for hosted tests"

    # Keep test credentials private and remove the copy after the module finishes.
    with TemporaryDirectory(prefix="anthropic-oauth-user-agent-") as directory:
        copied_path = Path(directory) / "anthropic-oauth.json"
        CredentialStore(copied_path).save_login(credential)
        yield {
            "provider": "anthropic",
            "auth_mode": "oauth",
            "base_url": "https://api.anthropic.com",
            "anthropic_oauth_credentials_path": str(copied_path),
            "model": "claude-opus-5-5",
            "timeout": 60,
            "max_retries": 0,
            "max_tokens": 128,
            "request_options": {
                "thinking": {"type": "adaptive"},
                "output_config": {"effort": "low"},
            },
        }


def _send(config: dict[str, Any], *, stream: bool) -> list[dict[str, Any]]:
    core = AgentCore()
    core.register_feature(AnthropicOAuthFeature)
    core.register_feature(RequestOptionsFeature)
    core.register_provider(
        AnthropicProvider,
        extensions=[AnthropicReasoningExtension, AnthropicUsageExtension],
    )
    session = core.add_message(
        core.create_session(),
        "user",
        "Reply with exactly OK.",
        config=config,
    )
    if not stream:
        _session, finals = core.send_request(session, config)
        return finals
    final_event = None
    for event in core.send_request_stream(session, config):
        if event.get("type") == "final":
            final_event = event
    assert final_event is not None
    return final_event["messages"]


@pytest.mark.timeout(180)
@pytest.mark.parametrize("transport", ["sdk", "requests"])
@pytest.mark.parametrize(
    "user_agent", [None, "claude-cli/2.1.280", "claude-cli/2.1.251"]
)
def test_saved_oauth_opus_55_user_agent_acceptance(
    saved_oauth_config: dict[str, Any],
    transport: str,
    user_agent: str | None,
) -> None:
    config = {**saved_oauth_config, "provider_transport": transport}
    if user_agent is not None:
        config["user_agent"] = user_agent

    models = AnthropicProvider().get_models(config)
    assert any(model["id"] == config["model"] for model in models)

    for stream in (False, True):
        if user_agent == "claude-cli/2.1.251":
            with pytest.raises(
                RuntimeError, match="claude_code_version_too_old"
            ) as error:
                _send(config, stream=stream)
            assert getattr(error.value.__cause__, "status_code", None) == 400
            assert "2.1.280" in str(error.value)
        else:
            finals = _send(config, stream=stream)
            assert finals and finals[-1]["content"].strip() == "OK"
            assert finals[-1]["metadata"]["usage_prompt_tokens"] > 0
