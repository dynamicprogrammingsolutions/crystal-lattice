"""OpenAI Responses Fast mode extension.

Owns Fast mode configuration and request-state injection. Fast mode offers
the speed processing tiers: ``fast`` (the default) and ``ultrafast``. The
current service-tier name for the fast tier is ``fast``; the previous name
``priority`` is obsolete upstream and kept there only for compatibility.
The official API accepts ``fast``, but the ChatGPT backend
(``chatgpt.com/backend-api/codex``) rejects it with a 400 and only
accepts the legacy ``priority`` name, so the fast tier's wire value is
auth-mode dependent: ``fast`` for API-key auth and ``priority`` for
ChatGPT auth. The ultrafast tier uses the single wire value ``ultrafast``
for both auth modes. Responses may report either fast-tier name (the
official API still reports ``priority``), and reported tiers resolve
their prices through the pricing snapshot's tier normalization. Fast mode
applies to both API-key and ChatGPT auth modes.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from agent_core.types import ProviderExtensionPlugin


_ENABLE_FAST_MODE_KEY = "enable_fast_mode"
_FAST_MODE_TIER_KEY = "fast_mode_tier"
_FAST_MODE_STATE_KEY = "openai_responses_fast_mode"
_RAW_SERVICE_TIER_METADATA_KEY = "_openai_responses_service_tier"
_PUBLIC_SERVICE_TIER_KEY = "openai_service_tier"
_PUBLIC_FAST_MODE_APPLIED_KEY = "fast_mode_applied"

# The ChatGPT backend only accepts the legacy ``priority`` tier name; the
# official API accepts the current ``fast`` name.
_CHATGPT_WIRE_SERVICE_TIER = "priority"
_API_WIRE_SERVICE_TIER = "fast"
_ULTRAFAST_WIRE_SERVICE_TIER = "ultrafast"

_FAST_MODE_TIERS = ("fast", "ultrafast")
_DEFAULT_FAST_MODE_TIER = "fast"


class OpenAIResponsesFastModeExtension(ProviderExtensionPlugin):
    name: str = "openai_responses_fast_mode"
    version: str = "0.1.0"
    priority: int = 55

    def get_tags(
        self, config: Dict[str, Any], models: List[Dict[str, Any]]
    ) -> List[str]:
        _ = config, models
        return ["ext:openai_responses_fast_mode"]

    def required_tags(self) -> List[str]:
        return ["openai_responses"]

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            _ENABLE_FAST_MODE_KEY: {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": (
                    "Applies the selected speed processing tier to Responses "
                    "calls for both API-key and ChatGPT auth modes. The fast "
                    f'tier sends ``service_tier: "{_API_WIRE_SERVICE_TIER}"`` '
                    f'(or the legacy ``"{_CHATGPT_WIRE_SERVICE_TIER}"`` name '
                    "required by the ChatGPT backend); the ultrafast tier "
                    f'sends ``service_tier: "{_ULTRAFAST_WIRE_SERVICE_TIER}"`` '
                    "on both backends."
                ),
            },
            _FAST_MODE_TIER_KEY: {
                "type": "string",
                "enum": list(_FAST_MODE_TIERS),
                "required": False,
                "default": _DEFAULT_FAST_MODE_TIER,
                "description": (
                    "Speed tier applied when Fast mode is enabled: ``fast`` "
                    "(the default) or ``ultrafast``. Ignored while "
                    "``enable_fast_mode`` is false."
                ),
            },
        }

    def get_ui_elements(
        self,
        config: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        models: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        _ = tags, models
        effective_config = config if isinstance(config, dict) else {}
        if effective_config.get("show_fast_mode_ui") is False:
            return []
        if self._effective_auth_mode({"config": effective_config}) == "chatgpt":
            return []
        return [
            {
                "type": "checkbox",
                "key": _ENABLE_FAST_MODE_KEY,
                "label": "Enable Fast mode",
                "description": (
                    "Applies the selected speed processing tier to Responses "
                    "calls for both API-key and ChatGPT auth modes."
                ),
            },
            {
                "type": "select",
                "key": _FAST_MODE_TIER_KEY,
                "label": "Fast mode tier",
                "options": [
                    {"value": value, "label": value} for value in _FAST_MODE_TIERS
                ],
                "description": (
                    "Speed tier used while Fast mode is enabled: ``fast`` or "
                    "``ultrafast``."
                ),
            },
        ]

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        if config.get(_ENABLE_FAST_MODE_KEY) is not True:
            return state
        tier = config.get(_FAST_MODE_TIER_KEY)
        normalized_tier = tier if isinstance(tier, str) else ""
        if normalized_tier not in _FAST_MODE_TIERS:
            normalized_tier = _DEFAULT_FAST_MODE_TIER
        return {
            **state,
            _FAST_MODE_STATE_KEY: {"enabled": True, "tier": normalized_tier},
        }

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        _ = messages
        return list(native_messages)

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []

        for message in messages:
            if not isinstance(message, dict) or message.get("role") != "assistant":
                out.append(message)
                continue

            metadata = (
                message.get("metadata")
                if isinstance(message.get("metadata"), dict)
                else {}
            )
            native_indices = (
                metadata.get("native_indices") if isinstance(metadata, dict) else None
            )
            if not isinstance(native_indices, list):
                out.append(message)
                continue

            service_tier = self._service_tier_from_native_indices(
                native_messages, native_indices
            )
            if not isinstance(service_tier, str) or not service_tier:
                out.append(message)
                continue

            out.append(
                {
                    **message,
                    "metadata": {
                        **metadata,
                        _PUBLIC_SERVICE_TIER_KEY: service_tier,
                        # ``priority`` is the obsolete name for the fast tier;
                        # backends may still report it during the transition.
                        # ``ultrafast`` is its own tier and reports verbatim.
                        _PUBLIC_FAST_MODE_APPLIED_KEY: service_tier
                        in (
                            _API_WIRE_SERVICE_TIER,
                            _CHATGPT_WIRE_SERVICE_TIER,
                            _ULTRAFAST_WIRE_SERVICE_TIER,
                        ),
                    },
                }
            )

        return out

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        fast_settings = state.get(_FAST_MODE_STATE_KEY)
        if not isinstance(fast_settings, dict):
            return native_messages, state

        request = state.get("request")
        if not isinstance(request, dict):
            return native_messages, state

        payload = dict(request.get("payload") or {})
        payload["service_tier"] = self._wire_service_tier_for_state(state)
        return native_messages, {**state, "request": {**request, "payload": payload}}

    @staticmethod
    def _effective_auth_mode(state: Dict[str, Any]) -> str:
        config = state.get("config") if isinstance(state, dict) else None
        if not isinstance(config, dict):
            return "api"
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

    def _wire_service_tier_for_state(self, state: Dict[str, Any]) -> str:
        fast_settings = state.get(_FAST_MODE_STATE_KEY)
        tier = fast_settings.get("tier") if isinstance(fast_settings, dict) else None
        if tier == _ULTRAFAST_WIRE_SERVICE_TIER:
            return _ULTRAFAST_WIRE_SERVICE_TIER
        if self._effective_auth_mode(state) == "chatgpt":
            return _CHATGPT_WIRE_SERVICE_TIER
        return _API_WIRE_SERVICE_TIER

    def _service_tier_from_native_indices(
        self,
        native_messages: List[Dict[str, Any]],
        native_indices: List[Any],
    ) -> Optional[str]:
        for index in reversed(native_indices):
            if not isinstance(index, int) or not (0 <= index < len(native_messages)):
                continue
            item = native_messages[index]
            if not isinstance(item, dict):
                continue
            internal = item.get("_metadata")
            if not isinstance(internal, dict):
                continue
            service_tier = internal.get(_RAW_SERVICE_TIER_METADATA_KEY)
            if isinstance(service_tier, str) and service_tier:
                return service_tier
        return None
