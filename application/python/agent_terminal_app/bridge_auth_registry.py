"""Process-local bridge account access-token provider registry."""

from __future__ import annotations

from dataclasses import dataclass, field
import random
import threading
from typing import Callable


AccessTokenProvider = Callable[[], str | None]


@dataclass(frozen=True)
class BridgeCredential:
    token: str | None = field(default=None, repr=False)
    state: str = "sign_in_required"
    check_after: float = 2.0


def retry_delay(failures: int) -> float:
    ceiling = min(60.0, 2.0 ** min(failures, 6))
    return random.uniform(0.8 * ceiling, ceiling)


CredentialProvider = Callable[[str | None], BridgeCredential]
RevisionProvider = Callable[[], object]

_lock = threading.RLock()
_provider: AccessTokenProvider | None = None
_credential_provider: CredentialProvider | None = None
_revision_provider: RevisionProvider | None = None


def register_access_token_provider(
    provider: AccessTokenProvider,
    credential_provider: CredentialProvider | None = None,
    revision_provider: RevisionProvider | None = None,
) -> None:
    if not callable(provider):
        raise TypeError("bridge access token provider must be callable")
    global _provider, _credential_provider, _revision_provider
    with _lock:
        _provider = provider
        _credential_provider = credential_provider
        _revision_provider = revision_provider


def unregister_access_token_provider(provider: object) -> None:
    global _provider, _credential_provider, _revision_provider
    with _lock:
        if _provider is provider:
            _provider = _credential_provider = _revision_provider = None


def get_access_token() -> str | None:
    with _lock:
        provider = _provider
    if provider is None:
        return None
    token = provider()
    return token if isinstance(token, str) and token else None


def get_credential(rejected_token: str | None = None) -> BridgeCredential:
    with _lock:
        provider = _credential_provider
    if provider:
        return provider(rejected_token)
    token = get_access_token()
    return BridgeCredential(token, "available") if token else BridgeCredential()


def credential_revision() -> object:
    with _lock:
        provider = _revision_provider
    return provider() if provider else None
