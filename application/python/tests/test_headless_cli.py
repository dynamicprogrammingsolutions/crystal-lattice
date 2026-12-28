from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from typing import Any

import pytest

from agent_terminal_app import open_runtime
from application.python.tests.fixtures.headless_runtime_plugins import (
    write_instruction_config,
    write_model_catalog_config,
)

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[3]


def _write_config(path: Path, *, delay_ms: int = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "deterministic": {
                        "provider": "deterministic_stream",
                        "model": "cli-test",
                        "stream_chunk_count": 3,
                        "stream_chunk_delay_ms": delay_ms,
                    }
                },
                "plugins": [
                    "plugins.deterministic_stream_provider.DeterministicStreamProvider",
                    "headless_runtime_plugins.DateSessionFilterAppPlugin",
                ],
                "agents": {
                    "alpha": {"provider": "deterministic"},
                    "beta": {"provider": "deterministic"},
                },
            }
        ),
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("as_instructions", [False, True])
def test_inspect_and_run_share_literal_appended_instructions(
    tmp_path: Path, as_instructions: bool
) -> None:
    config = write_instruction_config(
        tmp_path / "config.json", as_instructions=as_instructions
    )
    sessions = tmp_path / "sessions"
    appended = tmp_path / "child role.txt"
    appended.write_text("Read-only review.\nKeep {{literal}}.", encoding="utf-8")
    instruction_file = tmp_path / "compiled instructions.txt"
    preview = _run(
        tmp_path,
        config,
        sessions,
        "inspect",
        "--agent",
        "alpha",
        "--set",
        "model=second-model",
        "--set",
        "fail_if_inference=true",
        "--instructions-append-file",
        str(appended),
        "--output",
        str(instruction_file),
        "--format",
        "json",
    )
    assert preview.returncode == 0, preview.stderr
    small = _json_stdout(preview)
    assert small["agent_id"] == "alpha" and small["model"] == "second-model"
    assert small["reasoning_settings"] == {"reasoning_effort": "high"}
    assert "instructions" not in small
    assert len(preview.stdout) < 1024
    expected = "Base alpha / second-model / high\n\n" + appended.read_text()
    assert instruction_file.read_text() == expected
    assert not list(sessions.glob("*.json"))
    full = _run(
        tmp_path,
        config,
        sessions,
        "inspect",
        "--agent",
        "alpha",
        "--set",
        "model=second-model",
        "--instructions-append-file",
        str(appended),
        "--instructions",
        "--format",
        "json",
    )
    assert full.returncode == 0, full.stderr
    assert _json_stdout(full)["instructions"] == expected
    run = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--set",
        "model=second-model",
        "--instructions-append-file",
        str(appended),
        "--prompt",
        "Assignment facts",
        "--format",
        "json",
    )
    assert run.returncode == 0, run.stderr
    result = _json_stdout(run)
    assert json.loads(result["output_text"])["instructions"] == expected
    follow = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--session",
        result["session_id"],
        "--prompt",
        "Follow-up",
        "--format",
        "json",
    )
    assert follow.returncode == 0, follow.stderr
    assert (
        json.loads(_json_stdout(follow)["output_text"])["instructions"]
        == "Base alpha / base-model / low"
    )
    current = _run(
        tmp_path,
        config,
        sessions,
        "inspect",
        "--session",
        result["session_id"],
        "--instructions",
    )
    assert current.returncode == 0, current.stderr
    assert current.stdout.rstrip() == "Base alpha / base-model / low"


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("--agent", "unknown"),
        ("--session", "missing"),
        ("--agent", "alpha", "--instructions-append", " "),
        ("--agent", "alpha", "--instructions-append-file", "missing.txt"),
    ],
)
def test_inspection_reports_usage_errors_without_writes(tmp_path: Path, args) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    result = _run(tmp_path, config, tmp_path / "sessions", "inspect", *args)
    assert result.returncode == 2, result.stderr
    assert result.stdout == ""
    assert not list((tmp_path / "sessions").glob("*.json"))


