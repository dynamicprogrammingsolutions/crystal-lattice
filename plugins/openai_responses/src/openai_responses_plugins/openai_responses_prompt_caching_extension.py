"""OpenAI Responses prompt caching extension.

Owns prompt-cache request shaping plus the session-owned prompt cache key
lifecycle described in subtask 130.
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

from agent_core.types import ProviderExtensionPlugin, Session


_ENABLE_KEY = "enable_prompt_cache_key"
_PROMPT_CACHE_KEY = "prompt_cache_key"
_RETENTION_24H_KEY = "enable_prompt_cache_retention_24h"
_RETENTION_VALUE = "24h"
_CACHE_MODE_KEY = "prompt_cache_mode"
_CACHE_TTL_KEY = "prompt_cache_ttl"
_CACHE_BREAKPOINTS_KEY = "prompt_cache_breakpoints"
_CACHE_TOOL_OUTPUT_BREAKPOINT_KEY = "prompt_cache_tool_output_breakpoint"
_CACHE_OPTIONS_FIELD = "prompt_cache_options"
_BREAKPOINT_FIELD = "prompt_cache_breakpoint"
_CACHE_MODES = ("implicit", "explicit")
_CACHE_TTLS = ("30m", "12h")
_CACHE_BREAKPOINT_POLICIES = ("none", "auto")
# OpenAI creates at most four cache writes per request; an implicit breakpoint
# (latest eligible message) uses one of them, leaving three for explicit ones.
_MAX_CACHE_WRITES = 4
_MIN_EXPLICIT_CACHE_MODEL_VERSION = (5, 6)
_MODEL_VERSION_PATTERN = re.compile(r"^gpt-(\d+)\.(\d+)")


def _effective_auth_mode(config: Dict[str, Any]) -> str:
    raw = config.get("_openai_responses_effective_auth_mode")
    if isinstance(raw, str) and raw.strip().lower() in {"api", "chatgpt"}:
        return raw.strip().lower()
    requested = config.get("auth_mode")
    if not isinstance(requested, str):
        return "api"
    normalized = requested.strip().lower()
    if normalized == "api_key":
        return "api"
    if normalized == "chatgpt":
        return "chatgpt"
    return "api"


def model_supports_explicit_cache(model: Any) -> bool:
    """Explicit breakpoints and the TTL options exist on GPT-5.6 and later."""
    match = _MODEL_VERSION_PATTERN.match(model if isinstance(model, str) else "")
    if match is None:
        return False
    return (
        int(match.group(1)),
        int(match.group(2)),
    ) >= _MIN_EXPLICIT_CACHE_MODEL_VERSION


def _normalize_choice(
    config: Dict[str, Any], key: str, allowed: Tuple[str, ...]
) -> Optional[str]:
    raw = config.get(key)
    if not isinstance(raw, str):
        return None
    normalized = raw.strip().lower()
    return normalized if normalized in allowed else None


def _is_message_item(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    item_type = item.get("type")
    if isinstance(item_type, str) and item_type and item_type != "message":
        return False
    return isinstance(item.get("role"), str)


def _mark_message_breakpoint(
    item: Dict[str, Any], ttl: Optional[str]
) -> Dict[str, Any]:
    """Return a copy of a message item whose last text block carries a breakpoint.

    Only the item, its content list and the marked block are copied; the
    stored history is never modified.
    """
    marker: Dict[str, Any] = {"mode": "explicit"}
    if ttl:
        marker["ttl"] = ttl
    content = item.get("content")
    if isinstance(content, str):
        blocks: List[Any] = [{"type": "input_text", "text": content}]
    elif isinstance(content, list) and content:
        blocks = list(content)
    else:
        return item
    index = len(blocks) - 1
    while index >= 0 and not (
        isinstance(blocks[index], dict) and blocks[index].get("type") == "input_text"
    ):
        index -= 1
    if index < 0:
        return item
    block = dict(blocks[index])
    block[_BREAKPOINT_FIELD] = marker
    blocks[index] = block
    return {**item, "content": blocks}


def _mark_tool_output_breakpoint(
    item: Dict[str, Any], ttl: Optional[str]
) -> Dict[str, Any]:
    marker: Dict[str, Any] = {"mode": "explicit"}
    if ttl:
        marker["ttl"] = ttl
    return {**item, _BREAKPOINT_FIELD: marker}


def place_prompt_cache_breakpoints(
    items: List[Any],
    *,
    mode: str,
    ttl: Optional[str] = None,
    include_tool_output: bool = False,
) -> List[Any]:
    """Return the input items with explicit breakpoints on the stable prefix.

    ``auto`` places at most three (implicit mode) or four (explicit mode)
    breakpoints, in prefix order: the end of the initial developer block, the
    last user message, and optionally the latest tool output. Items that are
    not messages with an ``input_text`` block are left untouched. Stored
    markers are never carried over: the result is rebuilt from the input.
    """
    budget = _MAX_CACHE_WRITES - (1 if mode == "implicit" else 0)
    if budget <= 0 or not items:
        return list(items)

    developer_end = 0
    for item in items:
        if _is_message_item(item) and item.get("role") in {"developer", "system"}:
            developer_end += 1
        else:
            break
    last_user = None
    last_tool_output = None
    for index, item in enumerate(items):
        if _is_message_item(item) and item.get("role") == "user":
            last_user = index
        if isinstance(item, dict) and item.get("type") == "function_call_output":
            last_tool_output = index

    targets: List[int] = []
    if developer_end:
        targets.append(developer_end - 1)
    if last_user is not None and last_user != developer_end - 1:
        targets.append(last_user)
    if include_tool_output and last_tool_output is not None:
        targets.append(last_tool_output)
    # Spend the budget on the latest boundaries first: they cover the largest
    # prefix and therefore the most tokens per write.
    targets = sorted(set(targets), reverse=True)[:budget]

    result = list(items)
    for index in sorted(targets):
        item = result[index]
        if not isinstance(item, dict):
            continue
        if item.get("type") == "function_call_output":
            result[index] = _mark_tool_output_breakpoint(item, ttl)
        elif _is_message_item(item):
            result[index] = _mark_message_breakpoint(item, ttl)
    return result


def prepare_prompt_cache_request(
    native_messages: List[Dict[str, Any]], state: Dict[str, Any]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Request-only cache shaping for the ``prepare_request`` hook.

    Applies the configured cache mode, TTL and breakpoints to the outgoing
    native messages and to ``state["request"]["payload"]``. The core never
    persists the hook result, so the stored history stays free of
    ``prompt_cache_breakpoint`` markers. Returns the inputs unchanged when
    nothing is configured, the values are invalid, the request goes to the
    ChatGPT endpoint (which rejects the fields), or the model predates
    GPT-5.6.
    """
    raw_config = state.get("config")
    config: Dict[str, Any] = raw_config if isinstance(raw_config, dict) else {}
    raw_request = state.get("request")
    request: Dict[str, Any] = raw_request if isinstance(raw_request, dict) else {}
    raw_payload = request.get("payload")
    payload: Dict[str, Any] = dict(raw_payload) if isinstance(raw_payload, dict) else {}
    mode = _normalize_choice(config, _CACHE_MODE_KEY, _CACHE_MODES) or "implicit"
    ttl = _normalize_choice(config, _CACHE_TTL_KEY, _CACHE_TTLS)
    policy = (
        _normalize_choice(config, _CACHE_BREAKPOINTS_KEY, _CACHE_BREAKPOINT_POLICIES)
        or "none"
    )
    include_tool_output = _truthy_value(config.get(_CACHE_TOOL_OUTPUT_BREAKPOINT_KEY))
    if mode == "implicit" and ttl is None and policy == "none":
        return native_messages, state
    if _effective_auth_mode(config) == "chatgpt":
        # The ChatGPT endpoint rejects prompt_cache_options and
        # prompt_cache_breakpoint with 400 "not supported on this model"
        # (verified 2026-12-02 on gpt-5.6-luna, gpt-6.1-terra, gpt-6.2-sol),
        # so the explicit controls apply to API-key requests only.
        return native_messages, state
    if not model_supports_explicit_cache(payload.get("model") or config.get("model")):
        return native_messages, state

    options: Dict[str, Any] = {}
    raw_options = payload.get(_CACHE_OPTIONS_FIELD)
    if isinstance(raw_options, dict):
        options.update(raw_options)
    if mode == "explicit":
        options["mode"] = "explicit"
    if ttl:
        options["ttl"] = ttl

    next_messages = native_messages
    if policy == "auto":
        next_messages = place_prompt_cache_breakpoints(
            native_messages,
            mode=mode,
            ttl=ttl,
            include_tool_output=include_tool_output,
        )
    next_payload = dict(payload)
    if options:
        next_payload[_CACHE_OPTIONS_FIELD] = options
    return next_messages, {**state, "request": {**request, "payload": next_payload}}


