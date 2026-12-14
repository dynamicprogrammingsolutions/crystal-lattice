"""Small request-setting views and explicitly inspected compiled instructions."""

from __future__ import annotations

from typing import Any, Mapping


def effective_run_context(
    config: Mapping[str, Any],
    state: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    request = state.get("request")
    request = request if isinstance(request, dict) else {}
    payload = request.get("payload")
    payload = payload if isinstance(payload, dict) else request
    session = (context or {}).get("session")
    metadata = session.get("metadata") if isinstance(session, dict) else {}
    metadata = metadata if isinstance(metadata, dict) else {}
    settings = {
        key: value
        for key, value in config.items()
        if "reasoning" in key.lower()
        and not any(
            word in key.lower()
            for word in ("secret", "password", "credential", "api_key", "auth")
        )
        and isinstance(value, (str, bool, int, float, type(None)))
    }
    reasoning = payload.get("reasoning")
    if isinstance(reasoning, dict) and isinstance(reasoning.get("effort"), str):
        settings["reasoning_effort"] = reasoning["effort"]
    model = payload.get("model", config.get("model"))
    return {
        "agent_id": metadata.get("agent_id"),
        "model": model if isinstance(model, str) else None,
        "reasoning_settings": settings,
    }


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            part["text"]
            for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    return ""


def compiled_request_instructions(
    native_messages: list[dict[str, Any]], state: Mapping[str, Any]
) -> str:
    """Read initialized instruction channels without exposing the request payload."""

    request = state.get("request")
    request = request if isinstance(request, dict) else {}
    payload = request.get("payload")
    payload = payload if isinstance(payload, dict) else {}
    channels = (
        request,
        payload,
        {"messages": native_messages},
    )
    for channel in channels:
        for key in ("instructions", "system"):
            text = _text(channel.get(key))
            if text:
                return text
        messages = channel.get("messages")
        if isinstance(messages, list):
            text = "\n\n".join(
                _text(message.get("content"))
                for message in messages
                if isinstance(message, dict)
                and message.get("role") in {"system", "developer"}
            )
            if text:
                return text
    return ""
