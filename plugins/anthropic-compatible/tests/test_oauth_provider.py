from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from types import SimpleNamespace
from typing import Any, Iterator

import pytest

from agent_core import AgentCore
from anthropic_auth_app import (
    AnthropicAuthAppPlugin,
    AnthropicOAuthFeature,
    CredentialStore,
    OAuthCredential,
)
from anthropic_plugins.provider import AnthropicProvider
from anthropic_plugins.tools_extension import AnthropicToolsExtension


class _Dumpable:
    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value

    def model_dump(self, **_: Any) -> dict[str, Any]:
        return self.value


class _Messages:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class _Models:
    def __init__(self, outcome: Any = None) -> None:
        self.outcome = outcome or [
            _Dumpable({"id": "claude-oauth", "display_name": "Claude OAuth"})
        ]

    def list(self, **_: Any) -> Any:
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


class _Client:
    def __init__(
        self,
        outcomes: list[Any] | None = None,
        *,
        models: Any = None,
    ) -> None:
        self.messages = _Messages(outcomes or [])
        self.beta = SimpleNamespace(messages=self.messages)
        self.models = _Models(models)
        self.closed = False

    def close(self) -> None:
        self.closed = True


class _Unauthorized(RuntimeError):
    status_code = 401


class _Runtime:
    effective_mode = "oauth"

    def __init__(
        self,
        access_token: str,
        *,
        refreshed: _Runtime | None = None,
    ) -> None:
        self.access_token = access_token
        self.credential_revision = 1
        self.refresh_adapter = object()
        self._refreshed = refreshed
        self.refresh_calls = 0

    def refreshed(self) -> _Runtime:
        self.refresh_calls += 1
        if self._refreshed is None:
            raise RuntimeError("refresh unavailable")
        return self._refreshed

    def __repr__(self) -> str:
        return "_Runtime(access_token='<redacted>')"