def test_resend_combines_instruction_append_and_jsonl_progress(tmp_path: Path) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    failed = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "Original assignment",
        "--set",
        "fail_if_inference=true",
        "--format",
        "json",
    )
    assert failed.returncode == 1, failed.stderr
    result = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--session",
        _json_stdout(failed)["session_id"],
        "--resend",
        "--instructions-append",
        "Retry role",
        "--progress-format",
        "jsonl",
        "--format",
        "json",
    )
    assert result.returncode == 0, result.stderr
    payload = _json_stdout(result)
    assert json.loads(payload["output_text"])["instructions"].endswith("\n\nRetry role")
    assert payload["final_message_indices"]
    progress = [
        json.loads(line) for line in result.stderr.splitlines() if line.startswith("{")
    ]
    assert [row["sequence"] for row in progress] == list(range(1, len(progress) + 1))
    assert any(row["kind"] == "assistant_message" for row in progress)


def test_models_command_preserves_json_and_prints_readable_rows(tmp_path: Path) -> None:
    config = write_model_catalog_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    result = _run(
        tmp_path, config, sessions, "models", "--agent", "alpha", "--format", "json"
    )
    assert result.returncode == 0, result.stderr
    payload = _json_stdout(result)
    assert payload == {
        "agent_id": "alpha",
        "models": [
            {
                "id": "model-z",
                "name": "Model Z",
                "description": "Fast\tmodel\nfor reviews",
                "capabilities": {"reasoning": True},
            },
            {"id": "model-a"},
        ],
    }
    assert "Model catalog discovery diagnostic" in result.stderr
    assert "must-not-appear" not in result.stdout
    text = _run(tmp_path, config, sessions, "models", "--agent", "alpha")
    assert text.returncode == 0, text.stderr
    assert text.stdout.splitlines() == [
        "model-z\tModel Z\tFast model for reviews",
        "model-a\t\t",
    ]
    beta = _run(
        tmp_path, config, sessions, "models", "--agent", "beta", "--format", "json"
    )
    assert beta.returncode == 0, beta.stderr
    assert _json_stdout(beta)["models"] == [{"id": "beta-model", "name": "Beta"}]
    empty = _run(
        tmp_path, config, sessions, "models", "--agent", "empty", "--format", "json"
    )
    assert empty.returncode == 0, empty.stderr
    assert _json_stdout(empty) == {"agent_id": "empty", "models": []}
    assert not list(sessions.glob("*.json"))


@pytest.mark.parametrize(
    "arguments",
    [(), ("--agent", "unknown"), ("--agent", "alpha", "--format", "csv")],
)
def test_models_command_reports_usage_errors(
    tmp_path: Path, arguments: tuple[str, ...]
) -> None:
    config = write_model_catalog_config(tmp_path / "config.json")
    result = _run(tmp_path, config, tmp_path / "sessions", "models", *arguments)
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr


