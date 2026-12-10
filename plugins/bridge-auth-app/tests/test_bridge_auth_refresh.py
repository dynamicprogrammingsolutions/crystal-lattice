from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from threading import Event

import pytest
import requests

from bridge_auth_app import BridgeAuthAppPlugin


@pytest.fixture
def session(tmp_path: Path):
    plugin = BridgeAuthAppPlugin()
    state = plugin.init(
        {
            "application": {
                "bridge_url": "https://bridge.example",
                "bridge_auth": {"credentials_path": str(tmp_path / "credential.json")},
            }
        }
    )
    now = datetime.now(timezone.utc)
    state["_store"].write(
        {
            "access_token": "private-old-access",
            "refresh_token": "private-refresh",
            "obtained_at": (now - timedelta(minutes=10)).isoformat(),
            "expires_at": (now - timedelta(seconds=1)).isoformat(),
            "issuer": "https://auth.example/",
            "client_id": "public-client",
            "token_endpoint": "https://auth.example/token",
        }
    )
    try:
        yield plugin, state
    finally:
        plugin.close(state)


def grants():
    return {
        "access_token": "private-new-access",
        "refresh_token": "private-rotated-refresh",
        "expires_in": 600,
    }


def test_status_refreshes_expired_access_and_persists_rotation(session, monkeypatch):
    plugin, state = session
    calls = []

    def exchange(method, url, **kwargs):
        calls.append(kwargs["data"])
        return grants()

    monkeypatch.setattr("bridge_auth_app._request_json", exchange)
    result = plugin.execute_action(None, "check_status", {}, None, state)
    assert result["auth_status"]["state"] == "authenticated"
    assert calls == [
        {
            "grant_type": "refresh_token",
            "refresh_token": "private-refresh",
            "client_id": "public-client",
        }
    ]
    assert state["_store"].read()["refresh_token"] == "private-rotated-refresh"
    assert "private-" not in json.dumps(result)


def test_concurrent_status_and_token_requests_share_refresh(session, monkeypatch):
    plugin, state = session
    calls = []

    def exchange(*args, **kwargs):
        calls.append(kwargs)
        return grants()

    monkeypatch.setattr("bridge_auth_app._request_json", exchange)

    def read(index):
        if index % 2:
            return plugin.execute_action(None, "check_status", {}, None, state)[
                "auth_status"
            ]["state"]
        return plugin._current_access_token(state)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(read, range(16)))
    assert set(results) == {"authenticated", "private-new-access"}
    assert len(calls) == 1


def test_temporary_refresh_failure_preserves_credential_and_recovers(
    session, monkeypatch
):
    plugin, state = session
    saved = state["_store"].read()

    def unavailable(*args, **kwargs):
        raise requests.ConnectionError("provider response with private-refresh")

    monkeypatch.setattr("bridge_auth_app._request_json", unavailable)
    result = plugin.execute_action(None, "check_status", {}, None, state)
    assert result["auth_status"]["state"] == "temporarily_unavailable"
    assert result["auth_status"]["error"] == "identity_provider_unavailable"
    stored = state["_store"].read()
    assert all(stored[key] == value for key, value in saved.items())
    resume = datetime.fromisoformat(stored["refresh_retry_at"].replace("Z", "+00:00"))
    assert "private-refresh" not in json.dumps(result)
    monkeypatch.setattr(
        "bridge_auth_app._request_json", lambda *args, **kwargs: grants()
    )
    for _ in range(10):
        assert plugin._current_access_token(state) is None
    monkeypatch.setattr(
        "bridge_auth_app._utcnow", lambda: resume + timedelta(milliseconds=1)
    )
    assert (
        plugin.execute_action(None, "check_status", {}, None, state)["auth_status"][
            "state"
        ]
        == "authenticated"
    )


def test_proactive_refresh_failure_uses_unexpired_access(session, monkeypatch):
    plugin, state = session
    now = datetime.now(timezone.utc)
    state["_store"].write(
        {
            **state["_store"].read(),
            "expires_at": (now + timedelta(seconds=20)).isoformat(),
        }
    )

    def unavailable(*args, **kwargs):
        raise requests.Timeout("private provider failure")

    monkeypatch.setattr("bridge_auth_app._request_json", unavailable)
    assert plugin._current_access_token(state) == "private-old-access"
    assert (
        plugin.execute_action(None, "check_status", {}, None, state)["auth_status"][
            "state"
        ]
        == "authenticated"
    )


def test_invalid_grant_requires_login_without_exposing_provider_body(
    session, monkeypatch
):
    plugin, state = session

    class Rejected:
        status_code = 400

        def json(self):
            return {"error": "invalid_grant", "error_description": "private-refresh"}

    monkeypatch.setattr(
        "bridge_auth_app.requests.request", lambda *args, **kwargs: Rejected()
    )
    result = plugin.execute_action(None, "check_status", {}, None, state)
    assert result["auth_status"]["state"] == "expired"
    assert result["auth_status"]["error"] == "reauthentication_required"
    assert "private-refresh" not in json.dumps(result)

    monkeypatch.setattr(
        "bridge_auth_app.requests.request",
        lambda *a, **k: pytest.fail("reused a denied grant"),
    )
    assert plugin._current_access_token(state, force_refresh=True) is None
    assert state["_store"].read()["refresh_denied"] is True


def test_short_lived_grant_does_not_refresh_on_every_read(session, monkeypatch):
    plugin, state = session
    calls = []

    def exchange(*args, **kwargs):
        calls.append(kwargs)
        return {**grants(), "expires_in": 30}

    monkeypatch.setattr("bridge_auth_app._request_json", exchange)
    assert plugin._current_access_token(state) == "private-new-access"
    for _ in range(8):
        assert plugin._current_access_token(state) == "private-new-access"
    assert len(calls) == 1


def test_logout_cannot_be_undone_by_an_inflight_refresh(session, monkeypatch):
    plugin, state = session
    entered, finish = Event(), Event()

    def exchange(*args, **kwargs):
        entered.set()
        assert finish.wait(timeout=5)
        return grants()

    monkeypatch.setattr("bridge_auth_app._request_json", exchange)
    with ThreadPoolExecutor(max_workers=2) as pool:
        refresh = pool.submit(plugin._current_access_token, state)
        assert entered.wait(timeout=5)
        logout = pool.submit(plugin.execute_action, None, "logout", {}, None, state)
        finish.set()
        refresh.result(timeout=5)
        assert logout.result(timeout=5)["auth_status"]["state"] == "logged_out"
    assert state["_store"].read() is None
    assert plugin._current_access_token(state) is None


def test_other_process_logout_during_device_exchange_cannot_restore_login(
    session, monkeypatch
):
    from bridge_auth_app import CredentialStore

    plugin, state = session
    store = state["_store"]
    attempt = {
        "login_id": "in-flight",
        "state": "pending",
        "issuer": "issuer",
        "client_id": "client",
        "token_endpoint": "endpoint",
        "device_code": "code",
        "interval": 1,
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
        "next_poll_at": datetime.now(timezone.utc),
    }
    state["_attempt"] = attempt
    store.pending_login.write_text(attempt["login_id"])

    class Exchange:
        status_code = 200
        content = b"non-empty"

        def json(self):
            return grants()

    def respond(*args, **kwargs):
        CredentialStore(store.path).delete()
        return Exchange()

    monkeypatch.setattr("bridge_auth_app.requests.post", respond)
    plugin._poll_device(state, attempt)
    assert attempt["state"] == "canceled"
    assert store.read() is None
