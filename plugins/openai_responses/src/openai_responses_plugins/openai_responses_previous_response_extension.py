"""Continue Responses API requests from the previous response.

With ``enable_previous_response_id`` on, every request after the first one in
a session sends ``previous_response_id`` (the id of the response that produced
the last assistant message) and only the input items that follow that message,
instead of replaying the whole history. The backend then has the earlier
context through that response; the usage's cached tokens show what it served.
Codex CLI relies on this continuation (over its WebSocket transport); this
extension makes it available over HTTP.

The trimmed input is request-only: the session history is unchanged. With an
API key the response must be stored for the id to resolve (``store`` stays at
its default). The ChatGPT (Codex) endpoint rejects the parameter over HTTP
("Unsupported parameter: previous_response_id"): its continuation exists only
on Codex's WebSocket transport, so the option is ignored with ChatGPT auth.
Nothing changes for a session's first request or when the last assistant
message has no response id.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from agent_core.types import ProviderExtensionPlugin

ENABLE_KEY = "enable_previous_response_id"
PREVIOUS_RESPONSE_ID = "previous_response_id"


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(value, (int, float)):
        return bool(value)
    return False


def effective_auth_mode(config: Any) -> str:
    """``"chatgpt"`` or ``"api"``, as the provider resolves it."""

    if not isinstance(config, dict):
        return "api"
    raw = config.get("_openai_responses_effective_auth_mode")
    if isinstance(raw, str) and raw.strip().lower() in {"api", "chatgpt"}:
        return raw.strip().lower()
    requested = config.get("auth_mode")
    if not isinstance(requested, str):
        return "api"
    normalized = requested.strip().lower()
    return "chatgpt" if normalized == "chatgpt" else "api"


# Response output items the provider stamps with the response id. A tool-call
# turn ends in a tool call item followed by its outputs, so the anchor is not
# always an assistant message; every Responses output item type is listed so a
# ``custom_tool_call`` (Codex-style tools) chains like a ``function_call``.
_CONTINUATION_ITEM_TYPES = (
    "message",
    "function_call",
    "custom_tool_call",
    "local_shell_call",
    "computer_call",
    "web_search_call",
    "file_search_call",
    "code_interpreter_call",
    "image_generation_call",
    "mcp_call",
)


def continuation_point(
    native_messages: List[Dict[str, Any]],
) -> Tuple[int, Optional[str]]:
    """Index and response id of the last response output item that has one.

    That is the last assistant message, or the last ``function_call`` when the
    response asked for tools; everything after it is what a continuation sends.
    """

    index = -1
    response_id: Optional[str] = None
    for position, item in enumerate(native_messages):
        if (
            not isinstance(item, dict)
            or item.get("type") not in _CONTINUATION_ITEM_TYPES
        ):
            continue
        if item.get("type") == "message" and item.get("role") != "assistant":
            continue
        metadata = item.get("_metadata")
        candidate = metadata.get("response_id") if isinstance(metadata, dict) else None
        if isinstance(candidate, str) and candidate:
            index, response_id = position, candidate
    return index, response_id


def wire_transport(config: Any) -> str:
    """``"websocket"`` or ``"http"``, with the provider's default applied.

    An explicit ``provider_transport`` wins; unset means the WebSocket for
    ChatGPT auth (the transport the Codex backend needs) and HTTP otherwise.
    """

    if not isinstance(config, dict):
        return "http"
    raw = config.get("provider_transport")
    value = raw.strip().lower() if isinstance(raw, str) else ""
    if value == "websocket":
        return "websocket"
    if value in ("sdk", "requests", "http"):
        return "http"
    return "websocket" if effective_auth_mode(config) == "chatgpt" else "http"


def continuation_enabled(config: Any) -> bool:
    """``enable_previous_response_id``: explicit value wins; unset means on for
    the WebSocket transport (where the backend serves it) and off over HTTP."""

    if isinstance(config, dict) and ENABLE_KEY in config:
        return _truthy(config.get(ENABLE_KEY))
    return wire_transport(config) == "websocket"


def prepare_previous_response_request(
    native_messages: List[Dict[str, Any]], state: Dict[str, Any]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    raw_config = state.get("config")
    config: Dict[str, Any] = raw_config if isinstance(raw_config, dict) else {}
    if not continuation_enabled(config):
        return native_messages, state
    if wire_transport(config) == "websocket":
        # The provider chains over its pooled socket connection itself; the
        # continuation depends on which response that connection produced.
        return native_messages, state
    if effective_auth_mode(config) == "chatgpt":
        # Rejected by the ChatGPT endpoint over HTTP (400 "Unsupported
        # parameter"); ChatGPT continuation exists on the WebSocket only.
        return native_messages, state
    index, response_id = continuation_point(native_messages)
    if response_id is None:
        return native_messages, state
    trailing = [item for item in native_messages[index + 1 :]]
    if not trailing:
        return native_messages, state
    raw_request = state.get("request")
    request: Dict[str, Any] = raw_request if isinstance(raw_request, dict) else {}
    payload = dict(request.get("payload") or {})
    if payload.get(PREVIOUS_RESPONSE_ID) == response_id:
        return trailing, state
    request = {**request, "payload": {**payload, PREVIOUS_RESPONSE_ID: response_id}}
    return trailing, {**state, "request": request}


class OpenAIResponsesPreviousResponseExtension(ProviderExtensionPlugin):
    """Sends ``previous_response_id`` and only the items after that response."""

    def __init__(self) -> None:
        super().__init__()
        self.name = "openai_responses_previous_response"
        self.version = "0.1.0"

    def get_tags(
        self, config: Dict[str, Any], models: List[Dict[str, Any]]
    ) -> List[str]:
        _ = config, models
        return ["ext:openai_responses_previous_response"]

    def required_tags(self) -> List[str]:
        return ["openai_responses"]

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            ENABLE_KEY: {
                "type": "boolean",
                "required": False,
                "default": "websocket: true, http: false",
                "title": "Continue from the previous response",
                "description": (
                    "Send previous_response_id (the response behind the session's "
                    "last output) and only the input items after it, instead of "
                    "replaying the whole history. The session history itself is "
                    "unchanged. Unset: on for the WebSocket transport (the default "
                    "for ChatGPT auth), off over HTTP; with ChatGPT auth over HTTP "
                    "the parameter is never sent (the endpoint rejects it)."
                ),
            }
        }

    def get_ui_elements(
        self,
        config: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
        models: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        _ = context, models
        effective = config if isinstance(config, dict) else {}
        if effective.get("show_previous_response_ui") is False:
            return []
        if (
            effective_auth_mode(effective) == "chatgpt"
            and wire_transport(effective) == "http"
        ):
            # Ineffective there: the ChatGPT endpoint rejects the parameter over HTTP.
            return []
        return [
            {
                "type": "checkbox",
                "key": ENABLE_KEY,
                "label": "Continue from the previous response",
                "default": continuation_enabled(effective),
            }
        ]

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        _ = config
        return state

    def prepare_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        _ = context
        return prepare_previous_response_request(native_messages, state)

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Optional[Dict[str, Any]] = None,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        _ = messages, state, context
        return native_messages

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
        state: Optional[Dict[str, Any]] = None,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        _ = native_messages, state, context
        return messages