def _write_long_tool_config(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "tool_provider": {
                        "provider": "deterministic_long_tool_provider",
                        "model": "cli-tool-test",
                    }
                },
                "plugins": [
                    "headless_runtime_plugins.DeterministicLongToolProvider",
                    "headless_runtime_plugins.DeterministicLongOutputTool",
                ],
                "agents": {
                    "tool-agent": {"provider": "tool_provider"},
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def _write_failure_config(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "failure": {
                        "provider": "deterministic_failure_provider",
                        "model": "cli-failure-test",
                    }
                },
                "plugins": [
                    "headless_runtime_plugins.DeterministicFailureProvider",
                ],
                "agents": {
                    "failure-agent": {"provider": "failure"},
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def _env(home: Path) -> dict[str, str]:
    return {
        **os.environ,
        "HOME": str(home),
        "PYTHONPATH": os.pathsep.join(
            [
                str(ROOT / "core" / "python"),
                str(ROOT / "application" / "python"),
                str(ROOT / "application" / "python" / "tests" / "fixtures"),
                str(ROOT),
            ]
        ),
        "PYTHONUNBUFFERED": "1",
    }


def _command(
    workspace: Path,
    config: Path,
    sessions: Path,
    *args: str,
) -> list[str]:
    return [
        sys.executable,
        "-m",
        "agent_terminal_app",
        "--config",
        str(config),
        "--sessions-dir",
        str(sessions),
        "--no-log-file",
        *args,
    ]


def _run(
    workspace: Path,
    config: Path,
    sessions: Path,
    *args: str,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        _command(workspace, config, sessions, *args),
        cwd=workspace,
        env=_env(workspace / "home"),
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )


def _json_stdout(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    try:
        parsed = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"stdout was not one JSON document:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        ) from exc
    assert isinstance(parsed, dict)
    return parsed


def test_agents_and_json_run_follow_up_and_history(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"

    agents = _run(
        tmp_path,
        config,
        sessions,
        "agents",
        "--format",
        "json",
    )
    assert agents.returncode == 0, agents.stderr
    assert agents.stderr == ""
    assert _json_stdout(agents) == {"agents": ["alpha", "beta"]}

    first = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "first CLI task",
        "--format",
        "json",
    )
    assert first.returncode == 0, first.stderr
    first_payload = _json_stdout(first)
    assert first_payload["status"] == "succeeded"
    assert first_payload["output_text"] == "SYS= | USER=first CLI task"
    assert first_payload["output_text_length"] == len(first_payload["output_text"])
    assert first_payload["output_text_truncated"] is False
    assert "final_messages" not in first_payload
    assert "Request started" in first.stderr
    assert "Configuring logging" not in first.stdout
    session_id = first_payload["session_id"]

    follow_up = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--session",
        session_id,
        "--prompt",
        "follow-up CLI task",
        "--format",
        "json",
    )
    assert follow_up.returncode == 0, follow_up.stderr
    follow_payload = _json_stdout(follow_up)
    assert follow_payload["session_id"] == session_id
    assert follow_payload["output_text"] == "SYS= | USER=follow-up CLI task"

    history = _run(
        tmp_path,
        config,
        sessions,
        "history",
        "--session",
        session_id,
        "--start",
        "-3",
        "--format",
        "json",
    )
    assert history.returncode == 0, history.stderr
    history_payload = _json_stdout(history)
    assert [row["index"] for row in history_payload["messages"]] == [1, 2, 3]
    assert [row["role"] for row in history_payload["messages"]] == [
        "assistant",
        "user",
        "assistant",
    ]

    full = _run(
        tmp_path,
        config,
        sessions,
        "history",
        "--session",
        session_id,
        "--index",
        "-1",
        "--format",
        "json",
    )
    assert full.returncode == 0, full.stderr
    full_payload = _json_stdout(full)
    assert full_payload["index"] == 3
    assert full_payload["message"]["content"] == "SYS= | USER=follow-up CLI task"


def test_agent_details_and_ephemeral_run_with_request_settings(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"

    agents = _run(
        tmp_path,
        config,
        sessions,
        "agents",
        "--details",
        "--format",
        "json",
    )
    assert agents.returncode == 0, agents.stderr
    descriptors = _json_stdout(agents)["agent_descriptors"]
    assert [item["id"] for item in descriptors] == ["alpha", "beta"]
    assert descriptors[0]["provider_route"] == "deterministic"
    assert descriptors[0]["provider_plugin"] == "deterministic_stream"
    assert descriptors[0]["effective_settings"]["model"] == "cli-test"

    text_agents = _run(
        tmp_path,
        config,
        sessions,
        "agents",
        "--details",
    )
    assert text_agents.returncode == 0, text_agents.stderr
    assert text_agents.stdout.splitlines() == [
        "alpha\tdeterministic\tcli-test\t",
        "beta\tdeterministic\tcli-test\t",
    ]

    result = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--ephemeral",
        "--set",
        "model=temporary-model",
        "--prompt",
        "inspect safely",
        "--format",
        "json",
    )
    assert result.returncode == 0, result.stderr
    payload = _json_stdout(result)
    assert payload["status"] == "succeeded"
    assert payload["persistence"] == "ephemeral"
    assert isinstance(payload["session_id"], str)
    assert payload["session_id"]
    assert payload["output_text"] == "SYS= | USER=inspect safely"
    assert "(ephemeral)" not in result.stdout
    assert not list(sessions.glob("*.json"))


def test_ephemeral_cli_rejects_follow_up_and_malformed_setting(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"

    follow_up = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--session",
        "session-id",
        "--ephemeral",
        "--prompt",
        "follow up",
    )
    assert follow_up.returncode == 2
    assert "--ephemeral cannot be combined with --session" in follow_up.stderr

    malformed = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--set",
        "model",
        "--prompt",
        "inspect",
    )
    assert malformed.returncode == 2
    assert "--set must use KEY=VALUE" in malformed.stderr


def test_sessions_and_messages_commands_chain_text_and_json(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    run = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "find Crystal Lattice",
        "--format",
        "json",
    )
    assert run.returncode == 0, run.stderr
    session_id = _json_stdout(run)["session_id"]

    listed = _run(
        tmp_path,
        config,
        sessions,
        "sessions",
        "--filter",
        "modified_after=1970-01-01T00:00:00Z",
        "--include",
        "$.sessions[*].session_id",
        "--format",
        "text",
    )
    assert listed.returncode == 0, listed.stderr
    assert listed.stdout == f"{session_id}\n"
    assert listed.stderr == ""

    messages = _run(
        tmp_path,
        config,
        sessions,
        "messages",
        "--session",
        listed.stdout.strip(),
        "--include",
        "$.messages[*].index",
        "--include",
        "$.messages[*].message.role",
        "--include",
        "$.messages[*].message.content",
        "--exclude",
        '$.messages[?(@.message.role == "tool")]',
        "--format",
        "json",
    )
    assert messages.returncode == 0, messages.stderr
    assert _json_stdout(messages) == {
        "messages": [
            {
                "index": 0,
                "message": {
                    "role": "user",
                    "content": "find Crystal Lattice",
                },
            },
            {
                "index": 1,
                "message": {
                    "role": "assistant",
                    "content": "SYS= | USER=find Crystal Lattice",
                },
            },
        ],
        "view": {
            "kind": "live",
            "snapshot_id": None,
            "readonly": False,
        },
    }

    text = _run(
        tmp_path,
        config,
        sessions,
        "messages",
        "--session",
        session_id,
        "--include",
        "$.messages[*].index",
        "--include",
        "$.messages[*].message.role",
        "--include",
        "$.messages[*].message.content",
        "--format",
        "text",
    )
    assert text.returncode == 0, text.stderr
    matching = [
        line for line in text.stdout.splitlines() if "crystal lattice" in line.lower()
    ]
    assert matching == [
        f"{session_id} [0] user content: find Crystal Lattice",
        f"{session_id} [1] assistant content: SYS= | USER=find Crystal Lattice",
    ]


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (
            ["sessions", "--filter", "unknown=value"],
            "unknown session filter",
        ),
        (
            ["sessions", "--include", "$["],
            "invalid include JSONPath",
        ),
        (
            ["messages", "--session", "missing"],
            "not found",
        ),
    ],
)
def test_query_commands_reject_invalid_inputs(
    tmp_path: Path,
    args: list[str],
    error: str,
) -> None:
    config = _write_config(tmp_path / "config.json")
    result = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        *args,
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert error in result.stderr


