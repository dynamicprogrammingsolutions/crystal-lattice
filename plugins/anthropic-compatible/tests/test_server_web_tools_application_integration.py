from __future__ import annotations

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from typing import Any, Iterator

import pytest

from agent_app.application_future import AgentApplication
from agent_app.events import InMemoryEventStore


pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[3]
ANTHROPIC_PLUGIN = ROOT / "plugins" / "anthropic-compatible"
CLAUDE_TOOLS_PLUGIN = ROOT / "plugins" / "claude-tools"


class _AnthropicFixture:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []


@contextmanager
def _anthropic_server() -> Iterator[tuple[str, _AnthropicFixture]]:
    fixture = _AnthropicFixture()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/v1/models"):
                self._json(
                    {
                        "data": [
                            {
                                "id": "claude-local-fixture",
                                "display_name": "Claude Local Fixture",
                            }
                        ]
                    }
                )
                return
            self.send_error(404)

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/v1/messages":
                self.send_error(404)
                return
            size = int(self.headers.get("Content-Length") or "0")
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
            fixture.requests.append(payload)
            if len(fixture.requests) == 1:
                content = [
                    {
                        "type": "server_tool_use",
                        "id": "search_1",
                        "name": "web_search",
                        "input": {"query": "example domain"},
                    },
                    {
                        "type": "web_search_tool_result",
                        "tool_use_id": "search_1",
                        "content": [
                            {
                                "type": "web_search_result",
                                "url": "https://example.com",
                                "title": "Example Domain",
                                "encrypted_content": "opaque-search",
                            }
                        ],
                    },
                    {
                        "type": "server_tool_use",
                        "id": "fetch_1",
                        "name": "web_fetch",
                        "input": {"url": "https://example.com"},
                    },
                    {
                        "type": "web_fetch_tool_result",
                        "tool_use_id": "fetch_1",
                        "content": {
                            "type": "web_fetch_result",
                            "url": "https://example.com",
                            "retrieved_at": "2026-08-24T12:00:00Z",
                            "content": {
                                "type": "document",
                                "title": "Example Domain",
                                "source": {
                                    "type": "text",
                                    "media_type": "text/plain",
                                    "data": "provider continuation body",
                                },
                            },
                        },
                    },
                    {
                        "type": "text",
                        "text": "Example domains are reserved.",
                        "citations": [
                            {
                                "type": "web_search_result_location",
                                "url": "https://example.com",
                                "title": "Example Domain",
                                "cited_text": "reserved",
                                "encrypted_index": "opaque-index",
                            }
                        ],
                    },
                ]
                usage = {
                    "input_tokens": 5,
                    "output_tokens": 4,
                    "server_tool_use": {
                        "web_search_requests": 1,
                        "web_fetch_requests": 1,
                    },
                }
            else:
                content = [{"type": "text", "text": "Follow-up complete."}]
                usage = {"input_tokens": 8, "output_tokens": 2}
            self._json(
                {
                    "id": f"msg_{len(fixture.requests)}",
                    "model": "claude-local-fixture",
                    "role": "assistant",
                    "content": content,
                    "stop_reason": "end_turn",
                    "usage": usage,
                }
            )

        def _json(self, value: dict[str, Any]) -> None:
            payload = json.dumps(value).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:  # pragma: no cover
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host = str(server.server_address[0])
        port = int(server.server_address[1])
        yield f"http://{host}:{port}", fixture
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _config(tmp_path: Path, base_url: str, *, opt_in_to_client_web: bool) -> Path:
    config = {
        "plugin_cache_dir": str(tmp_path / "plugin-cache"),
        "plugin_policy": {"install_deps": False},
        "plugins": [
            f"path:{ANTHROPIC_PLUGIN}",
            f"path:{CLAUDE_TOOLS_PLUGIN}",
        ],
        "providers": {
            "fixture": {
                "provider": "anthropic",
                "provider_transport": "requests",
                "api_key": "local-test-key",
                "base_url": base_url,
                "model": "claude-local-fixture",
                "max_retries": 0,
                "capabilities": {
                    "anthropic_server_web_search": True,
                    "anthropic_server_web_fetch": True,
                },
            }
        },
        "agents": {
            "default": {
                "provider": "fixture",
                "plugins": [
                    f"path:{CLAUDE_TOOLS_PLUGIN}",
                ],
                **(
                    {
                        "enabled_plugins": [
                            "claude_web_search_tool",
                            "claude_web_fetch_tool",
                        ]
                    }
                    if opt_in_to_client_web
                    else {}
                ),
            }
        },
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def _last_final(events: list[dict[str, Any]]) -> dict[str, Any]:
    finals = [event for event in events if event.get("type") == "final"]
    assert finals
    return finals[-1]


@pytest.mark.parametrize("opt_in_to_client_web", [False, True])
def test_descriptor_loaded_application_server_only_and_reload_follow_up(
    tmp_path: Path,
    opt_in_to_client_web: bool,
) -> None:
    with _anthropic_server() as (base_url, fixture):
        app = AgentApplication(
            str(_config(tmp_path, base_url, opt_in_to_client_web=opt_in_to_client_web)),
            str(tmp_path / "sessions"),
            event_store=InMemoryEventStore(),
        )
        core, base_config, session = app.create_session("default")
        ui_by_key = {
            element["key"]: element
            for element in core.get_ui_schema(config=base_config)
            if isinstance(element.get("key"), str)
        }
        assert (
            ui_by_key["enable_anthropic_server_web_search"]["label"]
            == "Enable Anthropic server web search"
        )
        assert (
            ui_by_key["enable_anthropic_server_web_fetch"]["label"]
            == "Enable Anthropic server web fetch"
        )
        if opt_in_to_client_web:
            assert (
                ui_by_key["web_search_enabled"]["label"]
                == "Enable client web search (Gemini/Tavily)"
            )
            assert ui_by_key["web_fetch_enabled"]["label"] == "Enable client web fetch"
        else:
            assert "web_search_enabled" not in ui_by_key
            assert "web_fetch_enabled" not in ui_by_key

        config_overrides = {
            "enable_anthropic_server_web_search": True,
            "enable_anthropic_server_web_fetch": True,
        }
        if opt_in_to_client_web:
            config_overrides.update(web_search_enabled=False, web_fetch_enabled=False)
        effective = app.resolve_effective_config(
            base_config,
            session,
            config_overrides,
        )
        session = core.add_message(
            session,
            "user",
            "Search and fetch example.com.",
            config=effective,
        )
        app.save_session(session)

        first_events = list(
            app.send_request(
                core,
                session,
                base_config,
                overrides=config_overrides,
                stream=False,
            )
        )
        first = _last_final(first_events)
        assistant = first["messages"][-1]

        request_tool_names = [
            tool.get("name")
            for tool in fixture.requests[0]["tools"]
            if isinstance(tool, dict)
        ]
        assert "web_search" in request_tool_names
        assert "web_fetch" in request_tool_names
        assert "WebSearch" not in request_tool_names
        assert "WebFetch" not in request_tool_names
        assert assistant["metadata"]["web_search_sources"][0]["url"] == (
            "https://example.com"
        )
        assert assistant["metadata"]["url_citations"][0]["url"] == (
            "https://example.com"
        )
        assert assistant["metadata"]["anthropic_server_web_usage"] == {
            "web_search_requests": 1,
            "web_fetch_requests": 1,
        }
        assert "tool_calls" not in assistant["metadata"]
        assert "provider continuation body" not in repr(assistant["metadata"])

        loaded = app.load_session(session.session_id)
        assert loaded is not None
        next_core, next_base, reloaded = loaded
        next_effective = app.resolve_effective_config(
            next_base,
            reloaded,
            config_overrides,
        )
        reloaded = next_core.add_message(
            reloaded,
            "user",
            "Continue from the sources.",
            config=next_effective,
        )
        app.save_session(reloaded)
        second_events = list(
            app.send_request(
                next_core,
                reloaded,
                next_base,
                overrides=config_overrides,
                stream=False,
            )
        )

        assert _last_final(second_events)["messages"][-1]["content"] == (
            "Follow-up complete."
        )
        replayed = [
            block
            for message in fixture.requests[1]["messages"]
            if message.get("role") == "assistant"
            for block in (
                message.get("content")
                if isinstance(message.get("content"), list)
                else []
            )
            if isinstance(block, dict)
        ]
        assert any(block.get("type") == "server_tool_use" for block in replayed)
        assert any(block.get("type") == "web_search_tool_result" for block in replayed)
        assert any(block.get("type") == "web_fetch_tool_result" for block in replayed)
