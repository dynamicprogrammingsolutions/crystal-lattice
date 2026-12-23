from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from agent_terminal_app import AgentRunInspection, open_runtime
from fixtures.plugin_sources import isolated_plugin_installs as isolated_plugin_installs

from application.python.tests.fixtures.headless_runtime_plugins import (
    write_instruction_config,
)


pytestmark = pytest.mark.usefixtures("isolated_plugin_installs")


@pytest.mark.integration
@pytest.mark.plugin_install
@pytest.mark.parametrize("as_instructions", [False, True])
def test_preview_matches_provider_input_and_append_is_request_scoped(
    tmp_path: Path, as_instructions: bool
) -> None:
    config = write_instruction_config(
        tmp_path / "config.json", as_instructions=as_instructions
    )
    original_config = config.read_bytes()
    sessions = tmp_path / "sessions"
    overrides = {"model": "second-model", "fail_if_inference": True}
    appended = "Review only.\nPreserve {{literal}}."
    with open_runtime(config_path=config, session_root=sessions) as runtime:
        preview = runtime.inspect_run(
            agent_id="alpha",
            overrides=overrides,
            instructions_append=appended,
        )
        assert isinstance(preview, AgentRunInspection)
        assert preview.agent_id == "alpha"
        assert preview.model == "second-model"
        assert preview.reasoning_settings == {"reasoning_effort": "high"}
        assert preview.instructions == f"Base alpha / second-model / high\n\n{appended}"
        assert "instructions" not in preview.to_dict()
        assert (
            preview.to_dict(include_instructions=True)["instructions"]
            == preview.instructions
        )
        assert len(preview.to_dict()["instructions_sha256"]) == 64
        assert not list(sessions.glob("*.json")), "Inspection saved a session"
        run = runtime.run(
            "Assignment facts",
            agent_id="alpha",
            overrides={"model": "second-model"},
            instructions_append=appended,
            stream=False,
        )
        assert run.status == "succeeded", run.error
        actual = json.loads(run.output_text)
        assert actual["instructions"] == preview.instructions
        assert actual["model"] == preview.model
        assert actual["reasoning_effort"] == "high"
        assert actual["user"] == "Assignment facts"
        path = sessions / f"{run.session_id}.json"
        before = path.read_bytes()
        snapshot = runtime.application.create_session_snapshot(
            run.session_id, reason="Inspection test"
        )
        runtime.application.select_session_snapshot(
            run.session_id, snapshot.snapshot_id
        )
        session_preview = runtime.inspect_run(
            session_id=run.session_id,
            overrides={"model": "second-model"},
            instructions_append=appended,
        )
        assert session_preview.instructions == preview.instructions
        assert path.read_bytes() == before
        assert (
            runtime.application.inspect_selected_session_snapshot(run.session_id)
            == snapshot.snapshot_id
        )
        runtime.application.clear_selected_session_snapshot(run.session_id)
        follow = runtime.run("Follow-up", session_id=run.session_id, stream=False)
        assert follow.status == "succeeded", follow.error
        assert (
            json.loads(follow.output_text)["instructions"]
            == "Base alpha / base-model / low"
        )
        assert config.read_bytes() == original_config


@pytest.mark.integration
@pytest.mark.plugin_install
def test_inspection_uses_live_overrides_and_provider_normalized_model(
    tmp_path: Path,
) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    with open_runtime(
        config_path=config, session_root=tmp_path / "sessions"
    ) as runtime:
        _core, _base, session = runtime.application.create_session("beta")
        runtime.application.patch_session_settings(
            session.session_id,
            {"model": "second-model", "reasoning_effort": "medium"},
        )
        preview = runtime.inspect_run(
            session_id=session.session_id,
            overrides={"normalized_model": "canonical-model"},
        )
        assert preview.model == "canonical-model"
        assert preview.reasoning_settings["reasoning_effort"] == "medium"
        assert preview.instructions == "Base beta / canonical-model / medium"


@pytest.mark.integration
@pytest.mark.plugin_install
def test_concurrent_inspections_do_not_share_request_context(tmp_path: Path) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    with open_runtime(
        config_path=config, session_root=tmp_path / "sessions"
    ) as runtime:
        # Warm plugin installation before parallel runtime use.
        runtime.inspect_run(agent_id="alpha")

        def inspect(index: int):
            agent = "alpha" if index % 2 else "beta"
            model = f"model-{index}"
            preview = runtime.inspect_run(
                agent_id=agent, overrides={"model": model, "reasoning_effort": "high"}
            )
            return preview, f"Base {agent} / {model} / high"

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(inspect, range(12)))
        assert all(preview.instructions == expected for preview, expected in results)
        assert not list((tmp_path / "sessions").glob("*.json"))


@pytest.mark.integration
@pytest.mark.plugin_install
def test_context_reflects_final_request_options_model_and_reasoning(
    tmp_path: Path,
) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    overrides = {
        "request_options": {"model": "payload-model", "reasoning": {"effort": "medium"}}
    }
    with open_runtime(
        config_path=config, session_root=tmp_path / "sessions"
    ) as runtime:
        preview = runtime.inspect_run(agent_id="alpha", overrides=overrides)
        assert preview.model == "payload-model"
        assert preview.reasoning_settings["reasoning_effort"] == "medium"
        assert preview.instructions == "Base alpha / payload-model / medium"
        run = runtime.run("Task", agent_id="alpha", overrides=overrides, stream=False)
        assert run.status == "succeeded", run.error
        assert json.loads(run.output_text)["instructions"] == preview.instructions