@pytest.mark.parametrize("source", ["prompt", "file", "stdin"])
def test_run_accepts_each_prompt_source(tmp_path: Path, source: str) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    prompt = f"{source} task"
    source_args: list[str]
    input_text = None
    if source == "prompt":
        source_args = ["--prompt", prompt]
    elif source == "file":
        prompt_path = tmp_path / "prompt.md"
        prompt_path.write_text(prompt, encoding="utf-8")
        source_args = ["--prompt-file", str(prompt_path)]
    else:
        source_args = ["--stdin"]
        input_text = prompt

    result = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        *source_args,
        "--format",
        "text",
        input_text=input_text,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == f"SYS= | USER={prompt}\n"
    assert "[session]" in result.stderr


def test_run_resend_retries_without_appending_a_user_message(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    first = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "resend task",
        "--format",
        "json",
    )
    assert first.returncode == 0, first.stderr
    session_id = _json_stdout(first)["session_id"]

    resent = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--session",
        session_id,
        "--resend",
        "--format",
        "json",
    )
    assert resent.returncode == 0, resent.stderr
    assert _json_stdout(resent)["output_text"] == "SYS= | USER=resend task"

    history = _run(
        tmp_path,
        config,
        sessions,
        "history",
        "--session",
        session_id,
        "--format",
        "json",
    )
    assert history.returncode == 0, history.stderr
    rows = _json_stdout(history)["messages"]
    assert [row["role"] for row in rows] == ["user", "assistant", "assistant"]
    assert [row["content"] for row in rows if row["role"] == "user"] == ["resend task"]