def _response(text: str = "ok") -> _Dumpable:
    return _Dumpable(
        {
            "id": "msg_oauth",
            "model": "claude-oauth",
            "role": "assistant",
            "content": [{"type": "text", "text": text}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
    )


def _oauth_state(
    provider: AnthropicProvider,
    runtime: Any,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    config = {
        "provider": "anthropic",
        "auth_mode": "oauth",
        "base_url": "https://api.anthropic.com",
        "model": "claude-oauth",
        "max_tokens": 8,
    }
    state = provider.init(config)
    state["_anthropic_oauth_runtime"] = runtime
    return provider.initialize_request(
        [
            {"role": "system", "content": "Project instructions."},
            {"role": "user", "content": "hello"},
        ],
        state,
    )


def test_sdk_oauth_client_uses_bearer_and_configured_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class CapturedClient:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr("anthropic_plugins.provider.Anthropic", CapturedClient)
    runtime = _Runtime("oauth-access")

    AnthropicProvider()._client(
        {
            "base_url": "https://api.anthropic.com",
            "user_agent": "custom-client/1.0",
            "headers": {
                "Authorization": "Bearer configured",
                "x-api-key": "configured-key",
                "anthropic-beta": "configured-beta",
            },
        },
        runtime,
    )

    assert captured["api_key"] is None
    assert captured["auth_token"] == "oauth-access"
    assert captured["default_headers"]["User-Agent"] == "custom-client/1.0"
    assert captured["default_headers"]["x-app"] == "cli"
    assert "Authorization" not in captured["default_headers"]
    assert "x-api-key" not in captured["default_headers"]
    assert "anthropic-beta" not in captured["default_headers"]


def test_oauth_request_adds_identity_system_betas_and_sanitizes_headers() -> None:
    provider = AnthropicProvider()
    native, state = _oauth_state(provider, _Runtime("oauth-access"))

    payload = provider._request_payload(state)
    kwargs, use_beta = provider._request_kwargs(
        state["config"],
        {
            **payload,
            "extra_headers": {
                "Authorization": "Bearer wrong",
                "x-api-key": "wrong",
                "anthropic-beta": "custom-beta",
                "x-safe": "kept",
            },
        },
        stream=False,
        oauth=True,
    )

    assert native[-1]["content"] == "hello"
    assert payload["system"] == [
        {
            "type": "text",
            "text": "You are Claude Code, Anthropic's official CLI for Claude.",
        },
        {"type": "text", "text": "Project instructions."},
    ]
    assert use_beta is True
    assert kwargs["betas"] == [
        "custom-beta",
        "claude-code-20250219",
        "oauth-2025-04-20",
    ]
    assert kwargs["extra_headers"] == {"x-safe": "kept"}


@pytest.mark.parametrize("channel", ["messages", "instructions"])
def test_oauth_identity_is_preserved_with_compiled_instruction_channels(
    channel: str,
) -> None:
    provider = AnthropicProvider()
    native, state = _oauth_state(provider, _Runtime("oauth-access"))
    compiled = "Compiled project instructions.\n\nChild role."
    if channel == "messages":
        state["request"]["messages"] = [
            {"role": "system", "content": compiled},
            {"role": "user", "content": "hello"},
        ]
    else:
        state["request"]["instructions"] = compiled
    payload = provider._request_payload(state)
    assert payload["system"] == [
        {
            "type": "text",
            "text": "You are Claude Code, Anthropic's official CLI for Claude.",
        },
        {"type": "text", "text": compiled},
    ]
    assert payload["messages"] == [{"role": "user", "content": "hello"}]
    assert native[0]["content"] == "Project instructions."


def test_oauth_tools_use_canonical_names_without_changing_api_mode() -> None:
    extension = AnthropicToolsExtension()
    tool = {
        "type": "function",
        "function": {
            "name": "websearch",
            "description": "search",
            "parameters": {"type": "object", "properties": {}},
        },
    }
    base_state = {
        "config": {"tools": [tool]},
        "request": {"payload": {}},
    }
    oauth_state = extension.init(
        {"tools": [tool]},
        {
            **base_state,
            "_anthropic_oauth_runtime": _Runtime("oauth-access"),
        },
    )
    _messages, oauth_state = extension.initialize_request([], oauth_state)
    api_state = extension.init({"tools": [tool]}, base_state)
    _messages, api_state = extension.initialize_request([], api_state)

    assert oauth_state["request"]["payload"]["tools"][0]["name"] == "WebSearch"
    assert api_state["request"]["payload"]["tools"][0]["name"] == "websearch"


def test_non_streaming_401_refreshes_and_rebuilds_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refreshed = _Runtime("new-access")
    original = _Runtime("old-access", refreshed=refreshed)
    first = _Client([_Unauthorized("old-access rejected")])
    second = _Client([_response("retried")])
    clients = [first, second]
    seen_tokens: list[str] = []
    provider = AnthropicProvider()

    def client_for(config: dict[str, Any], runtime: Any = None) -> _Client:
        _ = config
        seen_tokens.append(runtime.access_token)
        return clients.pop(0)

    monkeypatch.setattr(provider, "_client", client_for)
    native, state = _oauth_state(provider, original)

    _partials, finals, history, returned_state = provider.call_api(native, state)

    assert finals[0]["content"] == [{"type": "text", "text": "retried"}]
    assert history[-1] == finals[0]
    assert seen_tokens == ["old-access", "new-access"]
    assert original.refresh_calls == 1
    assert returned_state["_anthropic_oauth_runtime"] is refreshed
    serialized = json.dumps(history) + repr(returned_state)
    assert "old-access" not in serialized
    assert "new-access" not in serialized


def test_streaming_401_retries_only_before_first_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refreshed = _Runtime("new-access")
    original = _Runtime("old-access", refreshed=refreshed)
    first = _Client([_Unauthorized("unauthorized")])
    second = _Client(
        [
            [
                {"type": "message_start", "message": {"content": []}},
                {"type": "message_stop"},
            ]
        ]
    )
    clients = [first, second]
    provider = AnthropicProvider()
    monkeypatch.setattr(
        provider,
        "_client",
        lambda _config, _runtime=None: clients.pop(0),
    )
    native, state = _oauth_state(provider, original)

    events = list(provider.stream_api(native, state))

    assert [event["type"] for event in events] == [
        "message_start",
        "message_stop",
    ]
    assert original.refresh_calls == 1


def test_streaming_401_after_output_does_not_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class PartialThenUnauthorized:
        def __iter__(self) -> Iterator[dict[str, Any]]:
            yield {"type": "message_start", "message": {"content": []}}
            raise _Unauthorized("post-output unauthorized")

        def close(self) -> None:
            return None

    refreshed = _Runtime("new-access")
    original = _Runtime("old-access", refreshed=refreshed)
    client = _Client([PartialThenUnauthorized()])
    provider = AnthropicProvider()
    monkeypatch.setattr(provider, "_client", lambda _config, _runtime=None: client)
    native, state = _oauth_state(provider, original)
    stream = provider.stream_api(native, state)

    assert next(stream)["type"] == "message_start"
    with pytest.raises(RuntimeError, match="Unauthorized"):
        next(stream)
    assert original.refresh_calls == 0
    assert len(client.messages.calls) == 1


def test_oauth_error_redacts_access_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _Runtime("oauth-secret-token")
    client = _Client([RuntimeError("failed oauth-secret-token")])
    provider = AnthropicProvider()
    monkeypatch.setattr(provider, "_client", lambda _config, _runtime=None: client)
    native, state = _oauth_state(provider, runtime)

    with pytest.raises(RuntimeError) as error:
        provider.call_api(native, state)

    assert "oauth-secret-token" not in str(error.value)
    assert "<redacted>" in str(error.value)


def _saved_credential(path: Path, *, expires_in: int) -> None:
    now = datetime.now(timezone.utc)
    CredentialStore(path).save_login(
        OAuthCredential(
            access_token="saved-access",
            refresh_token="saved-refresh",
            token_type="Bearer",
            obtained_at=now - timedelta(minutes=10),
            expires_at=now + timedelta(seconds=expires_in),
            revision=1,
        )
    )


class _TokenServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _TokenHandler)
        self.calls = 0


class _TokenHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        server = self.server
        assert isinstance(server, _TokenServer)
        server.calls += 1
        length = int(self.headers.get("Content-Length") or "0")
        self.rfile.read(length)
        body = json.dumps(
            {
                "access_token": "refreshed-access",
                "refresh_token": "refreshed-refresh",
                "expires_in": 3600,
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        _ = (format, args)


@contextmanager
def _token_server() -> Iterator[_TokenServer]:
    server = _TokenServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_model_discovery_uses_valid_saved_oauth(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "auth.json"
    _saved_credential(path, expires_in=3600)
    captured: list[Any] = []
    provider = AnthropicProvider()

    def client_for(config: dict[str, Any], runtime: Any = None) -> _Client:
        _ = config
        captured.append(runtime)
        return _Client(models=None)

    monkeypatch.setattr(provider, "_client", client_for)
    models = provider.get_models(
        {
            "auth_mode": "oauth",
            "base_url": "https://api.anthropic.com",
            "anthropic_oauth_credentials_path": str(path),
        }
    )

    assert models[0]["id"] == "claude-oauth"
    assert captured[0].access_token == "saved-access"


def test_model_discovery_preflight_refreshes_expiring_oauth(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "auth.json"
    _saved_credential(path, expires_in=30)
    captured: list[Any] = []
    provider = AnthropicProvider()

    def client_for(config: dict[str, Any], runtime: Any = None) -> _Client:
        _ = config
        captured.append(runtime)
        return _Client(models=None)

    monkeypatch.setattr(provider, "_client", client_for)
    with _token_server() as token_server:
        models = provider.get_models(
            {
                "auth_mode": "oauth",
                "base_url": "https://api.anthropic.com",
                "anthropic_oauth_credentials_path": str(path),
                "anthropic_oauth_fixture": {
                    "token_endpoint": (
                        f"http://127.0.0.1:{token_server.server_port}/token"
                    )
                },
            }
        )

    assert models[0]["id"] == "claude-oauth"
    assert token_server.calls == 1
    assert captured[0].access_token == "refreshed-access"


class _OAuthStackProvider(AnthropicProvider):
    response: Any = None
    runtimes: list[Any] = []

    def get_models(self, config: dict[str, Any]) -> list[dict[str, Any]]:
        _ = config
        return [{"id": "claude-oauth", "name": "Claude OAuth"}]

    def _client(
        self,
        config: dict[str, Any],
        oauth_runtime: Any | None = None,
    ) -> _Client:
        _ = config
        type(self).runtimes.append(oauth_runtime)
        return _Client([type(self).response])


def test_core_stack_uses_feature_runtime_without_persisting_tokens(
    tmp_path: Path,
) -> None:
    path = tmp_path / "auth.json"
    _saved_credential(path, expires_in=3600)
    app_plugin = AnthropicAuthAppPlugin()
    app_state = app_plugin.init(
        {
            "application": {
                "anthropic_auth": {
                    "credentials_path": str(path),
                }
            }
        }
    )
    _OAuthStackProvider.response = _response("stack")
    _OAuthStackProvider.runtimes = []
    core = AgentCore()
    core.register_feature(AnthropicOAuthFeature)
    core.register_provider(_OAuthStackProvider)
    config = {
        "provider": "anthropic",
        "auth_mode": "oauth",
        "base_url": "https://api.anthropic.com",
        "anthropic_oauth_credentials_path": str(path),
        "model": "claude-oauth",
        "max_tokens": 8,
    }
    try:
        session = core.add_message(
            core.create_session(),
            "user",
            "hello",
            config=config,
        )
        next_session, finals = core.send_request(session, config)
    finally:
        app_plugin.close(app_state)

    assert finals[-1]["content"] == "stack"
    assert _OAuthStackProvider.runtimes[-1].access_token == "saved-access"
    persisted = json.dumps(next_session.to_dict())
    assert "saved-access" not in persisted
    assert "saved-refresh" not in persisted
    assert "refresh_adapter" not in persisted


def test_core_stack_reports_actionable_auth_required_without_credential(
    tmp_path: Path,
) -> None:
    path = tmp_path / "missing.json"
    core = AgentCore()
    core.register_feature(AnthropicOAuthFeature)
    core.register_provider(_OAuthStackProvider)
    config = {
        "provider": "anthropic",
        "auth_mode": "oauth",
        "base_url": "https://api.anthropic.com",
        "anthropic_oauth_credentials_path": str(path),
        "model": "claude-oauth",
    }
    session = core.add_message(
        core.create_session(),
        "user",
        "hello",
        config=config,
    )

    with pytest.raises(
        RuntimeError,
        match="Run `crystal-lattice auth login anthropic`",
    ):
        core.send_request(session, config)
