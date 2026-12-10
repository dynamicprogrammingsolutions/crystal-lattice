"""Request-time Anthropic OAuth credential ownership and refresh."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import os
from pathlib import Path
import threading
from typing import Any
from urllib.parse import urlparse

from .credentials import (
    CredentialStore,
    CredentialStoreError,
    DEFAULT_CREDENTIALS_RELATIVE_PATH,
    OAuthCredential,
)
from .protocol import (
    ANTHROPIC_AUTHORIZE_ENDPOINT,
    ANTHROPIC_CALLBACK_URI,
    ANTHROPIC_CLIENT_ID,
    ANTHROPIC_SCOPES,
    ANTHROPIC_TOKEN_ENDPOINT,
    OAuthProtocolClient,
    OAuthProtocolConfig,
    OAuthProtocolError,
)


_PATHS_LOCK = threading.Lock()
_APPLICATION_PATHS: Counter[str] = Counter()


class AnthropicAuthRequiredError(RuntimeError):
    """Safe actionable failure for absent, invalid, or unusable OAuth auth."""

    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(
            "Anthropic OAuth authentication required: "
            f"{classification}. Run `crystal-lattice auth login anthropic`."
        )


def normalize_auth_mode(value: Any) -> str:
    if not isinstance(value, str):
        return "api"
    normalized = value.strip().lower()
    if normalized == "api_key":
        return "api"
    if normalized not in {"api", "oauth", "auto"}:
        raise AnthropicAuthRequiredError("invalid_auth_mode")
    return normalized


def is_official_anthropic_base_url(value: Any) -> bool:
    raw = value if isinstance(value, str) and value else "https://api.anthropic.com"
    parsed = urlparse(raw)
    return (
        parsed.scheme == "https"
        and parsed.hostname == "api.anthropic.com"
        and parsed.port in {None, 443}
        and parsed.username is None
        and parsed.password is None
        and parsed.path.rstrip("/") in {"", "/v1"}
        and not parsed.params
        and not parsed.query
        and not parsed.fragment
    )


def resolve_credentials_path(config: dict[str, Any]) -> Path:
    raw = config.get("anthropic_oauth_credentials_path")
    if isinstance(raw, str) and raw.strip():
        return Path(raw).expanduser().absolute()
    config_dir = os.environ.get("CONFIG_DIR")
    root = Path(config_dir).expanduser() if config_dir else Path.cwd()
    return (root / DEFAULT_CREDENTIALS_RELATIVE_PATH).absolute()


def register_application_credentials_path(path: str | Path) -> None:
    key = str(Path(path).expanduser().absolute())
    with _PATHS_LOCK:
        _APPLICATION_PATHS[key] += 1


def unregister_application_credentials_path(path: str | Path) -> None:
    key = str(Path(path).expanduser().absolute())
    with _PATHS_LOCK:
        if _APPLICATION_PATHS[key] <= 1:
            _APPLICATION_PATHS.pop(key, None)
        else:
            _APPLICATION_PATHS[key] -= 1


def _require_matching_application_path(path: Path) -> None:
    with _PATHS_LOCK:
        registered = set(_APPLICATION_PATHS)
    if registered and str(path) not in registered:
        raise AnthropicAuthRequiredError("credential_path_mismatch")


def _fixture(config: dict[str, Any]) -> dict[str, Any]:
    raw = config.get("anthropic_oauth_fixture")
    return raw if isinstance(raw, dict) else {}


def _string(value: Any, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


def _protocol_from_config(config: dict[str, Any]) -> OAuthProtocolClient:
    fixture = _fixture(config)
    raw_scopes = fixture.get("scopes")
    scopes = (
        tuple(raw_scopes)
        if isinstance(raw_scopes, list)
        and raw_scopes
        and all(isinstance(item, str) and item for item in raw_scopes)
        else ANTHROPIC_SCOPES
    )
    timeout = fixture.get("timeout_seconds")
    timeout_seconds = (
        float(timeout)
        if isinstance(timeout, (int, float))
        and not isinstance(timeout, bool)
        and timeout > 0
        else 30.0
    )
    return OAuthProtocolClient(
        OAuthProtocolConfig(
            client_id=_string(fixture.get("client_id"), ANTHROPIC_CLIENT_ID),
            scopes=scopes,
            authorize_endpoint=_string(
                fixture.get("authorize_endpoint"),
                ANTHROPIC_AUTHORIZE_ENDPOINT,
            ),
            token_endpoint=_string(
                fixture.get("token_endpoint"),
                ANTHROPIC_TOKEN_ENDPOINT,
            ),
            redirect_uri=_string(
                fixture.get("redirect_uri"),
                ANTHROPIC_CALLBACK_URI,
            ),
            timeout_seconds=timeout_seconds,
        )
    )


def _permanent_refresh_error(exc: Exception) -> bool:
    return isinstance(exc, OAuthProtocolError) and exc.http_status in {400, 401}


@dataclass(frozen=True, repr=False)
class OAuthRefreshAdapter:
    credential_path: Path
    protocol: OAuthProtocolClient

    def refresh(self, expected_revision: int) -> OAuthRuntimeAuth:
        store = CredentialStore(self.credential_path)
        try:
            result = store.refresh_revision(
                expected_revision,
                lambda current: self.protocol.refresh(current.refresh_token),
                invalidate_on_error=_permanent_refresh_error,
            )
        except (CredentialStoreError, OAuthProtocolError) as exc:
            classification = getattr(exc, "classification", "refresh_failed")
            raise AnthropicAuthRequiredError(
                f"oauth_refresh_{classification}"
            ) from None
        return OAuthRuntimeAuth.from_credential(
            result.credential,
            credential_path=self.credential_path,
            refresh_adapter=self,
        )

    def __repr__(self) -> str:
        return "OAuthRefreshAdapter(" f"credential_path={str(self.credential_path)!r})"


@dataclass(frozen=True, repr=False)
class OAuthRuntimeAuth:
    effective_mode: str
    credential_path: Path | None = None
    access_token: str | None = None
    credential_revision: int | None = None
    refresh_adapter: OAuthRefreshAdapter | None = None
    auth_error: str | None = None

    @classmethod
    def api(cls) -> OAuthRuntimeAuth:
        return cls(effective_mode="api")

    @classmethod
    def required(cls, classification: str) -> OAuthRuntimeAuth:
        return cls(
            effective_mode="auth_required",
            auth_error=classification,
        )

    @classmethod
    def from_credential(
        cls,
        credential: OAuthCredential,
        *,
        credential_path: Path,
        refresh_adapter: OAuthRefreshAdapter,
    ) -> OAuthRuntimeAuth:
        return cls(
            effective_mode="oauth",
            credential_path=credential_path,
            access_token=credential.access_token,
            credential_revision=credential.revision,
            refresh_adapter=refresh_adapter,
        )

    def refreshed(self) -> OAuthRuntimeAuth:
        if (
            self.effective_mode != "oauth"
            or self.refresh_adapter is None
            or self.credential_revision is None
        ):
            raise AnthropicAuthRequiredError("oauth_refresh_unavailable")
        return self.refresh_adapter.refresh(self.credential_revision)

    def __repr__(self) -> str:
        return (
            "OAuthRuntimeAuth("
            f"effective_mode={self.effective_mode!r}, "
            f"credential_path={str(self.credential_path)!r}, "
            f"credential_revision={self.credential_revision!r}, "
            f"auth_error={self.auth_error!r}, "
            "access_token='<redacted>', refresh_adapter='<private>')"
        )


def resolve_runtime_auth(
    config: dict[str, Any],
    *,
    protocol: OAuthProtocolClient | None = None,
) -> OAuthRuntimeAuth:
    """Resolve API/OAuth precedence and preflight-refresh saved OAuth auth."""

    requested_mode = normalize_auth_mode(config.get("auth_mode"))
    official = is_official_anthropic_base_url(config.get("base_url"))
    if requested_mode == "api":
        return OAuthRuntimeAuth.api()
    if requested_mode == "oauth" and not official:
        raise AnthropicAuthRequiredError("oauth_requires_official_host")
    if requested_mode == "auto" and not official:
        return OAuthRuntimeAuth.api()

    credential_path = resolve_credentials_path(config)
    _require_matching_application_path(credential_path)
    store = CredentialStore(credential_path)
    try:
        credential = store.read()
    except CredentialStoreError as exc:
        raise AnthropicAuthRequiredError(f"credential_{exc.classification}") from None
    if credential is None:
        if requested_mode == "auto":
            return OAuthRuntimeAuth.api()
        raise AnthropicAuthRequiredError("credential_missing")

    oauth_protocol = protocol or _protocol_from_config(config)
    adapter = OAuthRefreshAdapter(credential_path, oauth_protocol)
    try:
        result = store.refresh_if_needed(
            lambda current: oauth_protocol.refresh(current.refresh_token),
            invalidate_on_error=_permanent_refresh_error,
        )
    except (CredentialStoreError, OAuthProtocolError) as exc:
        classification = getattr(exc, "classification", "refresh_failed")
        raise AnthropicAuthRequiredError(f"oauth_refresh_{classification}") from None
    return OAuthRuntimeAuth.from_credential(
        result.credential,
        credential_path=credential_path,
        refresh_adapter=adapter,
    )


__all__ = [
    "AnthropicAuthRequiredError",
    "OAuthRefreshAdapter",
    "OAuthRuntimeAuth",
    "is_official_anthropic_base_url",
    "normalize_auth_mode",
    "register_application_credentials_path",
    "resolve_credentials_path",
    "resolve_runtime_auth",
    "unregister_application_credentials_path",
]
