"""Cache benchmark harness checks.

The offline test proves the harness builds a production-shaped request
(tools block, long developer prompt, synthetic tool-loop history) through the
real application path. The live test runs the capability probe against the
ChatGPT backend with the saved login and only requires every probe to be
either accepted or rejected with a recorded error, never to crash.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = (
    REPO_ROOT / "plugins" / "openai_responses" / "scripts" / "benchmark_prompt_cache.py"
)


def _load_script() -> Any:
    spec = importlib.util.spec_from_file_location("benchmark_prompt_cache", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Make the script importable under its own name so the tool plugin path
    # ``<module>.BenchmarkTools`` resolves inside the application.
    sys.path.insert(0, str(SCRIPT.parent))
    sys.path.insert(0, str(REPO_ROOT / "plugins" / "openai_responses" / "tests"))
    sys.modules.setdefault("benchmark_prompt_cache", module)
    spec.loader.exec_module(module)
    return module


class _FakeStreamEvent:
    def __init__(self, payload: Dict[str, Any]) -> None:
        self._payload = payload

    def model_dump(self, mode: str = "python") -> Dict[str, Any]:
        return self._payload


class _FakeStream:
    def __init__(self, events: List[Dict[str, Any]]) -> None:
        self._events = events

    def __enter__(self) -> "_FakeStream":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        _ = (exc_type, exc, tb)

    def __iter__(self):
        for event in self._events:
            yield _FakeStreamEvent(event)


class _FakeResponses:
    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    def create(self, **kwargs: Any) -> _FakeStream:
        self.calls.append(kwargs)
        return _FakeStream(
            [
                {"type": "response.output_text.delta", "delta": "OK"},
                {
                    "type": "response.completed",
                    "response": {
                        "id": "resp_bench",
                        "output": [
                            {
                                "type": "message",
                                "role": "assistant",
                                "content": [{"type": "output_text", "text": "OK"}],
                            }
                        ],
                        "usage": {
                            "input_tokens": 15000,
                            "input_tokens_details": {"cached_tokens": 13000},
                            "output_tokens": 2,
                            "total_tokens": 15002,
                        },
                    },
                },
            ]
        )


class _FakeClient:
    def __init__(self, responses: _FakeResponses) -> None:
        self.responses = responses

    def with_options(self, **kwargs: Any) -> "_FakeClient":
        return self


@pytest.mark.integration
@pytest.mark.openai
def test_benchmark_harness_builds_a_production_shaped_request(
    tmp_path: Path, monkeypatch: Any
) -> None:
    bench = _load_script()
    import openai_responses_plugins.openai_responses_provider as provider_module
    from openai_responses_plugins.openai_responses_provider import (
        OpenAIResponsesProvider,
    )
    from openai_responses_plugins import chatgpt_credentials as credentials_module

    credentials_path = tmp_path / "state" / "auth" / "chatgpt-auth.json"
    credentials_path.parent.mkdir(parents=True)
    credentials_path.write_text(
        json.dumps(
            {
                "access_token": "token",
                "refresh_token": "refresh",
                "token_type": "Bearer",
                "account_id": "acct",
                "account_email": "user@example.com",
                "plan_type": "plus",
            }
        )
    )
    monkeypatch.setenv("CHATGPT_TEST_STATE_DIR", str(tmp_path / "state"))
    responses = _FakeResponses()
    client = _FakeClient(responses)
    monkeypatch.setattr(provider_module, "OpenAI", lambda **kwargs: client)
    monkeypatch.setattr(
        OpenAIResponsesProvider,
        "_create_sdk_client_with_options",
        lambda self, config, *, timeout, max_retries: client,
    )
    monkeypatch.setattr(OpenAIResponsesProvider, "get_models", lambda self, config: [])
    monkeypatch.setattr(
        credentials_module, "credentials_are_valid", lambda credentials: True
    )
    _ = credentials_module

    app = bench._build_app(
        tmp_path,
        "gpt-5.6-luna",
        bench.VARIANTS["implicit-breakpoints"],
        tmp_path / "journal.ndjson",
        config_dir=tmp_path / "config",
        instance="harness",
    )
    core, base_config, session = app.create_session("default")
    session = bench._append_history(
        app, core, base_config, session, bench._turn_native_items(1)
    )
    # Rounds send the history as it stands: the last item is the tool output,
    # exactly like a production tool-loop step.
    result = bench._send(app, session.session_id)

    assert result["ok"], result["errors"]
    assert len(responses.calls) == 1
    sent = responses.calls[-1]
    assert sent["model"] == "gpt-5.6-luna"
    assert [tool["name"] for tool in sent["tools"]] == [
        "lookup",
        "store",
        "list_records",
        "summarize",
    ]
    assert sent["input"][0]["role"] == "developer"
    assert len(sent["input"][0]["content"][0]["text"]) > 20000
    assert sent["input"][-1]["type"] == "function_call_output"
    assert sent["prompt_cache_key"]
    # ChatGPT mode: the endpoint rejects the explicit fields, so the policy
    # leaves the request untouched even when the variant asks for breakpoints.
    assert "prompt_cache_options" not in sent
    assert "prompt_cache_breakpoint" not in json.dumps(sent["input"])
    reloaded = app.load_session(session.session_id)
    assert reloaded is not None
    assert "prompt_cache_breakpoint" not in json.dumps(
        (reloaded[2].metadata or {}).get("native_messages")
    )


@pytest.mark.saved_credentials
@pytest.mark.integration
@pytest.mark.api
@pytest.mark.openai
@pytest.mark.slow_integration
def test_benchmark_probe_runs_against_the_saved_chatgpt_login(tmp_path: Path) -> None:
    bench = _load_script()
    credentials = tmp_path / "state" / "auth" / "chatgpt-auth.json"
    source = bench._credentials_path(bench._state_dir())
    if not source.exists():
        pytest.skip(f"saved ChatGPT login not found at {source}")
    import shutil

    credentials.parent.mkdir(parents=True)
    shutil.copy(source, credentials)

    exit_code = bench.run_probe("gpt-5.6-luna", tmp_path)

    results = json.loads((tmp_path / "probe" / "results.json").read_text())
    assert [row["probe"] for row in results] == [
        "breakpoint-on-text",
        "ttl-12h",
        "ttl-30m",
        "explicit-breakpoint-on-text",
        "breakpoint-on-tool-output",
    ]
    for row in results:
        # Accepted (usage recorded) or rejected with the backend's error on file.
        assert row["ok"] or row["errors"], row
        if row["ok"]:
            assert row["usage"] and row["usage"]["input_tokens"]
    _ = exit_code
