"""The terminal hands the core a resolved request configuration for messages.

Appending a message makes the core build provider-native history and
prepare tool schemas through feature plugins. The plugins are given the
configuration the caller passes and expect request-time values:
``tool-schema-control`` rejects the unresolved ``$template``/``$variants``
descriptors of a base configuration. With the base configuration, five
default-config agents could not accept their first message at all; the
default configuration itself is covered by
``test_terminal_first_message_default_config_agents.py``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from agent_app.application_future import AgentApplication
from agent_app.events import InMemoryEventStore
from agent_core import AgentCore, MessageRole, Session
from agent_terminal_app.terminal_app import TerminalApplication


def _config(path: Path) -> Path:
    """An echo configuration whose Bash description is a template."""
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "echo": {
                        "provider": "echo_openai_like",
                        "model": "echo-test-1",
                    }
                },
                "plugins": ["plugins.echo_openai_like_provider.EchoOpenAILikeProvider"],
                "agents": {
                    "default": {
                        "provider": "echo",
                        "tool_schema_defaults": {
                            "Bash": {
                                "description": {
                                    "$template": "Use {{kind}} commands",
                                    "variables": {"kind": "shell"},
                                }
                            }
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    return path


@pytest.fixture
def handed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> list[dict[str, Any]]:
    """Configurations the terminal handed to the core, in call order."""
    seen: list[dict[str, Any]] = []
    original = AgentCore.add_message

    def spy(
        self: AgentCore,
        session: Session,
        role: MessageRole,
        content: str,
        metadata: dict[str, Any] | None,
        config: dict[str, Any],
        *args: Any,
        **kwargs: Any,
    ) -> Session:
        seen.append(config)
        return original(self, session, role, content, metadata, config, *args, **kwargs)

    monkeypatch.setattr(AgentCore, "add_message", spy)
    return seen


def _terminal(tmp_path: Path) -> tuple[TerminalApplication, AgentApplication]:
    config_path = _config(tmp_path / "config.json")
    app = AgentApplication(
        str(config_path), str(tmp_path / "sessions"), event_store=InMemoryEventStore()
    )
    return (
        TerminalApplication(
            config_path=str(config_path),
            session_root=str(tmp_path / "sessions"),
            agent_app=app,
        ),
        app,
    )


def test_first_appended_message_hands_over_the_resolved_config(
    tmp_path: Path, handed_over: list[dict[str, Any]]
) -> None:
    """The first message of a session is the one that builds native history."""
    term_app, app = _terminal(tmp_path)
    try:
        term_app.start_new_session(agent_id="default")
        term_app.append_user_message("list the files")
    finally:
        app.close()

    assert len(handed_over) == 1
    description = handed_over[0]["tool_schema_defaults"]["Bash"]["description"]
    assert description == "Use shell commands"


def test_added_message_hands_over_the_resolved_config(
    tmp_path: Path, handed_over: list[dict[str, Any]]
) -> None:
    term_app, app = _terminal(tmp_path)
    try:
        session = term_app.start_new_session(agent_id="default")
        role: MessageRole = "user"
        term_app.add_message(session.session_id, role=role, content="hello")
    finally:
        app.close()

    assert len(handed_over) == 1
    description = handed_over[0]["tool_schema_defaults"]["Bash"]["description"]
    assert description == "Use shell commands"
