"""OpenAI Responses request debug log extension.

Opt-in diagnostics for prompt-cache behaviour. Writes one NDJSON record per
request (from the request-only ``prepare_request`` hook, so it reflects the
final inputs including the rendered system prompt), one record per transport
event (retry, failure) and one per response. Message content is never
written: every prompt component is reduced to a SHA-256 digest and a length,
so the log can be shared and diffed without leaking conversations.

The request record carries a client-side prefix comparison against the
previous request of the same session (as seen by this process). Joined with
the backend-reported ``cached_tokens`` on the response record, it separates
"our prompt prefix changed" from "the backend did not serve the cache".
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from agent_core.types import ProviderExtensionPlugin

from .chatgpt_usage_journal import session_id_from_state


# Internal metadata key under which the usage extension keeps the raw backend
# usage block on native items. Mirrored here to avoid importing a private name.
_RAW_USAGE_METADATA_KEY = "_openai_responses_usage_raw"


_ENABLE_KEY = "enable_request_debug_log"
_PATH_KEY = "request_debug_log_path"
_KEEP_CONTENT_KEY = "request_debug_log_keep_content"
_DEFAULT_FILE_NAME = "openai_responses_requests.ndjson"
_DEBUG_ID_KEY = "_openai_responses_request_debug_id"

# Wire payload keys that are fingerprinted separately (items, tools block,
# instructions) rather than as scalar parameters.
_SEPARATE_PAYLOAD_KEYS = frozenset({"input", "tools", "instructions"})

# Scalar payload parameters that are safe to log verbatim; everything else in
# the payload is logged as a digest plus length.
_VERBATIM_PARAMS = frozenset(
    {
        "model",
        "service_tier",
        "stream",
        "store",
        "prompt_cache_key",
        "prompt_cache_retention",
        "parallel_tool_calls",
        "truncation",
        "max_output_tokens",
        "max_tool_calls",
        "previous_response_id",
        "reasoning",
        "text",
        "include",
        "prompt_cache_options",
        "user",
        "background",
        "top_p",
        "temperature",
    }
)

# Small structured parameters that carry settings rather than content.
_VERBATIM_STRUCTURED = frozenset(
    {"reasoning", "text", "include", "prompt_cache_options"}
)

# In-process memory of the last request fingerprint per session and of the
# pending request record per debug id. Extensions are short-lived, so this
# deliberately lives at module level. It is bounded and only used when the
# debug log is enabled.
_LAST_BY_SESSION: Dict[str, Dict[str, Any]] = {}
_PENDING_BY_DEBUG_ID: Dict[str, Dict[str, Any]] = {}
_LAST_SESSION_LIMIT = 256
_PENDING_LIMIT = 256


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()[:16]


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


_RESPONSE_ONLY_FIELDS = frozenset({"_metadata", "id", "status", "namespace", "phase"})


def _without_metadata(item: Any) -> Any:
    if isinstance(item, dict):
        return {k: v for k, v in item.items() if k not in _RESPONSE_ONLY_FIELDS}
    return item


def _item_digest(item: Any, keep_content: bool) -> Dict[str, Any]:
    clean = _without_metadata(item)
    role = clean.get("role") if isinstance(clean, dict) else None
    kind = clean.get("type") if isinstance(clean, dict) else None
    digest: Dict[str, Any] = {
        "role": role if isinstance(role, str) else "",
        "type": kind if isinstance(kind, str) else "",
        "sha": _sha(clean),
        "chars": len(_canonical(clean)),
    }
    if keep_content:
        digest["content"] = clean
    return digest


def _digest_block(value: Any, keep_content: bool) -> Dict[str, Any]:
    if value is None:
        return {"sha": None, "chars": 0}
    block = {
        "sha": _sha(value),
        "chars": len(value) if isinstance(value, str) else len(_canonical(value)),
    }
    if isinstance(value, list):
        block["n"] = len(value)
    if keep_content:
        block["content"] = value
    return block


def _tool_names(tools: Any) -> List[str]:
    names: List[str] = []
    for tool in tools if isinstance(tools, list) else []:
        if isinstance(tool, dict):
            name = tool.get("name") or (tool.get("function") or {}).get("name")
            if isinstance(name, str):
                names.append(name)
    return names


def _param_digests(payload: Dict[str, Any], keep_content: bool) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in sorted(payload):
        value = payload[key]
        if key in _VERBATIM_PARAMS and (
            isinstance(value, (str, int, float, bool, type(None)))
            or key in _VERBATIM_STRUCTURED
        ):
            out[key] = value
        else:
            out[key] = _digest_block(value, keep_content)
    return out


def _compare_prefix(
    current: List[Dict[str, Any]], previous: Optional[List[Dict[str, Any]]]
) -> Dict[str, Any]:
    if previous is None:
        return {"kind": "first", "matched_items": 0, "changed_at": None}
    matched = 0
    changed_at = None
    for index, item in enumerate(current):
        if index >= len(previous):
            break
        if (item["role"], item["type"], item["sha"]) == (
            previous[index]["role"],
            previous[index]["type"],
            previous[index]["sha"],
        ):
            matched += 1
        else:
            changed_at = index
            break
    if changed_at is None:
        kind = "append_only" if len(current) >= len(previous) else "truncated"
    else:
        kind = "modified"
    return {
        "kind": kind,
        "matched_items": matched,
        "changed_at": changed_at,
        "prev_n_items": len(previous),
        "prev_sha_at_change": (
            previous[changed_at]["sha"] if changed_at is not None else None
        ),
    }


def resolve_request_debug_log_path(config: Optional[Dict[str, Any]] = None) -> Path:
    """Return the debug log path for ``config`` (the default location when unset)."""

    return _resolve_log_path(config if isinstance(config, dict) else {})


def _resolve_log_path(config: Dict[str, Any]) -> Path:
    raw = config.get(_PATH_KEY)
    if isinstance(raw, str) and raw.strip():
        expanded = os.path.expanduser(os.path.expandvars(raw.strip()))
        path = Path(expanded)
        if path.is_dir():
            path = path / _DEFAULT_FILE_NAME
        return path
    return Path.home() / ".crystal" / "logs" / _DEFAULT_FILE_NAME


def _append_line(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(record, sort_keys=True, ensure_ascii=False, default=str)
        )
        handle.write("\n")


def _hit_verdict(hit_ratio: Optional[float]) -> str:
    if hit_ratio is None:
        return "unknown"
    if hit_ratio < 0.10:
        return "miss"
    if hit_ratio < 0.75:
        return "partial"
    return "hit"


def iter_request_debug_rows(path: str | Path) -> Iterator[Dict[str, Any]]:
    """Join ``response`` records to the last ``request`` of their ``debug_id``.

    Yields ``{**request, "response": response}`` rows in file order. Malformed
    lines and responses without a request are skipped.
    """

    requests: Dict[str, Dict[str, Any]] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("event") == "request":
                requests[record.get("debug_id")] = record
            elif record.get("event") == "response":
                request = requests.get(record.get("debug_id"))
                if request is not None:
                    yield {**request, "response": record}


def summarize_request_debug_log(path: str | Path) -> Dict[str, Any]:
    """Join request and response records and relate cache hits to prefix changes.

    Returns per-model counts of cache verdicts split by whether the client-side
    prefix was stable (``append_only`` with the same tools, instructions and
    parameters), changed, or this was the first request seen for the session
    (``first_*``). Misses with a stable prefix point at the backend or
    transport; misses with a changed prefix point at this client.

    Every wire attempt is a request record; the ``response`` record joins to
    the last attempt of its ``debug_id``.
    """
    requests: Dict[str, Dict[str, Any]] = {}
    joined: List[Dict[str, Any]] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("event") == "request":
                requests[record.get("debug_id")] = record
            elif record.get("event") == "response":
                request = requests.get(record.get("debug_id"))
                if request is not None:
                    joined.append({**request, "response": record})

    per_model: Dict[str, Dict[str, int]] = {}
    for row in joined:
        prefix = row.get("prefix") or {}
        stable = (
            prefix.get("kind") == "append_only"
            and not prefix.get("tools_changed")
            and not prefix.get("instructions_changed")
            and not prefix.get("params_changed")
        )
        if prefix.get("kind") == "first":
            group = "first"
        else:
            group = "stable" if stable else "changed"
        verdict = row["response"].get("verdict", "unknown")
        bucket = per_model.setdefault(str(row.get("model")), {})
        bucket[f"{group}_{verdict}"] = bucket.get(f"{group}_{verdict}", 0) + 1
    return {"requests": len(requests), "joined": len(joined), "per_model": per_model}


class OpenAIResponsesRequestDebugExtension(ProviderExtensionPlugin):
    name: str = "openai_responses_request_debug"
    version: str = "0.1.0"
    priority: int = 990

    def get_tags(
        self, config: Dict[str, Any], models: List[Dict[str, Any]]
    ) -> List[str]:
        _ = config, models
        return ["ext:openai_responses_request_debug"]

    def required_tags(self) -> List[str]:
        return ["openai_responses"]

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            _ENABLE_KEY: {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": "Write a content-free fingerprint of every request and the backend cache report.",
            },
            _PATH_KEY: {
                "type": "string",
                "required": False,
                "description": "NDJSON file (or directory) for the request debug log. Defaults to ~/.crystal/logs/.",
            },
            _KEEP_CONTENT_KEY: {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": "Also log prompt content in clear text. Off by default; only for local debugging.",
            },
        }

    def get_ui_elements(
        self,
        config: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        models: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        _ = tags, models
        return [
            {
                "type": "checkbox",
                "key": _ENABLE_KEY,
                "label": "Log request fingerprints (cache debugging)",
                "description": "Writes hashed request structures and cache reports to an NDJSON log.",
            },
            {
                "type": "text",
                "key": _PATH_KEY,
                "label": "Request debug log path",
            },
        ]

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        _ = config
        return state

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        return native_messages

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        return messages

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Allocate the debug id for this request; the fingerprint is taken later.

        The inputs are only complete after features ran, so the record is
        written from ``prepare_request`` instead of here.
        """
        if not _truthy(_state_config(state).get(_ENABLE_KEY)):
            return native_messages, state
        debug_id = _new_debug_id()
        session_id = _context_session_id(context) or session_id_from_state(state) or ""
        _remember_pending(debug_id, {"session_id": session_id or None, "attempts": 0})
        return native_messages, {**state, _DEBUG_ID_KEY: debug_id}

    def prepare_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Fingerprint the final inputs and append the ``request`` record."""
        config = _state_config(state)
        if not _truthy(config.get(_ENABLE_KEY)):
            return native_messages, state
        debug_id = state.get(_DEBUG_ID_KEY)
        debug_id = debug_id if isinstance(debug_id, str) else _new_debug_id()
        session_id = (
            _context_session_id(context)
            or session_id_from_state(state)
            or _PENDING_BY_DEBUG_ID.get(debug_id, {}).get("session_id")
            or ""
        )
        fingerprint = _request_fingerprint(
            native_messages, state, session_id=session_id
        )
        fingerprint["record"]["debug_id"] = debug_id
        fingerprint["memory"]["debug_id"] = debug_id
        try:
            _append_line(_resolve_log_path(config), fingerprint["record"])
        except OSError:
            pass

        _remember_pending(
            debug_id,
            {
                "session_id": session_id or None,
                "prefix": fingerprint["record"]["prefix"],
            },
        )
        if session_id:
            if (
                len(_LAST_BY_SESSION) >= _LAST_SESSION_LIMIT
                and session_id not in _LAST_BY_SESSION
            ):
                _LAST_BY_SESSION.pop(next(iter(_LAST_BY_SESSION)))
            _LAST_BY_SESSION[session_id] = fingerprint["memory"]
        return native_messages, state

    def process_chunk(
        self,
        native_chunk: Optional[Dict[str, Any]],
        partial_messages: List[Dict[str, Any]],
        final_messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]
    ]:
        return partial_messages, final_messages, native_messages, state

    def finalize(
        self,
        final_messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        config = _state_config(state)
        debug_id = state.get(_DEBUG_ID_KEY) if isinstance(state, dict) else None
        if not _truthy(config.get(_ENABLE_KEY)) or not isinstance(debug_id, str):
            return final_messages, native_messages, state

        # The core finalizes more than once per request; the pending entry is
        # consumed by the first finalize so each record is written once.
        pending = _PENDING_BY_DEBUG_ID.pop(debug_id, None)
        if not pending:
            return final_messages, native_messages, state

        raw_request = state.get("request")
        request: Dict[str, Any] = raw_request if isinstance(raw_request, dict) else {}
        session_id = (
            (pending or {}).get("session_id") or session_id_from_state(state) or ""
        )
        log_path = _resolve_log_path(config)
        transport_events = list(request.get("transport_events") or [])
        for event in transport_events:
            try:
                _append_line(
                    log_path,
                    {
                        "event": "transport",
                        "ts": time.time(),
                        "debug_id": debug_id,
                        "session_id": session_id,
                        **{k: v for k, v in event.items() if k != "type"},
                    },
                )
            except OSError:
                pass

        found = _find_usage(native_messages)
        if found is None:
            return final_messages, native_messages, state
        usage, response_id = found

        input_tokens = usage.get("input_tokens")
        details = usage.get("input_tokens_details")
        details = details if isinstance(details, dict) else {}
        cached = details.get("cached_tokens")
        output_details = usage.get("output_tokens_details")
        output_details = output_details if isinstance(output_details, dict) else {}
        hit_ratio = (
            float(cached) / float(input_tokens)
            if isinstance(cached, (int, float))
            and isinstance(input_tokens, (int, float))
            and input_tokens
            else None
        )
        retries = [event for event in transport_events if event.get("kind") == "retry"]
        record = {
            "event": "response",
            "ts": time.time(),
            "debug_id": debug_id,
            "session_id": session_id,
            "response_id": response_id,
            "model": config.get("model"),
            "transport": request.get("transport", "http"),
            "attempts": 1 + len(retries),
            "usage": {
                "input_tokens": input_tokens,
                "cached_tokens_backend": cached,
                "cache_write_tokens_backend": details.get("cache_write_tokens"),
                "cache_write_tokens_details": details.get("cache_write_tokens_details"),
                "output_tokens": usage.get("output_tokens"),
                "reasoning_tokens": output_details.get("reasoning_tokens"),
            },
            "hit_ratio": hit_ratio,
            "verdict": _hit_verdict(hit_ratio),
            "prefix": pending.get("prefix"),
        }
        try:
            _append_line(log_path, record)
        except OSError:
            pass
        return final_messages, native_messages, state


def _new_debug_id() -> str:
    return f"req_{int(time.time() * 1000)}_{os.urandom(3).hex()}"


def _context_session_id(context: Optional[Dict[str, Any]]) -> Optional[str]:
    if not isinstance(context, dict):
        return None
    value = context.get("session_id")
    return value if isinstance(value, str) and value else None


def _remember_pending(debug_id: str, entry: Dict[str, Any]) -> None:
    if debug_id in _PENDING_BY_DEBUG_ID:
        _PENDING_BY_DEBUG_ID[debug_id] = {
            **_PENDING_BY_DEBUG_ID[debug_id],
            **entry,
        }
        return
    if len(_PENDING_BY_DEBUG_ID) >= _PENDING_LIMIT:
        _PENDING_BY_DEBUG_ID.pop(next(iter(_PENDING_BY_DEBUG_ID)))
    _PENDING_BY_DEBUG_ID[debug_id] = entry


def _request_fingerprint(
    native_messages: List[Dict[str, Any]],
    state: Dict[str, Any],
    *,
    session_id: str,
) -> Dict[str, Any]:
    """Build the request record for the final inputs of ``state``'s request.

    ``native_messages`` are the request-only inputs handed to the hook; the
    payload parameters come from ``state["request"]``. Response-only fields
    the provider strips before sending are ignored so the digests track what
    the backend receives.
    """
    config = _state_config(state)
    keep_content = _truthy(config.get(_KEEP_CONTENT_KEY))
    raw_request = state.get("request")
    request: Dict[str, Any] = raw_request if isinstance(raw_request, dict) else {}
    raw_payload = request.get("payload")
    payload: Dict[str, Any] = dict(raw_payload) if isinstance(raw_payload, dict) else {}
    debug_id = (
        state.get(_DEBUG_ID_KEY) if isinstance(state.get(_DEBUG_ID_KEY), str) else None
    )
    debug_id = debug_id or _new_debug_id()

    items = [_item_digest(item, keep_content) for item in native_messages]
    instructions = _digest_block(
        payload.get("instructions", request.get("instructions")), keep_content
    )
    tools = _digest_block(payload.get("tools"), keep_content)
    tools["names"] = _tool_names(payload.get("tools"))
    params = _param_digests(
        {k: v for k, v in payload.items() if k not in _SEPARATE_PAYLOAD_KEYS},
        keep_content,
    )

    previous = _LAST_BY_SESSION.get(session_id) if session_id else None
    prefix = _compare_prefix(items, previous["items"] if previous else None)
    if previous is not None:
        prefix["tools_changed"] = tools["sha"] != previous["tools_sha"]
        prefix["instructions_changed"] = (
            instructions["sha"] != previous["instructions_sha"]
        )
        prefix["params_changed"] = sorted(
            key
            for key in set(params) | set(previous["params"])
            if params.get(key) != previous["params"].get(key)
        )
        prefix["prev_debug_id"] = previous["debug_id"]
        prefix["prev_ts"] = previous["ts"]
    else:
        prefix["tools_changed"] = None
        prefix["instructions_changed"] = None
        prefix["params_changed"] = []
        prefix["prev_debug_id"] = None
        prefix["prev_ts"] = None

    record = {
        "event": "request",
        "ts": time.time(),
        "debug_id": debug_id,
        "session_id": session_id,
        "working_directory": config.get("working_directory"),
        "model": payload.get("model") or config.get("model"),
        "auth_mode": config.get("_openai_responses_effective_auth_mode")
        or config.get("auth_mode"),
        "n_items": len(items),
        "items": items,
        "instructions": instructions,
        "tools": tools,
        "params": params,
        "prefix": prefix,
    }
    memory = {
        "debug_id": debug_id,
        "ts": record["ts"],
        "items": items,
        "tools_sha": tools["sha"],
        "instructions_sha": instructions["sha"],
        "params": params,
    }
    return {"record": record, "memory": memory}


def _find_usage(
    native_messages: List[Dict[str, Any]],
) -> Optional[Tuple[Dict[str, Any], Optional[str]]]:
    """Return ``(usage, response_id)`` of the latest response item, if any.

    Prefers the raw usage the usage extension keeps internally; falls back to
    the persisted public ``usage`` metadata for callers that strip internals.
    """
    for key in (_RAW_USAGE_METADATA_KEY, "usage"):
        for item in reversed(native_messages):
            internal = item.get("_metadata") if isinstance(item, dict) else None
            if not isinstance(internal, dict):
                continue
            candidate = internal.get(key)
            if isinstance(candidate, dict) and candidate:
                response_id = internal.get("response_id")
                return candidate, response_id if isinstance(response_id, str) else None
    return None


def _truthy(value: Any) -> bool:
    return bool(value) and str(value).strip().lower() not in {"0", "false", "no", "off"}


def _state_config(state: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(state, dict):
        return {}
    config = state.get("config")
    return config if isinstance(config, dict) else {}


__all__ = ["OpenAIResponsesRequestDebugExtension", "summarize_request_debug_log"]
