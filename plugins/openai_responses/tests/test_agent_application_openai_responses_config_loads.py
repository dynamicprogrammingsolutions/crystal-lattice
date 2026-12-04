from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import json
import os

import pytest

from agent_app.application_future import AgentApplication
from openai_responses_plugins.openai_responses_provider import OpenAIResponsesProvider


def test_openai_responses_agent_application_config_loads(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test_key")
    monkeypatch.setattr(OpenAIResponsesProvider, "get_models", lambda self, config: [])

    cfg: Dict[str, Any] = {
        "plugin_cache_dir": str(tmp_path / ".plugin_cache"),
        "providers": {
            "openai_responses": {
                "provider": "openai_responses",
                "model": "gpt-5-mini",
                "api_key": os.getenv("OPENAI_API_KEY"),
                "base_url": "https://api.openai.com/v1",
                "timeout": 60,
            }
        },
        "plugins": [
            "openai_responses_plugins.openai_responses_provider.OpenAIResponsesProvider",
            "openai_responses_plugins.openai_responses_attachments_extension.OpenAIResponsesAttachmentsExtension",
            "openai_responses_plugins.openai_responses_flex_processing_extension.OpenAIResponsesFlexProcessingExtension",
            "openai_responses_plugins.openai_responses_fast_mode_extension.OpenAIResponsesFastModeExtension",
            "openai_responses_plugins.openai_responses_native_compaction_extension.OpenAIResponsesNativeCompactionExtension",
            "openai_responses_plugins.openai_responses_prompt_caching_extension.OpenAIResponsesPromptCachingExtension",
            "openai_responses_plugins.openai_responses_tools_extension.OpenAIResponsesToolsExtension",
            "openai_responses_plugins.openai_responses_reasoning_extension.OpenAIResponsesReasoningExtension",
            "openai_responses_plugins.openai_responses_usage_extension.OpenAIResponsesUsageExtension",
            "openai_responses_plugins.openai_responses_verbosity_extension.OpenAIResponsesVerbosityExtension",
        ],
        "agents": {"default": {"provider": "openai_responses"}},
    }

    config_path = tmp_path / "config_openai_responses_agent_app.json"
    config_path.write_text(json.dumps(cfg), encoding="utf-8")
    session_root = tmp_path / "sessions"

    app = AgentApplication(str(config_path), str(session_root))
    errs = app.get_config_errors()
    assert errs == [], f"expected no config/plugin errors, got: {errs}"

    core, base_config, session = app.create_session("default")

    assert base_config["provider"] == "openai_responses"
    assert session.metadata["agent_id"] == "default"
    overrides = session.metadata.get("overrides") or {}
    assert isinstance(overrides.get("prompt_cache_key"), str)
    assert overrides["prompt_cache_key"].startswith("opcache_")

    providers = getattr(core, "_providers")
    assert len(providers) == 1

    provider_wrapper = providers[0]
    assert provider_wrapper.plugin_class.__name__ == "OpenAIResponsesProvider"

    extension_names = [ext.plugin_class.__name__ for ext in provider_wrapper.extensions]
    assert extension_names == [
        "OpenAIResponsesAttachmentsExtension",
        "OpenAIResponsesFlexProcessingExtension",
        "OpenAIResponsesFastModeExtension",
        "OpenAIResponsesNativeCompactionExtension",
        "OpenAIResponsesPromptCachingExtension",
        "OpenAIResponsesToolsExtension",
        "OpenAIResponsesReasoningExtension",
        "OpenAIResponsesUsageExtension",
        "OpenAIResponsesVerbosityExtension",
    ]


def test_chatgpt_session_creation_does_not_require_saved_login(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(OpenAIResponsesProvider, "get_models", lambda self, config: [])
    credentials_path = tmp_path / "auth" / "chatgpt-auth.json"
    cfg: Dict[str, Any] = {
        "plugin_cache_dir": str(tmp_path / ".plugin_cache"),
        "providers": {
            "openai_responses": {
                "provider": "openai_responses",
                "model": "gpt-5-mini",
                "auth_mode": "chatgpt",
                "chatgpt_credentials_path": str(credentials_path),
                "timeout": 60,
            }
        },
        "plugins": [
            "openai_responses_plugins.openai_responses_provider.OpenAIResponsesProvider",
            "openai_responses_plugins.openai_responses_chatgpt_auth_feature.OpenAIResponsesChatGPTAuthFeature",
            "openai_responses_plugins.openai_responses_prompt_caching_extension.OpenAIResponsesPromptCachingExtension",
        ],
        "agents": {"default": {"provider": "openai_responses"}},
    }
    config_path = tmp_path / "config_openai_responses_chatgpt.json"
    config_path.write_text(json.dumps(cfg), encoding="utf-8")

    app = AgentApplication(str(config_path), str(tmp_path / "sessions"))
    core, base_config, session = app.create_session("default")

    assert credentials_path.exists() is False
    assert session.messages == []
    prompt_cache_key = ((session.metadata or {}).get("overrides") or {}).get(
        "prompt_cache_key"
    )
    assert isinstance(prompt_cache_key, str)
    assert prompt_cache_key.startswith("opcache_")

    with pytest.raises(
        ValueError,
        match="chatgpt auth_mode requires a valid saved ChatGPT login",
    ):
        core.add_message(session, "user", "hello", config=base_config)
