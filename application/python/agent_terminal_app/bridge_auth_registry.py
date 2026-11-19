"""Process-local bridge account access-token provider registry."""

from __future__ import annotations

import threading
from typing import Callable


AccessTokenProvider = Callable[[], str | None]

_lock = threading.RLock()
_provider: AccessTokenProvider | None = None


def register_access_token_provider(provider: AccessTokenProvider) -> None:
    if not callable(provider):
        raise TypeError("bridge access token provider must be callable")
    global _provider
    with _lock:
        _provider = provider


def unregister_access_token_provider(provider: AccessTokenProvider) -> None:
    global _provider
    with _lock:
        if _provider is provider:
            _provider = None


def get_access_token() -> str | None:
    with _lock:
        provider = _provider
    if provider is None:
        return None
    token = provider()
    return token if isinstance(token, str) and token else None