def _truthy_value(value: Any) -> bool:
    return bool(value) and str(value).strip().lower() not in {"0", "false", "no", "off"}


class OpenAIResponsesPromptCachingExtension(ProviderExtensionPlugin):
    name: str = "openai_responses_prompt_caching"
    version: str = "0.1.0"
    priority: int = 55

    def get_tags(
        self, config: Dict[str, Any], models: List[Dict[str, Any]]
    ) -> List[str]:
        _ = config, models
        return ["ext:openai_responses_prompt_caching"]

    def required_tags(self) -> List[str]:
        return ["openai_responses"]

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            _ENABLE_KEY: {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "Enable session-owned prompt cache key injection.",
            },
            _PROMPT_CACHE_KEY: {
                "type": "string",
                "required": False,
                "description": "Session-owned OpenAI prompt cache key.",
            },
            _RETENTION_24H_KEY: {
                "type": "boolean",
                "required": False,
                "description": "Request 24-hour prompt cache retention for eligible requests.",
            },
            _CACHE_MODE_KEY: {
                "type": "string",
                "required": False,
                "default": "implicit",
                "description": "Prompt cache mode for GPT-5.6 and later: implicit (default) or explicit.",
            },
            _CACHE_TTL_KEY: {
                "type": "string",
                "required": False,
                "description": "Prompt cache TTL for GPT-5.6 and later: 30m or 12h. Omit for the backend default.",
            },
            _CACHE_BREAKPOINTS_KEY: {
                "type": "string",
                "required": False,
                "default": "none",
                "description": "Place explicit prompt cache breakpoints on the stable prefix (auto) or none.",
            },
            _CACHE_TOOL_OUTPUT_BREAKPOINT_KEY: {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": "Also place an explicit breakpoint on the latest tool output.",
            },
        }

    def get_ui_elements(
        self,
        config: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        models: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        _ = config, tags, models
        return [
            {
                "type": "checkbox",
                "key": _ENABLE_KEY,
                "label": "Enable prompt cache key",
            },
            {
                "type": "text",
                "key": _PROMPT_CACHE_KEY,
                "label": "Prompt cache key",
            },
            {
                "type": "checkbox",
                "key": _RETENTION_24H_KEY,
                "label": "Use 24-hour prompt cache retention",
            },
            {
                "type": "select",
                "key": _CACHE_MODE_KEY,
                "label": "Prompt cache mode",
                "options": [
                    {"value": "implicit", "label": "Implicit (default)"},
                    {"value": "explicit", "label": "Explicit breakpoints only"},
                ],
            },
            {
                "type": "select",
                "key": _CACHE_TTL_KEY,
                "label": "Prompt cache TTL",
                "options": [
                    {"value": "", "label": "Backend default"},
                    {"value": "30m", "label": "30 minutes"},
                    {"value": "12h", "label": "12 hours"},
                ],
            },
            {
                "type": "select",
                "key": _CACHE_BREAKPOINTS_KEY,
                "label": "Explicit cache breakpoints",
                "options": [
                    {"value": "none", "label": "None"},
                    {"value": "auto", "label": "Developer block and last user message"},
                ],
            },
            {
                "type": "checkbox",
                "key": _CACHE_TOOL_OUTPUT_BREAKPOINT_KEY,
                "label": "Also break the cache at the latest tool output",
            },
            {
                "ui_type": "session_action",
                "id": "regenerate_prompt_cache_key",
                "label": "Regenerate prompt cache key",
                "icon": "refresh-cw",
                "order": 47,
                "action_id": "regenerate_prompt_cache_key",
                "action_owner": "provider_extension",
                "fixed_params": {},
                "param_map": {
                    "session_id": "$session.session_id",
                },
                "rich_ui": {
                    "kind": "button",
                    "placements": ["session_settings"],
                    "anchor_key": _PROMPT_CACHE_KEY,
                    "position": "after",
                },
            },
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
        return prepare_prompt_cache_request(native_messages, state)

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        _ = messages
        return native_messages

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        _ = native_messages
        return messages

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        config = state.get("config") if isinstance(state.get("config"), dict) else {}
        request = state.get("request") or {}
        payload = dict(request.get("payload", {}))
        changed = False
        chatgpt_mode = _effective_auth_mode(config) == "chatgpt"

        if self._prompt_cache_key_enabled(config):
            prompt_cache_key = self._normalized_prompt_cache_key(config)
            if prompt_cache_key is not None:
                if payload.get(_PROMPT_CACHE_KEY) != prompt_cache_key:
                    payload[_PROMPT_CACHE_KEY] = prompt_cache_key
                    changed = True
            else:
                if _PROMPT_CACHE_KEY in payload:
                    payload.pop(_PROMPT_CACHE_KEY, None)
                    changed = True
        else:
            if _PROMPT_CACHE_KEY in payload:
                payload.pop(_PROMPT_CACHE_KEY, None)
                changed = True

        if not chatgpt_mode and self._truthy(config.get(_RETENTION_24H_KEY)):
            if payload.get("prompt_cache_retention") != _RETENTION_VALUE:
                payload["prompt_cache_retention"] = _RETENTION_VALUE
                changed = True
        else:
            if "prompt_cache_retention" in payload:
                payload.pop("prompt_cache_retention", None)
                changed = True

        if not changed:
            return native_messages, state

        return native_messages, {**state, "request": {**request, "payload": payload}}

    def get_actions(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        _ = state
        return [
            {
                "id": "ensure_prompt_cache_key",
                "label": "Ensure prompt cache key",
                "inputs": {},
                "trigger": ["session_create", "request_prepare"],
            },
            {
                "id": "regenerate_prompt_cache_key",
                "label": "Regenerate prompt cache key",
                "description": "Generate a fresh session-owned prompt cache key.",
                "inputs": {},
            },
        ]

    def execute_action(
        self,
        action_id: str,
        session: Session,
        native_messages: List[Dict[str, Any]],
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Dict[str, Any]:
        _ = params, context
        config = state.get("config") if isinstance(state.get("config"), dict) else {}

        if action_id == "ensure_prompt_cache_key":
            return self._ensure_prompt_cache_key(session, native_messages, config)

        if action_id == "regenerate_prompt_cache_key":
            next_key = self._generate_prompt_cache_key()
            return {
                "native_messages": native_messages,
                "session_metadata": self._session_metadata_with_overrides(
                    session,
                    {_PROMPT_CACHE_KEY: next_key},
                ),
                "message": "Regenerated prompt cache key",
            }

        raise ValueError(f"Unknown action_id {action_id!r}")

    def _ensure_prompt_cache_key(
        self,
        session: Session,
        native_messages: List[Dict[str, Any]],
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self._prompt_cache_key_enabled(config):
            return {"native_messages": native_messages}

        if self._current_session_prompt_cache_key(session) is not None:
            return {"native_messages": native_messages}

        next_key = self._generate_prompt_cache_key()
        return {
            "native_messages": native_messages,
            "session_metadata": self._session_metadata_with_overrides(
                session,
                {_PROMPT_CACHE_KEY: next_key},
            ),
        }

    def _session_metadata_with_overrides(
        self,
        session: Session,
        overrides_patch: Dict[str, Any],
    ) -> Dict[str, Any]:
        metadata = dict(session.metadata) if isinstance(session.metadata, dict) else {}
        current_overrides = metadata.get("overrides")
        normalized_overrides = (
            current_overrides if isinstance(current_overrides, dict) else {}
        )
        metadata["overrides"] = {**normalized_overrides, **overrides_patch}
        return metadata

    def _current_session_prompt_cache_key(self, session: Session) -> Optional[str]:
        metadata = session.metadata if isinstance(session.metadata, dict) else {}
        overrides = metadata.get("overrides")
        if not isinstance(overrides, dict):
            return None
        return self._normalized_prompt_cache_key(overrides)

    @staticmethod
    def _truthy(value: Any) -> bool:
        return value is True

    def _prompt_cache_key_enabled(self, config: Dict[str, Any]) -> bool:
        raw = config.get(_ENABLE_KEY)
        return raw is not False

    @staticmethod
    def _normalized_prompt_cache_key(config: Dict[str, Any]) -> Optional[str]:
        raw = config.get(_PROMPT_CACHE_KEY)
        if not isinstance(raw, str):
            return None
        cleaned = raw.strip()
        return cleaned or None

    @staticmethod
    def _generate_prompt_cache_key() -> str:
        return f"opcache_{uuid.uuid4().hex}"
