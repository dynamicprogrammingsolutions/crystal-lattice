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


def test_authentik_leaves_confirmation_to_the_provider():
    from bridge_auth_app.browser import authorization

    url, _ = authorization(
        "https://auth.example/application/o/authorize/",
        "http://localhost:1457/auth/callback",
        "bridge-client",
        "openid profile email offline_access",
    )
    assert "prompt" not in parse_qs(urlsplit(url).query)


def test_first_sign_in_and_logout_require_fresh_authorization(login):
    action, state, _ = login
    _, query, _ = start(action)
    assert set(query["prompt"][0].split()) == {"login", "consent"}
    action("logout")
    _, query, _ = start(action)
    assert set(query["prompt"][0].split()) == {"login", "consent"}


def test_provider_authorized_identity_change_has_no_second_app_prompt(
    login, monkeypatch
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
        lambda method, url, **kw: (
            {"sub": "bob", "preferred_username": "Bob"}
            if url.endswith("/userinfo")
            else {
                "access_token": "bob-token",
                "refresh_token": "bob-refresh",
                "expires_in": 600,
            }
        ),
    )
    login_id, query, callback = start(action)
    assert query["prompt"] == ["consent"]
    result = action("browser_login_callback", login_id=login_id, redirect_url=callback)
    assert result["auth_status"]["state"] == "authenticated"
    assert store.read()["identity"]["sub"] == "bob"
    assert "confirmation_name" not in result["auth_status"]
    assert not any(
        a["id"].startswith("confirm_login") for a in plugin.get_actions(state)
    )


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


@pytest.mark.parametrize("reason", ["access_denied", "server_error"])
def test_denial_consumes_only_matching_attempt(login, monkeypatch, reason):
    action, state, _ = login
    login_id, _, callback = start(action)
    monkeypatch.setattr(
        "bridge_auth_app._request_json",
        lambda *a, **k: pytest.fail("unexpected exchange"),
    )
    url = callback.replace(
        "code=approved", f"error={reason}&error_description=private-value"
    )
    for malformed in [
        url + "&code=c",
        url + "&error=again",
        url + "&iss=wrong",
        url.replace("state=", "state=other"),
    ]:
        with pytest.raises(ValueError):
            action("browser_login_callback", login_id=login_id, redirect_url=malformed)
    result = action("browser_login_callback", login_id=login_id, redirect_url=url)
    assert result["auth_status"]["state"] == "failed"
    assert "private-value" not in str(result)
    assert not state["_store"].pending_login.exists()
    assert action("check_status", login_id=login_id)["auth_status"]["state"] == "failed"
    with pytest.raises(ValueError, match="inactive_attempt"):
        action("browser_login_callback", login_id=login_id, redirect_url=callback)


def test_terminal_device_denial_is_actionable(login, monkeypatch):
    import time
    from types import SimpleNamespace

    action, state, plugin = login
    monkeypatch.setattr(
        plugin,
        "_discovery",
        lambda _: (
            "https://auth.example/",
            "public",
            "openid",
            {
                "device_authorization_endpoint": "https://auth.example/device",
                "authorization_endpoint": "https://auth.example/authorize",
                "token_endpoint": "https://auth.example/token",
            },
        ),
    )
    monkeypatch.setattr(
        "bridge_auth_app._request_json",
        lambda *a, **k: {
            "device_code": "private-device",
            "user_code": "1234",
            "verification_uri": "https://auth.example/activate",
            "expires_in": 60,
            "interval": 1,
        },
    )
    monkeypatch.setattr(
        "bridge_auth_app.requests.post",
        lambda *a, **k: SimpleNamespace(
            status_code=400,
            content=b"response",
            json=lambda: {
                "error": "access_denied",
                "error_description": "private-detail",
            },
        ),
    )
    result = action("login_start")
    login_id = result["auth_status"]["login_id"]
    deadline = time.monotonic() + 8
    while result["auth_status"]["state"] == "pending" and time.monotonic() < deadline:
        time.sleep(0.1)
        result = action("check_status", login_id=login_id)
    assert result["auth_status"]["state"] == "failed"
    assert (
        "denied" in result["display"]["body"]
        and "Try again" in result["display"]["body"]
    )
    assert "private-detail" not in str(result) and "private-device" not in str(result)
    assert not state["_store"].read()
