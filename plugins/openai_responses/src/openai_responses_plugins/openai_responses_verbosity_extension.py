"""OpenAI Responses verbosity extension.

Injects Responses API ``text.verbosity`` for models that advertise the
``supports_verbosity`` capability tag.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from agent_core.types import ProviderExtensionPlugin

from .openai_responses_codex_models import (
    VERBOSITY_LEVELS,
    model_controls,
    setting_default_description,
)


class OpenAIResponsesVerbosityExtension(ProviderExtensionPlugin):
    name: str = "openai_responses_verbosity"
    version: str = "0.1.0"
    priority: int = 50

    def get_tags(
        self, config: Dict[str, Any], models: List[Dict[str, Any]]
    ) -> List[str]:
        return ["ext:openai_responses_verbosity"]

    def required_tags(self) -> List[str]:
        return ["openai_responses", "supports_verbosity"]

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "verbosity": {
                "type": "string",
                "required": False,
                "enum": list(VERBOSITY_LEVELS),
                "description": "Response verbosity level for supported models.",
            }
        }

    def get_ui_elements(
        self,
        config: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        models: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        if isinstance(tags, list) and "ext:openai_responses_verbosity" not in tags:
            return []
        if isinstance(config, dict) and config.get("show_verbosity_ui") is False:
            return []
        controls = model_controls(config.get("model") if config else None)
        if not controls.verbosity:
            return []
        options = [{"value": value, "label": value} for value in controls.verbosity]
        return [
            {
                "ui_type": "config",
                "type": "select",
                "key": "verbosity",
                "label": "Verbosity",
                "icon": "align-left",
                "description": setting_default_description(controls.default_verbosity),
                "options": options,
                "rich_ui": {
                    "kind": "dropdown",
                    "label": "Verbosity",
                    "show_label": False,
                    "show_icon": True,
                    "options": options,
                    "placements": ["composer"],
                    "default_pinned": True,
                },
            }
        ]

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        verbosity = config.get("verbosity")
        if (
            isinstance(verbosity, str)
            and verbosity in model_controls(config.get("model")).verbosity
        ):
            return {**state, "openai_responses_verbosity": {"verbosity": verbosity}}
        return state

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        return list(native_messages)

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        return list(messages)

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        cfg = state.get("openai_responses_verbosity") or {}
        verbosity = cfg.get("verbosity")
        if not isinstance(verbosity, str) or verbosity not in VERBOSITY_LEVELS:
            return list(native_messages), state

        request = state.get("request") or {}
        payload = dict(request.get("payload", {}))

        text = payload.get("text")
        config = state.get("config") or {}
        options = config.get("request_options") or {}
        raw_text = options.get("text") if isinstance(options, dict) else None
        payload["text"] = {
            **(text if isinstance(text, dict) else {"format": {"type": "text"}}),
            "verbosity": verbosity,
        }
        if isinstance(raw_text, dict):
            # RequestOptions applies later. Preserve its explicit text fields
            # while supplying verbosity if the raw block does not specify it.
            config = {
                **config,
                "request_options": {
                    **options,
                    "text": {**payload["text"], **raw_text},
                },
            }
        return list(native_messages), {
            **state,
            "config": config,
            "request": {**request, "payload": payload},
        }
