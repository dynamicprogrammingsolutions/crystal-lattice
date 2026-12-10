"""Anthropic server-side web search extension."""

from __future__ import annotations

from typing import Any

from agent_core.types import ProviderExtensionPlugin

from .server_web_tools import (
    append_server_tool,
    attach_stream_event,
    merge_projected_metadata,
    normalize_domains,
    optional_positive_int,
    project_server_web_metadata,
    stream_event,
    validate_domain_filters,
)

_STATE_KEY = "anthropic_server_web_search"
_TOOL_TYPE = "web_search_20250305"


def _descriptor(config: dict[str, Any]) -> dict[str, Any]:
    allowed = normalize_domains(
        config.get("anthropic_server_web_search_allowed_domains")
    )
    blocked = normalize_domains(
        config.get("anthropic_server_web_search_blocked_domains")
    )
    validate_domain_filters(allowed, blocked, tool_label="Anthropic server web search")
    descriptor: dict[str, Any] = {
        "type": _TOOL_TYPE,
        "name": "web_search",
    }
    if allowed:
        descriptor["allowed_domains"] = allowed
    if blocked:
        descriptor["blocked_domains"] = blocked
    max_uses = optional_positive_int(
        config.get("anthropic_server_web_search_max_uses"),
        key="anthropic_server_web_search_max_uses",
    )
    if max_uses is not None:
        descriptor["max_uses"] = max_uses

    location: dict[str, str] = {}
    for config_key, target_key in (
        ("anthropic_server_web_search_location_country", "country"),
        ("anthropic_server_web_search_location_city", "city"),
        ("anthropic_server_web_search_location_region", "region"),
        ("anthropic_server_web_search_location_timezone", "timezone"),
    ):
        value = config.get(config_key)
        if isinstance(value, str) and value.strip():
            location[target_key] = value.strip()
    if location:
        descriptor["user_location"] = {"type": "approximate", **location}
    return descriptor


class AnthropicWebSearchExtension(ProviderExtensionPlugin):
    name = "anthropic_web_search"
    version = "0.1.0"
    priority = 45

    def required_tags(self) -> list[str]:
        return ["provider:anthropic", "supports_anthropic_server_web_search"]

    def get_tags(
        self,
        config: dict[str, Any],
        models: list[dict[str, Any]],
    ) -> list[str]:
        return ["ext:anthropic_web_search"]

    def get_config_schema(self) -> dict[str, Any]:
        return {
            "enable_anthropic_server_web_search": {
                "type": "boolean",
                "default": False,
            },
            "anthropic_server_web_search_allowed_domains": {
                "type": "array",
                "items": {"type": "string"},
                "required": False,
            },
            "anthropic_server_web_search_blocked_domains": {
                "type": "array",
                "items": {"type": "string"},
                "required": False,
            },
            "anthropic_server_web_search_max_uses": {
                "type": "integer",
                "required": False,
            },
            "anthropic_server_web_search_location_country": {
                "type": "string",
                "required": False,
            },
            "anthropic_server_web_search_location_city": {
                "type": "string",
                "required": False,
            },
            "anthropic_server_web_search_location_region": {
                "type": "string",
                "required": False,
            },
            "anthropic_server_web_search_location_timezone": {
                "type": "string",
                "required": False,
            },
        }

    def get_ui_elements(
        self,
        config: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return [
            {
                "ui_type": "config",
                "type": "checkbox",
                "key": "enable_anthropic_server_web_search",
                "label": "Enable Anthropic server web search",
                "icon": "globe",
                "description": "Run web search on Anthropic's servers.",
                "rich_ui": {
                    "kind": "toggle",
                    "label": "Anthropic server search",
                    "show_label": False,
                    "placements": ["composer"],
                    "default_pinned": False,
                    "options": [
                        {
                            "value": False,
                            "label": "Off",
                            "icon": "globe",
                            "tone": "primary",
                        },
                        {
                            "value": True,
                            "label": "On",
                            "icon": "globe",
                            "tone": "success",
                        },
                    ],
                },
            },
            {
                "type": "text",
                "key": "anthropic_server_web_search_allowed_domains",
                "label": "Anthropic search allowed domains",
            },
            {
                "type": "text",
                "key": "anthropic_server_web_search_blocked_domains",
                "label": "Anthropic search blocked domains",
            },
            {
                "type": "number",
                "key": "anthropic_server_web_search_max_uses",
                "label": "Anthropic search maximum uses",
            },
            {
                "type": "text",
                "key": "anthropic_server_web_search_location_country",
                "label": "Anthropic search location country",
            },
            {
                "type": "text",
                "key": "anthropic_server_web_search_location_city",
                "label": "Anthropic search location city",
            },
            {
                "type": "text",
                "key": "anthropic_server_web_search_location_region",
                "label": "Anthropic search location region",
            },
            {
                "type": "text",
                "key": "anthropic_server_web_search_location_timezone",
                "label": "Anthropic search location timezone",
            },
            {
                "ui_type": "message_footer",
                "data": ("metadata.anthropic_server_web_usage.web_search_requests"),
                "template": "Anthropic searches: {{data}}",
                "condition": {
                    "not": {
                        "path": (
                            "metadata.anthropic_server_web_usage." "web_search_requests"
                        ),
                        "eq": 0,
                    }
                },
            },
        ]

    def init(self, config: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
        if config.get("enable_anthropic_server_web_search") is not True:
            return state
        return {
            **state,
            _STATE_KEY: {"descriptor": _descriptor(config)},
        }

    def initialize_request(
        self,
        native_messages: list[dict[str, Any]],
        state: dict[str, Any],
        *,
        context: dict[str, Any] | None = None,
    ):
        extension_state = state.get(_STATE_KEY)
        descriptor = (
            extension_state.get("descriptor")
            if isinstance(extension_state, dict)
            else None
        )
        if not isinstance(descriptor, dict):
            return list(native_messages), state
        return list(native_messages), append_server_tool(
            state,
            descriptor,
            name="web_search",
            type_prefix="web_search_",
        )

    def process_chunk(
        self,
        native_chunk: dict[str, Any] | None,
        partial_messages: list[dict[str, Any]],
        final_messages: list[dict[str, Any]],
        native_messages: list[dict[str, Any]],
        state: dict[str, Any],
    ):
        event = stream_event(native_chunk or {}, state, tool="web_search")
        return (
            attach_stream_event(partial_messages, event),
            list(final_messages),
            list(native_messages),
            state,
        )

    def from_native_messages(
        self,
        native_messages: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        state: dict[str, Any] | None = None,
        *,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if len(messages) != len(native_messages):
            return list(messages)
        output: list[dict[str, Any]] = []
        for native, message in zip(native_messages, messages):
            projection = project_server_web_metadata(native, tool="web_search")
            metadata = merge_projected_metadata(
                dict(message.get("metadata") or {}),
                projection,
            )
            output.append({**message, "metadata": metadata})
        return output


__all__ = ["AnthropicWebSearchExtension"]