def test_run_resend_requires_a_persisted_session(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    result = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        "run",
        "--agent",
        "alpha",
        "--resend",
    )

    assert result.returncode == 2
    assert "--resend requires --session" in result.stderr


def test_json_timeout_has_stable_result_and_exit_code(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json", delay_ms=100)
    result = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "timeout task",
        "--timeout",
        "0.02",
        "--format",
        "json",
    )

    assert result.returncode == 124
    payload = _json_stdout(result)
    assert payload["status"] == "cancelled"
    assert payload["error"]["category"] == "timeout"
    assert "exceeded the configured timeout" in result.stderr


def test_cli_long_tool_progress_and_result_remain_compact(tmp_path: Path) -> None:
    config = _write_long_tool_config(tmp_path / "config.json")
    result = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        "run",
        "--agent",
        "tool-agent",
        "--prompt",
        "use the long tool",
        "--format",
        "json",
    )

    assert result.returncode == 0, result.stderr
    payload = _json_stdout(result)
    assert payload["output_text"] == "Long tool workflow completed"
    assert "long-result-" not in result.stdout
    assert "long-result-" not in result.stderr
    assert "Generated deterministic long output" in result.stderr

    history = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        "history",
        "--session",
        payload["session_id"],
        "--format",
        "json",
    )
    history_payload = _json_stdout(history)
    tool_row = next(row for row in history_payload["messages"] if row["role"] == "tool")
    assert tool_row["content"] == "Generated deterministic long output"
    assert tool_row["content_truncated"] is True


def test_cli_jsonl_progress_and_compact_full_result_modes(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    prompt_path = tmp_path / "long-prompt.md"
    prompt_path.write_text("x" * 10_000, encoding="utf-8")

    compact = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt-file",
        str(prompt_path),
        "--progress-format",
        "jsonl",
        "--format",
        "json",
    )

    assert compact.returncode == 0, compact.stderr
    payload = _json_stdout(compact)
    assert payload["output_text_truncated"] is True
    assert payload["output_text_length"] > len(payload["output_text"])
    assert len(json.dumps(payload["output_text"])) <= 6_000
    assert len(compact.stdout) < 8_192
    assert "final_messages" not in payload
    progress_lines = [
        json.loads(line) for line in compact.stderr.splitlines() if line.startswith("{")
    ]
    assert progress_lines
    assert [item["sequence"] for item in progress_lines] == list(
        range(1, len(progress_lines) + 1)
    )
    assert any(item["kind"] == "assistant_message" for item in progress_lines)
    assert max(len(line) for line in compact.stderr.splitlines()) < 1_024

    full = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "full result",
        "--no-progress",
        "--full-result",
        "--format",
        "json",
    )
    assert full.returncode == 0, full.stderr
    full_payload = _json_stdout(full)
    assert full_payload["final_messages"]
    assert full_payload["output_text"] == "SYS= | USER=full result"

    invalid = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "invalid",
        "--full-result",
    )
    assert invalid.returncode == 2
    assert "--full-result requires --format json" in invalid.stderr


