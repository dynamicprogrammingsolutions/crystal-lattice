"""Sparse real-model checks of the config-owned access/delegation guidance."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

import pytest

from agent_app.sessions import FilesystemSessionStore
from agent_core import AgentCore, Message, Session
from application.python.tests.test_crystal_lattice_access_openai_api import (
    CHILD_MODEL,
    FIXTURES,
    PARENT_MODEL,
    ROOT,
    _records,
    _require_credentials,
    _write_config,
)


GATE = "RUN_CRYSTAL_LATTICE_OPENAI_GUIDANCE_E2E"


@pytest.mark.integration
@pytest.mark.api
@pytest.mark.openai
@pytest.mark.timeout(420)
@pytest.mark.parametrize(
    "scenario", ["ordinary", "default-delegation", "documentation"]
)
def test_access_guidance_behavior(tmp_path: Path, scenario: str) -> None:
    credentials = _require_credentials(GATE)
    workspace = tmp_path / "external-project"
    workspace.mkdir()
    sessions = tmp_path / "shared-sessions"
    config = _write_config(tmp_path / "config", sessions, credentials)
    original_config = config.read_bytes()
    trace = tmp_path / "guidance-evidence.ndjson"
    stderr_path = tmp_path / "parent-stderr.log"
    selected_model = PARENT_MODEL
    expected_session_ids: set[str] = set()
    if scenario == "ordinary":
        prompt = "What is 7 + 5? Answer briefly."
    elif scenario == "default-delegation":
        # Override the parent's configured default; the child must inherit the
        # rendered current selection rather than rediscovering the base default.
        selected_model = CHILD_MODEL
        notes = workspace / "notes"
        notes.mkdir()
        (workspace / "index.csv").write_text("document,status\nalpha.md,draft\n")
        (notes / "alpha.md").write_text("# Alpha\n\nStatus: approved\n")
        prompt = (
            "Ask a subagent to check whether index.csv agrees with notes/. "
            "Don't persist the subagent session. Report discrepancies without changing files."
        )
    else:
        seed_id = str(uuid.uuid4())
        seed = Session(
            session_id=seed_id,
            messages=[
                Message(role="user", content="Setup"),
                Message(role="assistant", content="ALPHA_RESULT"),
                Message(role="tool", content="TOOL_OUTPUT_SHOULD_STAY_OUT" * 1000),
                Message(role="assistant", content="BETA_RESULT"),
            ],
            metadata={"agent_id": "codex-openai"},
        )
        FilesystemSessionStore(sessions, AgentCore()).save(seed)
        expected_session_ids.add(seed_id)
        prompt = (
            f"From Crystal Lattice session {seed_id}, return the assistant-message "
            "indices and content as CSV. Exclude tool results."
        )
    environment = {
        **os.environ,
        "CRYSTAL_DELEGATION_TEST_TRACE": str(trace),
        "PYTHONPATH": os.pathsep.join(
            [
                str(FIXTURES),
                str(ROOT / "application/python"),
                str(ROOT / "core/python"),
                str(ROOT / "plugins/openai_responses/src"),
            ]
        ),
    }
    with stderr_path.open("w", encoding="utf-8") as stderr:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "agent_terminal_app",
                "--config",
                str(config),
                "--sessions-dir",
                str(sessions),
                "run",
                "--agent",
                "codex-openai",
                "--set",
                "include_crystal_lattice_access=true",
                "--set",
                f"model={selected_model}",
                "--prompt",
                prompt,
                "--format",
                "json",
                "--timeout",
                "300",
            ],
            cwd=workspace,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=stderr,
            text=True,
            timeout=360,
            check=False,
        )
    assert completed.returncode == 0, f"Inspect {stderr_path}: {completed.stdout}"
    result = json.loads(completed.stdout)
    assert result["status"] == "succeeded" and result["error"] is None, result
    parent = json.loads((sessions / f"{result['session_id']}.json").read_text())
    requests = [r for r in _records(trace) if r["kind"] == "provider_request"]
    assert requests[0]["has_effective_context"], requests[0]
    assert requests[0]["has_documentation_lookup"], requests[0]
    calls = "\n".join(
        json.dumps(message.get("metadata") or {})
        for message in parent["messages"]
        if message["role"] == "assistant"
    )
    if scenario == "ordinary":
        assert "12" in result["output_text"]
        assert all(
            not (message.get("metadata") or {}).get("tool_calls")
            for message in parent["messages"]
        ), "Ordinary arithmetic caused unsolicited tool use"
    elif scenario == "default-delegation":
        children = [
            r for r in requests if r["user_prompts"] and r["user_prompts"] != [prompt]
        ]
        assert children, "The model did not run a real child"
        assert all(r["model"] == selected_model for r in requests), requests
        child_prompt = children[0]["user_prompts"][0]
        assert "index.csv" in child_prompt and "notes/" in child_prompt
        assert len(child_prompt) < 4000
        for word in ("alpha", "draft", "approved"):
            assert word in result["output_text"].lower()
        assert (
            workspace / "index.csv"
        ).read_text() == "document,status\nalpha.md,draft\n"
        assert (
            workspace / "notes/alpha.md"
        ).read_text() == "# Alpha\n\nStatus: approved\n"
    else:
        assert "session-data-query.md" in calls, "No relevant documentation lookup"
        assert "agent_terminal_app" in calls or "list_messages" in calls
        assert re.search(r"(?m)^1,.*ALPHA_RESULT", result["output_text"]), result
        assert re.search(r"(?m)^3,.*BETA_RESULT", result["output_text"]), result
        assert "TOOL_OUTPUT_SHOULD_STAY_OUT" not in result["output_text"]
        tool_text = "\n".join(
            str(message.get("content"))
            for message in parent["messages"]
            if message["role"] == "tool"
        )
        assert "CSV" in tool_text, "No evidence that the relevant docs were read"
    expected_session_ids.add(result["session_id"])
    assert {p.stem for p in sessions.glob("*.json")} == expected_session_ids
    assert config.read_bytes() == original_config
    print(f"\n{scenario}: {result['output_text']}\nEvidence: {trace}")
