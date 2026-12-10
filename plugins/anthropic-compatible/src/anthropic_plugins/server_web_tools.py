"""Shared Anthropic server web-tool request and response helpers."""

from __future__ import annotations

import re
from typing import Any


MAX_SERVER_TOOL_EVENTS = 32
MAX_WEB_SOURCES = 32
MAX_URL_CITATIONS = 64
MAX_URL_CHARS = 4096
MAX_TITLE_CHARS = 512
MAX_TEXT_PREVIEW_CHARS = 1024

_DOMAIN_SPLIT = re.compile(r"[,\n]")


def normalize_domains(value: Any) -> list[str]:
    if isinstance(value, str):
        values: list[Any] = _DOMAIN_SPLIT.split(value)
    elif isinstance(value, (list, tuple)):
        values = list(value)
    else:
        values = []
    output: list[str] = []
    for item in values:
        if not isinstance(item, str):
            continue
        domain = item.strip().lower()
        if domain and domain not in output:
            output.append(domain)
    return output


def optional_positive_int(value: Any, *, key: str) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{key} must be a positive integer")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} must be a positive integer") from exc
    if parsed <= 0:
        raise ValueError(f"{key} must be a positive integer")
    return parsed


def validate_domain_filters(
    allowed: list[str],
    blocked: list[str],
    *,
    tool_label: str,
) -> None:
    if allowed and blocked:
        raise ValueError(
            f"{tool_label} allowed and blocked domains cannot both be configured"
        )


def append_server_tool(
    state: dict[str, Any],
    descriptor: dict[str, Any],
    *,
    name: str,
    type_prefix: str,
) -> dict[str, Any]:
    request = state.get("request")
    request = request if isinstance(request, dict) else {}
    payload = dict(request.get("payload") or {})
    raw_tools = payload.get("tools")
    tools = list(raw_tools) if isinstance(raw_tools, list) else []
    if not any(
        isinstance(tool, dict)
        and tool.get("name") == name
        and isinstance(tool.get("type"), str)
        and str(tool["type"]).startswith(type_prefix)
        for tool in tools
    ):
        tools.append(dict(descriptor))
    payload["tools"] = tools
    return {
        **state,
        "request": {
            **request,
            "payload": payload,
        },
    }


def _bounded_string(
    value: Any,
    limit: int,
    truncation: dict[str, int],
) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    if len(value) <= limit:
        return value
    truncation["fields_truncated"] = truncation.get("fields_truncated", 0) + 1
    return value[:limit]


def _safe_input(
    value: Any,
    *,
    tool: str,
    truncation: dict[str, int],
) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    key = "query" if tool == "web_search" else "url"
    bounded = _bounded_string(
        value.get(key),
        MAX_TEXT_PREVIEW_CHARS if key == "query" else MAX_URL_CHARS,
        truncation,
    )
    return {key: bounded} if bounded else None


def _event_for_result(
    block: dict[str, Any],
    *,
    tool: str,
    truncation: dict[str, int],
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "provider": "anthropic",
        "tool": tool,
        "phase": "completed",
    }
    tool_use_id = _bounded_string(
        block.get("tool_use_id"),
        MAX_TITLE_CHARS,
        truncation,
    )
    if tool_use_id:
        event["tool_use_id"] = tool_use_id

    content = block.get("content")
    if tool == "web_search":
        if isinstance(content, dict) and content.get("type") == (
            "web_search_tool_result_error"
        ):
            event["phase"] = "failed"
            code = _bounded_string(
                content.get("error_code"),
                MAX_TITLE_CHARS,
                truncation,
            )
            if code:
                event["error_code"] = code
        elif isinstance(content, list):
            event["source_count"] = sum(
                1
                for item in content
                if isinstance(item, dict) and item.get("type") == "web_search_result"
            )
        return event

    if isinstance(content, dict) and content.get("type") == (
        "web_fetch_tool_result_error"
    ):
        event["phase"] = "failed"
        code = _bounded_string(
            content.get("error_code"),
            MAX_TITLE_CHARS,
            truncation,
        )
        if code:
            event["error_code"] = code
        return event
    if isinstance(content, dict) and content.get("type") == "web_fetch_result":
        url = _bounded_string(content.get("url"), MAX_URL_CHARS, truncation)
        retrieved_at = _bounded_string(
            content.get("retrieved_at"),
            MAX_TITLE_CHARS,
            truncation,
        )
        if url:
            event["url"] = url
        if retrieved_at:
            event["retrieved_at"] = retrieved_at
    return event


