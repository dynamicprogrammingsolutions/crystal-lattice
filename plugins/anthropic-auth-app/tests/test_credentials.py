from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import multiprocessing
import os
from pathlib import Path
import stat
import threading
import time

import pytest

from anthropic_auth_app import (
    CredentialStore,
    CredentialStoreError,
    OAuthCredential,
    OAuthTokenSet,
)


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def credential(
    *,
    access: str = "access-1",
    refresh: str = "refresh-1",
    expires_in: int = 3600,
    revision: int = 1,
) -> OAuthCredential:
    return OAuthCredential(
        access_token=access,
        refresh_token=refresh,
        token_type="Bearer",
        obtained_at=NOW,
        expires_at=NOW + timedelta(seconds=expires_in),
        revision=revision,
        scope="user:inference",
    )


def tokens(
    *,
    access: str = "access-2",
    refresh: str = "refresh-2",
    expires_in: int = 3600,
) -> OAuthTokenSet:
    return OAuthTokenSet(
        access_token=access,
        refresh_token=refresh,
        token_type="Bearer",
        obtained_at=NOW,
        expires_at=NOW + timedelta(seconds=expires_in),
        scope="user:inference",
    )


def test_atomic_round_trip_uses_owner_only_permissions(tmp_path: Path) -> None:
    path = tmp_path / "private" / "auth.json"
    store = CredentialStore(path)

    saved = store.save_login(credential(revision=99))
    loaded = store.read()

    assert saved.revision == 1
    assert loaded == saved
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["provider"] == "anthropic"
    assert payload["credential_type"] == "oauth"
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert stat.S_IMODE(store.lock_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_owner_only_files_do_not_depend_on_process_umask(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("POSIX mode bits are not authoritative on Windows")
    previous_umask = os.umask(0)
    try:
        store = CredentialStore(tmp_path / "private" / "auth.json")
        store.save_login(credential())
    finally:
        os.umask(previous_umask)

    assert stat.S_IMODE(store.path.stat().st_mode) == 0o600
    assert stat.S_IMODE(store.lock_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(store.path.parent.stat().st_mode) == 0o700


def test_login_replacement_advances_revision(tmp_path: Path) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    first = store.save_login(credential())
    second = store.save_login(credential(access="access-new", refresh="refresh-new"))

    assert first.revision == 1
    assert second.revision == 2
    assert store.read() == second


def test_failed_atomic_replace_preserves_previous_credential(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    original = store.save_login(credential())

    def fail_replace(source: Path, destination: Path) -> None:
        _ = (source, destination)
        raise OSError("replace failed")

    monkeypatch.setattr("anthropic_auth_app.credentials.os.replace", fail_replace)
    with pytest.raises(CredentialStoreError, match="write_failed"):
        store.save_login(credential(access="access-new", refresh="refresh-new"))

    assert store.read() == original
    assert list(tmp_path.glob(".auth.json.*.tmp")) == []


def test_insecure_permissions_are_rejected(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("POSIX mode bits are not authoritative on Windows")
    store = CredentialStore(tmp_path / "auth.json")
    store.save_login(credential())
    store.path.chmod(0o644)

    with pytest.raises(CredentialStoreError, match="insecure_permissions"):
        store.read()


@pytest.mark.parametrize(
    ("mutation", "classification"),
    [
        (lambda data: {**data, "schema_version": 2}, "unsupported_schema"),
        (lambda data: {**data, "provider": "other"}, "wrong_provider"),
        (lambda data: {**data, "credential_type": "api_key"}, "wrong_credential_type"),
        (
            lambda data: {
                key: value for key, value in data.items() if key != "access_token"
            },
            "missing_field",
        ),
        (lambda data: {**data, "revision": 0}, "invalid_revision"),
        (lambda data: {**data, "extra": "value"}, "unknown_field"),
        (lambda data: {**data, "expires_at": data["obtained_at"]}, "invalid_expiry"),
    ],
)
def test_schema_validation_rejects_invalid_documents(
    tmp_path: Path,
    mutation,
    classification: str,
) -> None:
    path = tmp_path / "auth.json"
    payload = mutation(credential().to_dict())
    path.write_text(json.dumps(payload), encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)

    with pytest.raises(CredentialStoreError) as error:
        CredentialStore(path).read()

    assert error.value.classification == classification
    assert "access-1" not in str(error.value)
    assert "refresh-1" not in str(error.value)


def test_oversized_and_symlink_credentials_are_rejected(tmp_path: Path) -> None:
    oversized = tmp_path / "oversized.json"
    oversized.write_bytes(b"x" * (64 * 1024 + 1))
    if os.name != "nt":
        oversized.chmod(0o600)
    with pytest.raises(CredentialStoreError, match="credential_file_too_large"):
        CredentialStore(oversized).read()

    if os.name == "nt":
        return
    target = tmp_path / "target.json"
    target.write_text("{}", encoding="utf-8")
    target.chmod(0o600)
    link = tmp_path / "link.json"
    link.symlink_to(target)
    with pytest.raises(CredentialStoreError, match="unsafe_file_type"):
        CredentialStore(link).read()


def test_duplicate_credential_fields_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "auth.json"
    raw = json.dumps(credential().to_dict())
    raw = raw.replace(
        '"access_token": "access-1"',
        '"access_token": "access-1", "access_token": "access-2"',
    )
    path.write_text(raw, encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)

    with pytest.raises(CredentialStoreError, match="malformed_json"):
        CredentialStore(path).read()


def test_stale_refresh_cannot_replace_newer_credential(tmp_path: Path) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    first = store.save_login(credential(expires_in=60))
    newer = store.save_login(credential(access="newer", refresh="newer-refresh"))

    result = store.save_refresh(expected_revision=first.revision, tokens=tokens())

    assert not result.refreshed
    assert result.credential == newer
    assert store.read() == newer


def test_concurrent_threads_refresh_once(tmp_path: Path) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    store.save_login(credential(expires_in=60))
    refresh_count = 0
    refresh_count_lock = threading.Lock()
    results = []

    def refresh(current: OAuthCredential) -> OAuthTokenSet:
        nonlocal refresh_count
        assert current.refresh_token == "refresh-1"
        with refresh_count_lock:
            refresh_count += 1
        time.sleep(0.05)
        return tokens()

    def worker() -> None:
        results.append(store.refresh_if_needed(refresh, now=NOW))

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=2)

    assert all(not thread.is_alive() for thread in threads)
    assert refresh_count == 1
    assert sum(result.refreshed for result in results) == 1
    assert store.read() == results[0].credential


def _process_refresh(path: str, marker_path: str) -> None:
    store = CredentialStore(path)

    def refresh(current: OAuthCredential) -> OAuthTokenSet:
        assert current.refresh_token == "refresh-1"
        with Path(marker_path).open("a", encoding="utf-8") as marker:
            marker.write("refresh\n")
            marker.flush()
            os.fsync(marker.fileno())
        time.sleep(0.1)
        return OAuthTokenSet(
            access_token="access-process",
            refresh_token="refresh-process",
            token_type="Bearer",
            obtained_at=NOW,
            expires_at=NOW + timedelta(hours=1),
            scope=None,
        )

    store.refresh_if_needed(refresh, now=NOW)


def test_cross_process_refresh_is_serialized(tmp_path: Path) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    store.save_login(credential(expires_in=60))
    marker = tmp_path / "refreshes.txt"
    context = multiprocessing.get_context("spawn")
    processes = [
        context.Process(target=_process_refresh, args=(str(store.path), str(marker)))
        for _ in range(2)
    ]

    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=10)

    assert [process.exitcode for process in processes] == [0, 0]
    assert marker.read_text(encoding="utf-8").splitlines() == ["refresh"]
    loaded = store.read()
    assert loaded is not None
    assert loaded.access_token == "access-process"
    assert loaded.revision == 2


def test_logout_waits_for_refresh_and_prevents_resurrection(tmp_path: Path) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    store.save_login(credential(expires_in=60))
    refresh_started = threading.Event()
    release_refresh = threading.Event()

    def refresh(current: OAuthCredential) -> OAuthTokenSet:
        _ = current
        refresh_started.set()
        assert release_refresh.wait(timeout=2)
        return tokens()

    refresh_thread = threading.Thread(
        target=lambda: store.refresh_if_needed(refresh, now=NOW)
    )
    logout_result: list[bool] = []
    logout_thread = threading.Thread(
        target=lambda: logout_result.append(store.logout())
    )

    refresh_thread.start()
    assert refresh_started.wait(timeout=2)
    logout_thread.start()
    time.sleep(0.05)
    assert logout_thread.is_alive()
    release_refresh.set()
    refresh_thread.join(timeout=2)
    logout_thread.join(timeout=2)

    assert logout_result == [True]
    assert store.read() is None


def test_refresh_can_atomically_invalidate_the_rejected_revision(
    tmp_path: Path,
) -> None:
    store = CredentialStore(tmp_path / "auth.json")
    store.save_login(credential(expires_in=60))

    class PermanentRefreshError(RuntimeError):
        pass

    with pytest.raises(PermanentRefreshError):
        store.refresh(
            lambda _current: (_ for _ in ()).throw(PermanentRefreshError()),
            invalidate_on_error=lambda exc: isinstance(
                exc,
                PermanentRefreshError,
            ),
        )

    assert store.read() is None


def test_credential_repr_redacts_tokens() -> None:
    value = credential(access="access-canary", refresh="refresh-canary")

    assert "access-canary" not in repr(value)
    assert "refresh-canary" not in repr(value)
