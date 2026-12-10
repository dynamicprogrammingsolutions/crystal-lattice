from __future__ import annotations

import os
from dataclasses import dataclass
import uuid
from typing import Any, Dict, Optional

try:
    from openai import AsyncOpenAI, OpenAI
except ImportError:
    AsyncOpenAI = None
    OpenAI = None


DEFAULT_API_BASE_URL = "https://api.openai.com/v1"
DEFAULT_CHATGPT_BASE_URL = "https://chatgpt.com/backend-api/codex"
DEFAULT_TIMEOUT = 60.0


@dataclass(frozen=True)
class PreparedResponsesInput:
    input_items: list[Dict[str, Any]]
    instructions: Optional[str]


def normalize_auth_mode(raw: Any) -> str:
    if not isinstance(raw, str):
        return "api"
    normalized = raw.strip().lower()
    if normalized == "api_key":
        return "api"
    if normalized in {"api", "chatgpt", "auto"}:
        return normalized
    return "api"


def effective_auth_mode(config: Dict[str, Any]) -> str:
    raw = config.get("_openai_responses_effective_auth_mode")
    if isinstance(raw, str) and raw.strip().lower() in {"api", "chatgpt"}:
        return raw.strip().lower()
    requested = normalize_auth_mode(config.get("auth_mode"))
    return "chatgpt" if requested == "chatgpt" else "api"


def resolve_api_key(config: Dict[str, Any]) -> str:
    mode = effective_auth_mode(config)
    if mode == "chatgpt":
        access_token = config.get("chatgpt_access_token")
        if isinstance(access_token, str) and access_token.strip():
            return access_token.strip()
        raise ValueError(
            "[openai_responses_provider] chatgpt auth_mode requires a valid saved ChatGPT login"
        )

    api_key = config.get("api_key") or os.getenv("OPENAI_API_KEY")
    if not isinstance(api_key, str) or not api_key.strip():
        requested_mode = normalize_auth_mode(config.get("auth_mode"))
        if requested_mode == "auto":
            raise ValueError(
                "[openai_responses_provider] auto auth_mode requires either a saved ChatGPT login or config.api_key / OPENAI_API_KEY"
            )
        raise ValueError(
            "[openai_responses_provider] api_key is required (config.api_key or OPENAI_API_KEY)"
        )
    return api_key.strip()


def resolve_base_url(config: Dict[str, Any]) -> str:
    mode = effective_auth_mode(config)
    if mode == "chatgpt":
        base_url = (
            config.get("chatgpt_base_url")
            or config.get("base_url")
            or DEFAULT_CHATGPT_BASE_URL
        )
    else:
        base_url = (
            config.get("api_base_url") or config.get("base_url") or DEFAULT_API_BASE_URL
        )
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError(
            "[openai_responses_provider] base_url must be a non-empty string"
        )
    return base_url.rstrip("/")


def chatgpt_default_headers(config: Dict[str, Any]) -> Dict[str, str]:
    if effective_auth_mode(config) != "chatgpt":
        return {}
    headers: Dict[str, str] = {}
    account_id = config.get("chatgpt_account_id")
    if isinstance(account_id, str) and account_id.strip():
        headers["ChatGPT-Account-Id"] = account_id.strip()
    originator = config.get("chatgpt_originator")
    if isinstance(originator, str) and originator.strip():
        headers["Originator"] = originator.strip()
    return headers


# Fixed namespace for deriving stable session ids from persisted session keys.
_SESSION_ID_NAMESPACE = uuid.UUID("5e1d7d3a-8b6f-4d2a-9c3b-0f6a2d7c9e11")


def session_routing_headers(session_key: Any) -> Dict[str, str]:
    """``session_id`` for a session: the ChatGPT backend's prompt-cache route.

    The backend routes prompt-cache lookups by this header. With it, a new
    connection sending the full history is served (98 % measured, 0 % without)
    and even plain HTTP requests hit (89–99 % of rounds, vs 20–30 % without);
    ``conversation_id`` and ``x-client-request-id`` add nothing. The id is a
    deterministic UUID derived from the persisted session key, so a restart
    reuses it.
    """

    key = str(session_key or "").strip()
    if not key:
        return {}
    return {"session_id": str(uuid.uuid5(_SESSION_ID_NAMESPACE, key))}