def stream_event(
    native_chunk: dict[str, Any],
    state: dict[str, Any],
    *,
    tool: str,
) -> dict[str, Any] | None:
    event_type = native_chunk.get("type")
    block: dict[str, Any] | None = None
    if event_type == "content_block_start":
        candidate = native_chunk.get("content_block")
        if isinstance(candidate, dict) and candidate.get("type") in {
            "web_search_tool_result",
            "web_fetch_tool_result",
        }:
            block = candidate
    elif event_type == "content_block_stop":
        index = native_chunk.get("index")
        accumulator = state.get("accumulator")
        content = accumulator.get("content") if isinstance(accumulator, dict) else None
        if (
            isinstance(index, int)
            and isinstance(content, list)
            and 0 <= index < len(content)
            and isinstance(content[index], dict)
        ):
            candidate = content[index]
            if (
                candidate.get("type") == "server_tool_use"
                and candidate.get("name") == tool
            ):
                block = candidate
    if block is None:
        return None

    truncation: dict[str, int] = {}
    if block.get("type") == "server_tool_use":
        result: dict[str, Any] = {
            "provider": "anthropic",
            "tool": tool,
            "phase": "started",
        }
        tool_use_id = _bounded_string(
            block.get("id"),
            MAX_TITLE_CHARS,
            truncation,
        )
        if tool_use_id:
            result["tool_use_id"] = tool_use_id
        safe_input = _safe_input(block.get("input"), tool=tool, truncation=truncation)
        if safe_input:
            result["input"] = safe_input
        return result

    expected_type = f"{tool}_tool_result"
    if block.get("type") != expected_type:
        return None
    return _event_for_result(block, tool=tool, truncation=truncation)


