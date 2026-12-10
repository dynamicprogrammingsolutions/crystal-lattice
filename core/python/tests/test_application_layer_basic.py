"""Basic tests for the future application layer wrapper around AgentCore.

These tests exercise :mod:`agent_app.application_future` instead of the
original, dict-based application layer. They use the typed
``create_session`` helper and the ``send_request`` event
iterator.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_app.application_future import AgentApplication
from agent_core import AgentCore
from tests.fixtures import model_required_provider
from .dummy_provider import DummyProvider  # noqa: F401  (imported for side effects)


def _make_config(tmp_path: Path) -> Path:
    cfg = {
        "providers": {"dummy": {"provider": "dummy_provider", "model": "test-model"}},
        "plugins": [
            "tests.dummy_provider.DummyProvider",
        ],
        "agents": {
            "default": {"provider": "dummy"},
        },
    }
    path = tmp_path / "config.json"
    path.write_text(__import__("json").dumps(cfg), encoding="utf-8")
    return path


def test_create_session_and_persist(tmp_path: Path) -> None:
    config_path = _make_config(tmp_path)
    session_root = tmp_path / "sessions"

    app = AgentApplication(str(config_path), str(session_root), core_factory=AgentCore)

    core, base_config, session = app.create_session("default")
    session_id = session.session_id

    # Session file should exist on disk
    path = session_root / f"{session_id}.json"
    assert path.exists()


def test_create_session_applies_request_overrides_without_storing_them(
    tmp_path: Path,
) -> None:
    # The agent has no model of its own: every run supplies it as a request
    # override, and the session a run creates must be built with it.
    cfg = {
        "providers": {"strict": {"provider": "model_required_fixture"}},
        "plugins": ["tests.fixtures.model_required_provider.ModelRequiredProvider"],
        "agents": {"default": {"provider": "strict"}},
    }
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(cfg), encoding="utf-8")
    app = AgentApplication(
        str(config_path), str(tmp_path / "sessions"), core_factory=AgentCore
    )
    model_required_provider.INIT_CONFIGS.clear()

    with pytest.raises(ValueError, match="model is required"):
        app.create_session("default")

    core, base_config, session = app.create_session(
        "default", overrides={"model": "from-override"}
    )
    assert "model" not in base_config  # the base config is unchanged
    assert core is not None
    assert [config["model"] for config in model_required_provider.INIT_CONFIGS] == [
        "from-override",
        "from-override",
    ]
    assert "model" not in (session.metadata.get("overrides") or {})
    stored = json.loads(
        (tmp_path / "sessions" / f"{session.session_id}.json").read_text(
            encoding="utf-8"
        )
    )
    assert "model" not in (stored["metadata"].get("overrides") or {})

    _core, _base, ephemeral = app.create_session_ephemeral(
        "default", overrides={"model": "ephemeral-model"}
    )
    assert model_required_provider.INIT_CONFIGS[-1]["model"] == "ephemeral-model"
    assert (
        ephemeral.metadata.get("overrides") is None
        or "model" not in ephemeral.metadata["overrides"]
    )


def test_add_message_updates_session(tmp_path: Path) -> None:
    config_path = _make_config(tmp_path)
    session_root = tmp_path / "sessions"

    app = AgentApplication(str(config_path), str(session_root), core_factory=AgentCore)

    core, base_config, session = app.create_session("default")

    # Add a user message via the core-first API.
    new_session = core.add_message(session, "user", "Hello")
    app.save_session(new_session)

    as_dict = new_session.to_dict()
    assert len(as_dict["messages"]) == 1
    assert as_dict["messages"][0]["role"] == "user"
    assert as_dict["messages"][0]["content"] == "Hello"


def test_disabled_agents_are_not_available_or_forwarded_to_runtime_config(
    tmp_path: Path,
) -> None:
    config_path = _make_config(tmp_path)
    config = __import__("json").loads(config_path.read_text(encoding="utf-8"))
    config["agents"] = {
        "enabled": {"provider": "dummy", "enabled": "${env:ENABLED_AGENT}"},
        "disabled": {"provider": "dummy", "enabled": "${env:DISABLED_AGENT}"},
    }
    config_path.write_text(__import__("json").dumps(config), encoding="utf-8")

    app = AgentApplication(
        str(config_path),
        str(tmp_path / "sessions"),
        core_factory=AgentCore,
        config_env={
            "ENABLED_AGENT": "true",
            "DISABLED_AGENT": "false",
        },
    )

    assert app.list_agents() == ["enabled"]
    _core, base_config, _session = app.create_session("enabled")
    assert "enabled" not in base_config


def test_send_request_non_streaming(tmp_path: Path) -> None:
    config_path = _make_config(tmp_path)
    session_root = tmp_path / "sessions"

    app = AgentApplication(str(config_path), str(session_root), core_factory=AgentCore)

    core, base_config, session = app.create_session("default")
    session = core.add_message(session, "user", "Hi")
    app.save_session(session)

    final_messages: list[dict] = []

    # Use the new core-first event iterator instead of the legacy
    # dict-based send_request API.
    for ev in app.send_request(
        core, session, base_config, overrides=None, stream=False
    ):
        if ev.get("type") == "final":
            final_messages = list(ev.get("messages") or [])

    assert final_messages, "expected at least one final message"
    last = final_messages[-1]
    assert last["role"] == "assistant"
    assert "Echo: Hi" in last.get("content", "")
