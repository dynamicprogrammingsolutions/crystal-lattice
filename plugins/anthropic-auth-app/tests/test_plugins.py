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
        "sync_auth_notification",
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


class _NotificationApp:
    def __init__(self) -> None:
        self.notifications: dict[str, dict] = {}

    def create_session_notification(self, session_id: str, payload: dict) -> dict:
        current = self.notifications.get(session_id)
        stored = {
            **payload,
            "id": current["id"] if current else f"notification-{session_id}",
            "status": "pending",
            "revision": int(current["revision"]) + 1 if current else 1,
        }
        self.notifications[session_id] = stored
        return stored

    def list_session_notifications(self, session_id: str) -> list[dict]:
        current = self.notifications.get(session_id)
        return [current] if current and current["status"] == "pending" else []

    def resolve_session_notification(
        self,
        session_id: str,
        notification_id: str,
        resolution: dict,
    ) -> dict:
        current = self.notifications[session_id]
        assert current["id"] == notification_id
        stored = {
            **current,
            "status": "resolved",
            "resolution": resolution,
            "revision": int(current["revision"]) + 1,
        }
        self.notifications[session_id] = stored
        return stored

    def list_session_summaries(self) -> list[dict]:
        return [{"session_id": session_id} for session_id in self.notifications]


def test_request_lifecycle_publishes_stable_direct_oauth_notification(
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
    app = _NotificationApp()
    context = {
        "lifecycle": "request_prepare",
        "session_id": "session-1",
        "config": {
            "provider": "anthropic",
            "auth_mode": "oauth",
            "base_url": "https://api.anthropic.com",
            "anthropic_oauth_credentials_path": str(tmp_path / "auth.json"),
        },
    }
    try:
        first = plugin.execute_action(app, "sync_auth_notification", {}, context, state)
        second = plugin.execute_action(
            app,
            "sync_auth_notification",
            {},
            {**context, "lifecycle": "request_error"},
            state,
        )

        assert first["notification_status"] == "published"
        assert second["notification_id"] == first["notification_id"]
        notification = app.notifications["session-1"]
        assert notification["revision"] == 2
        assert notification["display"]["actions"] == [
            {
                "kind": "invoke_ui_element",
                "id": "anthropic-auth-browser-login",
                "label": "Sign in in browser",
                "plugin": "anthropic_auth",
                "element_id": "anthropic_browser_login",
                "ui_type": "session_browser_auth",
            },
            {
                "kind": "run_action",
                "id": "anthropic-auth-logout",
                "label": "Log out",
                "plugin": "anthropic_auth",
                "action_id": "logout",
                "preserve_display": True,
            },
        ]
        assert "token" not in json.dumps(notification).lower()

        checked = plugin.execute_action(
            app,
            "check_status",
            {},
            {"session_id": "session-1"},
            state,
        )
        assert checked["auth_status"]["state"] == "logged_out"
        assert app.notifications["session-1"]["status"] == "pending"

        completed = plugin.execute_action(
            app,
            "sync_auth_notification",
            {},
            {**context, "lifecycle": "request_complete"},
            state,
        )
        assert completed["notification_status"] == "resolved"
        assert app.notifications["session-1"]["status"] == "resolved"
    finally:
        plugin.close(state)


@pytest.mark.parametrize(
    "config",
    [
        {
            "provider": "anthropic",
            "auth_mode": "api",
            "base_url": "https://api.anthropic.com",
        },
        {
            "provider": "anthropic",
            "auth_mode": "auto",
            "api_key": "fixture-api-key",
            "base_url": "https://api.anthropic.com",
        },
        {
            "provider": "anthropic",
            "auth_mode": "oauth",
            "base_url": "https://compatible.example.test",
        },
        {
            "provider": "openrouter",
            "auth_mode": "oauth",
            "base_url": "https://api.anthropic.com",
        },
    ],
)
def test_request_lifecycle_excludes_non_direct_oauth_configurations(
    tmp_path: Path,
    config: dict,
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
    app = _NotificationApp()
    try:
        result = plugin.execute_action(
            app,
            "sync_auth_notification",
            {},
            {
                "lifecycle": "request_error",
                "session_id": "session-1",
                "config": config,
            },
            state,
        )
        assert result["notification_status"] == "unchanged"
        assert app.notifications == {}
    finally:
        plugin.close(state)


@pytest.mark.parametrize(
    "credential_text",
    [
        None,
        "{not-json",
        json.dumps(
            {
                "schema_version": 1,
                "provider": "anthropic",
                "credential_type": "oauth",
                "access_token": "expired-access",
                "refresh_token": "expired-refresh",
                "token_type": "Bearer",
                "obtained_at": "2020-01-01T00:00:00Z",
                "expires_at": "2020-01-01T01:00:00Z",
                "revision": 1,
            }
        ),
    ],
    ids=["missing", "malformed", "expired"],
)
def test_auth_required_state_classifies_unusable_anthropic_credentials(
    tmp_path: Path,
    credential_text: str | None,
) -> None:
    path = tmp_path / "auth.json"
    if credential_text is not None:
        path.write_text(credential_text, encoding="utf-8")
    plugin = AnthropicAuthAppPlugin()
    state = plugin.init(
        {
            "application": {
                "anthropic_auth": {
                    "credentials_path": str(path),
                }
            }
        }
    )
    try:
        assert plugin._authentication_required(
            state,
            {
                "provider": "anthropic",
                "auth_mode": "oauth",
                "base_url": "https://api.anthropic.com",
                "anthropic_oauth_credentials_path": str(path),
            },
        )
    finally:
        plugin.close(state)


def test_auto_mode_environment_api_key_does_not_require_anthropic_oauth(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "environment-api-key")
    path = tmp_path / "missing.json"
    plugin = AnthropicAuthAppPlugin()
    state = plugin.init(
        {
            "application": {
                "anthropic_auth": {
                    "credentials_path": str(path),
                }
            }
        }
    )
    try:
        assert not plugin._authentication_required(
            state,
            {
                "provider": "anthropic",
                "auth_mode": "auto",
                "base_url": "https://api.anthropic.com",
                "anthropic_oauth_credentials_path": str(path),
            },
        )
    finally:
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
        slash_commands = {
            tuple(element["path"]): element["action_id"]
            for element in oauth_elements
            if element["ui_type"] == "slash_command"
        }
        assert slash_commands == {
            ("login", "anthropic"): "login_start",
            ("logout",): "logout",
        }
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
