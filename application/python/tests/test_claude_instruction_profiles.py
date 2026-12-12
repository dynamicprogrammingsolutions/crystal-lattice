from pathlib import Path

from agent_app.config import (
    build_agent_config,
    load_resolved_config,
    resolve_request_config,
)
from feature_system_message.system_message_feature import SystemMessageFeature


ROOT = Path(__file__).resolve().parents[3]


def test_shipped_profiles_recompute_without_losing_provider_rules() -> None:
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
        assert bool(effective["bash_cmd_guidance"]) == (model != "claude-opus-5-5")
    explicit = resolve_request_config(
        base, {"model": "claude-opus-5-5", "bash_cmd_guidance": "EXPLICIT"}
    )
    assert explicit["bash_cmd_guidance"] == "EXPLICIT"
