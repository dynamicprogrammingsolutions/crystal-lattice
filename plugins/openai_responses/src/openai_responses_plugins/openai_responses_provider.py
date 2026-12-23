"""OpenAI Responses provider implementation.

Provider scope for subtask 030:
- provider identity/config/tags
- request initialization for /responses
- generic core <-> Responses-native conversion
- non-streaming SDK call path

Extension-owned business logic (tools/reasoning/usage/verbosity shaping and
extraction) is intentionally out of scope here.
"""

from __future__ import annotations

import hashlib
import io
import json
import queue
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple
from urllib.error import HTTPError

try:
    from openai import OpenAI
except ImportError:
    OpenAI = Any

from agent_core.tool_result_payloads import (
    TOOL_RESULT_FIELD,
    make_text_tool_result,
    openai_responses_tool_result_output,
    provider_native_tool_result_display,
)
from agent_core.types import ProviderPlugin, ProviderRequestCancelled
from agent_core.utils import get_logger
from .openai_responses_attachment_assets import (
    build_openai_provider_ref,
    merge_openai_provider_ref,
    openai_provider_ref,
    openai_provider_ref_is_usable,
)
from .openai_responses_attachment_parts import (
    decode_base64_bytes,
    decode_data_url,
    default_filename_for_mime,
    image_content_to_input_image,
    pdf_content_to_input_file,
)
from .openai_responses_attachment_policy import (
    ATTACHMENT_SOURCES_METADATA_KEY as _ATTACHMENT_SOURCES_METADATA_KEY,
    ATTACHMENT_UPLOAD_MODE_UPLOAD as _ATTACHMENT_UPLOAD_MODE_UPLOAD,
    IMAGE_ATTACHMENT_MODE_UPLOAD as _IMAGE_ATTACHMENT_MODE_UPLOAD,
    UPLOADED_ATTACHMENTS_METADATA_KEY as _UPLOADED_ATTACHMENTS_METADATA_KEY,
    attachment_source_map,
    normalized_multipart_part,
    resolve_attachment_upload_mode,
    resolve_image_attachment_mode,
    uploaded_attachment_map,
)
from .openai_responses_attachment_assets import session_asset_ref_from_content
from .chatgpt_credentials import (
    ChatGPTRefreshPermanentError,
    ChatGPTRefreshTransientError,
    credentials_are_valid as _chatgpt_credentials_are_valid_shared,
    credentials_have_access_token,
    isoformat_utc,
    invalidate_chatgpt_credentials,
    load_credentials as _load_chatgpt_credentials_shared,
    refresh_chatgpt_credentials,
    resolve_credentials_path as _resolve_chatgpt_credentials_path_shared,
)
from .chatgpt_rate_limits import (
    parse_all_rate_limit_headers,
    parse_rate_limit_event as _parse_rate_limit_event_shared,
    persist_rate_limit_snapshots,
    resolve_rate_limits_path as _resolve_chatgpt_rate_limits_path_shared,
)
from .chatgpt_usage_journal import (
    append_rate_limit_snapshot,
    resolve_usage_journal_path,
    resolve_working_directory,
    session_id_from_state,
)
from .openai_responses_runtime import (
    DEFAULT_API_BASE_URL as _DEFAULT_BASE_URL,
    DEFAULT_CHATGPT_BASE_URL as _DEFAULT_CHATGPT_BASE_URL,
    DEFAULT_TIMEOUT as _DEFAULT_TIMEOUT,
    authorization_header_value as _authorization_header_value_shared,
    build_openai_sdk_client as _build_openai_sdk_client_shared,
    chatgpt_default_headers as _chatgpt_default_headers_shared,
    effective_auth_mode as _effective_auth_mode_shared,
    normalize_auth_mode as _normalize_auth_mode_shared,
    prepare_input_and_instructions_for_endpoint as _prepare_input_and_instructions_shared,
    resolve_api_key as _resolve_api_key_shared,
    session_routing_headers as _session_routing_headers_shared,
    resolve_base_url as _resolve_base_url_shared,
    should_strip_leading_system_or_developer_message as _should_strip_leading_shared,
    strip_leading_system_or_developer_message as _strip_leading_shared,
)
from .openai_responses_previous_response_extension import (
    continuation_enabled as _previous_response_continuation_enabled,
)
from .openai_responses_previous_response_extension import (
    continuation_input as _continuation_input_shared,
    continuation_target as _previous_response_continuation_target,
    response_history_digest as _response_history_digest_shared,
    CONTINUATION_PREFIX_DIGEST_KEY as _CONTINUATION_PREFIX_DIGEST_KEY,
    HISTORY_DIGEST_KEY as _HISTORY_DIGEST_KEY,
)
from .openai_responses_websocket import (
    DEFAULT_IDLE_TIMEOUT_MS as _DEFAULT_WEBSOCKET_IDLE_TIMEOUT_MS,
)
from .openai_responses_websocket import ResponsesWebSocketConnection
from .openai_responses_websocket import ResponsesWebSocketError
from .openai_responses_websocket import is_previous_response_error
from .openai_responses_websocket import pool_from_context
from .openai_responses_websocket import websocket_responses_url
from .openai_responses_codex_models import (
    codex_catalog,
    load_manual_chatgpt_model_descriptors,
    model_controls,
)

log = get_logger("openai_responses_provider")

JsonObject = Dict[str, Any]
_RAW_USAGE_METADATA_KEY = "_openai_responses_usage_raw"
_RAW_SERVICE_TIER_METADATA_KEY = "_openai_responses_service_tier"
_RAW_REASONING_CONTEXT_METADATA_KEY = "_openai_responses_reasoning_context"
_RAW_REASONING_MODE_METADATA_KEY = "_openai_responses_reasoning_mode"
_CHATGPT_RATE_LIMIT_SNAPSHOTS_STATE_KEY = (
    "_openai_responses_chatgpt_rate_limit_snapshots"
)
_IMAGE_ATTACHMENT_TYPES = ["png", "jpg", "jpeg", "webp", "gif"]
_PDF_ATTACHMENT_TYPES = ["pdf"]
_COMPACTION_ITEM_TYPES = {"compaction", "compaction_summary"}


def _openai_sdk_version() -> str:
    """The same client identity on the socket as the SDK sends over HTTP."""
    try:
        from openai import __version__ as version  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return "unknown"
    return str(version)


def _record_transport_event(state: Dict[str, Any], event: Dict[str, Any]) -> None:
    """Record a transport-level fact (retry, failure) for diagnostics.

    Stored in place on ``state["request"]["transport_events"]``: the request
    dict is shared through the shallow state copies the stream pipeline makes,
    so extensions see the events in ``finalize``. They never become content.
    The list append is atomic, so the worker thread may record while the
    consumer thread reads.
    """
    if not isinstance(state, dict):
        return
    request = state.get("request")
    if not isinstance(request, dict):
        request = {}
        state["request"] = request
    events = request.get("transport_events")
    if not isinstance(events, list):
        events = []
        request["transport_events"] = events
    events.append(dict(event))


@dataclass
class _InflightRequest:
    cancelled: threading.Event = field(default_factory=threading.Event)
    done: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    closers: List[Callable[[], None]] = field(default_factory=list)

    def add_closer(self, closer: Callable[[], None]) -> None:
        with self.lock:
            self.closers.append(closer)
            already_cancelled = self.cancelled.is_set()
        if already_cancelled:
            try:
                closer()
            except Exception:
                pass

    def cancel(self) -> None:
        self.cancelled.set()
        with self.lock:
            closers = list(self.closers)
        for closer in closers:
            try:
                closer()
            except Exception:
                continue


