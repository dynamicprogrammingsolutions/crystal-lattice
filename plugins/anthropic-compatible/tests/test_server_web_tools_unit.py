from __future__ import annotations

from typing import Any

import pytest

from anthropic_plugins.content_blocks import reduce_event
from anthropic_plugins.server_web_tools import (
    MAX_SERVER_TOOL_EVENTS,
    MAX_TEXT_PREVIEW_CHARS,
    MAX_URL_CITATIONS,
    MAX_WEB_SOURCES,
)
from anthropic_plugins.web_fetch_extension import AnthropicWebFetchExtension
from anthropic_plugins.web_search_extension import AnthropicWebSearchExtension
from plugins.request_options_feature import RequestOptionsFeature


def _state(config: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "config": dict(config or {}),
        "request": {
            "payload": {
                "model": "claude-test",
                "messages": [],
                "tools": [
                    {
                        "name": "WebSearch",
                        "description": "Client search",
                        "input_schema": {"type": "object"},
                    },
                    {
                        "name": "WebFetch",
                        "description": "Client fetch",
                        "input_schema": {"type": "object"},
                    },
                ],
            }
        },
        "accumulator": None,
    }


def test_search_request_maps_supported_basic_controls() -> None:
    extension = AnthropicWebSearchExtension()
    config = {
        "enable_anthropic_server_web_search": True,
        "anthropic_server_web_search_allowed_domains": (
            "Example.com, docs.example.com\nexample.com"
        ),
        "anthropic_server_web_search_max_uses": 4,
        "anthropic_server_web_search_location_country": "US",
        "anthropic_server_web_search_location_city": "New York",
        "anthropic_server_web_search_location_region": "NY",
        "anthropic_server_web_search_location_timezone": "America/New_York",
    }

    state = extension.init(config, _state(config))
    _native, state = extension.initialize_request([], state)
    tools = state["request"]["payload"]["tools"]

    assert tools[:2][0]["name"] == "WebSearch"
    assert tools[:2][1]["name"] == "WebFetch"
    assert tools[-1] == {
        "type": "web_search_20250305",
        "name": "web_search",
        "allowed_domains": ["example.com", "docs.example.com"],
        "max_uses": 4,
        "user_location": {
            "type": "approximate",
            "country": "US",
            "city": "New York",
            "region": "NY",
            "timezone": "America/New_York",
        },
    }
    assert "max_results" not in tools[-1]
    assert "response_inclusion" not in tools[-1]
    assert "allowed_callers" not in tools[-1]
    assert "defer_loading" not in tools[-1]


def test_fetch_request_maps_supported_basic_controls() -> None:
    extension = AnthropicWebFetchExtension()
    config = {
        "enable_anthropic_server_web_fetch": True,
        "anthropic_server_web_fetch_blocked_domains": [
            "private.example",
            "PRIVATE.EXAMPLE",
        ],
        "anthropic_server_web_fetch_max_uses": "3",
        "anthropic_server_web_fetch_max_content_tokens": 2048,
        "anthropic_server_web_fetch_citations": False,
    }

    state = extension.init(config, _state(config))
    _native, state = extension.initialize_request([], state)

    assert state["request"]["payload"]["tools"][-1] == {
        "type": "web_fetch_20250910",
        "name": "web_fetch",
        "blocked_domains": ["private.example"],
        "max_uses": 3,
        "max_content_tokens": 2048,
        "citations": {"enabled": False},
    }
    assert "use_cache" not in state["request"]["payload"]["tools"][-1]
    assert "response_inclusion" not in state["request"]["payload"]["tools"][-1]
    assert "allowed_callers" not in state["request"]["payload"]["tools"][-1]
    assert "defer_loading" not in state["request"]["payload"]["tools"][-1]


def test_server_descriptors_are_not_duplicated() -> None:
    search = AnthropicWebSearchExtension()
    fetch = AnthropicWebFetchExtension()
    config = {
        "enable_anthropic_server_web_search": True,
        "enable_anthropic_server_web_fetch": True,
    }
    state = search.init(config, _state(config))
    state = fetch.init(config, state)

    for _ in range(2):
        _native, state = search.initialize_request([], state)
        _native, state = fetch.initialize_request([], state)

    tools = state["request"]["payload"]["tools"]
    assert [tool.get("name") for tool in tools].count("web_search") == 1
    assert [tool.get("name") for tool in tools].count("web_fetch") == 1
    assert [tool.get("name") for tool in tools].count("WebSearch") == 1
    assert [tool.get("name") for tool in tools].count("WebFetch") == 1


