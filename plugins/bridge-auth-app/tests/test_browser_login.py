import base64
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from bridge_auth_app import BridgeAuthAppPlugin, _utcnow


@pytest.fixture
def login(tmp_path, monkeypatch):
    plugin = BridgeAuthAppPlugin()
    state = plugin.init(
        {
            "application": {
                "bridge_url": "https://bridge.example",
                "bridge_auth": {"credentials_path": str(tmp_path / "grant")},
            }
        }
    )
    issuer = "https://auth.example/application/o/bridge/"
    monkeypatch.setattr(
        plugin,
        "_discovery",
        lambda _: (
            issuer,
            "bridge-client",
            "openid offline_access",
            {
                "issuer": issuer,
                "authorization_endpoint": "https://auth.example/authorize",
                "token_endpoint": "https://auth.example/token",
            },
        ),
    )

    def action(name, **params):
        return plugin.execute_action(None, name, params, None, state)

    yield action, state, plugin
    plugin.close(state)


def start(action):
    redirect = "http://localhost:1457/auth/callback"
    response = action("browser_login_start", redirect_uri=redirect)
    query = parse_qs(urlsplit(response["authorization_url"]).query)
    assert query["redirect_uri"] == [redirect]
    assert query["code_challenge_method"] == ["S256"]
    return (
        response["auth_status"]["login_id"],
        query,
        redirect + "?" + urlencode({"state": query["state"][0], "code": "approved"}),
    )


def test_exact_browser_callback_and_single_redemption(login, monkeypatch):
    action, state, plugin = login
    with pytest.raises(ValueError):
        action("browser_login_start", redirect_uri="https://invalid.example/callback")
    login_id, query, callback = start(action)
    for wrong_callback in (
        callback.replace(":1457/", ":1455/"),
        callback + "&state=second",
        callback + "&code=second",
        callback + "#fragment",
        callback.replace(query["state"][0], "wrong"),
    ):
        with pytest.raises(ValueError):
            action(
                "browser_login_callback", login_id=login_id, redirect_url=wrong_callback
            )
    with pytest.raises(ValueError):
        action(
            "browser_login_callback", login_id="other-attempt", redirect_url=callback
        )

    def exchange(method, url, *, data):
        assert (method, url) == ("POST", "https://auth.example/token")
        digest = hashlib.sha256(data["code_verifier"].encode()).digest()
        assert (
            base64.urlsafe_b64encode(digest).decode().rstrip("=")
            == query["code_challenge"][0]
        )
        return {"access_token": "test-access", "refresh_token": "test-refresh"}

    monkeypatch.setattr("bridge_auth_app._request_json", exchange)
    assert "authorization_url" not in action("check_status", login_id=login_id)
    result = action("browser_login_callback", login_id=login_id, redirect_url=callback)
    assert result["auth_status"]["state"] == "authenticated"
    assert "test-refresh" not in json.dumps(result)
    assert state["_store"].read()["refresh_token"] == "test-refresh"
    with pytest.raises(ValueError):
        action("browser_login_callback", login_id=login_id, redirect_url=callback)


@pytest.mark.parametrize(
    "operation", ["logout", "cancel_login", "replacement", "expiry", "shutdown"]
)
def test_retired_browser_attempt_cannot_write_after_exchange(
    login, monkeypatch, operation
):
    action, state, plugin = login
    login_id, _, callback = start(action)
    requested, release = Event(), Event()

    def exchange(*args, **kwargs):
        requested.set()
        assert release.wait(5)
        return {"access_token": "late", "refresh_token": "late-refresh"}

    monkeypatch.setattr("bridge_auth_app._request_json", exchange)
    with ThreadPoolExecutor(max_workers=1) as pool:
        response = pool.submit(
            action, "browser_login_callback", login_id=login_id, redirect_url=callback
        )
        assert requested.wait(5)
        try:
            if operation == "replacement":
                replacement, _, _ = start(action)
            elif operation == "expiry":
                state["_attempt"]["expires_at"] = _utcnow() - timedelta(seconds=1)
            elif operation == "shutdown":
                plugin.close(state)
            else:
                action(operation, login_id=login_id)
        finally:
            release.set()
        with pytest.raises(ValueError, match="inactive_attempt"):
            response.result(timeout=5)
    assert state["_store"].read() is None
    if operation == "replacement":
        assert state["_store"].owns_login(replacement)


