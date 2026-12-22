"""A new session accepts its first message for every default-config agent.

Regression. The terminal handed the core the unresolved base configuration
when it appended a message. For the first message of a session the core
prepares tool schemas from that configuration, and the
``tool-schema-control`` feature rejects unresolved descriptors, so the
agents that use the ``claude_tool_schemas`` mixin (``claude-anthropic``,
``claude-openrouter``, ``deepseek-ollama``, ``glm-ollama``, ``zai``) failed
with ``tool_schema_defaults.Bash.description must be text`` before any
request was made.

No provider is contacted: model discovery is answered from an empty catalog.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fixtures.plugin_sources import (
    isolated_plugin_installs as isolated_plugin_installs,
)

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = (
    ROOT
    / "application"
    / "python"
    / "agent_terminal_app"
    / "default_config"
    / "config.json"
)

try:
    AGENT_IDS = sorted(json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))["agents"])
except (OSError, KeyError, ValueError):  # pragma: no cover - defensive at collection
    AGENT_IDS = []


@pytest.mark.integration
@pytest.mark.plugin_install
@pytest.mark.usefixtures("isolated_plugin_installs", "offline_model_discovery")
@pytest.mark.parametrize("agent_id", AGENT_IDS)
def test_first_message_is_accepted_for_default_config_agent(
    agent_id: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from agent_app.application_future import AgentApplication
    from agent_app.events import InMemoryEventStore
    from agent_terminal_app.terminal_app import TerminalApplication

    # The configuration references every provider key; only presence is
    # checked here and nothing is called.
    for name in (
        "OPENROUTER_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "TAVILY_API_KEY",
        "FIREWORKS_API_KEY",
        "ZAI_API_KEY",
    ):
        monkeypatch.setenv(name, "test-key")
    monkeypatch.setenv("CLOUD_ORCHESTRATOR_URL", "http://cloud-orchestrator.test")
    monkeypatch.setenv("CLOUD_ORCHESTRATOR_TOKEN", "test-cloud-token")
    monkeypatch.setenv("CONFIG_DIR", str(DEFAULT_CONFIG.parent.resolve()))
    monkeypatch.setenv(
        "CLOUD_RUNTIME_BUILD_CONTEXT", str(tmp_path / "cloud-runtime-context")
    )
    monkeypatch.setenv("BUILTIN_PLUGINS", str((ROOT / "plugins").resolve()))

    agent_app = AgentApplication(
        str(DEFAULT_CONFIG),
        str(tmp_path / "sessions"),
        event_store=InMemoryEventStore(),
    )
    try:
        assert agent_app.get_config_errors() == []
        term_app = TerminalApplication(
            config_path=str(DEFAULT_CONFIG),
            session_root=str(tmp_path / "sessions"),
            agent_app=agent_app,
        )
        session = term_app.start_new_session(agent_id=agent_id)
        term_app.append_user_message(f"ping {agent_id}")
    finally:
        agent_app.close()

    loaded = agent_app.load_session(session.session_id)
    assert loaded is not None
    # Some agents open with a system message; the appended one is last.
    last = loaded[2].messages[-1]
    assert last.role == "user" and last.content == f"ping {agent_id}"