@pytest.mark.parametrize(
    ("extension", "config"),
    [
        (
            AnthropicWebSearchExtension(),
            {
                "enable_anthropic_server_web_search": True,
                "anthropic_server_web_search_allowed_domains": ["a.example"],
                "anthropic_server_web_search_blocked_domains": ["b.example"],
            },
        ),
        (
            AnthropicWebFetchExtension(),
            {
                "enable_anthropic_server_web_fetch": True,
                "anthropic_server_web_fetch_allowed_domains": ["a.example"],
                "anthropic_server_web_fetch_blocked_domains": ["b.example"],
            },
        ),
        (
            AnthropicWebSearchExtension(),
            {
                "enable_anthropic_server_web_search": True,
                "anthropic_server_web_search_max_uses": 0,
            },
        ),
        (
            AnthropicWebFetchExtension(),
            {
                "enable_anthropic_server_web_fetch": True,
                "anthropic_server_web_fetch_max_content_tokens": -1,
            },
        ),
    ],
)
def test_invalid_server_web_configuration_fails_before_request(
    extension: Any,
    config: dict[str, Any],
) -> None:
    with pytest.raises(ValueError):
        extension.init(config, _state(config))


def test_disabled_server_tools_do_not_validate_or_add_descriptors() -> None:
    config = {
        "enable_anthropic_server_web_search": False,
        "enable_anthropic_server_web_fetch": False,
        "anthropic_server_web_search_allowed_domains": ["a.example"],
        "anthropic_server_web_search_blocked_domains": ["b.example"],
        "anthropic_server_web_fetch_max_uses": 0,
    }
    search = AnthropicWebSearchExtension()
    fetch = AnthropicWebFetchExtension()
    state = search.init(config, _state(config))
    state = fetch.init(config, state)
    _native, state = search.initialize_request([], state)
    _native, state = fetch.initialize_request([], state)

    assert [tool.get("name") for tool in state["request"]["payload"]["tools"]] == [
        "WebSearch",
        "WebFetch",
    ]


def test_request_shaping_does_not_depend_on_auth_mode() -> None:
    extension = AnthropicWebSearchExtension()
    common = {
        "enable_anthropic_server_web_search": True,
        "anthropic_server_web_search_max_uses": 2,
    }
    descriptors: list[dict[str, Any]] = []
    for auth_config in (
        {"auth_mode": "api", "api_key": "secret"},
        {"auth_mode": "oauth", "oauth_access_token": "saved"},
    ):
        config = {**common, **auth_config}
        state = extension.init(config, _state(config))
        _native, state = extension.initialize_request([], state)
        descriptors.append(state["request"]["payload"]["tools"][-1])

    assert descriptors[0] == descriptors[1]


def test_raw_request_options_retain_final_tools_precedence() -> None:
    config = {
        "enable_anthropic_server_web_search": True,
        "request_options": {
            "tools": [
                {
                    "type": "web_search_20260318",
                    "name": "web_search",
                    "response_inclusion": "full",
                }
            ]
        },
    }
    extension = AnthropicWebSearchExtension()
    state = extension.init(config, _state(config))
    _native, state = extension.initialize_request([], state)
    feature = RequestOptionsFeature()
    state = feature.init(config, state)
    _native, state = feature.initialize_request([], state)

    assert state["request"]["payload"]["tools"] == [
        {
            "type": "web_search_20260318",
            "name": "web_search",
            "response_inclusion": "full",
        }
    ]


def test_ui_labels_distinguish_anthropic_server_tools() -> None:
    search_ui = AnthropicWebSearchExtension().get_ui_elements({})
    fetch_ui = AnthropicWebFetchExtension().get_ui_elements({})

    assert search_ui[0]["label"] == "Enable Anthropic server web search"
    assert search_ui[0]["rich_ui"]["label"] == "Anthropic server search"
    assert fetch_ui[0]["label"] == "Enable Anthropic server web fetch"
    assert fetch_ui[0]["rich_ui"]["label"] == "Anthropic server fetch"
    assert not any(
        element.get("key") == "anthropic_server_web_search_max_results"
        for element in search_ui
    )


