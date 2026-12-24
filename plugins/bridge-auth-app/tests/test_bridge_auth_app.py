from __future__ import annotations

import json
import os
from threading import Event
import time

import pytest
from pathlib import Path

from agent_terminal_app.bridge_auth_registry import get_access_token
from bridge_auth_app import BridgeAuthAppPlugin


class _Response:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code
        self.content = json.dumps(payload).encode()

    def json(self) -> dict:
        return self._payload


def _config(tmp_path: Path) -> dict:
    return {
        "application": {
            "bridge_url": "wss://bridge.example/ws/websocket",
            "bridge_auth": {
                "credentials_path": str(tmp_path / "bridge-oauth.json"),
            },
        }
    }


@pytest.mark.parametrize("complete_link", [True, False])
def test_device_login_persists_credentials_and_supplies_bridge_token(
    tmp_path: Path,
    monkeypatch,
    complete_link,
) -> None:
    ca_bundle = str(tmp_path / "private-lan-ca.pem")
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", ca_bundle)

    approved = Event()

    def request(method: str, url: str, **kwargs):
        assert kwargs["verify"] == ca_bundle
        _ = kwargs
        if url == "https://bridge.example/bridge/v1/authentication":
            return _Response(
                {
                    "version": 1,
                    "authentication": {
                        "mode": "oidc",
                        "issuer": "https://auth.example/application/o/bridge/",
                        "client_id": "public-client",
                        "scopes": ["openid", "offline_access"],
                    },
                    "pairing": {"mode": "disabled"},
                }
            )
        if url.endswith("/.well-known/openid-configuration"):
            return _Response(
                {
                    "device_authorization_endpoint": "https://auth.example/device",
                    "authorization_endpoint": "https://auth.example/authorize",
                    "token_endpoint": "https://auth.example/token",
                }
            )
        if method == "POST" and url == "https://auth.example/device":
            return _Response(
                {
                    "device_code": "private-device-code",
                    "user_code": "ABCD-EFGH",
                    "verification_uri": "https://auth.example/activate",
                    **(
                        {
                            "verification_uri_complete": "https://auth.example/activate?code=ABCD"
                        }
                        if complete_link
                        else {}
                    ),
                    "expires_in": 600,
                    "interval": 1,
                }
            )
        if method == "POST" and url == "https://auth.example/token":
            assert kwargs["data"]["grant_type"] == "refresh_token"
            return _Response(
                {
                    "access_token": "refreshed-access",
                    "refresh_token": "refresh-token-2",
                    "expires_in": 600,
                    "token_type": "Bearer",
                }
            )
        raise AssertionError(f"unexpected request {method} {url}")

    def post(url: str, **kwargs):
        assert url == "https://auth.example/token"
        assert kwargs["data"]["device_code"] == "private-device-code"
        if not approved.is_set():
            return _Response({"error": "authorization_pending"}, 400)
        return _Response(
            {
                "access_token": "access-token",
                "refresh_token": "refresh-token",
                "expires_in": 600,
                "token_type": "Bearer",
            }
        )

    monkeypatch.setattr("bridge_auth_app.requests.request", request)
    monkeypatch.setattr("bridge_auth_app.requests.post", post)

    plugin = BridgeAuthAppPlugin()
    state = plugin.init(_config(tmp_path))
    try:
        started = plugin.execute_action(None, "login_start", {}, None, state)
        assert started["auth_status"]["state"] == "pending"
        assert started["auth_status"]["user_code"] == "ABCD-EFGH"
        assert ("Copy code" in json.dumps(started["display"])) == (not complete_link)
        assert "private-device-code" not in json.dumps(started)

        approved.set()
        deadline = time.monotonic() + 5
        while (
            not (tmp_path / "bridge-oauth.json").exists()
            and time.monotonic() < deadline
        ):
            time.sleep(0.05)
        assert (
            tmp_path / "bridge-oauth.json"
        ).exists(), "Browser approval required a status action"
        completed = plugin.execute_action(
            None,
            "check_status",
            {"login_id": started["auth_status"]["login_id"]},
            None,
            state,
        )
        assert completed["auth_status"]["state"] == "authenticated"
        assert get_access_token() == "access-token"

        credential_path = tmp_path / "bridge-oauth.json"
        saved = json.loads(credential_path.read_text(encoding="utf-8"))
        assert saved["refresh_token"] == "refresh-token"
        if os.name != "nt":
            assert credential_path.stat().st_mode & 0o777 == 0o600

        refreshed = plugin.execute_action(None, "refresh", {}, None, state)
        assert refreshed["auth_status"]["state"] == "authenticated"
        assert get_access_token() == "refreshed-access"

        logged_out = plugin.execute_action(None, "logout", {}, None, state)
        assert logged_out["auth_status"]["state"] == "logged_out"
        assert get_access_token() is None
        assert not credential_path.exists()
    finally:
        plugin.close(state)


