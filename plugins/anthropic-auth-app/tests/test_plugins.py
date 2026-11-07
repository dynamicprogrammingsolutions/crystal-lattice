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
    login_start = plugin.get_actions(state)[0]
    assert login_start["inputs"]["redirect_uri"] == {
        "type": "string",
        "required": False,
    }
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


def test_session_ui_is_direct_anthropic_only_and_declares_browser_auth(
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
        assert "session_browser_auth" in ui_types
        visible_login_elements = [
            element
            for element in oauth_elements
            if element["ui_type"] in {"session_action", "session_browser_auth"}
            and (
                element.get("action_id") == "login_start"
                or element["ui_type"] == "session_browser_auth"
            )
        ]
        assert [element["id"] for element in visible_login_elements] == [
            "anthropic_browser_login"
        ]
        callback = next(
            element
            for element in oauth_elements
            if element["ui_type"] == "session_action_callback"
        )
        assert callback["action_id"] == "complete_login_callback"
        browser = next(
            element
            for element in oauth_elements
            if element["ui_type"] == "session_browser_auth"
        )
        assert browser == {
            "ui_type": "session_browser_auth",
            "id": "anthropic_browser_login",
            "label": "Sign in to Anthropic in browser",
            "icon": "log-in",
            "order": 4,
            "start": {
                "action_id": "login_start",
                "fixed_params": {"method": "browser"},
                "result_condition": {
                    "path": "auth_status.method",
                    "eq": "browser",
                },
            },
            "authorization_url_path": "authorization_url",
            "foreground": plugin._foreground_contract(),
            "callback": {
                "plugin": "anthropic_auth",
                "element_id": "anthropic_oauth_callback",
            },
            "loopback_receiver": {
                "owner": "ui",
                "bind_host": "127.0.0.1",
                "advertised_host": "localhost",
                "ports": [53692],
                "path": "/callback",
                "bind_before_start": True,
                "redirect_uri_param": "redirect_uri",
                "one_shot": True,
            },
            "presentation": {
                "ios": {
                    "kind": "as_web_authentication_session",
                    "prefers_ephemeral": False,
                },
                "android": {
                    "kind": "custom_tabs",
                },
                "macos": {
                    "kind": "default_system_browser",
                },
            },
        }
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