def test_streaming_reducer_appends_citations_delta() -> None:
    _partial, accumulator, _completed = reduce_event(
        None,
        {
            "type": "content_block_start",
            "index": 0,
            "content_block": {"type": "text", "text": ""},
        },
    )
    _partial, accumulator, _completed = reduce_event(
        accumulator,
        {
            "type": "content_block_delta",
            "index": 0,
            "delta": {
                "type": "citations_delta",
                "citation": {
                    "type": "web_search_result_location",
                    "url": "https://example.com",
                    "title": "Example",
                    "cited_text": "Example text",
                    "encrypted_index": "opaque",
                },
            },
        },
    )

    assert accumulator["content"][0]["citations"] == [
        {
            "type": "web_search_result_location",
            "url": "https://example.com",
            "title": "Example",
            "cited_text": "Example text",
            "encrypted_index": "opaque",
        }
    ]


def test_server_web_projection_is_safe_bounded_and_non_executable() -> None:
    long_query = "q" * (MAX_TEXT_PREVIEW_CHARS + 10)
    content: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    for index in range(MAX_SERVER_TOOL_EVENTS):
        content.extend(
            [
                {
                    "type": "server_tool_use",
                    "id": f"search_{index}",
                    "name": "web_search",
                    "input": {
                        "query": long_query,
                        "secret": "must-not-project",
                    },
                    "caller": {"type": "direct", "opaque": "hidden"},
                },
                {
                    "type": "web_search_tool_result",
                    "tool_use_id": f"search_{index}",
                    "content": [
                        {
                            "type": "web_search_result",
                            "url": f"https://example.com/{index}",
                            "title": f"Result {index}",
                            "page_age": "1 day",
                            "encrypted_content": "must-not-project",
                        }
                    ],
                },
            ]
        )
    for index in range(MAX_URL_CITATIONS + 5):
        citations.append(
            {
                "type": "web_search_result_location",
                "url": f"https://citation.example/{index}",
                "title": f"Citation {index}",
                "cited_text": "cited",
                "encrypted_index": "must-not-project",
            }
        )
    content.append({"type": "text", "text": "answer", "citations": citations})
    native = {
        "role": "assistant",
        "content": content,
        "_metadata": {
            "anthropic_usage": {
                "server_tool_use": {
                    "web_search_requests": MAX_SERVER_TOOL_EVENTS,
                    "web_fetch_requests": 0,
                }
            }
        },
    }
    core = {"role": "assistant", "content": "answer", "metadata": {}}

    projected = AnthropicWebSearchExtension().from_native_messages([native], [core])[0]
    metadata = projected["metadata"]

    assert len(metadata["server_tool_events"]) == MAX_SERVER_TOOL_EVENTS
    assert len(metadata["web_search_sources"]) == MAX_WEB_SOURCES
    assert len(metadata["url_citations"]) == MAX_URL_CITATIONS
    assert metadata["server_tool_metadata_truncation"]["events_omitted"] == (
        MAX_SERVER_TOOL_EVENTS
    )
    assert metadata["server_tool_metadata_truncation"]["citations_omitted"] == 5
    assert metadata["server_tool_metadata_truncation"]["fields_truncated"] > 0
    assert len(metadata["server_tool_events"][0]["input"]["query"]) == (
        MAX_TEXT_PREVIEW_CHARS
    )
    assert metadata["anthropic_server_web_usage"] == {
        "web_search_requests": MAX_SERVER_TOOL_EVENTS
    }
    assert "tool_calls" not in metadata
    assert "encrypted_content" not in repr(metadata)
    assert "encrypted_index" not in repr(metadata)
    assert "must-not-project" not in repr(metadata)


