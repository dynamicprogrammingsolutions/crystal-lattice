from __future__ import annotations

import json
import runpy
import subprocess
from pathlib import Path

import pytest
from fixtures.plugin_sources import (
    isolated_plugin_installs as isolated_plugin_installs,
)
from fixtures.plugin_sources import (
    system_message_plugin as system_message_plugin,
)


ROOT = Path(__file__).resolve().parents[3]
HELPERS_ROOT = (
    ROOT
    / "application"
    / "python"
    / "agent_terminal_app"
    / "default_config"
    / "system_messages"
    / "helpers"
)


def test_claude_runtime_resolves_relative_working_directory(
    monkeypatch,
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "repo" / "workspace"
    workspace.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    namespace = runpy.run_path(
        str(HELPERS_ROOT / "claude_runtime.py"),
        init_globals={"CONFIG": {"working_directory": "repo/workspace"}},
    )

    assert namespace["cwd"] == str(workspace.resolve())
    assert isinstance(namespace["shell"], str)
    assert namespace["shell"]


def test_claude_environment_helper_renders_effective_working_directory(
    monkeypatch,
    tmp_path: Path,
) -> None:
    repo_root = tmp_path / "repo"
    workspace = repo_root / "workspace"
    workspace.mkdir(parents=True)

    subprocess.run(
        ["git", "init"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )

    monkeypatch.chdir(tmp_path)

    runtime_ns = runpy.run_path(
        str(HELPERS_ROOT / "claude_runtime.py"),
        init_globals={
            "CONFIG": {
                "working_directory": "repo/workspace",
                "model": "anthropic/claude-haiku-4.5",
            }
        },
    )
    environment_ns = runpy.run_path(
        str(HELPERS_ROOT / "render_claude_environment_section.py"),
        init_globals=runtime_ns,
    )

    environment_text = str(environment_ns["SYSTEM_MESSAGE_VALUE"])

    assert "# Environment" in environment_text
    assert f" - Primary working directory: {workspace.resolve()}" in environment_text
    assert " - Is a git repository: true" in environment_text
    assert " - Platform:" in environment_text
    assert " - Shell:" in environment_text
    assert " - OS Version:" in environment_text
    assert (
        " - You are powered by the model anthropic/claude-haiku-4.5."
        in environment_text
    )


@pytest.mark.integration
@pytest.mark.plugin_install
@pytest.mark.usefixtures("offline_model_discovery")
@pytest.mark.usefixtures("isolated_plugin_installs", "system_message_plugin")
def test_default_config_claude_system_message_renders_sections_tasks_and_agents(
    monkeypatch,
    tmp_path: Path,
    request: pytest.FixtureRequest,
) -> None:
    from agent_app.application_future import AgentApplication
    from agent_app.events import InMemoryEventStore
    from feature_system_message.system_message_feature import SystemMessageFeature

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "AGENTS.md").write_text(
        "Workspace agent instructions.\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(workspace)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("TAVILY_API_KEY", "test-tavily-key")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-fireworks-key")
    monkeypatch.setenv("ZAI_API_KEY", "test-zai-key")
    monkeypatch.setenv("CLOUD_ORCHESTRATOR_URL", "http://cloud-orchestrator.test")
    monkeypatch.setenv("CLOUD_ORCHESTRATOR_TOKEN", "test-cloud-token")

    config_path = (
        ROOT
        / "application"
        / "python"
        / "agent_terminal_app"
        / "default_config"
        / "config.json"
    )
    monkeypatch.setenv("CONFIG_DIR", str(config_path.parent.resolve()))
    monkeypatch.setenv(
        "CLOUD_RUNTIME_BUILD_CONTEXT", str(tmp_path / "cloud-runtime-context")
    )
    monkeypatch.setenv("BUILTIN_PLUGINS", str((ROOT / "plugins").resolve()))

    app = AgentApplication(
        str(config_path),
        str(tmp_path / "sessions"),
        event_store=InMemoryEventStore(),
    )
    request.addfinalizer(app.close)
    assert app.get_config_errors() == []

    _core, base_config, _session = app.create_session("claude-openrouter")
    base_config = {**base_config, "include_tasks": True}

    feature = SystemMessageFeature()
    state = feature.init(app.resolve_effective_config(base_config, _session), {})
    native, _new_state = feature.initialize_request(
        [{"role": "user", "content": "Inspect the repo."}],
        state,
    )

    compiled = native[0]["_metadata"]["compiled_content"]

    assert native[0]["role"] == "system"
    assert "# Harness" in compiled
    assert "# Using your tools" in compiled
    assert "# Environment" in compiled
    assert "# Context management" in compiled
    assert "Primary working directory:" in compiled
    assert "When a file-oriented tool requires an absolute path" in compiled
    assert (
        "Task files are standalone handoffs for agents without the current "
        "conversation." in compiled
    )
    assert "# Contextual Instructions (AGENTS.md)" in compiled
    assert "Workspace agent instructions." in compiled


@pytest.mark.integration
@pytest.mark.plugin_install
@pytest.mark.usefixtures("offline_model_discovery")
@pytest.mark.usefixtures("isolated_plugin_installs")
def test_default_config_claude_agent_uses_claude_tools(
    monkeypatch,
    tmp_path: Path,
    request: pytest.FixtureRequest,
) -> None:
    from agent_app.application_future import AgentApplication
    from agent_app.events import InMemoryEventStore

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.chdir(workspace)

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("TAVILY_API_KEY", "test-tavily-key")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-fireworks-key")
    monkeypatch.setenv("ZAI_API_KEY", "test-zai-key")
    monkeypatch.setenv("CLOUD_ORCHESTRATOR_URL", "http://cloud-orchestrator.test")
    monkeypatch.setenv("CLOUD_ORCHESTRATOR_TOKEN", "test-cloud-token")

    config_path = (
        ROOT
        / "application"
        / "python"
        / "agent_terminal_app"
        / "default_config"
        / "config.json"
    )
    monkeypatch.setenv("CONFIG_DIR", str(config_path.parent.resolve()))
    monkeypatch.setenv(
        "CLOUD_RUNTIME_BUILD_CONTEXT", str(tmp_path / "cloud-runtime-context")
    )

    app = AgentApplication(
        str(config_path),
        str(tmp_path / "sessions"),
        event_store=InMemoryEventStore(),
    )
    request.addfinalizer(app.close)
    assert app.get_config_errors() == []

    expected_agents = {
        "claude-openrouter": {
            "provider": "openrouter",
            "model": "anthropic/claude-haiku-4.5",
        },
        "claude-anthropic": {
            "provider": "anthropic",
            "model": "claude-sonnet-5",
        },
    }
    for agent_id, expected in expected_agents.items():
        _core, base_config, _session = app.create_session(agent_id)

        assert base_config["provider"] == expected["provider"]
        assert base_config["model"] == expected["model"]
        assert base_config["claude_read_images_enabled"] is True
        assert base_config["mcp_enabled"] is False
        assert base_config["mcp_reuse_runtime"] is True
        assert base_config["mcp_fail_on_startup_error"] is False
        assert "filesystem" in base_config["mcp_servers"]
        if agent_id == "claude-openrouter":
            assert base_config["gemini_api_key"] == "test-gemini-key"
            assert base_config["tavily_api_key"] == "test-tavily-key"
            assert base_config["web_search_enabled"] is True
            assert base_config["web_search_provider"] == "gemini_api"
        else:
            assert "gemini_api_key" not in base_config
            assert "tavily_api_key" not in base_config
            assert "web_search_enabled" not in base_config
            assert "web_search_provider" not in base_config

        plugin_ids = {
            entry["id"]
            for entry in app.list_plugins_for_agent(agent_id)
            if entry["kind"] == "tools"
        }
        assert "claude_read_tool" in plugin_ids
        assert "claude_write_tool" in plugin_ids
        assert "claude_edit_tool" in plugin_ids
        assert "claude_glob_tool" in plugin_ids
        assert "claude_grep_tool" in plugin_ids
        assert "claude_bash_tool" in plugin_ids
        assert "claude_task_stop_tool" in plugin_ids
        assert "claude_web_fetch_tool" in plugin_ids
        assert "claude_web_search_tool" in plugin_ids
        assert "claude_mcp_tool" in plugin_ids
        assert "shell" not in plugin_ids

        enabled_ids = app.get_agent_plugins(agent_id)
        if agent_id == "claude-openrouter":
            assert enabled_ids is None or (
                "claude_web_fetch_tool" in enabled_ids
                and "claude_web_search_tool" in enabled_ids
            )
        else:
            assert enabled_ids is not None
            assert "claude_web_fetch_tool" not in enabled_ids
            assert "claude_web_search_tool" not in enabled_ids

    for agent_id in ("glm-ollama", "deepseek-ollama", "zai"):
        _core, base_config, _session = app.create_session(agent_id)
        assert base_config.get("claude_read_images_enabled") is not True
        enabled_ids = app.get_agent_plugins(agent_id)
        assert enabled_ids is None or (
            "claude_web_fetch_tool" in enabled_ids
            and "claude_web_search_tool" in enabled_ids
        )

    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert "claude" not in config["agents"]
    for agent_id in (
        "claude-openrouter",
        "claude-anthropic",
    ):
        claude_agent = config["agents"][agent_id]
        assert "claude_mcp_defaults" in claude_agent["mixin_refs"]
        assert claude_agent["plugins"] == ["path:${env:BUILTIN_PLUGINS}/claude-tools"]
        assert "claude_tool_schemas" in claude_agent["mixin_refs"]
    assert "tool_schema_defaults" not in config["mixins"]["claude_system_message"]
    assert "system_message" not in config["mixins"]["claude_tool_schemas"]


def test_default_config_claude_system_message_uses_stable_outer_template() -> None:
    from agent_app.config import build_agent_config, load_resolved_config, resolve_request_config

    path = ROOT / "application/python/agent_terminal_app/default_config/config.json"
    loaded, errors, _ = load_resolved_config(path, env={})
    assert not [e for e in errors if e.get("severity") != "warning"]
    base = build_agent_config(loaded, "claude-openrouter")
    for model in ("claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"):
        message = resolve_request_config(base, {"model": model})["system_message"]
        assert message["template"] == base["system_message"]["template"]
        assert "{{CLAUDE_INSTRUCTIONS}}" in message["template"]
        text = message["variables"]["CLAUDE_INSTRUCTIONS"]
        assert "# Using your tools" in text and "# Harness" in text
        assert "{{" not in text
        assert ("IMPORTANT: Avoid" in text) == (model != "claude-opus-5-5")


def _resolve_default_config_with_env(monkeypatch, config_path: Path):
    from agent_app.config import (
        build_config_resolution_env,
        load_raw_config,
        resolve_placeholders,
    )

    for key in (
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "TAVILY_API_KEY",
        "OPENAI_API_KEY",
        "FIREWORKS_API_KEY",
        "ZAI_API_KEY",
        "CLOUD_ORCHESTRATOR_URL",
        "CLOUD_ORCHESTRATOR_TOKEN",
    ):
        monkeypatch.setenv(key, "test")
    monkeypatch.setenv("CONFIG_DIR", str(config_path.parent.resolve()))
    monkeypatch.setenv("BUILTIN_PLUGINS", str((ROOT / "plugins").resolve()))

    raw = load_raw_config(config_path)
    resolved_placeholders, _errors = resolve_placeholders(
        raw, env=build_config_resolution_env(config_path)
    )
    return resolved_placeholders


def test_default_config_claude_bash_presets_resolve_coherent_combinations(
    monkeypatch,
) -> None:
    """The two independent Bash options select text inside complete model files."""
    from agent_app.config import build_agent_config, resolve_config_mixins, resolve_request_config

    config_path = (
        ROOT
        / "application"
        / "python"
        / "agent_terminal_app"
        / "default_config"
        / "config.json"
    )
    resolved_placeholders = _resolve_default_config_with_env(monkeypatch, config_path)

    expected_presets = {
        "claude_bash_upstream_parity": (True, False, False),
        "claude_bash_permissive": (True, False, True),
        "claude_bash_permissive_visible": (True, True, True),
        "claude_bash_permissive_no_persistence": (False, False, True),
    }
    for preset_name, (persistence, include, permissive) in expected_presets.items():
        probe_config = dict(resolved_placeholders)
        probe_config["agents"] = {
            **resolved_placeholders["agents"],
            "__preset_probe__": {
                "provider": "openrouter",
                "mixin_refs": ["claude_system_message", "claude_tool_schemas", preset_name],
            },
        }
        resolved, errors = resolve_config_mixins(probe_config)
        assert errors == []

        agent_config = build_agent_config(resolved, "__preset_probe__")
        assert agent_config["bash_cwd_persistence"] == persistence
        assert agent_config["bash_include_cwd_in_result"] == include
        assert agent_config["bash_permissive_cd_guidance"] == permissive
        effective = resolve_request_config(agent_config, None)
        assert effective["system_message_enabled"] is True
        assert "{{CLAUDE_INSTRUCTIONS}}" in effective["system_message"]["template"]
        for text in (effective["system_message"]["variables"]["CLAUDE_INSTRUCTIONS"],
                     effective["tool_schema_defaults"]["Bash"]["description"]):
            assert ("does not persist" in text) == (not persistence)
            assert ("use cd when" in text) == permissive

    resolved, errors = resolve_config_mixins(resolved_placeholders)
    assert not errors
    for agent_id in ("claude-openrouter", "claude-anthropic", "glm-ollama", "deepseek-ollama", "zai"):
        effective = resolve_request_config(build_agent_config(resolved, agent_id), None)
        assert effective["system_message_enabled"] is True
        instructions = effective["system_message"]["variables"]["CLAUDE_INSTRUCTIONS"]
        assert ("does not persist" in instructions) == (not effective["bash_cwd_persistence"])
        assert set(effective["tool_schema_defaults"]) == {"Bash"}
        assert set(effective["tool_schema_defaults"]["Bash"]) == {"description"}
        assert "tool_schema_overrides" not in effective


@pytest.mark.integration
@pytest.mark.plugin_install
@pytest.mark.usefixtures("isolated_plugin_installs", "system_message_plugin")
def test_claude_bash_preset_applies_to_agent_and_renders_system_message(
    monkeypatch,
    tmp_path: Path,
    request: pytest.FixtureRequest,
) -> None:
    """Listing a preset after both Claude instruction mixins in an
    agent's ``mixin_refs`` yields the preset's Bash tool configuration keys
    and renders the preset's tool-usage section end to end."""
    from agent_app.application_future import AgentApplication
    from agent_app.events import InMemoryEventStore
    from feature_system_message.system_message_feature import SystemMessageFeature

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.chdir(workspace)

    config_path = (
        ROOT
        / "application"
        / "python"
        / "agent_terminal_app"
        / "default_config"
        / "config.json"
    )
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["agents"]["glm-ollama"]["mixin_refs"] = [
        "claude_system_message",
        "claude_tool_schemas",
        "claude_bash_permissive_no_persistence",
        "claude_mcp_defaults",
    ]
    preset_config_path = tmp_path / "config.json"
    preset_config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    _resolved_placeholders = _resolve_default_config_with_env(monkeypatch, config_path)
    monkeypatch.setenv(
        "CLOUD_RUNTIME_BUILD_CONTEXT", str(tmp_path / "cloud-runtime-context")
    )

    app = AgentApplication(
        str(preset_config_path),
        str(tmp_path / "sessions"),
        event_store=InMemoryEventStore(),
    )
    request.addfinalizer(app.close)
    assert app.get_config_errors() == []

    _core, base_config, _session = app.create_session("glm-ollama")
    assert base_config["bash_cwd_persistence"] is False
    assert base_config["bash_include_cwd_in_result"] is False
    assert base_config["bash_permissive_cd_guidance"] is True

    feature = SystemMessageFeature()
    state = feature.init(app.resolve_effective_config(base_config, _session), {})
    native, _new_state = feature.initialize_request(
        [{"role": "user", "content": "Inspect the repo."}],
        state,
    )
    compiled = native[0]["_metadata"]["compiled_content"]
    assert "# Using your tools" in compiled
    assert (
        "The working directory does not persist between commands; chain "
        "`cd dir && cmd` in a single Bash call"
    ) in compiled
    assert "persists between commands, so `cd` alone" not in compiled