class OpenAIResponsesProvider(ProviderPlugin):
    name: str = "openai_responses"
    version: str = "0.1.0"

    def __init__(self) -> None:
        self._inflight_lock = threading.Lock()
        self._inflight_requests: Dict[str, _InflightRequest] = {}

    def _register_inflight(self, request_id: str | None) -> _InflightRequest:
        runtime = _InflightRequest()
        if isinstance(request_id, str) and request_id:
            with self._inflight_lock:
                self._inflight_requests[request_id] = runtime
        return runtime

    def _clear_inflight(
        self, request_id: str | None, runtime: _InflightRequest
    ) -> None:
        runtime.done.set()
        if isinstance(request_id, str) and request_id:
            with self._inflight_lock:
                current = self._inflight_requests.get(request_id)
                if current is runtime:
                    self._inflight_requests.pop(request_id, None)

    def cancel_request(self, request_id: str) -> bool:
        if not isinstance(request_id, str) or not request_id:
            return False
        with self._inflight_lock:
            runtime = self._inflight_requests.get(request_id)
        if runtime is None:
            return False
        runtime.cancel()
        return True

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "model": {"type": "string", "required": True},
            "auth_mode": {
                "type": "string",
                "required": False,
                "default": "api",
                "description": "Authentication mode: api, chatgpt, or auto.",
            },
            "auth_mode_options": {
                "type": "array",
                "required": False,
                "description": (
                    "Optional UI subset of api, chatgpt, and auto. "
                    "Request behavior remains controlled by auth_mode."
                ),
            },
            "api_key": {
                "type": "string",
                "required": False,
                "description": "OpenAI API key (defaults to OPENAI_API_KEY env var).",
            },
            "provider_transport": {
                "type": "string",
                "required": False,
                "description": (
                    "Wire transport: sdk or requests (HTTP POST /responses), or "
                    "websocket (response.create frames over the Responses WebSocket: "
                    "the ChatGPT Codex endpoint with ChatGPT auth, or "
                    "wss://api.openai.com/v1 with an API key; streaming requests "
                    "only). Unset: websocket for ChatGPT auth, sdk otherwise."
                ),
            },
            "chatgpt_session_headers": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": (
                    "ChatGPT auth: send the session_id routing header (derived from the "
                    "session's prompt cache key); the backend routes prompt-cache lookups "
                    "by it, so new connections and HTTP requests hit the cache."
                ),
            },
            "websocket_warmup": {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": (
                    "provider_transport=websocket: open a session's connection with a "
                    "generate=false request that ingests the static prefix, so the first "
                    "real request continues from it. Adds one request per new connection."
                ),
            },
            "websocket_extra_headers": {
                "type": "object",
                "required": False,
                "description": (
                    "provider_transport=websocket: extra handshake headers (string to "
                    "string). Only Authorization and the ChatGPT account headers are "
                    "sent by default."
                ),
            },
            "websocket_client_metadata": {
                "type": "object",
                "required": False,
                "description": (
                    "provider_transport=websocket: extra client_metadata entries "
                    "(string to string) added to every response.create frame."
                ),
            },
            "websocket_idle_timeout_ms": {
                "type": "integer",
                "required": False,
                "default": _DEFAULT_WEBSOCKET_IDLE_TIMEOUT_MS,
                "description": (
                    "provider_transport=websocket: pooled connections idle longer than "
                    "this are closed before their next use. The server keeps idle "
                    "connections for 20+ minutes and caps them at 60 minutes."
                ),
            },
            "tls_ca_bundle": {
                "type": "string",
                "required": False,
                "description": (
                    "Optional CA bundle path used by provider_transport=requests."
                ),
            },
            "base_url": {
                "type": "string",
                "required": False,
                "default": _DEFAULT_BASE_URL,
            },
            "api_base_url": {
                "type": "string",
                "required": False,
                "default": _DEFAULT_BASE_URL,
            },
            "chatgpt_base_url": {
                "type": "string",
                "required": False,
                "default": _DEFAULT_CHATGPT_BASE_URL,
            },
            "chatgpt_account_id": {
                "type": "string",
                "required": False,
                "description": "ChatGPT account id used for ChatGPT-backed requests.",
            },
            "chatgpt_credentials_path": {
                "type": "string",
                "required": False,
                "description": "Path to saved ChatGPT credentials for chatgpt/auto auth mode.",
            },
            "chatgpt_rate_limits_path": {
                "type": "string",
                "required": False,
                "description": "Path to the persisted ChatGPT/Codex rate-limit snapshot sidecar.",
            },
            "strip_leading_system_or_developer_message": {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": (
                    "When true, drop the first provider-native message if it is "
                    "a system or developer message before sending the request. "
                    "Useful when top-level instructions replace older persisted "
                    "system/developer messages."
                ),
            },
            "timeout": {
                "type": "number",
                "required": False,
                "default": _DEFAULT_TIMEOUT,
            },
            "enable_terminal_error_retries": {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": (
                    "Enable automatic retries when a terminal error event is received "
                    "in the streaming response. Only retries when no visible output has "
                    "been emitted yet."
                ),
            },
            "terminal_error_max_retries": {
                "type": "integer",
                "required": False,
                "default": 2,
                "description": "Maximum retry attempts for terminal stream error events.",
            },
        }

    def get_ui_elements(
        self,
        config: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        models: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        model_options: List[Dict[str, str]] = []
        for model in models or []:
            if not isinstance(model, dict):
                continue
            model_id = model.get("id")
            if model_id is None:
                continue
            model_name = model.get("name")
            model_options.append(
                {
                    "label": (
                        str(model_name) if model_name is not None else str(model_id)
                    ),
                    "value": str(model_id),
                }
            )

        auth_mode_options = [
            {"value": "api", "label": "API"},
            {"value": "chatgpt", "label": "ChatGPT"},
            {"value": "auto", "label": "Auto"},
        ]
        configured_auth_modes = (
            config.get("auth_mode_options") if isinstance(config, dict) else None
        )
        show_auth_mode = True
        if isinstance(configured_auth_modes, list):
            if not configured_auth_modes:
                show_auth_mode = False
            allowed_auth_modes = {
                value for value in configured_auth_modes if isinstance(value, str)
            }
            filtered = [
                option
                for option in auth_mode_options
                if option["value"] in allowed_auth_modes
            ]
            if filtered:
                auth_mode_options = filtered

        elements = [
            {
                "ui_type": "config",
                "type": "dropdown",
                "key": "model",
                "label": "Model",
                "icon": "cpu",
                "options": model_options,
                "placeholder": "Search models or enter a model ID",
                "custom_value": {
                    "enabled": True,
                    "pattern": r"^[^\s]+$",
                    "option_label": "Use '{value}' as a custom model ID",
                },
                "rich_ui": {
                    "kind": "dropdown",
                    "label": "Model",
                    "show_label": False,
                    "options": model_options,
                    "placeholder": "Search models or enter a model ID",
                    "custom_value": {
                        "enabled": True,
                        "pattern": r"^[^\s]+$",
                        "option_label": "Use '{value}' as a custom model ID",
                    },
                    "placements": ["composer"],
                    "default_pinned": True,
                },
            },
        ]
        if show_auth_mode:
            elements.append(
                {
                    "ui_type": "config",
                    "type": "select",
                    "key": "auth_mode",
                    "label": "OpenAI auth mode",
                    "options": auth_mode_options,
                    "default": "api",
                }
            )
        elements.extend(
            [
                {
                    "ui_type": "config",
                    "type": "checkbox",
                    "key": "enable_terminal_error_retries",
                    "label": "Retry on terminal stream errors",
                },
                {
                    "ui_type": "config",
                    "type": "number",
                    "key": "terminal_error_max_retries",
                    "label": "Terminal error max retries",
                },
                {
                    "ui_type": "composer_attachment",
                    "key": "openai_responses:attachment:image",
                    "attachment_type": "image",
                    "attachment_action_plugin": "openai_responses_attachments",
                    "supports_url": True,
                    "supported_file_types": _IMAGE_ATTACHMENT_TYPES,
                    "display_placement": "below",
                    "label": "Image",
                    "icon": "image",
                },
            ]
        )
        return elements

    def get_models(self, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        try:
            if self._discovery_auth_mode(config) == "chatgpt":
                catalog = codex_catalog(refresh=True)
                manual = {
                    item["id"]: item for item in load_manual_chatgpt_model_descriptors()
                }
                models = {**manual, **catalog}
                return [
                    models[model_id]
                    for model_id in sorted(models)
                    if models[model_id].get("visibility", "list") == "list"
                ]

            client = self._create_sdk_client_for_discovery(config)
            models = self._normalize_model_descriptors(client.models.list())
            catalog = codex_catalog(refresh=True) if models else {}
            return [{**model, **catalog.get(model["id"], {})} for model in models]
        except Exception as exc:
            get_logger("openai_responses_provider").warning(
                "Failed to fetch models from OpenAI",
                error=str(exc),
                base_url=(config.get("base_url") or _DEFAULT_BASE_URL),
            )
            return []

    def get_tags(
        self, config: Dict[str, Any], models: List[Dict[str, Any]]
    ) -> List[str]:
        tags = [
            "provider:openai_responses",
            "openai_responses",
            "supports_streaming",
            "supports_reasoning",
            "supports_tools",
            # This provider stamps usage/cost metadata and a provider-defined
            # cost bucket, enabling the generic cost tracking plugin.
            "cost_tracking",
        ]

        controls = model_controls(config.get("model"))
        if controls.efforts:
            tags.append("supports_reasoning_effort")
        if controls.verbosity:
            tags.append("supports_verbosity")

        return tags

    def _coerce_timeout(self, raw: Any) -> float:
        try:
            timeout = float(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "[openai_responses_provider] timeout must be numeric"
            ) from exc
        if timeout <= 0:
            raise ValueError("[openai_responses_provider] timeout must be > 0")
        return timeout

    def _coerce_max_retries(self, raw: Any) -> int:
        try:
            max_retries = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "[openai_responses_provider] max_retries must be an integer"
            ) from exc
        if max_retries < 0:
            raise ValueError("[openai_responses_provider] max_retries must be >= 0")
        return max_retries

    def _config_terminal_error_retries_enabled(self, config: Dict[str, Any]) -> bool:
        raw = config.get("enable_terminal_error_retries")
        return raw is True

    def _config_terminal_error_max_retries(self, config: Dict[str, Any]) -> int:
        raw = config.get("terminal_error_max_retries")
        try:
            retries = int(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 2
        return retries if retries > 0 else 0

    def _resolve_api_key(self, config: Dict[str, Any]) -> str:
        return _resolve_api_key_shared(config)

    def _normalize_auth_mode(self, raw: Any) -> str:
        return _normalize_auth_mode_shared(raw)

    def _effective_auth_mode(self, config: Dict[str, Any]) -> str:
        return _effective_auth_mode_shared(config)

    def _resolve_model(self, config: Dict[str, Any]) -> str:
        model = config.get("model")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("[openai_responses_provider] model is required")
        return model.strip()

    def _resolve_base_url(self, config: Dict[str, Any]) -> str:
        return _resolve_base_url_shared(config)

    def _resolve_wire_transport(self, config: Dict[str, Any]) -> str:
        """``provider_transport`` picks the wire: sdk/requests over HTTP or websocket.

        Both backends speak the ``response.create`` protocol on their socket:
        the ChatGPT Codex endpoint (ChatGPT auth) and ``wss://api.openai.com/v1``
        (API key). Streaming requests only.
        """
        raw = config.get("provider_transport")
        value = raw.strip().lower() if isinstance(raw, str) else ""
        if value == "websocket":
            if self._effective_auth_mode(config) not in ("chatgpt", "api"):
                raise ValueError(
                    "[openai_responses_provider] provider_transport=websocket needs a "
                    "known auth mode (api or chatgpt)"
                )
            return "websocket"
        if value in ("sdk", "requests", "http"):
            return "http"
        if value:
            raise ValueError(
                "[openai_responses_provider] unsupported provider_transport "
                f"{raw!r} (expected sdk, requests or websocket)"
            )
        # Default: the Codex backend serves its cache only over the WebSocket;
        # the public API is served over HTTP.
        return "websocket" if self._effective_auth_mode(config) == "chatgpt" else "http"

    def _websocket_idle_timeout(self, config: Dict[str, Any]) -> float:
        raw = config.get(
            "websocket_idle_timeout_ms", _DEFAULT_WEBSOCKET_IDLE_TIMEOUT_MS
        )
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or raw <= 0:
            return _DEFAULT_WEBSOCKET_IDLE_TIMEOUT_MS / 1000.0
        return float(raw) / 1000.0

    def _websocket_string_map(self, config: Dict[str, Any], key: str) -> Dict[str, str]:
        raw = config.get(key)
        if not isinstance(raw, dict):
            return {}
        return {
            name: value
            for name, value in raw.items()
            if isinstance(name, str) and name and isinstance(value, str)
        }

    def _chatgpt_session_headers_enabled(self, config: Dict[str, Any]) -> bool:
        """``chatgpt_session_headers``: routing ids for the backend's prompt cache."""

        if self._effective_auth_mode(config) != "chatgpt":
            return False
        raw = config.get("chatgpt_session_headers")
        if isinstance(raw, bool):
            return raw
        return not (
            isinstance(raw, str) and raw.strip().lower() in ("0", "false", "no", "off")
        )

    def _session_routing_headers(
        self,
        config: Dict[str, Any],
        payload: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, str]:
        if not self._chatgpt_session_headers_enabled(config):
            return {}
        for source in (
            payload.get("prompt_cache_key"),
            (context or {}).get("session_id"),
        ):
            if isinstance(source, str) and source.strip():
                return _session_routing_headers_shared(source.strip())
        return {}

    def _websocket_warmup_enabled(self, config: Dict[str, Any]) -> bool:
        raw = config.get("websocket_warmup")
        if isinstance(raw, bool):
            return raw
        return isinstance(raw, str) and raw.strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )

    def _websocket_continuation_enabled(self, config: Dict[str, Any]) -> bool:
        return _previous_response_continuation_enabled(config)

    def _websocket_session_key(
        self, payload: Dict[str, Any], context: Optional[Dict[str, Any]]
    ) -> str:
        for source in (
            payload.get("prompt_cache_key"),
            (context or {}).get("session_id"),
        ):
            if isinstance(source, str) and source.strip():
                return source.strip()
        return "default"

    def _websocket_warmup_split(
        self, base_history: List[Dict[str, Any]]
    ) -> Optional[Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]]:
        """Static prefix (everything before the first user message) and the rest."""
        for index, item in enumerate(base_history):
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            if item.get("role") == "user":
                if index == 0:
                    return None
                return list(base_history[:index]), list(base_history[index:])
        return None

    def _websocket_frame(
        self,
        payload: Dict[str, Any],
        input_items: List[Dict[str, Any]],
        *,
        previous_response_id: Optional[str] = None,
        generate: Optional[bool] = None,
        client_metadata: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        frame: Dict[str, Any] = {
            "type": "response.create",
            **payload,
            "input": list(input_items),
            "stream": True,
        }
        frame.pop("previous_response_id", None)
        if previous_response_id:
            frame["previous_response_id"] = previous_response_id
        if generate is not None:
            frame["generate"] = generate
        if client_metadata:
            frame["client_metadata"] = dict(client_metadata)
        return frame

    def _create_sdk_client(self, config: Dict[str, Any]) -> OpenAI:
        timeout = self._coerce_timeout(config.get("timeout", _DEFAULT_TIMEOUT))
        return self._create_sdk_client_with_options(
            config, timeout=timeout, max_retries=None
        )

    def _chatgpt_default_headers(self, config: Dict[str, Any]) -> Dict[str, str]:
        return _chatgpt_default_headers_shared(config)

    def _create_sdk_client_with_options(
        self,
        config: Dict[str, Any],
        *,
        timeout: float,
        max_retries: Optional[int],
    ) -> OpenAI:
        return _build_openai_sdk_client_shared(
            config,
            timeout=timeout,
            max_retries=max_retries,
        )

    def _authorization_header_value(self, config: Dict[str, Any], token: str) -> str:
        return _authorization_header_value_shared(config, token)

    def _request_max_retries(self, request: Dict[str, Any]) -> Optional[int]:
        if "max_retries" not in request:
            return None
        return self._coerce_max_retries(request.get("max_retries"))

    def _request_instructions(self, request: Dict[str, Any]) -> Optional[str]:
        raw = request.get("instructions")
        if not isinstance(raw, str):
            return None
        text = raw.strip()
        return text or None

    def _should_strip_leading_system_or_developer_message(
        self,
        config: Dict[str, Any],
    ) -> bool:
        return _should_strip_leading_shared(config)

    def _strip_leading_system_or_developer_message(
        self,
        native_messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        return _strip_leading_shared(native_messages)

    def _request_client(
        self, client: Any, *, timeout: float, max_retries: Optional[int]
    ) -> Any:
        if max_retries is None:
            return client

        with_options = getattr(client, "with_options", None)
        if callable(with_options):
            return with_options(timeout=timeout, max_retries=max_retries)
        return client

    def _request_stream_recovery_mode(self, request: Dict[str, Any]) -> str:
        mode = request.get("stream_recovery_mode")
        if not isinstance(mode, str):
            return "disabled"
        normalized = mode.strip().lower()
        if normalized not in {"disabled", "early_only", "aggressive"}:
            return "disabled"
        return normalized

    def _request_stream_recovery_retries(self, request: Dict[str, Any]) -> int:
        raw = request.get("stream_recovery_retries")
        try:
            retries = int(raw)
        except (TypeError, ValueError):
            return 0
        return retries if retries > 0 else 0

    def _stream_event_has_visible_output(self, event: Dict[str, Any]) -> bool:
        event_type = event.get("type")
        if event_type == "response.output_text.delta":
            return isinstance(event.get("delta"), str) and bool(event.get("delta"))
        if event_type in (
            "response.reasoning_summary_text.delta",
            "response.reasoning_summary.delta",
            "response.reasoning.delta",
        ):
            delta = event.get("delta")
            if isinstance(delta, str):
                return bool(delta)
            if isinstance(delta, dict):
                return isinstance(delta.get("text"), str) and bool(delta.get("text"))
        return False

    def _create_sdk_client_for_discovery(self, config: Dict[str, Any]) -> OpenAI:
        if not isinstance(config, dict):
            raise TypeError("[openai_responses_provider] config must be a dict")
        return self._create_sdk_client(config)

    def _discovery_auth_mode(self, config: Dict[str, Any]) -> str:
        requested = self._normalize_auth_mode(config.get("auth_mode"))
        if requested == "chatgpt":
            return "chatgpt"
        if requested == "auto":
            token = config.get("chatgpt_access_token")
            if isinstance(token, str) and token.strip():
                return "chatgpt"
            credentials = self._load_json_file(self._chatgpt_credentials_path(config))
            if self._chatgpt_credentials_are_valid(credentials):
                return "chatgpt"
        return "api"

    def _chatgpt_credentials_path(self, config: Dict[str, Any]) -> Path:
        return _resolve_chatgpt_credentials_path_shared(config)

    def _chatgpt_rate_limits_path(self, config: Dict[str, Any]) -> Path:
        return _resolve_chatgpt_rate_limits_path_shared(config)

    def _load_json_file(self, path: Path) -> Dict[str, Any]:
        return _load_chatgpt_credentials_shared(path)

    def _chatgpt_credentials_are_valid(self, credentials: Dict[str, Any]) -> bool:
        return _chatgpt_credentials_are_valid_shared(credentials)

    def _chatgpt_credentials_can_attempt_request(
        self, credentials: Dict[str, Any]
    ) -> bool:
        return credentials_have_access_token(credentials)

    def _capture_chatgpt_rate_limits(
        self,
        config: Dict[str, Any],
        headers: Any,
        *,
        state: Optional[Dict[str, Any]] = None,
    ) -> None:
        if self._effective_auth_mode(config) != "chatgpt" or headers is None:
            return
        try:
            header_map = {
                str(key).lower(): value for key, value in dict(headers).items()
            }
        except Exception:
            return
        snapshots = parse_all_rate_limit_headers(header_map)
        if not snapshots:
            return
        self._persist_chatgpt_rate_limit_snapshots(
            config, snapshots, state=state, source="x-codex-headers"
        )

    def _capture_chatgpt_rate_limits_from_event(
        self,
        config: Dict[str, Any],
        event: Any,
        *,
        state: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Capture the ``codex.rate_limits`` WebSocket event.

        The socket never carries the ``x-codex-*`` rate-limit headers; the
        server reports the limits as this event on every response instead.
        """

        if self._effective_auth_mode(config) != "chatgpt" or not isinstance(
            event, dict
        ):
            return
        snapshots = _parse_rate_limit_event_shared(event)
        if not snapshots:
            return
        plan_type = event.get("plan_type")
        if not isinstance(plan_type, str) or not plan_type.strip():
            plan_type = config.get("chatgpt_plan_type")
        self._persist_chatgpt_rate_limit_snapshots(
            config,
            snapshots,
            state=state,
            source="codex.rate_limits",
            plan_type=plan_type,
        )

    def _persist_chatgpt_rate_limit_snapshots(
        self,
        config: Dict[str, Any],
        snapshots: List[Dict[str, Any]],
        *,
        state: Optional[Dict[str, Any]] = None,
        source: str = "x-codex-headers",
        plan_type: Any = None,
    ) -> None:
        if plan_type is None:
            plan_type = config.get("chatgpt_plan_type")
        captured_at = datetime.now(timezone.utc)
        next_state = persist_rate_limit_snapshots(
            self._chatgpt_rate_limits_path(config),
            snapshots,
            captured_at=captured_at,
            plan_type=plan_type,
            source=source,
        )
        if isinstance(state, dict):
            state[_CHATGPT_RATE_LIMIT_SNAPSHOTS_STATE_KEY] = {
                "captured_at": isoformat_utc(captured_at),
                "source": source,
                "snapshots": snapshots,
            }
            if isinstance(plan_type, str) and plan_type:
                state[_CHATGPT_RATE_LIMIT_SNAPSHOTS_STATE_KEY]["plan_type"] = plan_type
        try:
            append_rate_limit_snapshot(
                resolve_usage_journal_path(config),
                snapshots=snapshots,
                plan_type=(
                    next_state.get("plan_type")
                    if isinstance(next_state, dict)
                    else plan_type
                ),
                source=source,
                captured_at=captured_at,
                session_id=session_id_from_state(state),
                working_directory=resolve_working_directory(config),
                config=config,
            )
        except Exception:
            return

    def _capture_chatgpt_rate_limits_from_stream(
        self,
        config: Dict[str, Any],
        stream: Any,
        *,
        state: Optional[Dict[str, Any]] = None,
    ) -> None:
        response = getattr(stream, "_response", None)
        headers = getattr(response, "headers", None)
        self._capture_chatgpt_rate_limits(config, headers, state=state)

    def _chatgpt_config_with_credentials(
        self,
        config: Dict[str, Any],
        credentials: Dict[str, Any],
    ) -> Dict[str, Any]:
        updated = dict(config)
        updated["chatgpt_access_token"] = credentials.get("access_token")
        updated["chatgpt_token_type"] = credentials.get("token_type") or "Bearer"
        account_id = credentials.get("account_id") or config.get("chatgpt_account_id")
        if isinstance(account_id, str) and account_id.strip():
            updated["chatgpt_account_id"] = account_id.strip()
        else:
            updated.pop("chatgpt_account_id", None)
        updated["chatgpt_credentials_path"] = str(
            self._chatgpt_credentials_path(config)
        )
        updated["_openai_responses_effective_auth_mode"] = "chatgpt"
        updated["base_url"] = self._resolve_base_url(updated)
        return updated

    def _exception_status_code(self, exc: Exception) -> Optional[int]:
        status_code = getattr(exc, "status_code", None)
        if isinstance(status_code, int):
            return status_code
        response = getattr(exc, "response", None)
        response_status = getattr(response, "status_code", None)
        if isinstance(response_status, int):
            return response_status
        if isinstance(exc, HTTPError):
            return exc.code
        message = str(exc)
        if "Error code: 401" in message or "status 401" in message:
            return 401
        return None

    def _is_unauthorized_error(self, exc: Exception) -> bool:
        return self._exception_status_code(exc) == 401

    def _reload_chatgpt_credentials_if_changed(
        self,
        config: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        path = self._chatgpt_credentials_path(config)
        credentials = self._load_json_file(path)
        if not self._chatgpt_credentials_can_attempt_request(credentials):
            return None
        current_token = config.get("chatgpt_access_token")
        next_token = credentials.get("access_token")
        if not isinstance(next_token, str) or not next_token.strip():
            return None
        if (
            isinstance(current_token, str)
            and current_token.strip() == next_token.strip()
        ):
            return None
        return self._chatgpt_config_with_credentials(config, credentials)

    def _refresh_chatgpt_config(
        self,
        config: Dict[str, Any],
        *,
        timeout: float,
    ) -> Dict[str, Any]:
        path = self._chatgpt_credentials_path(config)
        credentials = refresh_chatgpt_credentials(path, timeout=timeout)
        return self._chatgpt_config_with_credentials(config, credentials)

    def _rebuild_request_client(
        self,
        config: Dict[str, Any],
        *,
        timeout: float,
        max_retries: Optional[int],
    ) -> Any:
        client = self._create_sdk_client_with_options(
            config,
            timeout=timeout,
            max_retries=max_retries,
        )
        return self._request_client(client, timeout=timeout, max_retries=max_retries)

    def _normalize_model_descriptors(self, raw_result: Any) -> List[Dict[str, Any]]:
        data = getattr(raw_result, "data", raw_result)
        if isinstance(data, dict) and isinstance(data.get("models"), list):
            data = data.get("models")
        if not isinstance(data, list):
            raise ValueError(
                "[openai_responses_provider] models list response missing data list"
            )

        normalized: List[Dict[str, Any]] = []
        for item in data:
            model_id = None
            model_name = None

            if isinstance(item, dict):
                model_id = item.get("id") or item.get("slug")
                model_name = item.get("name") or item.get("display_name")
            else:
                model_id = getattr(item, "id", None)
                model_name = getattr(item, "name", None)

            if not isinstance(model_id, str) or not model_id.strip():
                continue

            descriptor: Dict[str, Any] = {"id": model_id.strip()}
            if isinstance(model_name, str) and model_name.strip():
                descriptor["name"] = model_name.strip()
            normalized.append(descriptor)

        return normalized

    def init(self, config: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(config, dict):
            raise TypeError("[openai_responses_provider] config must be a dict")

        model = self._resolve_model(config)
        base_url = self._resolve_base_url(config)
        timeout = self._coerce_timeout(config.get("timeout", _DEFAULT_TIMEOUT))
        auth_mode = self._normalize_auth_mode(config.get("auth_mode"))

        normalized_config = {
            **config,
            "model": model,
            "base_url": base_url,
            "auth_mode": auth_mode,
            "timeout": timeout,
        }
        if auth_mode == "api":
            normalized_config["api_key"] = self._resolve_api_key(config)
        client: Any = None
        try:
            client = self._create_sdk_client(normalized_config)
        except ValueError:
            if auth_mode == "api":
                raise
        return {"config": normalized_config, "client": client}

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
        request_id: str | None = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        _ = request_id
        cfg = state.get("config") or {}

        model = self._resolve_model(cfg)
        api_key = self._resolve_api_key(cfg)
        base_url = self._resolve_base_url(cfg)
        timeout = self._coerce_timeout(cfg.get("timeout", _DEFAULT_TIMEOUT))

        payload: Dict[str, Any] = {"model": model}
        if self._effective_auth_mode(cfg) == "chatgpt":
            payload["store"] = False

        request = {
            "url": f"{base_url}/responses",
            "payload": payload,
            "headers": {
                "Content-Type": "application/json",
                "Authorization": self._authorization_header_value(cfg, api_key),
            },
            "timeout": timeout,
        }
        request["headers"].update(self._chatgpt_default_headers(cfg))

        request["messages"] = self._expanded_request_history(
            [msg for msg in native_messages if isinstance(msg, dict)],
            state,
            context,
        )

        return list(native_messages), {**state, "request": request}

    def _native_internal_from_core_metadata(self, metadata: Any) -> Dict[str, Any]:
        if not isinstance(metadata, dict):
            return {}
        out = dict(metadata)
        out.pop("native_indices", None)
        out.pop("display", None)
        return out

    def _core_metadata_from_native_internal(self, internal: Any) -> Dict[str, Any]:
        if not isinstance(internal, dict):
            return {}
        out = {
            key: value
            for key, value in internal.items()
            if key != "native_indices" and not str(key).startswith("_openai_responses_")
        }
        return out

    def _extract_text_and_images_from_content(
        self,
        content: Any,
        raw_internal_metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, List[Dict[str, Any]]]:
        text_parts: List[str] = []
        multipart_parts: List[Dict[str, Any]] = []
        source_map = self._attachment_source_map(raw_internal_metadata)

        if not isinstance(content, list):
            return "", multipart_parts

        for index, part in enumerate(content):
            if not isinstance(part, dict):
                continue

            ptype = part.get("type")
            if ptype in ("input_text", "output_text", "text"):
                text = part.get("text")
                if isinstance(text, str) and text:
                    text_parts.append(text)
                continue

            source_override = source_map.get(index)
            if isinstance(source_override, dict):
                multipart_parts.append(source_override)
                continue

            if ptype in ("input_image", "image_url"):
                image_url = part.get("image_url")
                if isinstance(image_url, dict):
                    image_url = image_url.get("url")
                if isinstance(image_url, str) and image_url:
                    multipart_parts.append(
                        {"type": "image", "content": {"url": image_url}, "metadata": {}}
                    )
                    continue

                file_id = part.get("file_id")
                if isinstance(file_id, str) and file_id:
                    multipart_parts.append(
                        {
                            "type": "image",
                            "content": {"file_id": file_id},
                            "metadata": {},
                        }
                    )
                continue

            if ptype == "input_file":
                file_url = part.get("file_url")
                file_id = part.get("file_id")
                file_data = part.get("file_data")
                filename = part.get("filename")
                payload: Dict[str, Any] = {}
                if isinstance(file_url, str) and file_url:
                    payload["url"] = file_url
                if isinstance(file_id, str) and file_id:
                    payload["file_id"] = file_id
                if isinstance(file_data, str) and file_data:
                    payload["data_base64"] = file_data
                if isinstance(filename, str) and filename:
                    payload["filename"] = filename
                if payload:
                    multipart_parts.append(
                        {"type": "pdf", "content": payload, "metadata": {}}
                    )

        return "\n".join(text_parts).strip(), multipart_parts

    def _attachment_upload_mode(self, state: Dict[str, Any]) -> str:
        return resolve_attachment_upload_mode(state)

    def _image_attachment_mode(self, state: Dict[str, Any]) -> str:
        return resolve_image_attachment_mode(state)

    def _normalized_multipart_part(
        self, part: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        return normalized_multipart_part(part)

    def _attachment_source_map(
        self, raw_internal_metadata: Optional[Dict[str, Any]]
    ) -> Dict[int, Dict[str, Any]]:
        return attachment_source_map(raw_internal_metadata)

    def _uploaded_attachment_map(
        self,
        raw_internal_metadata: Optional[Dict[str, Any]],
    ) -> Dict[int, Dict[str, Any]]:
        return uploaded_attachment_map(raw_internal_metadata)

    def _request_context(self, state: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        value = state.get("_request_context")
        return value if isinstance(value, dict) else None

    def _session_asset_store(
        self,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Any:
        resolved_context = (
            context if isinstance(context, dict) else self._request_context(state)
        )
        store = (
            resolved_context.get("session_asset_store")
            if isinstance(resolved_context, dict)
            else None
        )
        if store is None:
            config = state.get("config")
            if isinstance(config, dict):
                store = config.get("_session_asset_store")
        if store is None:
            raise RuntimeError(
                "[openai_responses_provider] session asset attachment requires session_asset_store in context"
            )
        return store

    def _session_asset_record_and_bytes(
        self,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        *,
        asset_ref: Dict[str, Any],
        expected_attachment_type: str,
    ) -> Tuple[Any, bytes]:
        store = self._session_asset_store(state, context)
        session_id = asset_ref.get("session_id")
        asset_id = asset_ref.get("asset_id")
        if not isinstance(session_id, str) or not isinstance(asset_id, str):
            raise ValueError(
                "[openai_responses_provider] invalid session asset reference"
            )
        record = store.load(session_id, asset_id)
        if record.attachment_type != expected_attachment_type:
            raise ValueError(
                f"[openai_responses_provider] session asset {asset_id!r} is not a {expected_attachment_type} attachment"
            )
        return record, store.load_bytes(session_id, asset_id)

    def _resolve_session_asset(
        self,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        asset_ref: Dict[str, Any],
        expected_attachment_type: str,
    ) -> Tuple[str, str, bytes]:
        record, payload_bytes = self._session_asset_record_and_bytes(
            state,
            context,
            asset_ref=asset_ref,
            expected_attachment_type=expected_attachment_type,
        )
        return record.filename, record.mime_type, payload_bytes

    def _image_part_to_input_image(
        self,
        content: Any,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        return image_content_to_input_image(
            content,
            resolve_session_asset=(
                lambda asset_ref, expected_attachment_type: self._resolve_session_asset(
                    state,
                    context,
                    asset_ref,
                    expected_attachment_type,
                )
            ),
        )

    def _expanded_tool_output(
        self,
        output: Any,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Any:
        if not isinstance(output, list):
            return output

        parts: List[Dict[str, Any]] = []
        for part in output:
            if not isinstance(part, dict):
                continue
            if part.get("type") != "input_image":
                parts.append(dict(part))
                continue

            image_url = part.get("image_url")
            if isinstance(image_url, dict) and image_url.get("asset_ref"):
                expanded = self._image_part_to_input_image(image_url, state, context)
                parts.append({**part, "image_url": expanded.get("image_url")})
                continue

            parts.append(dict(part))

        return parts

    def _expanded_request_history(
        self,
        history: List[Dict[str, Any]],
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        expanded: List[Dict[str, Any]] = []
        for item in history:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "function_call_output":
                expanded.append(
                    {
                        **item,
                        "output": self._expanded_tool_output(
                            item.get("output"),
                            state,
                            context,
                        ),
                    }
                )
                continue
            expanded.append(item)
        return expanded

    def _pdf_part_to_input_file(
        self,
        content: Any,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        return pdf_content_to_input_file(
            content,
            resolve_session_asset=(
                lambda asset_ref, expected_attachment_type: self._resolve_session_asset(
                    state,
                    context,
                    asset_ref,
                    expected_attachment_type,
                )
            ),
        )

    def _attachment_upload_cache_key(
        self,
        *,
        purpose: str,
        filename: str,
        mime_type: str,
        payload_bytes: bytes,
    ) -> str:
        digest = hashlib.sha256(payload_bytes).hexdigest()
        return f"{purpose}:{filename}:{mime_type}:{digest}"

    def _file_object_id(self, upload_response: Any) -> str:
        response_obj = self._safe_dict_payload(upload_response)
        file_id = response_obj.get("id")
        if not isinstance(file_id, str) or not file_id:
            raise RuntimeError(
                "[openai_responses_provider] file upload response missing id"
            )
        return file_id

    def _file_object_reference(
        self,
        upload_response: Any,
        *,
        purpose: str,
        filename: str,
        mime_type: str,
    ) -> Dict[str, Any]:
        response_obj = self._safe_dict_payload(upload_response)
        file_id = response_obj.get("id")
        if not isinstance(file_id, str) or not file_id:
            raise RuntimeError(
                "[openai_responses_provider] file upload response missing id"
            )
        return build_openai_provider_ref(
            file_id=file_id,
            purpose=purpose,
            filename=filename,
            mime_type=mime_type,
            expires_at=response_obj.get("expires_at"),
        )

    def _upload_attachment_bytes(
        self,
        *,
        client: Any,
        filename: str,
        mime_type: str,
        payload_bytes: bytes,
        purpose: str,
        timeout: float,
        upload_cache: Dict[str, str],
    ) -> Dict[str, Any]:
        cache_key = self._attachment_upload_cache_key(
            purpose=purpose,
            filename=filename,
            mime_type=mime_type,
            payload_bytes=payload_bytes,
        )
        cached_id = upload_cache.get(cache_key)
        if isinstance(cached_id, str) and cached_id:
            return build_openai_provider_ref(
                file_id=cached_id,
                purpose=purpose,
                filename=filename,
                mime_type=mime_type,
            )

        upload_handle = io.BytesIO(payload_bytes)
        upload_handle.name = filename
        try:
            upload_response = client.files.create(  # type: ignore[union-attr]
                file=(filename, upload_handle.read(), mime_type),
                purpose=purpose,
                timeout=timeout,
            )
        except Exception as exc:
            raise RuntimeError(f"OpenAI file upload failed: {exc}") from exc

        upload_ref = self._file_object_reference(
            upload_response,
            purpose=purpose,
            filename=filename,
            mime_type=mime_type,
        )
        file_id = upload_ref["file_id"]
        upload_cache[cache_key] = file_id
        return upload_ref

    def _upload_state_cache(self, state: Dict[str, Any]) -> Dict[str, str]:
        raw_cache = state.get("_openai_responses_upload_cache")
        return raw_cache if isinstance(raw_cache, dict) else {}

    def _uploaded_content_part(
        self,
        part: Dict[str, Any],
        *,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        source_override: Optional[Dict[str, Any]],
        uploaded_override: Optional[Dict[str, Any]],
        client: Any,
        timeout: float,
        upload_cache: Dict[str, str],
        force_reupload: bool = False,
    ) -> Dict[str, Any]:
        part_type = part.get("type")
        source_content = (
            source_override.get("content") if isinstance(source_override, dict) else {}
        )
        asset_ref = session_asset_ref_from_content(source_content)
        detail = (
            part.get("detail")
            if isinstance(part.get("detail"), str) and part.get("detail")
            else None
        )

        if (
            part_type == "input_image"
            and self._image_attachment_mode(state) != _IMAGE_ATTACHMENT_MODE_UPLOAD
        ):
            return dict(part)

        if asset_ref is not None:
            expected_attachment_type = "image" if part_type == "input_image" else "pdf"
            purpose = "vision" if part_type == "input_image" else "user_data"
            record, payload_bytes = self._session_asset_record_and_bytes(
                state,
                context,
                asset_ref=asset_ref,
                expected_attachment_type=expected_attachment_type,
            )
            provider_ref = openai_provider_ref(record.provider_refs)
            if not force_reupload and openai_provider_ref_is_usable(provider_ref):
                uploaded = {"type": part_type, "file_id": provider_ref["file_id"]}
                if detail is not None:
                    uploaded["detail"] = detail
                return uploaded

            upload_ref = self._upload_attachment_bytes(
                client=client,
                filename=record.filename,
                mime_type=record.mime_type,
                payload_bytes=payload_bytes,
                purpose=purpose,
                timeout=timeout,
                upload_cache=upload_cache,
            )
            self._session_asset_store(state, context).update_manifest(
                record.session_id,
                record.asset_id,
                provider_refs=merge_openai_provider_ref(
                    record.provider_refs, upload_ref
                ),
                metadata=record.metadata,
            )
            uploaded = {"type": part_type, "file_id": upload_ref["file_id"]}
            if detail is not None:
                uploaded["detail"] = detail
            return uploaded

        if (
            not force_reupload
            and isinstance(uploaded_override, dict)
            and uploaded_override
        ):
            return dict(uploaded_override)

        if part_type == "input_image":
            if isinstance(part.get("file_id"), str) and part.get("file_id"):
                return dict(part)

            image_url = part.get("image_url")
            if not isinstance(image_url, str) or not image_url.startswith("data:"):
                return dict(part)

            mime_type, data_base64 = decode_data_url(image_url)
            payload_bytes = decode_base64_bytes(
                data_base64, field_name="input_image.image_url"
            )
            filename = (
                source_content.get("filename")
                if isinstance(source_content, dict)
                else None
            )
            if not isinstance(filename, str) or not filename:
                filename = default_filename_for_mime(mime_type, "attachment-image")

            upload_ref = self._upload_attachment_bytes(
                client=client,
                filename=filename,
                mime_type=mime_type,
                payload_bytes=payload_bytes,
                purpose="vision",
                timeout=timeout,
                upload_cache=upload_cache,
            )
            uploaded = {
                "type": "input_image",
                "file_id": upload_ref["file_id"],
            }
            if detail is not None:
                uploaded["detail"] = detail
            return uploaded

        if part_type == "input_file":
            if isinstance(part.get("file_id"), str) and part.get("file_id"):
                return dict(part)

            filename = part.get("filename")
            if not isinstance(filename, str) or not filename:
                raise ValueError(
                    "[openai_responses_provider] input_file attachment requires filename for upload"
                )

            payload_bytes: Optional[bytes] = None
            mime_type = "application/pdf"
            file_data = part.get("file_data")
            file_url = part.get("file_url")
            if isinstance(file_data, str) and file_data:
                payload_bytes = decode_base64_bytes(
                    file_data, field_name="input_file.file_data"
                )
            elif isinstance(file_url, str) and file_url.startswith("data:"):
                mime_type, data_base64 = decode_data_url(file_url)
                payload_bytes = decode_base64_bytes(
                    data_base64, field_name="input_file.file_url"
                )
            elif isinstance(file_url, str) and file_url:
                return dict(part)
            else:
                raise ValueError(
                    "[openai_responses_provider] input_file attachment requires file_data or data URL for upload"
                )

            upload_ref = self._upload_attachment_bytes(
                client=client,
                filename=filename,
                mime_type=mime_type,
                payload_bytes=payload_bytes,
                purpose="user_data",
                timeout=timeout,
                upload_cache=upload_cache,
            )
            uploaded = {
                "type": "input_file",
                "file_id": upload_ref["file_id"],
            }
            if detail is not None:
                uploaded["detail"] = detail
            return uploaded

        return dict(part)

    def _prepare_uploaded_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        *,
        state: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        client: Any,
        timeout: float,
        upload_cache: Dict[str, str],
        persist_uploaded_refs: bool = False,
        force_reupload: bool = False,
    ) -> List[Dict[str, Any]]:
        rewritten: List[Dict[str, Any]] = []
        for item in native_messages:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, list):
                rewritten.append(dict(item))
                continue

            raw_metadata = (
                item.get("_metadata") if isinstance(item.get("_metadata"), dict) else {}
            )
            source_map = self._attachment_source_map(raw_metadata)
            uploaded_map = self._uploaded_attachment_map(raw_metadata)
            next_content: List[Dict[str, Any]] = []
            changed = False
            uploaded_entries: List[Dict[str, Any]] = []
            for index, part in enumerate(content):
                if not isinstance(part, dict):
                    continue
                next_part = self._uploaded_content_part(
                    part,
                    state=state,
                    context=context,
                    source_override=source_map.get(index),
                    uploaded_override=uploaded_map.get(index),
                    client=client,
                    timeout=timeout,
                    upload_cache=upload_cache,
                    force_reupload=force_reupload,
                )
                changed = changed or next_part != part
                next_content.append(next_part)
                if next_part != part or index in uploaded_map:
                    uploaded_entries.append(
                        {
                            "content_index": index,
                            "uploaded_part": dict(next_part),
                        }
                    )

            if persist_uploaded_refs:
                if uploaded_entries:
                    merged_metadata = {
                        **raw_metadata,
                        _UPLOADED_ATTACHMENTS_METADATA_KEY: uploaded_entries,
                    }
                    item["_metadata"] = merged_metadata
                rewritten.append(item)
                continue

            if changed:
                rewritten.append({**item, "content": next_content})
            else:
                rewritten.append(dict(item))
        return rewritten

    def _is_attachment_reference_error(self, exc: Exception) -> bool:
        message = str(exc).lower()
        patterns = (
            "no such file",
            "file not found",
            "file has expired",
            "expired file",
            "invalid file",
        )
        return any(pattern in message for pattern in patterns)

    def _extract_url_citations(
        self,
        output_items: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        citations: List[Dict[str, Any]] = []

        for item in output_items:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue

            content = item.get("content")
            if not isinstance(content, list):
                continue

            for part in content:
                if not isinstance(part, dict) or part.get("type") != "output_text":
                    continue
                annotations = part.get("annotations")
                if not isinstance(annotations, list):
                    continue

                for annotation in annotations:
                    if (
                        not isinstance(annotation, dict)
                        or annotation.get("type") != "url_citation"
                    ):
                        continue

                    payload = (
                        annotation.get("url_citation")
                        if isinstance(annotation.get("url_citation"), dict)
                        else annotation
                    )
                    if not isinstance(payload, dict):
                        continue

                    entry: Dict[str, Any] = {}
                    for key in ("url", "title", "content"):
                        value = payload.get(key)
                        if isinstance(value, str) and value:
                            entry[key] = value

                    for key in ("start_index", "end_index"):
                        value = payload.get(key)
                        if isinstance(value, int):
                            entry[key] = value

                    if not entry:
                        continue

                    already_seen = any(
                        entry.get("url") == existing.get("url")
                        and entry.get("start_index") == existing.get("start_index")
                        and entry.get("end_index") == existing.get("end_index")
                        for existing in citations
                    )
                    if not already_seen:
                        citations.append(entry)

        return citations

    def _extract_web_search_sources(
        self,
        output_items: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        sources: List[Dict[str, Any]] = []

        for item in output_items:
            if not isinstance(item, dict) or item.get("type") != "web_search_call":
                continue

            action = item.get("action")
            if not isinstance(action, dict):
                continue

            action_sources = action.get("sources")
            if not isinstance(action_sources, list):
                continue

            for source in action_sources:
                if not isinstance(source, dict):
                    continue

                entry: Dict[str, Any] = {}
                for key in ("url", "title", "content", "snippet"):
                    value = source.get(key)
                    if isinstance(value, str) and value:
                        entry[key] = value

                if not entry:
                    continue

                already_seen = any(
                    entry.get("url") == existing.get("url")
                    and entry.get("title") == existing.get("title")
                    for existing in sources
                )
                if not already_seen:
                    sources.append(entry)

        return sources

    def _assistant_candidate_from_response_item(
        self,
        item: Dict[str, Any],
        *,
        native_index: int,
        internal_md: Dict[str, Any],
        raw_internal_md: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        if item.get("type") != "message":
            return None

        role = item.get("role") if isinstance(item.get("role"), str) else "assistant"
        if role != "assistant":
            return None

        text, images = self._extract_text_and_images_from_content(
            item.get("content"),
            raw_internal_md if isinstance(raw_internal_md, dict) else None,
        )
        metadata = dict(internal_md)
        phase = item.get("phase")
        if isinstance(phase, str) and phase:
            metadata["phase"] = phase

        candidate: Dict[str, Any] = {
            "role": "assistant",
            "content": text,
            "metadata": metadata,
            "_segment_native_index": native_index,
        }
        if images:
            candidate["multipartContent"] = images
        return candidate

    def _build_response_segment_assistant(
        self,
        segment: List[Tuple[int, Dict[str, Any], Dict[str, Any]]],
    ) -> Dict[str, Any]:
        response_id: Optional[str] = None
        segment_indices: List[int] = []
        assistant_candidates: List[Dict[str, Any]] = []
        segment_output_items: List[Dict[str, Any]] = []

        for native_index, item, internal_md in segment:
            raw_internal_md = (
                item.get("_metadata")
                if isinstance(item.get("_metadata"), dict)
                else None
            )
            segment_indices.append(native_index)
            segment_output_items.append(item)
            if response_id is None:
                rid = internal_md.get("response_id")
                if isinstance(rid, str) and rid:
                    response_id = rid

            candidate = self._assistant_candidate_from_response_item(
                item,
                native_index=native_index,
                internal_md=internal_md,
                raw_internal_md=raw_internal_md,
            )
            if candidate is not None:
                assistant_candidates.append(candidate)

        canonical: Optional[Dict[str, Any]] = None
        for candidate in reversed(assistant_candidates):
            content = candidate.get("content")
            if isinstance(content, str) and content.strip():
                canonical = candidate
                break
        if canonical is None and assistant_candidates:
            for candidate in reversed(assistant_candidates):
                phase = (candidate.get("metadata") or {}).get("phase")
                if phase == "final_answer":
                    canonical = candidate
                    break
        if canonical is None and assistant_candidates:
            canonical = assistant_candidates[-1]

        phase_messages: List[Dict[str, Any]] = []
        for candidate in assistant_candidates:
            candidate_md = candidate.get("metadata") or {}
            phase_entry: Dict[str, Any] = {
                "content": (
                    candidate.get("content")
                    if isinstance(candidate.get("content"), str)
                    else ""
                ),
                "native_index": candidate.get("_segment_native_index"),
            }
            phase = candidate_md.get("phase")
            if isinstance(phase, str) and phase:
                phase_entry["phase"] = phase
            multipart = candidate.get("multipartContent")
            if isinstance(multipart, list) and multipart:
                phase_entry["multipartContent"] = multipart
            extra_md = {
                k: v
                for k, v in candidate_md.items()
                if k not in {"phase", "response_id"}
            }
            if extra_md:
                phase_entry["metadata"] = extra_md
            phase_messages.append(phase_entry)

        if canonical is None:
            metadata: Dict[str, Any] = {}
            if response_id:
                metadata["response_id"] = response_id
            url_citations = self._extract_url_citations(segment_output_items)
            if url_citations:
                metadata["url_citations"] = url_citations
            web_search_sources = self._extract_web_search_sources(segment_output_items)
            if web_search_sources:
                metadata["web_search_sources"] = web_search_sources
            metadata["native_indices"] = sorted(set(segment_indices))
            if phase_messages:
                metadata["phase_messages"] = phase_messages
            return {"role": "assistant", "content": "", "metadata": metadata}

        canonical_md_raw = canonical.get("metadata") or {}
        canonical_md = (
            dict(canonical_md_raw) if isinstance(canonical_md_raw, dict) else {}
        )
        if response_id:
            canonical_md["response_id"] = response_id
        url_citations = self._extract_url_citations(segment_output_items)
        if url_citations:
            canonical_md["url_citations"] = url_citations
        web_search_sources = self._extract_web_search_sources(segment_output_items)
        if web_search_sources:
            canonical_md["web_search_sources"] = web_search_sources
        canonical_md["native_indices"] = sorted(set(segment_indices))
        if phase_messages:
            canonical_md["phase_messages"] = phase_messages

        out: Dict[str, Any] = {
            "role": "assistant",
            "content": (
                canonical.get("content")
                if isinstance(canonical.get("content"), str)
                else ""
            ),
            "metadata": canonical_md,
        }
        multipart = canonical.get("multipartContent")
        if isinstance(multipart, list) and multipart:
            out["multipartContent"] = multipart
        return out

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        native: List[Dict[str, Any]] = []

        for msg in messages:
            if not isinstance(msg, dict):
                continue

            # Allow explicit provider-native pass-through.
            if isinstance(msg.get("type"), str):
                native.append(msg)
                continue

            role = msg.get("role")
            metadata = msg.get("metadata")
            internal_md = self._native_internal_from_core_metadata(metadata)

            if role in ("system", "user", "assistant", "developer"):
                content = msg.get("content", "")
                text = content if isinstance(content, str) else ""

                parts: List[Dict[str, Any]] = []
                attachment_sources: List[Dict[str, Any]] = []
                if text:
                    text_part_type = (
                        "output_text" if role == "assistant" else "input_text"
                    )
                    parts.append({"type": text_part_type, "text": text})

                multipart = msg.get("multipartContent")
                if isinstance(multipart, list):
                    for part in multipart:
                        if not isinstance(part, dict):
                            continue
                        normalized_part = self._normalized_multipart_part(part)
                        if normalized_part is None:
                            continue

                        if normalized_part.get("type") == "image":
                            native_part = self._image_part_to_input_image(
                                part.get("content"),
                                state,
                                context,
                            )
                        else:
                            native_part = self._pdf_part_to_input_file(
                                part.get("content"),
                                state,
                                context,
                            )

                        parts.append(native_part)
                        attachment_sources.append(
                            {
                                "content_index": len(parts) - 1,
                                "multipart_part": normalized_part,
                            }
                        )

                item: Dict[str, Any] = {
                    "type": "message",
                    "role": role,
                    "content": parts,
                }

                if role == "assistant" and isinstance(metadata, dict):
                    phase = metadata.get("phase")
                    if isinstance(phase, str) and phase:
                        item["phase"] = phase

                if internal_md:
                    item["_metadata"] = internal_md
                if attachment_sources:
                    base_metadata = (
                        item.get("_metadata")
                        if isinstance(item.get("_metadata"), dict)
                        else {}
                    )
                    item["_metadata"] = {
                        **base_metadata,
                        _ATTACHMENT_SOURCES_METADATA_KEY: attachment_sources,
                    }
                native.append(item)
                continue

            if role == "tool":
                tool_call_id = None
                if isinstance(metadata, dict):
                    tool_call_id = metadata.get("tool_call_id")
                if not isinstance(tool_call_id, str) or not tool_call_id:
                    raise ValueError(
                        "[openai_responses_provider] tool message requires metadata.tool_call_id"
                    )

                provider_native_tool_result = msg.get(TOOL_RESULT_FIELD)
                output: Any = openai_responses_tool_result_output(
                    provider_native_tool_result
                )
                if output is None:
                    output = msg.get("content", "")
                    if not isinstance(output, str):
                        try:
                            output = json.dumps(output, ensure_ascii=False)
                        except Exception:
                            output = ""

                item = {
                    "type": "function_call_output",
                    "call_id": tool_call_id,
                    "output": output,
                }

                internal_tool_md = dict(internal_md)
                internal_tool_md.pop("tool_call_id", None)
                if internal_tool_md:
                    item["_metadata"] = internal_tool_md

                native.append(item)
                continue

            raise ValueError(f"[openai_responses_provider] unsupported role: {role}")

        return native

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        owned_native_indices: set[int] = set()
        current_segment: List[Tuple[int, Dict[str, Any], Dict[str, Any]]] = []
        current_response_id: Optional[str] = None

        def _append_core_message(
            core_msg: Dict[str, Any], *, owned_indices: List[int]
        ) -> None:
            out.append(core_msg)
            owned_native_indices.update(i for i in owned_indices if isinstance(i, int))

        def _merge_native_indices(core_index: int, indices: List[int]) -> None:
            raw_md = out[core_index].get("metadata") or {}
            md = dict(raw_md) if isinstance(raw_md, dict) else {}
            existing = md.get("native_indices")
            existing_indices = (
                [i for i in existing if isinstance(i, int)]
                if isinstance(existing, list)
                else []
            )
            merged = sorted(
                set(existing_indices + [i for i in indices if isinstance(i, int)])
            )
            md["native_indices"] = merged
            out[core_index] = {**out[core_index], "metadata": md}
            owned_native_indices.update(merged)

        def _flush_response_segment() -> None:
            nonlocal current_segment, current_response_id
            if not current_segment:
                current_response_id = None
                return

            assistant_message = self._build_response_segment_assistant(current_segment)
            assistant_md = assistant_message.get("metadata") or {}
            assistant_indices = assistant_md.get("native_indices")
            _append_core_message(
                assistant_message,
                owned_indices=(
                    assistant_indices if isinstance(assistant_indices, list) else []
                ),
            )

            for native_index, item, internal_md in current_segment:
                if item.get("type") != "function_call_output":
                    continue

                call_id = item.get("call_id")
                if not isinstance(call_id, str) or not call_id:
                    continue

                output = item.get("output")
                if not isinstance(output, str):
                    try:
                        output = json.dumps(output, ensure_ascii=False)
                    except Exception:
                        output = ""

                tool_md = dict(internal_md)
                tool_md.setdefault("tool_call_id", call_id)
                tool_md["native_indices"] = [native_index]
                raw_output = item.get("output")
                if isinstance(raw_output, list):
                    tool_result = {
                        "type": "provider_native_tool_result",
                        "format": "openai.responses",
                        "output": [
                            dict(part) for part in raw_output if isinstance(part, dict)
                        ],
                        "text": output,
                    }
                    display = provider_native_tool_result_display(
                        tool_result,
                        tool_name=(
                            tool_md.get("tool_name")
                            if isinstance(tool_md.get("tool_name"), str)
                            else None
                        ),
                    )
                    if isinstance(display, dict):
                        tool_md["display"] = display
                else:
                    tool_result = make_text_tool_result(text=output)
                _append_core_message(
                    {
                        "role": "tool",
                        "content": output,
                        "metadata": tool_md,
                        TOOL_RESULT_FIELD: tool_result,
                    },
                    owned_indices=[native_index],
                )

            current_segment = []
            current_response_id = None

        for native_index, item in enumerate(native_messages):
            if not isinstance(item, dict):
                continue

            raw_internal_md = (
                item.get("_metadata") if isinstance(item.get("_metadata"), dict) else {}
            )
            internal_md = self._core_metadata_from_native_internal(
                item.get("_metadata")
            )
            response_id = (
                internal_md.get("response_id")
                if isinstance(internal_md.get("response_id"), str)
                else None
            )

            if response_id:
                if current_segment and response_id != current_response_id:
                    _flush_response_segment()
                current_response_id = response_id
                current_segment.append((native_index, item, internal_md))
                continue

            _flush_response_segment()

            # Streaming partial compatibility: allow chat-like shape.
            if "type" not in item and ("role" in item or "content" in item):
                role = (
                    item.get("role")
                    if isinstance(item.get("role"), str)
                    else "assistant"
                )
                content = (
                    item.get("content") if isinstance(item.get("content"), str) else ""
                )
                md = dict(internal_md)
                md["native_indices"] = [native_index]
                _append_core_message(
                    {"role": role, "content": content, "metadata": md},
                    owned_indices=[native_index],
                )
                continue

            item_type = item.get("type")

            if item_type == "message":
                role = (
                    item.get("role")
                    if isinstance(item.get("role"), str)
                    else "assistant"
                )
                text, images = self._extract_text_and_images_from_content(
                    item.get("content"),
                    raw_internal_md,
                )

                md = dict(internal_md)
                phase = item.get("phase")
                if isinstance(phase, str) and phase:
                    md.setdefault("phase", phase)
                md["native_indices"] = [native_index]

                core_msg: Dict[str, Any] = {
                    "role": role,
                    "content": text,
                    "metadata": md,
                }
                if images:
                    core_msg["multipartContent"] = images

                _append_core_message(
                    core_msg,
                    owned_indices=[native_index],
                )
                continue

            if item_type == "function_call_output":
                call_id = item.get("call_id")
                if not isinstance(call_id, str) or not call_id:
                    continue

                output = item.get("output")
                if not isinstance(output, str):
                    try:
                        output = json.dumps(output, ensure_ascii=False)
                    except Exception:
                        output = ""

                md = dict(internal_md)
                md.setdefault("tool_call_id", call_id)
                md["native_indices"] = [native_index]
                raw_output = item.get("output")
                if isinstance(raw_output, list):
                    tool_result = {
                        "type": "provider_native_tool_result",
                        "format": "openai.responses",
                        "output": [
                            dict(part) for part in raw_output if isinstance(part, dict)
                        ],
                        "text": output,
                    }
                    display = provider_native_tool_result_display(
                        tool_result,
                        tool_name=(
                            md.get("tool_name")
                            if isinstance(md.get("tool_name"), str)
                            else None
                        ),
                    )
                    if isinstance(display, dict):
                        md["display"] = display
                else:
                    tool_result = make_text_tool_result(text=output)

                _append_core_message(
                    {
                        "role": "tool",
                        "content": output,
                        "metadata": md,
                        TOOL_RESULT_FIELD: tool_result,
                    },
                    owned_indices=[native_index],
                )

        _flush_response_segment()

        dict_native_indices = {
            idx for idx, item in enumerate(native_messages) if isinstance(item, dict)
        }
        orphan_indices = sorted(dict_native_indices.difference(owned_native_indices))
        if not orphan_indices:
            return out

        owner_index: Optional[int] = None
        for core_index in range(len(out) - 1, -1, -1):
            if out[core_index].get("role") == "assistant":
                owner_index = core_index
                break
        if owner_index is None and out:
            owner_index = len(out) - 1

        if owner_index is None:
            out.append(
                {
                    "role": "assistant",
                    "content": "",
                    "metadata": {"native_indices": orphan_indices},
                }
            )
            return out

        _merge_native_indices(owner_index, orphan_indices)
        return out

    def _validate_native_item_list(self, items: List[Dict[str, Any]]) -> None:
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                raise RuntimeError(
                    f"[openai_responses_provider] invalid input item at index {idx}: expected dict"
                )
            item_type = item.get("type")
            if not isinstance(item_type, str) or not item_type:
                raise RuntimeError(
                    f"[openai_responses_provider] invalid input item at index {idx}: missing 'type'"
                )

    def _strip_internal_metadata(self, item: JsonObject) -> JsonObject:
        if "_metadata" not in item:
            return item
        return {k: v for k, v in item.items() if k != "_metadata"}

    def _sanitize_input_item(self, item: JsonObject) -> JsonObject:
        sanitized = dict(self._strip_internal_metadata(item))
        item_type = sanitized.get("type")

        if item_type in _COMPACTION_ITEM_TYPES:
            compacted: JsonObject = {
                "type": str(item_type),
                "encrypted_content": sanitized.get("encrypted_content", ""),
            }
            if isinstance(sanitized.get("id"), str) and sanitized.get("id"):
                compacted["id"] = sanitized["id"]
            return compacted

        # Web-search results require their id and status when replayed as input.
        response_only_fields = (
            ("namespace", "phase")
            if item_type == "web_search_call"
            else ("id", "status", "namespace", "phase")
        )
        for key in response_only_fields:
            sanitized.pop(key, None)

        content = sanitized.get("content")
        if isinstance(content, list):
            cleaned_content: List[Dict[str, Any]] = []
            role = (
                sanitized.get("role")
                if isinstance(sanitized.get("role"), str)
                else None
            )
            for part in content:
                if not isinstance(part, dict):
                    continue
                cleaned_part = dict(part)
                cleaned_part.pop("annotations", None)
                cleaned_part.pop("logprobs", None)
                if role == "assistant" and cleaned_part.get("type") == "input_text":
                    cleaned_part["type"] = "output_text"
                cleaned_content.append(cleaned_part)
            sanitized["content"] = cleaned_content

        return sanitized

    def _response_to_dict(self, response: Any) -> Dict[str, Any]:
        if isinstance(response, dict):
            return response
        if hasattr(response, "model_dump"):
            dumped = response.model_dump(mode="python")
            if isinstance(dumped, dict):
                return dumped
        raise RuntimeError("[openai_responses_provider] invalid SDK response payload")

    def _stream_event_to_dict(self, event: Any) -> Dict[str, Any]:
        if isinstance(event, dict):
            return event
        if hasattr(event, "model_dump"):
            dumped = event.model_dump(mode="python")
            if isinstance(dumped, dict):
                return dumped
        raise RuntimeError(
            "[openai_responses_provider] invalid SDK stream event payload"
        )

    def _iter_raw_sse_event_dicts(self, response: Any) -> Iterator[Dict[str, Any]]:
        iter_lines = getattr(response, "iter_lines", None)
        if not callable(iter_lines):
            raise RuntimeError(
                "[openai_responses_provider] raw streaming response is missing iter_lines()"
            )

        data_lines: List[str] = []
        for raw_line in iter_lines():
            line = raw_line if isinstance(raw_line, str) else str(raw_line)
            if not line:
                if not data_lines:
                    continue
                payload_text = "\n".join(data_lines).strip()
                data_lines = []
                if not payload_text or payload_text == "[DONE]":
                    continue
                try:
                    payload = json.loads(payload_text)
                except Exception as exc:
                    raise RuntimeError(
                        "[openai_responses_provider] invalid JSON event in raw streaming response"
                    ) from exc
                if isinstance(payload, dict):
                    yield payload
                continue
            if line.startswith(":"):
                continue
            if line.startswith("data:"):
                data_lines.append(line[5:].lstrip())

        if data_lines:
            payload_text = "\n".join(data_lines).strip()
            if payload_text and payload_text != "[DONE]":
                try:
                    payload = json.loads(payload_text)
                except Exception as exc:
                    raise RuntimeError(
                        "[openai_responses_provider] invalid trailing JSON event in raw streaming response"
                    ) from exc
                if isinstance(payload, dict):
                    yield payload

    def _safe_dict_payload(self, payload: Any) -> Dict[str, Any]:
        if isinstance(payload, dict):
            return payload
        if hasattr(payload, "model_dump"):
            dumped = payload.model_dump(mode="python")
            if isinstance(dumped, dict):
                return dumped
        return {}

    def _terminal_stream_error_message(self, event: Dict[str, Any]) -> Optional[str]:
        event_type = event.get("type")
        if not isinstance(event_type, str):
            return None

        if event_type == "error":
            message = (
                event.get("message") if isinstance(event.get("message"), str) else None
            )
            code = event.get("code") if isinstance(event.get("code"), str) else None
            if message is None and code is None:
                # The ChatGPT backend sometimes emits a bare ``error`` event
                # (observed for an over-long gpt-6.1-sol request). Keep the
                # remaining fields so the cause stays diagnosable.
                extra = {key: value for key, value in event.items() if key != "type"}
                extra_text = json.dumps(extra, default=str)[:500]
                message = (
                    f"unknown error (event fields: {extra_text})"
                    if extra
                    else "unknown error (no message or code in the error event)"
                )
                log.warning(
                    "openai_responses_terminal_error_event_without_message",
                    error_event=extra_text,
                )
            details = f" code={code}" if code else ""
            return f"OpenAI Responses stream failed: terminal event error{details}: {message}"

        if event_type == "response.failed":
            response_obj = self._safe_dict_payload(event.get("response"))
            response_id = (
                response_obj.get("id")
                if isinstance(response_obj.get("id"), str)
                else None
            )
            error_obj = (
                response_obj.get("error")
                if isinstance(response_obj.get("error"), dict)
                else {}
            )
            code = (
                error_obj.get("code")
                if isinstance(error_obj.get("code"), str)
                else None
            )
            message = (
                error_obj.get("message")
                if isinstance(error_obj.get("message"), str)
                else "response failed"
            )
            context: List[str] = []
            if isinstance(response_id, str) and response_id:
                context.append(f"response_id={response_id}")
            if isinstance(code, str) and code:
                context.append(f"code={code}")
            suffix = f" ({', '.join(context)})" if context else ""
            return f"OpenAI Responses stream failed: terminal event response.failed{suffix}: {message}"

        if event_type == "response.incomplete":
            response_obj = self._safe_dict_payload(event.get("response"))
            response_id = (
                response_obj.get("id")
                if isinstance(response_obj.get("id"), str)
                else None
            )
            details_obj = (
                response_obj.get("incomplete_details")
                if isinstance(response_obj.get("incomplete_details"), dict)
                else {}
            )
            reason = (
                details_obj.get("reason")
                if isinstance(details_obj.get("reason"), str)
                else None
            )
            context: List[str] = []
            if isinstance(response_id, str) and response_id:
                context.append(f"response_id={response_id}")
            if isinstance(reason, str) and reason:
                context.append(f"reason={reason}")
            suffix = f" ({', '.join(context)})" if context else ""
            return f"OpenAI Responses stream failed: terminal event response.incomplete{suffix}"

        return None

    def _response_internal_metadata(
        self, response_obj: Dict[str, Any]
    ) -> Dict[str, Any]:
        md: Dict[str, Any] = {}

        response_id = response_obj.get("id")
        if isinstance(response_id, str) and response_id:
            md["response_id"] = response_id

        # Keep raw usage available to extensions without exposing provider-owned
        # usage fields directly in core message metadata.
        usage = self._safe_dict_payload(response_obj.get("usage"))
        if usage:
            md[_RAW_USAGE_METADATA_KEY] = usage

        service_tier = response_obj.get("service_tier")
        if isinstance(service_tier, str) and service_tier:
            md[_RAW_SERVICE_TIER_METADATA_KEY] = service_tier

        reasoning_obj = self._safe_dict_payload(response_obj.get("reasoning"))
        if reasoning_obj:
            reasoning_context = reasoning_obj.get("context")
            if isinstance(reasoning_context, str) and reasoning_context:
                md[_RAW_REASONING_CONTEXT_METADATA_KEY] = reasoning_context
            reasoning_mode = reasoning_obj.get("mode")
            if isinstance(reasoning_mode, str) and reasoning_mode:
                md[_RAW_REASONING_MODE_METADATA_KEY] = reasoning_mode

        return md

    def _request_history(
        self, native_messages: List[Dict[str, Any]], state: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """The history a request was built from, as ``stream_api`` saw it.

        The request-only channel (``request["messages"]``) replaces the native
        history when extension hooks shaped the request; the same attachment
        expansion is applied so the digest covers the exact items the request
        was built from.
        """

        request = state.get("request")
        override = request.get("messages") if isinstance(request, dict) else None
        history = override if isinstance(override, list) else native_messages
        if isinstance(history, list):
            history = self._expanded_request_history(
                history, state, self._request_context(state)
            )
        return history if isinstance(history, list) else []

    def _record_history_digest(
        self,
        response_md: Dict[str, Any],
        history: List[Dict[str, Any]],
        output_items: List[Dict[str, Any]],
        request: Any,
    ) -> None:
        """Record on the response what the server now holds for it.

        The digest covers the input of this request followed by the stored
        output; a later request may continue from this response only while
        its history up to here still has that digest (see
        ``continuation_target``). When only the trailing items were sent, the
        chain continues from the digest of the part the server already held.
        """

        if not response_md.get("response_id") or not output_items:
            return
        start = (
            request.get(_CONTINUATION_PREFIX_DIGEST_KEY)
            if isinstance(request, dict)
            else None
        )
        try:
            response_md[_HISTORY_DIGEST_KEY] = _response_history_digest_shared(
                history, output_items, start=start if isinstance(start, str) else None
            )
        except Exception:
            return

    def _attach_internal_metadata_to_output(
        self,
        output_items: List[JsonObject],
        response_md: Dict[str, Any],
    ) -> List[JsonObject]:
        if not output_items:
            return list(output_items)

        annotated: List[JsonObject] = []
        for item in output_items:
            if not isinstance(item, dict):
                annotated.append(item)
                continue

            base_internal = item.get("_metadata")
            base_internal_dict = (
                base_internal if isinstance(base_internal, dict) else {}
            )

            if response_md:
                annotated.append(
                    {**item, "_metadata": {**base_internal_dict, **response_md}}
                )
                continue

            annotated.append(item)
        return annotated

    def call_api(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        request_id: str | None = None,
    ) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]
    ]:
        request = state.get("request")
        if not isinstance(request, dict):
            raise RuntimeError("[openai_responses_provider] missing request in state")
        context = self._request_context(state)
        cfg = state.get("config") or {}
        if self._effective_auth_mode(cfg) == "chatgpt":
            raise RuntimeError(
                "[openai_responses_provider] chatgpt auth_mode requires streaming requests; use send_request_stream or switch auth_mode to api/auto"
            )
        if self._resolve_wire_transport(cfg) == "websocket":
            raise RuntimeError(
                "[openai_responses_provider] provider_transport=websocket requires streaming "
                "requests; use send_request_stream"
            )

        override = request.get("messages")
        base_history = override if isinstance(override, list) else native_messages
        if isinstance(base_history, list):
            base_history = self._expanded_request_history(base_history, state, context)
        self._validate_native_item_list(base_history)
        prepared_input = _prepare_input_and_instructions_shared(
            base_history,
            self._request_instructions(request),
            cfg,
        )
        self._validate_native_item_list(prepared_input.input_items)

        payload = dict(request.get("payload") or {})
        if prepared_input.instructions is not None:
            payload["instructions"] = prepared_input.instructions

        request_history = list(prepared_input.input_items)

        timeout = self._coerce_timeout(request.get("timeout", _DEFAULT_TIMEOUT))
        max_retries = self._request_max_retries(request)
        extra_headers = dict(request.get("headers") or {})

        client = state.get("client")
        if client is None:
            client = self._create_sdk_client_with_options(
                cfg,
                timeout=timeout,
                max_retries=max_retries,
            )
        request_client = self._request_client(
            client, timeout=timeout, max_retries=max_retries
        )

        upload_cache = self._upload_state_cache(state)
        if self._attachment_upload_mode(state) == _ATTACHMENT_UPLOAD_MODE_UPLOAD:
            request_history = self._prepare_uploaded_native_messages(
                request_history,
                state=state,
                context=context,
                client=client,
                timeout=timeout,
                upload_cache=upload_cache,
            )
            self._prepare_uploaded_native_messages(
                native_messages,
                state=state,
                context=context,
                client=client,
                timeout=timeout,
                upload_cache=upload_cache,
                persist_uploaded_refs=True,
            )

        input_items = [self._sanitize_input_item(item) for item in request_history]
        runtime = self._register_inflight(request_id)
        results: queue.Queue[Tuple[str, Any]] = queue.Queue()

        def _close_client(candidate: Any) -> None:
            close = getattr(candidate, "close", None)
            if callable(close):
                close()

        def _worker() -> None:
            local_request_client = request_client
            runtime.add_closer(lambda: _close_client(local_request_client))
            try:
                if runtime.cancelled.is_set():
                    raise ProviderRequestCancelled(request_id)
                try:
                    sdk_response = local_request_client.responses.create(  # type: ignore[union-attr]
                        **{**payload, "input": input_items, "stream": False},
                        extra_headers=extra_headers,
                        timeout=timeout,
                    )
                except Exception as exc:
                    if self._attachment_upload_mode(
                        state
                    ) == _ATTACHMENT_UPLOAD_MODE_UPLOAD and self._is_attachment_reference_error(
                        exc
                    ):
                        retry_history = self._prepare_uploaded_native_messages(
                            request_history,
                            state=state,
                            context=context,
                            client=client,
                            timeout=timeout,
                            upload_cache=upload_cache,
                            force_reupload=True,
                        )
                        self._prepare_uploaded_native_messages(
                            native_messages,
                            state=state,
                            context=context,
                            client=client,
                            timeout=timeout,
                            upload_cache=upload_cache,
                            persist_uploaded_refs=True,
                            force_reupload=True,
                        )
                        retry_input_items = [
                            self._sanitize_input_item(item) for item in retry_history
                        ]
                        log.warning(
                            "attachment_upload_retrying",
                            action="call_api",
                            attempt=1,
                        )
                        _record_transport_event(
                            state,
                            {
                                "kind": "retry",
                                "reason": "attachment_upload",
                                "attempt": 2,
                            },
                        )
                        sdk_response = local_request_client.responses.create(  # type: ignore[union-attr]
                            **{**payload, "input": retry_input_items, "stream": False},
                            extra_headers=extra_headers,
                            timeout=timeout,
                        )
                    else:
                        raise
                results.put(("result", self._response_to_dict(sdk_response)))
            except Exception as exc:
                results.put(("error", exc))
            finally:
                runtime.done.set()

        worker = threading.Thread(target=_worker, daemon=True)
        worker.start()

        try:
            while True:
                try:
                    kind, value = results.get(timeout=0.1)
                except queue.Empty:
                    if runtime.cancelled.is_set():
                        raise ProviderRequestCancelled(request_id)
                    if runtime.done.is_set() and results.empty():
                        raise RuntimeError(
                            "OpenAI Responses call failed: request ended without result"
                        )
                    continue
                if kind == "result":
                    response_obj = value
                    break
                exc = value
                if runtime.cancelled.is_set():
                    raise ProviderRequestCancelled(request_id) from exc
                raise RuntimeError(f"OpenAI Responses call failed: {exc}") from exc
        finally:
            self._clear_inflight(request_id, runtime)
            worker.join(timeout=1.0)

        output = response_obj.get("output")
        if not isinstance(output, list):
            raise RuntimeError(
                "OpenAI Responses call failed: missing output list in response"
            )

        output_items = [item for item in output if isinstance(item, dict)]

        response_md = self._response_internal_metadata(response_obj)
        self._record_history_digest(response_md, base_history, output_items, request)
        annotated_output = self._attach_internal_metadata_to_output(
            output_items, response_md
        )

        new_state = {**state, "_openai_responses_upload_cache": upload_cache}
        return [], annotated_output, [*native_messages, *annotated_output], new_state

    def stream_api(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        request_id: str | None = None,
    ) -> Iterator[Dict[str, Any]]:
        request = state.get("request")
        if not isinstance(request, dict):
            raise RuntimeError("[openai_responses_provider] missing request in state")
        context = self._request_context(state)
        # Keep the caller-owned state dict for in-place rate-limit snapshot
        # sharing; `state` below may be rebound for the upload cache.
        capture_state = state

        override = request.get("messages")
        base_history = override if isinstance(override, list) else native_messages
        if isinstance(base_history, list):
            base_history = self._expanded_request_history(base_history, state, context)
        cfg = state.get("config") or {}
        self._validate_native_item_list(base_history)
        prepared_input = _prepare_input_and_instructions_shared(
            base_history,
            self._request_instructions(request),
            cfg,
        )
        self._validate_native_item_list(prepared_input.input_items)

        payload = dict(request.get("payload") or {})
        if prepared_input.instructions is not None:
            payload["instructions"] = prepared_input.instructions

        request_history = list(prepared_input.input_items)

        wire_transport = self._resolve_wire_transport(cfg)
        use_websocket = wire_transport == "websocket"
        request["transport"] = wire_transport
        websocket_continuation: Optional[Tuple[int, Optional[str]]] = None
        websocket_warmup_split: Optional[
            Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]
        ] = None
        websocket_session_key = "default"
        if use_websocket:
            websocket_target = None
            if self._websocket_continuation_enabled(cfg):
                # The protocol precondition (history unchanged since the anchor
                # response) is checked here; a failed check sends the full
                # history as a new chain on the pooled connection.
                websocket_target = _previous_response_continuation_target(base_history)
            websocket_continuation = (
                (websocket_target.anchor_index, websocket_target.response_id)
                if websocket_target is not None
                else None
            )
            websocket_session_key = self._websocket_session_key(payload, context)
            if self._websocket_warmup_enabled(cfg):
                websocket_warmup_split = self._websocket_warmup_split(base_history)

        timeout = self._coerce_timeout(request.get("timeout", _DEFAULT_TIMEOUT))
        max_retries = self._request_max_retries(request)
        stream_recovery_mode = self._request_stream_recovery_mode(request)
        stream_recovery_retries = self._request_stream_recovery_retries(request)
        extra_headers = dict(request.get("headers") or {})
        extra_headers.update(self._session_routing_headers(cfg, payload, context))

        local_cfg = dict(cfg)
        client = state.get("client")
        if client is None:
            client = self._create_sdk_client_with_options(
                local_cfg,
                timeout=timeout,
                max_retries=max_retries,
            )
        request_client = self._request_client(
            client, timeout=timeout, max_retries=max_retries
        )

        upload_cache = self._upload_state_cache(state)
        if self._attachment_upload_mode(state) == _ATTACHMENT_UPLOAD_MODE_UPLOAD:
            request_history = self._prepare_uploaded_native_messages(
                request_history,
                state=state,
                context=context,
                client=client,
                timeout=timeout,
                upload_cache=upload_cache,
            )
            self._prepare_uploaded_native_messages(
                native_messages,
                state=state,
                context=context,
                client=client,
                timeout=timeout,
                upload_cache=upload_cache,
                persist_uploaded_refs=True,
            )
            state = {**state, "_openai_responses_upload_cache": upload_cache}

        input_items = [self._sanitize_input_item(item) for item in request_history]
        runtime = self._register_inflight(request_id)
        results: queue.Queue[Tuple[str, Any]] = queue.Queue()
        wire_attempt = 0

        def _close_candidate(candidate: Any) -> None:
            close = getattr(candidate, "close", None)
            if callable(close):
                close()

        def _websocket_input(
            history: List[Dict[str, Any]], instructions: Optional[str]
        ) -> List[Dict[str, Any]]:
            prepared = _prepare_input_and_instructions_shared(
                history, instructions, cfg
            )
            self._validate_native_item_list(prepared.input_items)
            return [self._sanitize_input_item(item) for item in prepared.input_items]

        def _websocket_uploaded(history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            if self._attachment_upload_mode(state) != _ATTACHMENT_UPLOAD_MODE_UPLOAD:
                return history
            return self._prepare_uploaded_native_messages(
                history,
                state=state,
                context=context,
                client=client,
                timeout=timeout,
                upload_cache=upload_cache,
            )

        def trailing_input_factory() -> List[Dict[str, Any]]:
            assert websocket_continuation is not None
            trailing = _continuation_input_shared(
                base_history, websocket_continuation[0]
            )
            return _websocket_input(_websocket_uploaded(trailing), None)

        def warmup_input_factory(part: int) -> List[Dict[str, Any]]:
            assert websocket_warmup_split is not None
            history = websocket_warmup_split[part]
            instructions = self._request_instructions(request) if part == 0 else None
            return _websocket_input(_websocket_uploaded(history), instructions)

        def _worker() -> None:
            nonlocal wire_attempt
            local_request_client = request_client
            runtime.add_closer(
                lambda candidate=local_request_client: _close_candidate(candidate)
            )
            auth_recovery_used = False

            def _attempt_chatgpt_auth_recovery(exc: Exception) -> bool:
                nonlocal local_cfg, local_request_client, auth_recovery_used
                if (
                    auth_recovery_used
                    or self._effective_auth_mode(local_cfg) != "chatgpt"
                ):
                    return False
                if not self._is_unauthorized_error(exc):
                    return False

                reloaded_cfg = self._reload_chatgpt_credentials_if_changed(local_cfg)
                if reloaded_cfg is not None:
                    local_cfg = reloaded_cfg
                    local_request_client = self._rebuild_request_client(
                        local_cfg,
                        timeout=timeout,
                        max_retries=max_retries,
                    )
                    runtime.add_closer(
                        lambda candidate=local_request_client: _close_candidate(
                            candidate
                        )
                    )
                    log.warning(
                        "chatgpt_auth_recovery_retrying",
                        action="stream_api",
                        attempt=1,
                        source="reloaded_credentials",
                    )
                    auth_recovery_used = True
                    return True

                try:
                    refreshed_cfg = self._refresh_chatgpt_config(
                        local_cfg, timeout=timeout
                    )
                except ChatGPTRefreshPermanentError as refresh_exc:
                    invalidate_chatgpt_credentials(
                        self._chatgpt_credentials_path(local_cfg)
                    )
                    raise RuntimeError(str(refresh_exc)) from refresh_exc
                except ChatGPTRefreshTransientError as refresh_exc:
                    raise RuntimeError(str(refresh_exc)) from refresh_exc

                local_cfg = refreshed_cfg
                local_request_client = self._rebuild_request_client(
                    local_cfg,
                    timeout=timeout,
                    max_retries=max_retries,
                )
                runtime.add_closer(
                    lambda candidate=local_request_client: _close_candidate(candidate)
                )
                log.warning(
                    "chatgpt_auth_recovery_retrying",
                    action="stream_api",
                    attempt=1,
                    source="refreshed_config",
                )
                auth_recovery_used = True
                return True

            recovery_attempts = 0
            terminal_error_attempts = 0
            try:
                while True:
                    if runtime.cancelled.is_set():
                        raise ProviderRequestCancelled(request_id)
                    wire_attempt += 1
                    ws_events: Iterator[Dict[str, Any]] = iter(())
                    responses_resource = getattr(
                        local_request_client, "responses", None
                    )
                    raw_stream_resource = (
                        getattr(responses_resource, "with_streaming_response", None)
                        if responses_resource is not None
                        and self._effective_auth_mode(local_cfg) == "chatgpt"
                        else None
                    )
                    use_raw_streaming = bool(
                        raw_stream_resource is not None
                        and hasattr(raw_stream_resource, "create")
                    )
                    try:
                        if use_websocket:
                            ws_events = self._stream_websocket_request(
                                config_provider=lambda: local_cfg,
                                auth_recovery=_attempt_chatgpt_auth_recovery,
                                state=state,
                                capture_state=capture_state,
                                payload=payload,
                                input_items=input_items,
                                trailing_input_factory=trailing_input_factory,
                                continuation=websocket_continuation,
                                warmup_split=websocket_warmup_split,
                                warmup_input_factory=warmup_input_factory,
                                session_key=websocket_session_key,
                                context=context,
                                timeout=timeout,
                                runtime=runtime,
                            )
                        elif use_raw_streaming:
                            sdk_stream = raw_stream_resource.create(  # type: ignore[union-attr]
                                **{**payload, "input": input_items, "stream": True},
                                extra_headers=extra_headers,
                                timeout=timeout,
                            )
                        else:
                            sdk_stream = local_request_client.responses.create(  # type: ignore[union-attr]
                                **{**payload, "input": input_items, "stream": True},
                                extra_headers=extra_headers,
                                timeout=timeout,
                            )
                    except Exception as exc:
                        if self._attachment_upload_mode(
                            state
                        ) == _ATTACHMENT_UPLOAD_MODE_UPLOAD and self._is_attachment_reference_error(
                            exc
                        ):
                            retry_history = self._prepare_uploaded_native_messages(
                                request_history,
                                state=state,
                                context=context,
                                client=client,
                                timeout=timeout,
                                upload_cache=upload_cache,
                                force_reupload=True,
                            )
                            self._prepare_uploaded_native_messages(
                                native_messages,
                                state=state,
                                context=context,
                                client=client,
                                timeout=timeout,
                                upload_cache=upload_cache,
                                persist_uploaded_refs=True,
                                force_reupload=True,
                            )
                            retry_input_items = [
                                self._sanitize_input_item(item)
                                for item in retry_history
                            ]
                            log.warning(
                                "attachment_upload_retrying",
                                action="stream_api",
                                attempt=1,
                            )
                            wire_attempt += 1
                            _record_transport_event(
                                state,
                                {
                                    "kind": "retry",
                                    "reason": "attachment_upload",
                                    "attempt": wire_attempt,
                                },
                            )
                            if use_raw_streaming:
                                sdk_stream = raw_stream_resource.create(  # type: ignore[union-attr]
                                    **{
                                        **payload,
                                        "input": retry_input_items,
                                        "stream": True,
                                    },
                                    extra_headers=extra_headers,
                                    timeout=timeout,
                                )
                            else:
                                sdk_stream = local_request_client.responses.create(  # type: ignore[union-attr]
                                    **{
                                        **payload,
                                        "input": retry_input_items,
                                        "stream": True,
                                    },
                                    extra_headers=extra_headers,
                                    timeout=timeout,
                                )
                        else:
                            if _attempt_chatgpt_auth_recovery(exc):
                                _record_transport_event(
                                    state,
                                    {
                                        "kind": "retry",
                                        "reason": "chatgpt_auth_recovery",
                                        "attempt": wire_attempt,
                                        "error": str(exc)[:300],
                                    },
                                )
                                continue
                            raise

                    if not use_websocket:
                        runtime.add_closer(
                            lambda stream=sdk_stream: _close_candidate(stream)  # type: ignore[misc]
                        )
                    saw_completed = False
                    emitted_visible_output = False
                    stream_error: Exception | None = None

                    def _handle_event(event_dict: Dict[str, Any]) -> bool:
                        """Share one event with the consumer; False stops the loop."""
                        nonlocal saw_completed, emitted_visible_output, stream_error
                        if runtime.cancelled.is_set():
                            raise ProviderRequestCancelled(request_id)
                        if event_dict.get("type") == "response.completed":
                            saw_completed = True
                        if self._stream_event_has_visible_output(event_dict):
                            emitted_visible_output = True
                        if event_dict.get("type") == "error":
                            if (
                                self._config_terminal_error_retries_enabled(local_cfg)
                                and not emitted_visible_output
                            ):
                                terminal_msg = self._terminal_stream_error_message(
                                    event_dict
                                )
                                if terminal_msg is not None:
                                    stream_error = RuntimeError(terminal_msg)
                                    return False
                        results.put(("chunk", event_dict))
                        return True

                    try:
                        if use_websocket:
                            for event_dict in ws_events:
                                if not _handle_event(event_dict):
                                    break
                        elif hasattr(sdk_stream, "__enter__") and hasattr(
                            sdk_stream, "__exit__"
                        ):
                            with sdk_stream as stream:
                                runtime.add_closer(
                                    lambda active_stream=stream: _close_candidate(
                                        active_stream
                                    )
                                )
                                if use_raw_streaming:
                                    self._capture_chatgpt_rate_limits(
                                        local_cfg,
                                        getattr(stream, "headers", None),
                                        state=capture_state,
                                    )
                                    event_iter = self._iter_raw_sse_event_dicts(stream)
                                else:
                                    self._capture_chatgpt_rate_limits_from_stream(
                                        local_cfg,
                                        stream,
                                        state=capture_state,
                                    )
                                    event_iter = stream
                                for event in event_iter:
                                    if not _handle_event(
                                        self._stream_event_to_dict(event)
                                    ):
                                        break
                        else:
                            for event in sdk_stream:
                                if not _handle_event(self._stream_event_to_dict(event)):
                                    break
                    except Exception as exc:
                        stream_error = exc

                    if (
                        stream_error is not None
                        and not emitted_visible_output
                        and _attempt_chatgpt_auth_recovery(stream_error)
                    ):
                        _record_transport_event(
                            state,
                            {
                                "kind": "retry",
                                "reason": "chatgpt_auth_recovery",
                                "attempt": wire_attempt,
                                "error": str(stream_error)[:300],
                            },
                        )
                        continue

                    if saw_completed:
                        results.put(("done", None))
                        return

                    if (
                        stream_error is not None
                        and not emitted_visible_output
                        and self._config_terminal_error_retries_enabled(local_cfg)
                        and terminal_error_attempts
                        < self._config_terminal_error_max_retries(local_cfg)
                    ):
                        terminal_error_attempts += 1
                        log.warning(
                            "terminal_error_retrying",
                            action="stream_api",
                            attempt=terminal_error_attempts,
                            error=str(stream_error),
                        )
                        _record_transport_event(
                            state,
                            {
                                "kind": "retry",
                                "reason": "terminal_error",
                                "attempt": wire_attempt,
                                "error": str(stream_error)[:300],
                            },
                        )
                        continue

                    should_recover = (
                        stream_recovery_mode != "disabled"
                        and recovery_attempts < stream_recovery_retries
                        and (
                            stream_recovery_mode == "aggressive"
                            or not emitted_visible_output
                        )
                    )
                    if should_recover:
                        recovery_attempts += 1
                        log.warning(
                            "stream_recovery_retrying",
                            action="stream_api",
                            attempt=recovery_attempts,
                            mode=stream_recovery_mode,
                        )
                        _record_transport_event(
                            state,
                            {
                                "kind": "retry",
                                "reason": "stream_recovery",
                                "attempt": wire_attempt,
                                "mode": stream_recovery_mode,
                            },
                        )
                        continue

                    if stream_error is not None:
                        raise stream_error
                    results.put(("done", None))
                    return
            except Exception as exc:
                _record_transport_event(
                    state,
                    {
                        "kind": "failed",
                        "reason": (
                            "cancelled"
                            if isinstance(exc, ProviderRequestCancelled)
                            else "error"
                        ),
                        "attempt": wire_attempt,
                        "error": str(exc)[:300],
                    },
                )
                results.put(("error", exc))
            finally:
                runtime.done.set()

        worker = threading.Thread(target=_worker, daemon=True)
        worker.start()

        try:
            while True:
                try:
                    kind, value = results.get(timeout=0.1)
                except queue.Empty:
                    if runtime.cancelled.is_set():
                        raise ProviderRequestCancelled(request_id)
                    if runtime.done.is_set() and results.empty():
                        return
                    continue
                if kind == "chunk":
                    yield value
                    continue
                if kind == "done":
                    return
                exc = value
                if runtime.cancelled.is_set():
                    raise ProviderRequestCancelled(request_id) from exc
                raise RuntimeError(f"OpenAI Responses stream failed: {exc}") from exc
        finally:
            self._clear_inflight(request_id, runtime)
            worker.join(timeout=1.0)

    def _stream_websocket_request(
        self,
        *,
        config_provider: Callable[[], Dict[str, Any]],
        auth_recovery: Callable[[Exception], bool],
        state: Dict[str, Any],
        capture_state: Dict[str, Any],
        payload: Dict[str, Any],
        input_items: List[Dict[str, Any]],
        trailing_input_factory: Callable[[], List[Dict[str, Any]]],
        continuation: Optional[Tuple[int, Optional[str]]],
        warmup_split: Optional[Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]],
        warmup_input_factory: Callable[[int], List[Dict[str, Any]]],
        session_key: str,
        context: Optional[Dict[str, Any]],
        timeout: float,
        runtime: "_InflightRequest",
    ) -> Iterator[Dict[str, Any]]:
        """Send ``response.create`` frames over the pooled session connection.

        Later requests of a session continue from the connection's last response
        (``previous_response_id`` + new items only) when that response is the
        session's latest assistant turn. A continuation the server cannot
        resolve is retried once with the full history on a fresh connection;
        a 401 handshake goes through the ChatGPT auth recovery once. Nothing is
        ever sent over HTTP.
        """
        cfg = config_provider()
        pool = pool_from_context(context)
        pool.idle_timeout = self._websocket_idle_timeout(cfg)
        url = websocket_responses_url(self._resolve_base_url(cfg))
        user_agent = f"OpenAI/Python {_openai_sdk_version()}"

        def _connection(config: Dict[str, Any]) -> ResponsesWebSocketConnection:
            headers = {
                "Authorization": self._authorization_header_value(
                    config, self._resolve_api_key(config)
                )
            }
            headers.update(self._chatgpt_default_headers(config))
            if self._chatgpt_session_headers_enabled(config):
                headers.update(_session_routing_headers_shared(session_key))
            headers.update(
                self._websocket_string_map(config, "websocket_extra_headers")
            )
            return ResponsesWebSocketConnection(
                url=url,
                headers=headers,
                user_agent=user_agent,
                open_timeout=timeout,
                recv_timeout=timeout,
            )

        attempt = 0
        emitted = False
        received = 0
        continuation_retry_used = False
        reconnect_retry_used = False
        warmup_enabled = warmup_split is not None
        while True:
            attempt += 1
            connection, reused = pool.acquire(session_key, lambda: _connection(cfg))
            runtime.add_closer(connection.close)
            metadata = self._websocket_string_map(cfg, "websocket_client_metadata")
            response_id = continuation[1] if continuation is not None else None
            chain = bool(
                response_id
                and connection.alive
                and connection.last_response_id == response_id
            )
            frame = self._websocket_frame(
                payload,
                trailing_input_factory() if chain else input_items,
                previous_response_id=response_id if chain else None,
                client_metadata=metadata,
            )
            warm = warmup_enabled and not chain
            _record_transport_event(
                state,
                {
                    "kind": "connection",
                    "transport": "websocket",
                    "reused": reused,
                    "continuation": chain,
                    "previous_response_id": response_id if chain else None,
                    "input_items": len(frame["input"]),
                    "warmup": warm,
                    "attempt": attempt,
                },
            )
            try:
                if warm:
                    assert warmup_split is not None
                    warm_frame = self._websocket_frame(
                        payload,
                        warmup_input_factory(0),
                        generate=False,
                        client_metadata=metadata,
                    )
                    warm_error: Optional[Dict[str, Any]] = None
                    warm_usage: Optional[Dict[str, Any]] = None
                    for warm_event in connection.stream(warm_frame):
                        if warm_event.get("type") == "error":
                            warm_error = warm_event
                        response = warm_event.get("response")
                        if isinstance(response, dict) and isinstance(
                            response.get("usage"), dict
                        ):
                            warm_usage = response["usage"]
                    if (
                        warm_error is not None
                        or not connection.alive
                        or not connection.last_response_id
                    ):
                        # The warm-up only pre-ingests the prefix; never fail
                        # the request because of it.
                        log.warning(
                            "openai_responses_websocket_warmup_failed",
                            error=(
                                str(warm_error)[:300]
                                if warm_error is not None
                                else "no response id"
                            ),
                        )
                        _record_transport_event(
                            state,
                            {"kind": "warmup", "failed": True, "usage": warm_usage},
                        )
                        pool.drop(session_key, connection)
                        warmup_enabled = False
                        continue
                    _record_transport_event(
                        state,
                        {
                            "kind": "warmup",
                            "failed": False,
                            "response_id": connection.last_response_id,
                            "usage": warm_usage,
                        },
                    )
                    frame = self._websocket_frame(
                        {
                            key: value
                            for key, value in payload.items()
                            if key != "instructions"
                        },
                        warmup_input_factory(1),
                        previous_response_id=connection.last_response_id,
                        client_metadata=metadata,
                    )
                rejected_continuation: Optional[Dict[str, Any]] = None
                received = 0
                for event in connection.stream(frame):
                    received += 1
                    if event.get("type") == "codex.rate_limits":
                        self._capture_chatgpt_rate_limits_from_event(
                            cfg, event, state=capture_state
                        )
                    if (
                        event.get("type") == "error"
                        and chain
                        and not continuation_retry_used
                        and is_previous_response_error(event)
                    ):
                        continuation_retry_used = True
                        rejected_continuation = event
                        break
                    emitted = True
                    yield event
                if rejected_continuation is not None:
                    _record_transport_event(
                        state,
                        {
                            "kind": "retry",
                            "reason": "previous_response_not_found",
                            "attempt": attempt + 1,
                            "error": json.dumps(rejected_continuation)[:300],
                        },
                    )
                    pool.drop(session_key, connection)
                    continue
                return
            except ResponsesWebSocketError as exc:
                pool.drop(session_key, connection)
                if not emitted and exc.status_code == 401 and auth_recovery(exc):
                    cfg = config_provider()
                    _record_transport_event(
                        state,
                        {
                            "kind": "retry",
                            "reason": "chatgpt_auth_recovery",
                            "attempt": attempt + 1,
                            "error": str(exc)[:300],
                        },
                    )
                    continue
                if (
                    not emitted
                    and received == 0
                    and not reconnect_retry_used
                    and exc.phase in ("send", "receive")
                ):
                    # The server closes idle connections; a send that finds
                    # such a socket (or a drop before any event) is retried
                    # once on a fresh connection with the full history.
                    reconnect_retry_used = True
                    log.warning(
                        "openai_responses_websocket_reconnecting",
                        attempt=attempt + 1,
                        error=str(exc)[:300],
                    )
                    _record_transport_event(
                        state,
                        {
                            "kind": "retry",
                            "reason": "websocket_reconnect",
                            "attempt": attempt + 1,
                            "error": str(exc)[:300],
                        },
                    )
                    continue
                raise

    def process_chunk(
        self,
        native_chunk: Dict[str, Any],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]
    ]:
        event = native_chunk if isinstance(native_chunk, dict) else {}
        event_type = event.get("type")

        new_state: Dict[str, Any] = {
            **state,
            "_openai_responses_stream_started": True,
        }

        terminal_error_message = self._terminal_stream_error_message(event)
        if terminal_error_message is not None:
            raise RuntimeError(terminal_error_message)

        emitted_partials: List[Dict[str, Any]] = []
        emitted_finals: List[Dict[str, Any]] = []
        accumulated_output_items = state.get("_openai_responses_stream_output_items")
        output_items_state = (
            [item for item in accumulated_output_items if isinstance(item, dict)]
            if isinstance(accumulated_output_items, list)
            else []
        )

        if event_type == "response.output_text.delta":
            delta = event.get("delta")
            if isinstance(delta, str) and delta:
                emitted_partials.append({"role": "assistant", "content": delta})

        if event_type in (
            "response.reasoning_summary_text.delta",
            "response.reasoning_summary.delta",
            "response.reasoning.delta",
        ):
            delta = event.get("delta")
            if not isinstance(delta, str) and isinstance(delta, dict):
                raw_text = delta.get("text")
                delta = raw_text if isinstance(raw_text, str) else None
            if isinstance(delta, str) and delta:
                emitted_partials.append(
                    {
                        "role": "assistant",
                        "content": "",
                        "_metadata": {"reasoning": delta},
                    }
                )

        if event_type == "response.output_item.done":
            item = event.get("item")
            if isinstance(item, dict):
                output_items_state = [*output_items_state, item]
                new_state["_openai_responses_stream_output_items"] = output_items_state

        if event_type == "response.completed":
            response_payload = event.get("response")
            response_obj = self._response_to_dict(response_payload)

            output = response_obj.get("output")
            if isinstance(output, list):
                output_items = [item for item in output if isinstance(item, dict)]
            elif output_items_state:
                output_items = list(output_items_state)
            else:
                raise RuntimeError(
                    "OpenAI Responses stream failed: missing output list in response.completed event"
                )

            if not output_items and output_items_state:
                output_items = list(output_items_state)
            response_md = self._response_internal_metadata(response_obj)
            self._record_history_digest(
                response_md,
                self._request_history(native_messages, new_state),
                output_items,
                new_state.get("request"),
            )
            emitted_finals = self._attach_internal_metadata_to_output(
                output_items, response_md
            )

            new_state = {
                **new_state,
                "_openai_responses_stream_completed": True,
                "_openai_responses_stream_output_items": [],
            }

            if emitted_finals:
                return (
                    emitted_partials,
                    emitted_finals,
                    [*native_messages, *emitted_finals],
                    new_state,
                )

        return emitted_partials, emitted_finals, list(native_messages), new_state

    def finalize(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        started = bool(state.get("_openai_responses_stream_started"))
        completed = bool(state.get("_openai_responses_stream_completed"))
        if started and not completed:
            raise RuntimeError(
                "OpenAI Responses stream failed: stream ended without response.completed terminal event"
            )
        return [], list(native_messages), state