def test_fetch_projection_associates_document_citation_with_retrieved_url() -> None:
    native = {
        "role": "assistant",
        "content": [
            {
                "type": "server_tool_use",
                "id": "fetch_1",
                "name": "web_fetch",
                "input": {"url": "https://example.com/article"},
            },
            {
                "type": "web_fetch_tool_result",
                "tool_use_id": "fetch_1",
                "content": {
                    "type": "web_fetch_result",
                    "url": "https://example.com/article",
                    "retrieved_at": "2026-08-24T12:00:00Z",
                    "content": {
                        "type": "document",
                        "title": "Article",
                        "source": {
                            "type": "text",
                            "media_type": "text/plain",
                            "data": "full retrieved body must stay native",
                        },
                    },
                },
            },
            {
                "type": "text",
                "text": "answer",
                "citations": [
                    {
                        "type": "char_location",
                        "document_index": 0,
                        "document_title": "Article",
                        "start_char_index": 0,
                        "end_char_index": 7,
                        "cited_text": "Example",
                    }
                ],
            },
        ],
        "_metadata": {
            "anthropic_usage": {
                "server_tool_use": {
                    "web_search_requests": 0,
                    "web_fetch_requests": 1,
                }
            }
        },
    }
    core = {"role": "assistant", "content": "answer", "metadata": {}}

    projected = AnthropicWebFetchExtension().from_native_messages([native], [core])[0]
    metadata = projected["metadata"]

    assert metadata["url_citations"] == [
        {
            "url": "https://example.com/article",
            "title": "Article",
            "content": "Example",
            "citation_type": "char_location",
            "document_index": 0,
            "start_char_index": 0,
            "end_char_index": 7,
        }
    ]
    assert metadata["server_tool_events"][-1] == {
        "provider": "anthropic",
        "tool": "web_fetch",
        "phase": "completed",
        "tool_use_id": "fetch_1",
        "url": "https://example.com/article",
        "retrieved_at": "2026-08-24T12:00:00Z",
    }
    assert metadata["anthropic_server_web_usage"] == {"web_fetch_requests": 1}
    assert "full retrieved body" not in repr(metadata)


@pytest.mark.parametrize(
    ("extension", "tool", "result_type", "error_type", "error_code"),
    [
        (
            AnthropicWebSearchExtension(),
            "web_search",
            "web_search_tool_result",
            "web_search_tool_result_error",
            "max_uses_exceeded",
        ),
        (
            AnthropicWebFetchExtension(),
            "web_fetch",
            "web_fetch_tool_result",
            "web_fetch_tool_result_error",
            "url_not_allowed",
        ),
    ],
)
def test_server_result_errors_are_bounded_non_executable_events(
    extension: Any,
    tool: str,
    result_type: str,
    error_type: str,
    error_code: str,
) -> None:
    native = {
        "role": "assistant",
        "content": [
            {
                "type": "server_tool_use",
                "id": "server_1",
                "name": tool,
                "input": {"query": "query", "url": "https://example.com"},
            },
            {
                "type": result_type,
                "tool_use_id": "server_1",
                "content": {"type": error_type, "error_code": error_code},
            },
        ],
    }
    core = {"role": "assistant", "content": "", "metadata": {}}

    metadata = extension.from_native_messages([native], [core])[0]["metadata"]

    assert metadata["server_tool_events"][-1] == {
        "provider": "anthropic",
        "tool": tool,
        "phase": "failed",
        "tool_use_id": "server_1",
        "error_code": error_code,
    }
    assert "tool_calls" not in metadata


def test_stream_server_tool_events_are_chunk_local() -> None:
    extension = AnthropicWebSearchExtension()
    state = _state()
    state["accumulator"] = {
        "role": "assistant",
        "content": [
            {
                "type": "server_tool_use",
                "id": "search_1",
                "name": "web_search",
                "input": {"query": "Crystal Lattice"},
            }
        ],
    }

    partials, _, _, _ = extension.process_chunk(
        {"type": "content_block_stop", "index": 0},
        [],
        [],
        [],
        state,
    )

    assert partials == [
        {
            "role": "assistant",
            "content": "",
            "_metadata": {
                "server_tool_events": [
                    {
                        "provider": "anthropic",
                        "tool": "web_search",
                        "phase": "started",
                        "tool_use_id": "search_1",
                        "input": {"query": "Crystal Lattice"},
                    }
                ]
            },
        }
    ]
