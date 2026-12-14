from itertools import product
from pathlib import Path

import pytest
from agent_app.config import (
    build_agent_config,
    load_resolved_config,
    resolve_request_config,
)
from fixtures.plugin_sources import (
    claude_bash_plugin as claude_bash_plugin,
)
from fixtures.plugin_sources import (
    system_message_plugin as system_message_plugin,
)


ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.usefixtures("system_message_plugin")
def test_shipped_profiles_recompute_without_losing_provider_rules() -> None:
    from feature_system_message.system_message_feature import SystemMessageFeature

    config_path = (
        ROOT / "application/python/agent_terminal_app/default_config/config.json"
    )
    resolved, errors, _env = load_resolved_config(config_path, env={})
    assert not [error for error in errors if error.get("severity") != "warning"]
    base = build_agent_config(resolved, "claude-anthropic")
    history = [{"role": "user", "content": "Inspect the workspace."}]
    for model, extra, mode in (
        ("claude-opus-5-5", "Do build original games", "adaptive"),
        ("claude-haiku-5-5", "Ending your turn stops all work", "adaptive"),
        ("claude-sonnet-5-5", None, "adaptive"),
        ("claude-sonnet-4-5-20250929", None, "manual"),
        ("control-model", None, None),
    ):
        effective = resolve_request_config(base, {"model": model})
        feature = SystemMessageFeature()
        state = feature.init(effective, {})
        history, state = feature.initialize_request(history, state)
        rendered = state["request"]["messages"][0]["content"]
        assert history[0]["content"] == effective["system_message"]["template"]
        assert effective.get("anthropic_reasoning_mode") == mode
        assert ("Do build original games" in rendered) == (model == "claude-opus-5-5")
        assert ("Ending your turn stops all work" in rendered) == (
            model == "claude-haiku-5-5"
        )
        if extra:
            assert extra in rendered
        if model == "claude-sonnet-4-5-20250929":
            assert effective["anthropic_reasoning_budget_tokens"] == 1024
            assert "interleaved-thinking-2025-05-14" in effective["beta_headers"]
        description = effective["tool_schema_defaults"]["Bash"]["description"]
        assert ("IMPORTANT: Avoid" in description) == (model != "claude-opus-5-5")
        assert "{{" not in description and "# Git" in description
        assert "bash_cmd_guidance" not in effective


@pytest.mark.usefixtures("system_message_plugin", "claude_bash_plugin")
def test_model_and_independent_overrides_match_runtime_and_saved_templates() -> None:
    from claude_tools import ClaudeBashTool
    from feature_system_message.system_message_feature import SystemMessageFeature

    path = ROOT / "application/python/agent_terminal_app/default_config/config.json"
    resolved, errors, _ = load_resolved_config(path, env={})
    assert not [error for error in errors if error.get("severity") != "warning"]
    base = build_agent_config(resolved, "claude-anthropic")
    legacy = "{{INTRODUCTION}}\n{{TOOL_USAGE_PERMISSIVE_CD}}\n{{CONTEXT_MANAGEMENT}}"
    for model, persist, cd in product(
        (
            "claude-sonnet-5-5",
            "anthropic/claude-opus-5.5",
            "claude-haiku-5-5",
            "control",
        ),
        (True, False, None),
        (True, False),
    ):
        effective = resolve_request_config(
            base,
            {
                "model": model,
                "bash_cwd_persistence": persist,
                "bash_permissive_cd_guidance": cd,
                "shell_timeout_ms": 900,
                "shell_max_timeout_ms": 700,
                "max_output_chars": 42,
            },
        )
        tool = ClaudeBashTool().init(effective)
        assert tool["timeout_ms"] == 700
        assert tool["cwd_persistence"] == (persist is not False)
        policy = effective["tool_schema_defaults"]
        bash = policy["Bash"]["description"]
        assert "default 700, max 700" in bash and "42 characters" in bash
        assert all("{{" not in entry["description"] for entry in policy.values())
        feature = SystemMessageFeature()
        state = feature.init(effective, {})
        _, state = feature.initialize_request(
            [{"role": "system", "content": legacy}],
            state,
            context={"system_message_inspection": True},
        )
        text = state["request"]["messages"][0]["content"]
        for actual in (text, bash):
            assert ("does not persist" in actual) == (persist is False)
            assert ("use cd when" in actual) == cd
            assert ("IMPORTANT: Avoid" in actual) == ("opus" not in model)
            assert "{{" not in actual
