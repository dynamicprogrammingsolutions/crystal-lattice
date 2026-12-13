"""Configure and inspect the schemas offered to a model."""

from __future__ import annotations

import json
from typing import Any

from agent_core.types import FeaturePlugin, Session, ToolDescriptor
from .policy import prepare, prepare_payload


class ToolSchemaControl(FeaturePlugin):
    name = "tool_schema_control"
    version = "0.1.0"
    priority = 1000

    def get_config_schema(self) -> dict[str, Any]:
        return {
            key: {"type": "object", "default": {}, "description": description}
            for key, description in (
                (
                    "tool_schema_defaults",
                    "Configured tool descriptions, input descriptions and availability.",
                ),
                ("tool_schema_overrides", "Explicit edits to individual tool fields."),
            )
        }

    def get_actions(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            {
                "id": "inspect_tools",
                "label": "Inspect tools",
                "description": "Show the effective tool schemas for this session.",
                "inputs": {},
                "mutates_session": False,
            }
        ]

    def get_ui_elements(
        self,
        config: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return [
            {
                "ui_type": "session_action",
                "id": "inspect_tools",
                "action_id": "inspect_tools",
                "label": "Inspect tools",
                "icon": "list",
                "order": 96,
            }
        ]

    def prepare_tools(
        self,
        config: dict[str, Any],
        tools: list[ToolDescriptor],
        context: dict[str, Any] | None = None,
    ) -> list[ToolDescriptor]:
        return prepare(config, tools, (context or {}).get("available_tools", tools))

    def prepare_request(
        self,
        native_messages: list[dict[str, Any]],
        state: dict[str, Any],
        *,
        context: dict[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        context = context or {}
        config = context.get("config") or state.get("config") or {}
        inspect = bool(context.get("tool_schema_inspection"))
        if not inspect and not any(
            config.get(k)
            for k in (
                "tool_schema_defaults",
                "tool_schema_overrides",
                "disable_all_tools",
            )
        ):
            return native_messages, state
        request = state.get("request") or {}
        payload = request.get("payload") or {}
        updated, data = prepare_payload(
            config,
            payload,
            context.get("available_tools", []),
            context.get("tools", []),
            inspect=inspect,
        )
        state = {**state, "request": {**request, "payload": updated}}
        if inspect:
            state = {**state, "tool_schema_inspection": data}
        return native_messages, state

    def execute_action(
        self,
        action_id: str,
        session: Session,
        native_messages: list[dict[str, Any]],
        params: dict[str, Any],
        context: dict[str, Any] | None,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        if action_id != "inspect_tools":
            raise KeyError(action_id)
        if not context:
            raise RuntimeError("Tool inspection requires session action context")
        _, prepared = context["core"].initialize_action_request(
            native_messages,
            state,
            context["request_runtime"],
            {
                **context["request_context"],
                "system_message_inspection": True,
                "tool_schema_inspection": True,
            },
            prepare=True,
        )
        data = prepared["tool_schema_inspection"]
        lines = []
        for row in data["tools"]:
            label = "advertised" if row["advertised"] else "unavailable"
            lines.append(
                f"{row['tool_name']} ({label})\n"
                + json.dumps(
                    row.get("provider_schema") or row["effective"],
                    indent=2,
                    ensure_ascii=False,
                )
            )
        if data["inactive"]:
            lines.append("Inactive settings: " + ", ".join(data["inactive"]))
        return {
            "status": "ok",
            "data": data,
            "display": {
                "display_id": "tool-schemas",
                "title": "Tool schemas",
                "format": "text",
                "body": "\n\n".join(lines) or "No tools available.",
                "presentation": "modal",
                "variant": "info",
                "dismissible": True,
            },
        }