def test_cli_exact_summary_snapshots_and_explicit_read_views(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent / "fixtures"))
    config = _write_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"

    first = _run(
        tmp_path,
        config,
        sessions,
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "before snapshot",
        "--format",
        "json",
    )
    session_id = _json_stdout(first)["session_id"]
    with open_runtime(config_path=config, session_root=sessions) as runtime:
        snapshot = runtime.application.create_session_snapshot(
            session_id,
            reason="CLI read view",
            metadata={"purpose": "verification"},
        )
        runtime.run("live tail", session_id=session_id)
        runtime.application.select_session_snapshot(
            session_id,
            snapshot.snapshot_id,
        )

    exact_summary = _run(
        tmp_path,
        config,
        sessions,
        "sessions",
        "--session",
        session_id,
        "--format",
        "json",
    )
    assert exact_summary.returncode == 0, exact_summary.stderr
    assert _json_stdout(exact_summary)["session"]["session_id"] == session_id

    snapshots = _run(
        tmp_path,
        config,
        sessions,
        "snapshots",
        "--session",
        session_id,
        "--format",
        "json",
    )
    assert snapshots.returncode == 0, snapshots.stderr
    snapshot_payload = _json_stdout(snapshots)
    assert snapshot_payload["selected_snapshot_id"] == snapshot.snapshot_id
    assert snapshot_payload["snapshots"][0] == {
        "snapshot_id": snapshot.snapshot_id,
        "session_id": session_id,
        "created_at": snapshot.created_at,
        "reason": "CLI read view",
        "metadata": {"purpose": "verification"},
        "message_count": 2,
        "selected": True,
    }
    snapshots_text = _run(
        tmp_path,
        config,
        sessions,
        "snapshots",
        "--session",
        session_id,
    )
    assert snapshots_text.returncode == 0, snapshots_text.stderr
    assert snapshots_text.stdout.split("\t")[:2] == [
        "*",
        snapshot.snapshot_id,
    ]

    selected = _run(
        tmp_path,
        config,
        sessions,
        "messages",
        "--session",
        session_id,
        "--format",
        "json",
    )
    live = _run(
        tmp_path,
        config,
        sessions,
        "messages",
        "--session",
        session_id,
        "--live",
        "--format",
        "json",
    )
    explicit = _run(
        tmp_path,
        config,
        sessions,
        "history",
        "--session",
        session_id,
        "--snapshot",
        snapshot.snapshot_id,
        "--format",
        "json",
    )
    assert len(_json_stdout(selected)["messages"]) == 2
    assert _json_stdout(selected)["view"]["kind"] == "selected_snapshot"
    assert len(_json_stdout(live)["messages"]) == 4
    assert _json_stdout(live)["view"]["kind"] == "live"
    assert _json_stdout(explicit)["view"] == {
        "kind": "explicit_snapshot",
        "snapshot_id": snapshot.snapshot_id,
        "readonly": True,
    }

    with open_runtime(config_path=config, session_root=sessions) as runtime:
        assert (
            runtime.application.get_selected_session_snapshot(session_id)
            == snapshot.snapshot_id
        )


def test_cli_provider_failure_returns_json_and_failure_exit(tmp_path: Path) -> None:
    config = _write_failure_config(tmp_path / "config.json")
    result = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        "run",
        "--agent",
        "failure-agent",
        "--prompt",
        "fail",
        "--format",
        "json",
    )

    assert result.returncode == 1
    payload = _json_stdout(result)
    assert payload["status"] == "failed"
    assert payload["error"]["category"] == "request_failed"
    assert "deterministic provider failure" in result.stderr
    assert "Traceback" not in result.stdout