@pytest.mark.integration
@pytest.mark.plugin_install
def test_resend_preserves_append_progress_and_full_message_references(
    tmp_path: Path,
) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    with open_runtime(
        config_path=config, session_root=tmp_path / "sessions"
    ) as runtime:
        failed = runtime.run(
            "Original assignment",
            agent_id="alpha",
            overrides={"fail_if_inference": True},
            stream=False,
        )
        assert failed.status == "failed"
        progress = []
        result = runtime.resend(
            failed.session_id,
            instructions_append="Retry role",
            on_progress=progress.append,
            stream=False,
        )
        assert result.status == "succeeded", result.error
        assert json.loads(result.output_text)["instructions"].endswith("\n\nRetry role")
        assert [item.sequence for item in progress] == list(range(1, len(progress) + 1))
        assert result.final_message_indices
        message = runtime.get_message(
            result.session_id, result.final_message_indices[-1]
        )
        assert message["message"]["content"] == result.output_text
        rows = runtime.list_messages(result.session_id)["messages"]
        assert [
            row["message"]["content"]
            for row in rows
            if row["message"]["role"] == "user"
        ] == ["Original assignment"]


@pytest.mark.integration
@pytest.mark.plugin_install
def test_invalid_inspection_or_append_does_not_create_sessions(tmp_path: Path) -> None:
    config = write_instruction_config(tmp_path / "config.json")
    sessions = tmp_path / "sessions"
    with open_runtime(config_path=config, session_root=sessions) as runtime:
        with pytest.raises(ValueError, match="exactly one"):
            runtime.inspect_run()
        with pytest.raises(KeyError):
            runtime.inspect_run(agent_id="unknown")
        with pytest.raises(ValueError, match="non-empty"):
            runtime.run("Task", agent_id="alpha", instructions_append=" ")
        with pytest.raises(ValueError, match="system_message_enabled"):
            runtime.inspect_run(
                agent_id="alpha",
                overrides={"system_message_enabled": False},
                instructions_append="Instructions",
            )
        assert not list(sessions.glob("*.json"))


@pytest.mark.integration
@pytest.mark.parametrize("as_instructions", [False, True])
def test_anthropic_sdk_receives_the_compiled_preview(
    tmp_path: Path, as_instructions: bool
) -> None:
    config = write_instruction_config(
        tmp_path / "config.json", as_instructions=as_instructions
    )
    document = json.loads(config.read_text())
    document["plugins"] = [
        "path:${env:BUILTIN_PLUGINS}/anthropic-compatible",
        "path:${env:BUILTIN_PLUGINS}/feature-system-message",
    ]
    document["providers"]["echo"].update(
        provider="anthropic", api_key="fixture-key", model="claude-test"
    )
    config.write_text(json.dumps(document))
    # A standalone SDK consumer isolates the dynamically installed SDK and
    # plugin modules from unrelated provider-unit imports in this pytest process.
    script = tmp_path / "inspect_anthropic.py"
    script.write_text(
        """import contextlib
import importlib
import json
import sys
from types import SimpleNamespace
from agent_terminal_app import open_runtime

calls = []
def create(**kwargs):
    calls.append(kwargs)
    return {"id": "message-test", "model": "claude-test", "role": "assistant",
            "content": [{"type": "text", "text": "Result"}],
            "stop_reason": "end_turn", "usage": {}}

with contextlib.redirect_stdout(sys.stderr):
    with open_runtime(config_path=sys.argv[1], session_root=sys.argv[2]) as runtime:
        provider_module = importlib.import_module("anthropic_plugins.provider")
        client = SimpleNamespace(messages=SimpleNamespace(create=create),
                                 models=SimpleNamespace(list=lambda **kwargs: []),
                                 close=lambda: None)
        provider_module.Anthropic = lambda **kwargs: client
        preview = runtime.inspect_run(agent_id="alpha", instructions_append="Literal {{append}}")
        preview_calls = len(calls)
        result = runtime.run("Assignment", agent_id="alpha",
                             instructions_append="Literal {{append}}", stream=False)
print(json.dumps({"instructions": preview.instructions, "preview_calls": preview_calls,
                  "status": result.status, "error": result.error.to_dict() if result.error else None,
                  "calls": calls}))
""",
        encoding="utf-8",
    )
    root = Path(__file__).resolve().parents[3]
    completed = subprocess.run(
        [sys.executable, str(script), str(config), str(tmp_path / "sessions")],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                str(root / path)
                for path in [
                    "core/python",
                    "application/python",
                    "application/python/tests/fixtures",
                ]
            ),
        },
        text=True,
        capture_output=True,
        timeout=180,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["preview_calls"] == 0, "Preview called inference"
    assert (
        result["instructions"] == "Base alpha / claude-test / low\n\nLiteral {{append}}"
    )
    assert result["status"] == "succeeded", result["error"]
    assert result["calls"][-1]["system"] == result["instructions"]
    assert result["calls"][-1]["messages"] == [
        {"role": "user", "content": "Assignment"}
    ]