def attach_stream_event(
    partial_messages: list[dict[str, Any]],
    event: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    if event is None:
        return list(partial_messages)
    if partial_messages:
        target = dict(partial_messages[-1])
        metadata = dict(target.get("_metadata") or {})
        metadata["server_tool_events"] = [event]
        return [
            *partial_messages[:-1],
            {
                **target,
                "_metadata": metadata,
            },
        ]
    return [
        {
            "role": "assistant",
            "content": "",
            "_metadata": {"server_tool_events": [event]},
        }
    ]


def _blocks(native: dict[str, Any]) -> list[dict[str, Any]]:
    content = native.get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def _fetch_urls(
    blocks: list[dict[str, Any]],
    truncation: dict[str, int],
) -> list[str]:
    urls: list[str] = []
    for block in blocks:
        if block.get("type") != "web_fetch_tool_result":
            continue
        content = block.get("content")
        if not isinstance(content, dict) or content.get("type") != "web_fetch_result":
            continue
        url = _bounded_string(content.get("url"), MAX_URL_CHARS, truncation)
        if url and url not in urls:
            urls.append(url)
    return urls


def _citation_entry(
    citation: dict[str, Any],
    *,
    tool: str,
    fetch_urls: list[str],
    truncation: dict[str, int],
) -> dict[str, Any] | None:
    citation_type = citation.get("type")
    if tool == "web_search":
        if citation_type != "web_search_result_location":
            return None
        url = _bounded_string(citation.get("url"), MAX_URL_CHARS, truncation)
    else:
        if citation_type == "web_search_result_location":
            return None
        document_index = citation.get("document_index")
        url = None
        if isinstance(document_index, int) and 0 <= document_index < len(fetch_urls):
            url = fetch_urls[document_index]
        elif len(fetch_urls) == 1:
            url = fetch_urls[0]

    title = _bounded_string(
        citation.get("title") or citation.get("document_title"),
        MAX_TITLE_CHARS,
        truncation,
    )
    cited_text = _bounded_string(
        citation.get("cited_text"),
        MAX_TEXT_PREVIEW_CHARS,
        truncation,
    )
    entry: dict[str, Any] = {}
    if url:
        entry["url"] = url
    if title:
        entry["title"] = title
    if cited_text:
        entry["content"] = cited_text
    if isinstance(citation_type, str) and citation_type:
        entry["citation_type"] = citation_type
    for key in (
        "document_index",
        "search_result_index",
        "start_char_index",
        "end_char_index",
        "start_page_number",
        "end_page_number",
        "start_block_index",
        "end_block_index",
    ):
        value = citation.get(key)
        if isinstance(value, int):
            entry[key] = value
    return entry or None


def _event_identity(value: dict[str, Any]) -> tuple[Any, ...]:
    return (
        value.get("provider"),
        value.get("tool"),
        value.get("tool_use_id"),
        value.get("phase"),
    )


def _source_identity(value: dict[str, Any]) -> tuple[Any, ...]:
    return (value.get("url"), value.get("title"))


def _citation_identity(value: dict[str, Any]) -> tuple[Any, ...]:
    return (
        value.get("url"),
        value.get("citation_type"),
        value.get("document_index"),
        value.get("search_result_index"),
        value.get("start_char_index"),
        value.get("start_page_number"),
        value.get("start_block_index"),
        value.get("content"),
    )


def _dedupe(
    values: list[dict[str, Any]],
    identity: Any,
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for value in values:
        key = identity(value)
        if key in seen:
            continue
        seen.add(key)
        output.append(value)
    return output


def project_server_web_metadata(
    native: dict[str, Any],
    *,
    tool: str,
) -> dict[str, Any]:
    blocks = _blocks(native)
    truncation: dict[str, int] = {}
    events: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    fetch_urls = _fetch_urls(blocks, truncation) if tool == "web_fetch" else []

    for block in blocks:
        block_type = block.get("type")
        if block_type == "server_tool_use" and block.get("name") == tool:
            event: dict[str, Any] = {
                "provider": "anthropic",
                "tool": tool,
                "phase": "started",
            }
            tool_use_id = _bounded_string(
                block.get("id"),
                MAX_TITLE_CHARS,
                truncation,
            )
            if tool_use_id:
                event["tool_use_id"] = tool_use_id
            safe_input = _safe_input(
                block.get("input"),
                tool=tool,
                truncation=truncation,
            )
            if safe_input:
                event["input"] = safe_input
            events.append(event)
        elif block_type == f"{tool}_tool_result":
            events.append(_event_for_result(block, tool=tool, truncation=truncation))
            if tool == "web_search":
                content = block.get("content")
                if isinstance(content, list):
                    for result in content:
                        if (
                            not isinstance(result, dict)
                            or result.get("type") != "web_search_result"
                        ):
                            continue
                        entry: dict[str, Any] = {}
                        url = _bounded_string(
                            result.get("url"),
                            MAX_URL_CHARS,
                            truncation,
                        )
                        title = _bounded_string(
                            result.get("title"),
                            MAX_TITLE_CHARS,
                            truncation,
                        )
                        page_age = _bounded_string(
                            result.get("page_age"),
                            MAX_TITLE_CHARS,
                            truncation,
                        )
                        if url:
                            entry["url"] = url
                        if title:
                            entry["title"] = title
                        if page_age:
                            entry["page_age"] = page_age
                        if entry:
                            sources.append(entry)
        elif block_type == "text":
            raw_citations = block.get("citations")
            if not isinstance(raw_citations, list):
                continue
            for citation in raw_citations:
                if not isinstance(citation, dict):
                    continue
                citation_entry = _citation_entry(
                    citation,
                    tool=tool,
                    fetch_urls=fetch_urls,
                    truncation=truncation,
                )
                if citation_entry:
                    citations.append(citation_entry)

    metadata = native.get("_metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    raw_usage = metadata.get("anthropic_usage")
    raw_usage = raw_usage if isinstance(raw_usage, dict) else {}
    raw_server_usage = raw_usage.get("server_tool_use")
    raw_server_usage = raw_server_usage if isinstance(raw_server_usage, dict) else {}
    usage_key = f"{tool}_requests"
    usage_value = raw_server_usage.get(usage_key)

    projection: dict[str, Any] = {}
    if events:
        projection["server_tool_events"] = events
    if sources:
        projection["web_search_sources"] = sources
    if citations:
        projection["url_citations"] = citations
    if isinstance(usage_value, int) and usage_value >= 0:
        projection["anthropic_server_web_usage"] = {usage_key: usage_value}
    if truncation:
        projection["server_tool_metadata_truncation"] = truncation
    return projection


def merge_projected_metadata(
    metadata: dict[str, Any],
    projection: dict[str, Any],
) -> dict[str, Any]:
    output = dict(metadata)
    truncation = dict(output.get("server_tool_metadata_truncation") or {})
    projected_truncation = projection.get("server_tool_metadata_truncation")
    if isinstance(projected_truncation, dict):
        for key, value in projected_truncation.items():
            if isinstance(value, int):
                truncation[key] = int(truncation.get(key) or 0) + value

    for key, limit, identity, omitted_key in (
        (
            "server_tool_events",
            MAX_SERVER_TOOL_EVENTS,
            _event_identity,
            "events_omitted",
        ),
        (
            "web_search_sources",
            MAX_WEB_SOURCES,
            _source_identity,
            "sources_omitted",
        ),
        (
            "url_citations",
            MAX_URL_CITATIONS,
            _citation_identity,
            "citations_omitted",
        ),
    ):
        existing = output.get(key)
        added = projection.get(key)
        values = [
            item
            for raw in (existing, added)
            if isinstance(raw, list)
            for item in raw
            if isinstance(item, dict)
        ]
        if not values:
            continue
        values = _dedupe(values, identity)
        if len(values) > limit:
            truncation[omitted_key] = int(truncation.get(omitted_key) or 0) + (
                len(values) - limit
            )
            values = values[:limit]
        output[key] = values

    existing_usage = output.get("anthropic_server_web_usage")
    projected_usage = projection.get("anthropic_server_web_usage")
    if isinstance(projected_usage, dict):
        output["anthropic_server_web_usage"] = {
            **(dict(existing_usage) if isinstance(existing_usage, dict) else {}),
            **projected_usage,
        }

    if truncation:
        output["server_tool_metadata_truncation"] = truncation
    return output


__all__ = [
    "MAX_SERVER_TOOL_EVENTS",
    "MAX_TEXT_PREVIEW_CHARS",
    "MAX_TITLE_CHARS",
    "MAX_URL_CHARS",
    "MAX_URL_CITATIONS",
    "MAX_WEB_SOURCES",
    "append_server_tool",
    "attach_stream_event",
    "merge_projected_metadata",
    "normalize_domains",
    "optional_positive_int",
    "project_server_web_metadata",
    "stream_event",
    "validate_domain_filters",
]
