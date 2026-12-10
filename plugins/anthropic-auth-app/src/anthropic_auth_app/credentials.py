"""Versioned Anthropic OAuth credentials with serialized atomic persistence."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import stat
import tempfile
import threading
from typing import BinaryIO, Callable, Iterator

from .protocol import (
    DEFAULT_REFRESH_MARGIN_SECONDS,
    OAuthTokenSet,
)


CREDENTIAL_SCHEMA_VERSION = 1
CREDENTIAL_PROVIDER = "anthropic"
CREDENTIAL_TYPE = "oauth"
DEFAULT_CREDENTIALS_RELATIVE_PATH = "auth/anthropic-oauth.json"
MAX_CREDENTIAL_FILE_BYTES = 64 * 1024


class CredentialError(ValueError):
    """Safe credential validation failure."""

    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(f"Anthropic OAuth credential is invalid: {classification}")


class CredentialStoreError(RuntimeError):
    """Safe credential persistence failure."""

    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(f"Anthropic OAuth credential store failed: {classification}")


def _isoformat(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_time(value: object) -> datetime:
    if not isinstance(value, str) or not value:
        raise CredentialError("invalid_timestamp")
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise CredentialError("invalid_timestamp") from exc
    if parsed.tzinfo is None:
        raise CredentialError("timestamp_missing_timezone")
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True, repr=False)
class OAuthCredential:
    access_token: str
    refresh_token: str
    token_type: str
    obtained_at: datetime
    expires_at: datetime
    revision: int
    scope: str | None = None
    schema_version: int = CREDENTIAL_SCHEMA_VERSION
    provider: str = CREDENTIAL_PROVIDER
    credential_type: str = CREDENTIAL_TYPE

    def __post_init__(self) -> None:
        if (
            isinstance(self.schema_version, bool)
            or not isinstance(self.schema_version, int)
            or self.schema_version != CREDENTIAL_SCHEMA_VERSION
        ):
            raise CredentialError("unsupported_schema")
        if not isinstance(self.provider, str) or self.provider != CREDENTIAL_PROVIDER:
            raise CredentialError("wrong_provider")
        if (
            not isinstance(self.credential_type, str)
            or self.credential_type != CREDENTIAL_TYPE
        ):
            raise CredentialError("wrong_credential_type")
        if not self.access_token or not self.refresh_token:
            raise CredentialError("missing_token")
        if not self.token_type:
            raise CredentialError("missing_token_type")
        if (
            isinstance(self.revision, bool)
            or not isinstance(self.revision, int)
            or self.revision <= 0
        ):
            raise CredentialError("invalid_revision")
        if self.obtained_at.tzinfo is None or self.expires_at.tzinfo is None:
            raise CredentialError("timestamp_missing_timezone")
        if self.expires_at <= self.obtained_at:
            raise CredentialError("invalid_expiry")

    @classmethod
    def from_token_set(
        cls,
        tokens: OAuthTokenSet,
        *,
        revision: int,
    ) -> OAuthCredential:
        return cls(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            obtained_at=tokens.obtained_at,
            expires_at=tokens.expires_at,
            revision=revision,
            scope=tokens.scope,
        )

    @classmethod
    def from_dict(cls, payload: object) -> OAuthCredential:
        if not isinstance(payload, dict):
            raise CredentialError("invalid_document")
        allowed = {
            "schema_version",
            "provider",
            "credential_type",
            "access_token",
            "refresh_token",
            "token_type",
            "obtained_at",
            "expires_at",
            "scope",
            "revision",
        }
        if set(payload) - allowed:
            raise CredentialError("unknown_field")
        required = allowed - {"scope"}
        if not required.issubset(payload):
            raise CredentialError("missing_field")
        scope = payload.get("scope")
        if scope is not None and not isinstance(scope, str):
            raise CredentialError("invalid_scope")
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token")
        token_type = payload.get("token_type")
        if not isinstance(access_token, str) or not isinstance(refresh_token, str):
            raise CredentialError("invalid_token")
        if not isinstance(token_type, str):
            raise CredentialError("invalid_token_type")
        schema_version = payload.get("schema_version")
        revision = payload.get("revision")
        if isinstance(schema_version, bool) or not isinstance(schema_version, int):
            raise CredentialError("invalid_schema")
        if isinstance(revision, bool) or not isinstance(revision, int):
            raise CredentialError("invalid_revision")
        provider = payload.get("provider")
        credential_type = payload.get("credential_type")
        if not isinstance(provider, str) or not isinstance(credential_type, str):
            raise CredentialError("invalid_identity")
        return cls(
            schema_version=schema_version,
            provider=provider,
            credential_type=credential_type,
            access_token=access_token,
            refresh_token=refresh_token,
            token_type=token_type,
            obtained_at=_parse_time(payload.get("obtained_at")),
            expires_at=_parse_time(payload.get("expires_at")),
            scope=scope,
            revision=revision,
        )

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "schema_version": self.schema_version,
            "provider": self.provider,
            "credential_type": self.credential_type,
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "token_type": self.token_type,
            "obtained_at": _isoformat(self.obtained_at),
            "expires_at": _isoformat(self.expires_at),
            "revision": self.revision,
        }
        if self.scope is not None:
            payload["scope"] = self.scope
        return payload

    def needs_refresh(
        self,
        *,
        now: datetime | None = None,
        margin_seconds: int = DEFAULT_REFRESH_MARGIN_SECONDS,
    ) -> bool:
        tokens = OAuthTokenSet(
            access_token=self.access_token,
            refresh_token=self.refresh_token,
            token_type=self.token_type,
            obtained_at=self.obtained_at,
            expires_at=self.expires_at,
            scope=self.scope,
        )
        return tokens.needs_refresh(now=now, margin_seconds=margin_seconds)

    def __repr__(self) -> str:
        return (
            "OAuthCredential("
            f"provider={self.provider!r}, credential_type={self.credential_type!r}, "
            f"token_type={self.token_type!r}, obtained_at={self.obtained_at!r}, "
            f"expires_at={self.expires_at!r}, revision={self.revision!r}, "
            f"scope={self.scope!r}, tokens='<redacted>')"
        )


@dataclass(frozen=True)
class RefreshResult:
    credential: OAuthCredential
    refreshed: bool


_LOCKS_GUARD = threading.Lock()
_PROCESS_LOCKS: dict[str, threading.RLock] = {}


def _process_lock(path: Path) -> threading.RLock:
    key = str(path.absolute())
    with _LOCKS_GUARD:
        lock = _PROCESS_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _PROCESS_LOCKS[key] = lock
        return lock


def _lock_file(file: BinaryIO) -> None:
    if os.name == "nt":
        import msvcrt

        file.seek(0)
        file.write(b"\0")
        file.flush()
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl

        fcntl.flock(file.fileno(), fcntl.LOCK_EX)


def _unlock_file(file: BinaryIO) -> None:
    if os.name == "nt":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(file.fileno(), fcntl.LOCK_UN)


class _CredentialTransaction:
    def __init__(self, store: CredentialStore) -> None:
        self._store = store

    def read(self) -> OAuthCredential | None:
        return self._store._read_unlocked()

    def write(self, credential: OAuthCredential) -> None:
        self._store._write_unlocked(credential)

    def delete(self) -> None:
        self._store._delete_unlocked()


class CredentialStore:
    """One credential file with in-process and cross-process serialization."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser().absolute()
        self.lock_path = self.path.with_name(f"{self.path.name}.lock")
        self._thread_lock = _process_lock(self.path)

    @contextmanager
    def locked(self) -> Iterator[_CredentialTransaction]:
        self._ensure_parent()
        with self._thread_lock:
            flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
            try:
                lock_fd = os.open(self.lock_path, flags, 0o600)
            except OSError as exc:
                raise CredentialStoreError("lock_open_failed") from exc
            with os.fdopen(lock_fd, "a+b") as lock_file:
                self._secure_file(lock_file.fileno(), self.lock_path)
                try:
                    _lock_file(lock_file)
                except OSError as exc:
                    raise CredentialStoreError("lock_failed") from exc
                try:
                    yield _CredentialTransaction(self)
                finally:
                    try:
                        _unlock_file(lock_file)
                    except OSError as exc:
                        raise CredentialStoreError("unlock_failed") from exc

    def read(self) -> OAuthCredential | None:
        return self._read_unlocked()

    def save_login(self, credential: OAuthCredential) -> OAuthCredential:
        with self.locked() as transaction:
            current = transaction.read()
            revision = current.revision + 1 if current is not None else 1
            next_credential = replace(credential, revision=revision)
            transaction.write(next_credential)
            return next_credential

    def save_refresh(
        self,
        *,
        expected_revision: int,
        tokens: OAuthTokenSet,
    ) -> RefreshResult:
        with self.locked() as transaction:
            current = transaction.read()
            if current is None:
                raise CredentialStoreError("credential_missing")
            if current.revision != expected_revision:
                return RefreshResult(current, False)
            next_credential = OAuthCredential.from_token_set(
                tokens,
                revision=current.revision + 1,
            )
            transaction.write(next_credential)
            return RefreshResult(next_credential, True)

    def refresh_if_needed(
        self,
        refresh: Callable[[OAuthCredential], OAuthTokenSet],
        *,
        now: datetime | None = None,
        margin_seconds: int = DEFAULT_REFRESH_MARGIN_SECONDS,
        invalidate_on_error: Callable[[Exception], bool] | None = None,
    ) -> RefreshResult:
        with self.locked() as transaction:
            current = transaction.read()
            if current is None:
                raise CredentialStoreError("credential_missing")
            if not current.needs_refresh(now=now, margin_seconds=margin_seconds):
                return RefreshResult(current, False)
            try:
                tokens = refresh(current)
            except Exception as exc:
                if invalidate_on_error is not None and invalidate_on_error(exc):
                    transaction.delete()
                raise
            next_credential = OAuthCredential.from_token_set(
                tokens,
                revision=current.revision + 1,
            )
            transaction.write(next_credential)
            return RefreshResult(next_credential, True)

    def refresh_revision(
        self,
        expected_revision: int,
        refresh: Callable[[OAuthCredential], OAuthTokenSet],
        *,
        invalidate_on_error: Callable[[Exception], bool] | None = None,
    ) -> RefreshResult:
        """Refresh only when the locked credential still has the expected revision."""

        with self.locked() as transaction:
            current = transaction.read()
            if current is None:
                raise CredentialStoreError("credential_missing")
            if current.revision != expected_revision:
                return RefreshResult(current, False)
            try:
                tokens = refresh(current)
            except Exception as exc:
                if invalidate_on_error is not None and invalidate_on_error(exc):
                    transaction.delete()
                raise
            next_credential = OAuthCredential.from_token_set(
                tokens,
                revision=current.revision + 1,
            )
            transaction.write(next_credential)
            return RefreshResult(next_credential, True)

    def refresh(
        self,
        refresh: Callable[[OAuthCredential], OAuthTokenSet],
        *,
        invalidate_on_error: Callable[[Exception], bool] | None = None,
    ) -> RefreshResult:
        """Force one serialized refresh while holding the credential lock."""

        with self.locked() as transaction:
            current = transaction.read()
            if current is None:
                raise CredentialStoreError("credential_missing")
            try:
                tokens = refresh(current)
            except Exception as exc:
                if invalidate_on_error is not None and invalidate_on_error(exc):
                    transaction.delete()
                raise
            next_credential = OAuthCredential.from_token_set(
                tokens,
                revision=current.revision + 1,
            )
            transaction.write(next_credential)
            return RefreshResult(next_credential, True)

    def logout(self) -> bool:
        with self.locked() as transaction:
            existed = transaction.read() is not None
            transaction.delete()
            return existed

    def _ensure_parent(self) -> None:
        created = not self.path.parent.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if created and os.name != "nt":
            self.path.parent.chmod(0o700)

    def _read_unlocked(self) -> OAuthCredential | None:
        try:
            metadata = self.path.lstat()
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):
            raise CredentialStoreError("unsafe_file_type")
        if os.name != "nt" and stat.S_IMODE(metadata.st_mode) & 0o077:
            raise CredentialStoreError("insecure_permissions")
        if metadata.st_size > MAX_CREDENTIAL_FILE_BYTES:
            raise CredentialStoreError("credential_file_too_large")
        try:
            raw = self.path.read_bytes()
        except OSError as exc:
            raise CredentialStoreError("read_failed") from exc
        if len(raw) > MAX_CREDENTIAL_FILE_BYTES:
            raise CredentialStoreError("credential_file_too_large")
        try:
            payload = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=_strict_json_object,
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CredentialStoreError("malformed_json") from exc
        try:
            return OAuthCredential.from_dict(payload)
        except CredentialError as exc:
            raise CredentialStoreError(exc.classification) from exc

    def _write_unlocked(self, credential: OAuthCredential) -> None:
        self._ensure_parent()
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{self.path.name}.",
            suffix=".tmp",
            dir=str(self.path.parent),
        )
        temporary = Path(temporary_name)
        descriptor_open = True
        try:
            self._secure_file(fd, temporary)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                descriptor_open = False
                json.dump(
                    credential.to_dict(),
                    handle,
                    indent=2,
                    sort_keys=True,
                )
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            if os.name != "nt":
                self.path.chmod(0o600)
            self._fsync_parent()
        except OSError as exc:
            raise CredentialStoreError("write_failed") from exc
        finally:
            if descriptor_open:
                os.close(fd)
            temporary.unlink(missing_ok=True)

    def _delete_unlocked(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
            self._fsync_parent()
        except OSError as exc:
            raise CredentialStoreError("delete_failed") from exc

    def _secure_file(self, fd: int, path: Path) -> None:
        if os.name == "nt":
            return
        try:
            os.fchmod(fd, 0o600)
        except OSError as exc:
            raise CredentialStoreError("permission_failed") from exc
        if path.exists():
            path.chmod(0o600)

    def _fsync_parent(self) -> None:
        if os.name == "nt":
            return
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        try:
            directory_fd = os.open(self.path.parent, flags)
        except OSError:
            return
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)


def _strict_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise json.JSONDecodeError("duplicate object key", key, 0)
        result[key] = value
    return result