def test_login_actions_are_disabled_without_a_configured_bridge(tmp_path: Path) -> None:
    plugin = BridgeAuthAppPlugin()
    state = plugin.init(
        {
            "application": {
                "bridge_auth": {"credentials_path": str(tmp_path / "auth.json")}
            }
        }
    )
    try:
        elements = plugin.get_ui_elements(state)
        login_elements = [
            item
            for item in elements
            if item.get("action_id") == "login_start"
            or item["ui_type"] == "application_browser_auth"
        ]
        assert login_elements
        assert all(item["disabled"] is True for item in login_elements)
    finally:
        plugin.close(state)


def test_bridge_command_uses_provider_consent_without_app_continuation(tmp_path):
    from agent_app.command_ui import normalize_command_element

    plugin = BridgeAuthAppPlugin()
    state = plugin.init(_config(tmp_path))
    try:
        raw = next(
            item
            for item in plugin.get_ui_elements(state)
            if item["ui_type"] == "cli_command"
        )
        command = normalize_command_element(
            {**raw, "plugin": plugin.name, "action_owner": "application"}
        )
        assert not command["foreground"].get("continuation")
        assert command["foreground"]["pending_states"] == ["pending"]
    finally:
        plugin.close(state)


def test_both_commands_print_json_lines_for_a_program(tmp_path) -> None:
    plugin = BridgeAuthAppPlugin()
    state = plugin.init(_config(tmp_path))
    try:
        commands = {
            tuple(item["path"]): item
            for item in plugin.get_ui_elements(state)
            if item.get("ui_type") == "cli_command"
        }
        assert set(commands) == {
            ("auth", "login", "bridge"),
            ("auth", "status", "bridge"),
        }
        assert all(item["json_output"] is True for item in commands.values())
        status = commands[("auth", "status", "bridge")]
        assert status["action_id"] == "check_status"
        assert "foreground" not in status
    finally:
        plugin.close(state)


def test_the_sign_in_is_stored_next_to_the_loaded_configuration(
    tmp_path: Path, monkeypatch
) -> None:
    """Where a server looks for the sign-in decides who shares it.

    Next to the user's configuration, every workspace on that configuration
    shares one sign-in; next to a workspace's own configuration, only that
    workspace does.
    """
    config_dir = tmp_path / "user" / ".crystal"
    config_dir.mkdir(parents=True)
    monkeypatch.setenv("CONFIG_DIR", str(config_dir))
    plugin = BridgeAuthAppPlugin()
    try:
        state = plugin.init(
            {"application": {"bridge_url": "wss://bridge.example/ws/websocket"}}
        )
        assert (
            Path(state["_store"].path)
            == (config_dir / "auth" / "bridge-oauth.json").absolute()
        )
        state["_store"].write({"version": 1, "access_token": "a", "refresh_token": "r"})
        assert (config_dir / "auth" / "bridge-oauth.json").is_file()
    finally:
        plugin.close(state)

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.delenv("CONFIG_DIR")
    monkeypatch.chdir(workspace)
    plugin = BridgeAuthAppPlugin()
    state = plugin.init(
        {"application": {"bridge_url": "wss://bridge.example/ws/websocket"}}
    )
    try:
        assert (
            Path(state["_store"].path)
            == (workspace / "auth" / "bridge-oauth.json").absolute()
        )
    finally:
        plugin.close(state)
