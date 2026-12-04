from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import threading
import time
from typing import Any, Mapping

import pytest

from anthropic_auth_app import (
    AnthropicAuthRequiredError,
    AnthropicOAuthFeature,
    CredentialStore,
    OAuthCredential,
    OAuthHttpResponse,
    OAuthProtocolClient,
    OAuthProtocolConfig,
    OAuthRuntimeAuth,
    register_application_credentials_path,
    resolve_runtime_auth,
    unregister_application_credentials_path,
)


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class _RefreshTransport:
    def __init__(
        self,
        *,
        status: int = 200,
        delay: float = 0,
    ) -> None:
        self.status = status
        self.delay = delay
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        *,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> OAuthHttpResponse:
        _ = (timeout_seconds, max_response_bytes)
        with self._lock:
            self.calls.append({"url": url, "payload": dict(payload)})
        if self.delay:
            time.sleep(self.delay)
        body = (
            b'{"access_token":"access-new","refresh_token":"refresh-new",'
            b'"expires_in":3600}'
            if self.status == 200
            else b'{"error":"invalid_grant","secret":"provider-canary"}'
        )
        return OAuthHttpResponse(
            status=self.status,
            body=body,
            headers={},
            url=url,
        )


def _credential(
    *,
    expires_at: datetime,
    revision: int = 1,
) -> OAuthCredential:
    return OAuthCredential(
        access_token="access-old",
        refresh_token="refresh-old",
        token_type="Bearer",
        obtained_at=NOW - timedelta(hours=1),
        expires_at=expires_at,
        revision=revision,
    )


def _config(path: Path, **values: Any) -> dict[str, Any]:
    return {
        "provider": "anthropic",
        "auth_mode": "oauth",
        "base_url": "https://api.anthropic.com",
        "anthropic_oauth_credentials_path": str(path),
        **values,
    }


def test_auth_mode_table_preserves_api_and_compatible_endpoints(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    path.write_text("not-json", encoding="utf-8")

    assert resolve_runtime_auth(_config(path, auth_mode="api")).effective_mode == "api"
    assert (
        resolve_runtime_auth(
            _config(
                path,
                auth_mode="auto",
                base_url="http://localhost:11434",
            )
        ).effective_mode
        == "api"
    )
    with pytest.raises(
        AnthropicAuthRequiredError,
        match="oauth_requires_official_host",
    ):
        resolve_runtime_auth(
            _config(
                path,
                base_url="http://localhost:11434",
            )
        )

    missing = tmp_path / "missing.json"
    assert (
        resolve_runtime_auth(_config(missing, auth_mode="auto")).effective_mode == "api"
    )
    with pytest.raises(AnthropicAuthRequiredError, match="credential_missing"):
        resolve_runtime_auth(_config(missing))


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [
        ("https://api.anthropic.com", True),
        ("https://api.anthropic.com/", True),
        ("https://api.anthropic.com/v1", True),
        ("https://api.anthropic.com:443/v1/", True),
        ("http://api.anthropic.com", False),
        ("https://api.anthropic.com.evil.test", False),
        ("https://api.anthropic.com:444", False),
        ("https://user@api.anthropic.com", False),
        ("https://api.anthropic.com/v2", False),
    ],
)
def test_official_host_restriction(base_url: str, expected: bool) -> None:
    from anthropic_auth_app import is_official_anthropic_base_url

    assert is_official_anthropic_base_url(base_url) is expected


def test_application_and_provider_credential_paths_must_match(
    tmp_path: Path,
) -> None:
    app_path = tmp_path / "app.json"
    provider_path = tmp_path / "provider.json"
    register_application_credentials_path(app_path)
    try:
        with pytest.raises(
            AnthropicAuthRequiredError,
            match="credential_path_mismatch",
        ):
            resolve_runtime_auth(_config(provider_path))
    finally:
        unregister_application_credentials_path(app_path)


def test_valid_credential_becomes_private_runtime_without_config_mutation(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    CredentialStore(path).save_login(
        _credential(expires_at=datetime.now(timezone.utc) + timedelta(hours=1))
    )
    config = _config(path)
    original = dict(config)

    runtime = resolve_runtime_auth(config)

    assert runtime.effective_mode == "oauth"
    assert runtime.access_token == "access-old"
    assert runtime.credential_revision == 1
    assert config == original
    assert "access-old" not in repr(runtime)
    assert "refresh-old" not in repr(runtime)


def test_expiring_credential_preflight_refreshes_once_concurrently(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    CredentialStore(path).save_login(
        _credential(expires_at=datetime.now(timezone.utc) + timedelta(seconds=30))
    )
    transport = _RefreshTransport(delay=0.05)
    protocol = OAuthProtocolClient(
        OAuthProtocolConfig(token_endpoint="https://fixture.test/token"),
        transport=transport,
    )
    results: list[OAuthRuntimeAuth] = []

    def worker() -> None:
        results.append(resolve_runtime_auth(_config(path), protocol=protocol))

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    assert all(not thread.is_alive() for thread in threads)
    assert len(transport.calls) == 1
    assert {result.access_token for result in results} == {"access-new"}
    assert {result.credential_revision for result in results} == {2}


def test_concurrent_401_refresh_adapter_uses_expected_revision_once(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    CredentialStore(path).save_login(
        _credential(expires_at=datetime.now(timezone.utc) + timedelta(hours=1))
    )
    transport = _RefreshTransport(delay=0.05)
    protocol = OAuthProtocolClient(
        OAuthProtocolConfig(token_endpoint="https://fixture.test/token"),
        transport=transport,
    )
    runtime = resolve_runtime_auth(_config(path), protocol=protocol)
    results: list[OAuthRuntimeAuth] = []

    threads = [
        threading.Thread(target=lambda: results.append(runtime.refreshed()))
        for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    assert len(transport.calls) == 1
    assert {result.access_token for result in results} == {"access-new"}
    assert {result.credential_revision for result in results} == {2}


def test_permanent_preflight_refresh_failure_invalidates_credential(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    CredentialStore(path).save_login(
        _credential(expires_at=datetime.now(timezone.utc) + timedelta(seconds=30))
    )
    protocol = OAuthProtocolClient(
        OAuthProtocolConfig(token_endpoint="https://fixture.test/token"),
        transport=_RefreshTransport(status=401),
    )

    with pytest.raises(AnthropicAuthRequiredError) as error:
        resolve_runtime_auth(_config(path), protocol=protocol)

    assert "provider-canary" not in str(error.value)
    assert CredentialStore(path).read() is None


def test_feature_injects_runtime_state_without_tokens_in_config(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    CredentialStore(path).save_login(
        _credential(expires_at=datetime.now(timezone.utc) + timedelta(hours=1))
    )
    config = _config(path)
    feature = AnthropicOAuthFeature()

    state = feature.init(config, {"config": config})
    _messages, state = feature.initialize_request([], state)

    runtime = state["_anthropic_oauth_runtime"]
    assert runtime.access_token == "access-old"
    assert state["config"] is config
    assert "access_token" not in state["config"]
    assert "refresh_token" not in state["config"]
    assert "access-old" not in repr(state)