def authorization_header_value(config: Dict[str, Any], token: str) -> str:
    if effective_auth_mode(config) == "chatgpt":
        token_type = config.get("chatgpt_token_type")
        if isinstance(token_type, str) and token_type.strip():
            normalized = token_type.strip()
            if normalized.lower() == "bearer":
                normalized = "Bearer"
            return f"{normalized} {token}"
    return f"Bearer {token}"


def build_openai_sdk_client(
    config: Dict[str, Any],
    *,
    timeout: float,
    max_retries: Optional[int] = None,
) -> Any:
    if config.get("provider_transport") == "requests":
        from .requests_transport import RequestsOpenAIClient

        return RequestsOpenAIClient(
            api_key=resolve_api_key(config),
            base_url=resolve_base_url(config),
            timeout=timeout,
            default_headers=chatgpt_default_headers(config),
            max_retries=max_retries or 0,
            verify=config.get("tls_ca_bundle") or True,
        )
    if OpenAI is None:
        raise RuntimeError(
            "The OpenAI SDK is required unless provider_transport is requests"
        )
    kwargs: Dict[str, Any] = {
        "api_key": resolve_api_key(config),
        "base_url": resolve_base_url(config),
        "timeout": timeout,
    }
    default_headers = chatgpt_default_headers(config)
    if default_headers:
        kwargs["default_headers"] = default_headers
    if max_retries is not None:
        kwargs["max_retries"] = max_retries
    return OpenAI(**kwargs)


def build_async_openai_sdk_client(
    config: Dict[str, Any],
    *,
    timeout: float,
    max_retries: Optional[int] = None,
) -> Any:
    if config.get("provider_transport") == "requests":
        raise RuntimeError(
            "Async OpenAI operations are unavailable with provider_transport=requests"
        )
    if AsyncOpenAI is None:
        raise RuntimeError("The OpenAI SDK is required for async OpenAI operations")
    kwargs: Dict[str, Any] = {
        "api_key": resolve_api_key(config),
        "base_url": resolve_base_url(config),
        "timeout": timeout,
    }
    default_headers = chatgpt_default_headers(config)
    if default_headers:
        kwargs["default_headers"] = default_headers
    if max_retries is not None:
        kwargs["max_retries"] = max_retries
    return AsyncOpenAI(**kwargs)


def should_strip_leading_system_or_developer_message(
    config: Dict[str, Any],
) -> bool:
    return bool(config.get("strip_leading_system_or_developer_message", False))


def strip_leading_system_or_developer_message(
    native_messages: list[Dict[str, Any]],
) -> list[Dict[str, Any]]:
    if not native_messages:
        return native_messages
    first = native_messages[0]
    if not isinstance(first, dict):
        return native_messages
    item_type = first.get("type")
    if isinstance(item_type, str) and item_type and item_type != "message":
        return native_messages
    role = first.get("role")
    if role not in {"system", "developer"}:
        return native_messages
    return list(native_messages[1:])


def is_system_or_developer_message(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    item_type = item.get("type")
    if isinstance(item_type, str) and item_type and item_type != "message":
        return False
    return item.get("role") in {"system", "developer"}


def prepare_input_and_instructions_for_endpoint(
    native_messages: list[Dict[str, Any]],
    instructions: Optional[str],
    config: Dict[str, Any],
) -> PreparedResponsesInput:
    """Return the request ``input`` items and top-level ``instructions``.

    A leading system/developer message stays the first ``input`` item for
    every auth mode, including ChatGPT. The Responses prompt cache covers
    it there, whereas GPT-6.2 models bill the top-level ``instructions``
    field at the uncached rate on every request. Only the explicit
    ``strip_leading_system_or_developer_message`` option removes it, for
    setups where ``instructions`` replace older persisted system messages.

    The ChatGPT endpoint rejects ``system`` input messages, so in ChatGPT
    mode a leading ``system`` item is sent with the ``developer`` role. The
    rewrite applies to the outgoing copy only; stored native history keeps
    the ``system`` item.
    """
    if should_strip_leading_system_or_developer_message(config):
        return PreparedResponsesInput(
            input_items=strip_leading_system_or_developer_message(native_messages),
            instructions=instructions,
        )

    input_items = native_messages
    if (
        effective_auth_mode(config) == "chatgpt"
        and native_messages
        and is_system_or_developer_message(native_messages[0])
        and native_messages[0].get("role") == "system"
    ):
        input_items = [dict(native_messages[0], role="developer"), *native_messages[1:]]

    return PreparedResponsesInput(
        input_items=input_items,
        instructions=instructions,
    )