def test_first_sign_in_and_logout_require_fresh_authorization(login):
    action, state, _ = login
    _, query, _ = start(action)
    assert query["prompt"] == ["login"]
    action("logout")
    _, query, _ = start(action)
    assert query["prompt"] == ["login"]


@pytest.mark.parametrize(
    "decision", [True, False, "logout", "expired", "replaced", "dismissed"]
)
def test_recovery_holds_different_identity_until_confirmation(
    login, monkeypatch, decision
):
    action, state, plugin = login
    issuer = "https://auth.example/application/o/bridge/"
    store = state["_store"]
    previous = {
        "access_token": "previous-token",
        "refresh_token": "refresh-token",
        "issuer": issuer,
        "client_id": "public-client",
        "identity": {"sub": "alice", "name": "Alice"},
    }
    store.save_login(previous)
    monkeypatch.setattr(
        plugin,
        "_discovery",
        lambda _: (
            issuer,
            "public-client",
            "openid",
            {
                "issuer": issuer,
                "authorization_endpoint": "https://auth.example/authorize",
                "token_endpoint": "https://auth.example/token",
                "userinfo_endpoint": "https://auth.example/userinfo",
            },
        ),
    )
    monkeypatch.setattr(
        "bridge_auth_app._request_json",
        lambda method, url, **kw: {"sub": "bob", "preferred_username": "Bob"}
        if url.endswith("/userinfo")
        else {
            "access_token": "bob-token",
            "refresh_token": "bob-refresh",
            "expires_in": 600,
        },
    )
    login_id, query, callback = start(action)
    assert "prompt" not in query
    if decision == "dismissed":
        from agent_app.notifications import NotificationTransitionError

        class App:
            def create_application_notification(self, record):
                return {"id": "confirmation"}

            def resolve_application_notification(self, notice):
                raise NotificationTransitionError(
                    "already dismissed", {"status": "dismissed"}
                )

        state["_attempt"]["app"] = App()
    result = action("browser_login_callback", login_id=login_id, redirect_url=callback)
    assert result["auth_status"]["state"] == "confirmation_required"
    assert result["auth_status"]["confirmation_name"] == "Bob"
    assert store.read() == previous
    assert action("check_status", login_id=login_id)["display"]["variant"] == "warning"
    assert "bob-token" not in json.dumps(result)
    if decision == "dismissed":
        assert (
            action("cancel_login", login_id=login_id)["auth_status"]["state"]
            == "canceled"
        )
        assert store.read() == previous
        return
    if decision == "logout":
        action("logout")
    elif decision == "expired":
        state["_attempt"]["expires_at"] = _utcnow() - timedelta(seconds=1)
    elif decision == "replaced":
        start(action)
    if isinstance(decision, bool):
        result = action("confirm_login", login_id=login_id, accept=decision)
        assert result["auth_status"]["state"] == (
            "authenticated" if decision else "canceled"
        )
        assert store.read()["access_token"] == (
            "bob-token" if decision else "previous-token"
        )
    else:
        with pytest.raises(ValueError):
            action("confirm_login", login_id=login_id, accept=True)
        assert not store.read() or store.read()["access_token"] != "bob-token"


def test_grant_rejection_keeps_profile_history_and_logout_clears_it(login, monkeypatch):
    action, state, plugin = login
    issuer = "https://auth.example/application/o/bridge/"
    store = state["_store"]
    store.save_login(
        {
            "access_token": "alice-access",
            "refresh_token": "refresh",
            "issuer": issuer,
            "client_id": "public-client",
            "identity": {"sub": "alice", "name": "Alice"},
        }
    )
    # Model removal of the rejected grant; the token-free history persists separately.
    store.write({"refresh_denied": True})
    assert store.history(issuer, "public-client")["identity"]["sub"] == "alice"
    assert store.history(issuer, "another-client") is None
    action("logout")
    assert store.history(issuer, "public-client") is None
