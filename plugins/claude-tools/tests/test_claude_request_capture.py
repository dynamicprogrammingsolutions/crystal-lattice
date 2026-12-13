# Copyright 2026 Dynamic Programming Solutions Kft.
# Licensed under the Apache License, Version 2.0. See ../LICENSE.

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT / "investigation/scripts"))

from capture_claude_requests import (  # noqa: E402
    SENTINEL,
    capture_request,
    compare_captures,
    context_text,
    normalize_capture,
    system_text,
)
from investigate_system_message import _primary_request  # noqa: E402
from normalize_proxy_log import contains_user_home_path  # noqa: E402


def test_primary_request_does_not_select_auxiliary_title_prompt() -> None:
    title = {"body": {"system": [{"type": "text", "text": "Title " * 250}]}}
    main = {"body": {"system": [{"type": "text", "text": "Main agent " * 800}]}}

    assert _primary_request([title, main]) is main
    assert _primary_request([]) is None


def test_normalization_removes_paths_billing_hashes_and_identifiers() -> None:
    value = {
        "system": [
            {"text": "cc_version=2.1.346.abc; cch=12345; /tmp/probe/config/memory"}
        ],
        "messages": [
            {"user_id": "private-user", "text": "/tmp/probe/workspace /home/alice"}
        ],
    }

    normalized = normalize_capture(
        value,
        {
            "/tmp/probe/config": "<CLAUDE_CONFIG_DIR>",
            "/tmp/probe/workspace": "<WORKSPACE>",
        },
    )

    assert normalized["system"][0]["text"] == (
        "cc_version=2.1.346.<BUILD_HASH>; cch=<CACHE_HASH>; <CLAUDE_CONFIG_DIR>/memory"
    )
    assert normalized["messages"][0] == {
        "user_id": "<USER_ID>",
        "text": "<WORKSPACE> <USER_HOME>",
    }


def test_comparison_distinguishes_deferred_tools_and_new_input_fields(
    tmp_path: Path,
) -> None:
    before = tmp_path / "before"
    after = tmp_path / "after"
    old = {
        "model": "claude-test",
        "system": [{"type": "text", "text": "old system"}],
        "messages": [],
        "tools": [{"name": "Read", "input_schema": {"properties": {"file_path": {}}}}],
    }
    new = {
        "model": "claude-test",
        "system": [{"type": "text", "text": "new system"}],
        "messages": [
            {
                "role": "system",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "The following deferred tools are available. "
                            "Use ToolSearch to load tool schemas before calling them:\n"
                            "WebFetch\nWebSearch\n\nEnvironment."
                        ),
                    }
                ],
            }
        ],
        "tools": [
            {
                "name": "Read",
                "input_schema": {"properties": {"file_path": {}, "allow_large": {}}},
            }
        ],
    }
    for root, capture in ((before, old), (after, new)):
        (root / "default").mkdir(parents=True)
        (root / "default/model.json").write_text(json.dumps(capture))

    changes = compare_captures(before, after, tmp_path / "report")

    assert len(changes) == 1
    assert changes[0]["system_changed"] is True
    assert changes[0]["after_deferred_tool_names"] == ["WebFetch", "WebSearch"]
    assert changes[0]["input_fields_added"] == {"Read": ["allow_large"]}
    assert "new system" in (tmp_path / "report/default-model.system.diff").read_text()
    assert (
        "Environment." in (tmp_path / "report/default-model.context.diff").read_text()
    )


def test_generated_capture_artifacts_are_normalized_and_match_renderers() -> None:
    captures = PLUGIN_ROOT / "investigation/fixtures/cli-requests"
    paths = sorted(captures.glob("[0-9]*/*/*.json"))
    assert len(paths) >= 38
    for path in paths:
        serialized = path.read_text()
        capture = json.loads(serialized)
        assert not contains_user_home_path(serialized), path
        assert "claude-request-capture-" not in serialized, path
        assert "local-capture-key" not in serialized, path
        assert "local-capture-token" not in serialized, path
        assert capture["cli_returncode"] == 0, path
        assert capture["final_result"] == SENTINEL, path
        assert path.with_suffix(".system.md").read_text() == system_text(capture), path
        assert path.with_suffix(".context.md").read_text() == context_text(
            capture
        ), path


@pytest.mark.integration
def test_installed_claude_has_reproducible_captures_through_fake_endpoint() -> None:
    claude = shutil.which("claude")
    if claude is None:
        pytest.skip("Claude Code is required for the CLI capture integration test")
    version = subprocess.check_output([claude, "--version"], text=True).split()[0]
    first = capture_request(
        claude=claude, version=version, model="claude-opus-5-5", profile="standard"
    )
    second = capture_request(
        claude=claude, version=version, model="claude-opus-5-5", profile="standard"
    )

    assert first["final_result"] == second["final_result"] == SENTINEL
    assert first["system"] == second["system"]
    assert first["tools"] == second["tools"]
    assert first["messages"] == second["messages"]
    assert "Read" in {tool["name"] for tool in first["tools"]}
