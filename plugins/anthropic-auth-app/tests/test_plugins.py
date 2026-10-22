from __future__ import annotations

import json
from pathlib import Path

import pytest

from anthropic_auth_app import (
    AnthropicAuthAppPlugin,
    AnthropicOAuthFeature,
    LoginLifecycle,
)


def test_descriptor_registers_application_and_feature_entries() -> None:
    descriptor_path = Path(__file__).resolve().parents[1] / "agent_plugin.json"
    descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))

    assert descriptor["entries"] == [
        "anthropic_auth_app.AnthropicAuthAppPlugin",
        "anthropic_auth_app.AnthropicOAuthFeature",
    ]
    assert descriptor["kinds"] == {
        "anthropic_auth_app.AnthropicAuthAppPlugin": "application",
        "anthropic_auth_app.AnthropicOAuthFeature": "features",
    }


def test_application_plugin_exposes_approved_actions_and_global_command(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    plugin = AnthropicAuthAppPlugin()

    state = plugin.init({})

    assert state["credentials_path"] == str(
        (tmp_path / "auth" / "anthropic-oauth.json").absolute()
    )
    assert isinstance(state["_lifecycle"], LoginLifecycle)
    assert [action["id"] for action in plugin.get_actions(state)] == [
        "login_start",
        "complete_login_callback",
        "complete_manual_login",
        "check_status",
        "cancel_login",
        "refresh",
        "logout",
    ]
    elements = plugin.get_ui_elements(state)
    assert [element["ui_type"] for element in elements] == ["cli_command"]
    command = elements[0]
    assert command["path"] == ["auth", "login", "anthropic"]
    assert command["foreground"]["continuation"]["secret"] is True
    with pytest.raises(KeyError, match="Unknown action_id"):
        plugin.execute_action(None, "login", {}, None, state)
    plugin.close(state)


def test_application_plugin_honors_configured_credentials_path(
    tmp_path: Path,
) -> None:
    configured = tmp_path / "custom.json"
    state = AnthropicAuthAppPlugin().init(
        {
            "application": {
                "anthropic_auth": {
                    "credentials_path": str(configured),
                }
            }
        }
    )

    assert state["credentials_path"] == str(configured.absolute())
    AnthropicAuthAppPlugin().close(state)


def test_session_ui_is_direct_anthropic_only_and_has_no_browser_auth_type(
    tmp_path: Path,
) -> None:
    plugin = AnthropicAuthAppPlugin()
    state = plugin.init(
        {
            "application": {
                "anthropic_auth": {
                    "credentials_path": str(tmp_path / "auth.json"),
                }
            }
        }
    )
    try:
        api_elements = plugin.get_ui_elements(
            state,
            {"provider": "anthropic", "auth_mode": "api"},
            {"tags": ["provider:anthropic"]},
        )
        assert [element["ui_type"] for element in api_elements] == ["cli_command"]

        oauth_elements = plugin.get_ui_elements(
            state,
            {"provider": "anthropic", "auth_mode": "oauth"},
            {"tags": ["provider:anthropic"]},
        )
        ui_types = [element["ui_type"] for element in oauth_elements]
        assert "slash_command" in ui_types
        assert "session_action" in ui_types
        assert "session_action_callback" in ui_types
        assert "session_browser_auth" not in ui_types
        callback = next(
            element
            for element in oauth_elements
            if element["ui_type"] == "session_action_callback"
        )
        assert callback["action_id"] == "complete_login_callback"
    finally:
        plugin.close(state)


def test_feature_is_noop_scaffolding_with_anthropic_tag(tmp_path: Path) -> None:
    feature = AnthropicOAuthFeature()
    path = tmp_path / "credential.json"
    config = {"anthropic_oauth_credentials_path": str(path)}
    state = {"config": config, "sentinel": object()}

    updated = feature.init(config, state)

    assert feature.required_tags() == ["provider:anthropic"]
    assert updated["sentinel"] is state["sentinel"]
    assert updated["_anthropic_oauth_foundation"] == {
        "credentials_path": str(path.absolute())
    }
    assert "anthropic_oauth_credentials_path" in feature.get_config_schema()