def test_invalid_run_arguments_exit_with_usage_error(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    result = _run(
        tmp_path,
        config,
        tmp_path / "sessions",
        "run",
        "--agent",
        "alpha",
        "--prompt",
        "",
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert "prompt must not be empty" in result.stderr


def test_two_distinct_cli_sessions_run_concurrently(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json", delay_ms=100)
    sessions = tmp_path / "sessions"
    env = _env(tmp_path / "home")
    first = subprocess.Popen(
        _command(
            tmp_path,
            config,
            sessions,
            "run",
            "--agent",
            "alpha",
            "--prompt",
            "parallel one",
            "--format",
            "json",
        ),
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    second = subprocess.Popen(
        _command(
            tmp_path,
            config,
            sessions,
            "run",
            "--agent",
            "beta",
            "--prompt",
            "parallel two",
            "--format",
            "json",
        ),
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    first_stdout, first_stderr = first.communicate(timeout=20)
    second_stdout, second_stderr = second.communicate(timeout=20)

    assert first.returncode == 0, first_stderr
    assert second.returncode == 0, second_stderr
    first_payload = json.loads(first_stdout)
    second_payload = json.loads(second_stdout)
    assert first_payload["session_id"] != second_payload["session_id"]
    assert first_payload["status"] == second_payload["status"] == "succeeded"


@pytest.mark.skipif(os.name == "nt", reason="POSIX SIGINT behavior")
def test_sigint_cancels_active_cli_request(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json", delay_ms=1000)
    sessions = tmp_path / "sessions"
    process = subprocess.Popen(
        _command(
            tmp_path,
            config,
            sessions,
            "run",
            "--agent",
            "alpha",
            "--prompt",
            "interrupt task",
            "--format",
            "json",
        ),
        cwd=tmp_path,
        env=_env(tmp_path / "home"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if process.poll() is not None:
                break
            time.sleep(0.05)
            # The provider has a three-second deterministic stream, so a short
            # startup allowance is enough without consuming a pipe line.
            if time.monotonic() > deadline - 9:
                process.send_signal(signal.SIGINT)
                break
        stdout, stderr = process.communicate(timeout=10)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)

    assert process.returncode == 130, stderr
    assert stdout == ""
    assert "Agent request interrupted" in stderr


def test_inherited_request_options_reach_inspection_and_provider(
    tmp_path: Path,
) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    document = json.loads(config.read_text())
    provider = document["providers"]["echo"]
    provider["$merge"] = {"deep": ["request_options"]}
    provider["request_options"] = {"reasoning": {"effort": "medium"}}
    document["agents"]["alpha"]["request_options"] = {"model": "agent-model"}
    config.write_text(json.dumps(document))
    overrides = {"request_options": {"reasoning": {"effort": "high"}}}
    with open_runtime(config_path=config, session_root=sessions) as runtime:
        preview = runtime.inspect_run(agent_id="alpha", overrides=overrides)
        assert preview.model == "agent-model"
        assert preview.reasoning_settings["reasoning_effort"] == "high"
        persisted = runtime.run("Hello", agent_id="alpha", overrides=overrides)
        ephemeral = runtime.run(
            "Hello", agent_id="alpha", overrides=overrides, persistence="ephemeral"
        )
        for result in (persisted, ephemeral):
            assert result.status == "succeeded", result.error
            sent = json.loads(result.output_text)
            assert sent["model"] == preview.model
            assert sent["reasoning_effort"] == "high"
        follow = runtime.run("Again", session_id=persisted.session_id)
        assert json.loads(follow.output_text)["reasoning_effort"] == "medium"
    for arguments, expected in [
        ([], "agent-model"),
        (["--set", '$merge="shallow"'], "base-model"),
    ]:
        run = _run(
            tmp_path,
            config,
            sessions,
            "run",
            "--agent",
            "alpha",
            *arguments,
            "--set",
            'request_options={"reasoning":{"effort":"high"}}',
            "--prompt",
            "Hello",
            "--format",
            "json",
        )
        assert run.returncode == 0, run.stderr
        sent = json.loads(_json_stdout(run)["output_text"])
        assert sent["model"] == expected
        assert sent["reasoning_effort"] == "high"
