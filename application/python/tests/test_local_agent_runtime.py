from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import threading
from typing import Any

import pytest

from agent_app import SessionRequestAlreadyRunningError
from agent_terminal_app import (
    AgentRunResult,
    RunProgress,
    SessionReadView,
    SessionSnapshotInventory,
    open_runtime,
)
from agent_terminal_app.local_runtime import normalize_run_progress
from application.python.tests.fixtures.headless_runtime_plugins import (
    write_model_catalog_config,
    write_model_required_config,
)


def _write_config(
    path: Path,
    *,
    delay_ms: int = 0,
    model: str = "deterministic-test",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "deterministic": {
                        "provider": "deterministic_stream",
                        "model": model,
                        "stream_chunk_count": 3,
                        "stream_chunk_delay_ms": delay_ms,
                    }
                },
                "plugins": [
                    "plugins.deterministic_stream_provider.DeterministicStreamProvider"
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


def test_list_models_uses_agent_configuration_without_sessions_or_inference(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent / "fixtures"))
    config = write_model_catalog_config(tmp_path / "config.json")
    original_config = config.read_bytes()
    sessions = tmp_path / "sessions"
    with open_runtime(config_path=config, session_root=sessions) as runtime:
        models = runtime.list_models(agent_id="alpha")
        assert models == (
            {
                "id": "model-z",
                "name": "Model Z",
                "description": "Fast\tmodel\nfor reviews",
                "capabilities": {"reasoning": True},
            },
            {"id": "model-a"},
        )
        assert runtime.list_models("alpha") == models
        assert runtime.list_models("beta") == ({"id": "beta-model", "name": "Beta"},)
        assert runtime.list_models("empty") == ()
        with pytest.raises(KeyError, match="Unknown agent_id"):
            runtime.list_models("unknown")
        with pytest.raises(ValueError, match="non-empty"):
            runtime.list_models("")
        assert runtime.list_sessions()["sessions"] == []
    with pytest.raises(RuntimeError, match="closed"):
        runtime.list_models("alpha")
    assert not list(sessions.glob("*.json"))
    assert config.read_bytes() == original_config
    assert "must-not-appear" not in json.dumps(models)


def _write_long_tool_config(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "tool_provider": {
                        "provider": "deterministic_long_tool_provider",
                        "model": "tool-test",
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
                        "model": "failure-test",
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


def test_open_runtime_runs_and_follows_up_with_bounded_progress(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / ".crystal" / "config.json")
    progress: list[RunProgress] = []

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        assert runtime.list_agents() == ("alpha", "beta")
        resolved_env = runtime.application.get_resolved_env()
        cli_argv = json.loads(resolved_env["CRYSTAL_LATTICE_CLI_ARGV_JSON"])
        assert cli_argv[-4:] == [
            "--config",
            str(config.resolve()),
            "--sessions-dir",
            str((tmp_path / "sessions").resolve()),
        ]
        first = runtime.run(
            "first task",
            agent_id="alpha",
            on_progress=progress.append,
        )
        follow_up = runtime.run(
            "follow up",
            session_id=first.session_id,
            on_progress=progress.append,
        )

        assert isinstance(first, AgentRunResult)
        assert first.status == "succeeded"
        assert first.agent_id == "alpha"
        assert first.persistence == "persisted"
        assert first.output_text == "SYS= | USER=first task"
        assert not hasattr(first, "final_session")
        assert follow_up.status == "succeeded"
        assert follow_up.session_id == first.session_id
        assert follow_up.agent_id == "alpha"
        assert follow_up.output_text == "SYS= | USER=follow up"

        stored = runtime.application.load_session_record(first.session_id)
        assert stored is not None
        assert [message.role for message in stored.messages] == [
            "user",
            "assistant",
            "user",
            "assistant",
        ]

    progress_kinds = [item.kind for item in progress]
    assert progress_kinds.count("request_started") == 2
    assert progress_kinds.count("assistant_started") == 2
    assert progress_kinds.count("request_completed") == 2
    assert all(len(item.message) <= 240 for item in progress)


def test_runtime_resend_does_not_append_another_user_message(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / ".crystal" / "config.json")

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        first = runtime.run("first task", agent_id="alpha")
        resent = runtime.resend(first.session_id)

        assert resent.status == "succeeded"
        assert resent.session_id == first.session_id
        assert resent.agent_id == "alpha"
        assert resent.output_text == "SYS= | USER=first task"

        stored = runtime.application.load_session_record(first.session_id)
        assert stored is not None
        assert [message.role for message in stored.messages] == [
            "user",
            "assistant",
            "assistant",
        ]
        assert [
            message.content for message in stored.messages if message.role == "user"
        ] == ["first task"]


def test_runtime_describes_agents_and_runs_without_persisting_session(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / "config.json")
    session_root = tmp_path / "sessions"
    progress: list[RunProgress] = []

    with open_runtime(
        config_path=config,
        session_root=session_root,
    ) as runtime:
        descriptors = runtime.list_agent_descriptors()
        assert [item["id"] for item in descriptors] == ["alpha", "beta"]
        alpha = runtime.describe_agent("alpha")
        assert alpha["provider_route"] == "deterministic"
        assert alpha["provider_plugin"] == "deterministic_stream"
        assert alpha["effective_settings"]["model"] == "deterministic-test"
        assert any(item.get("key") == "model" for item in alpha["config_schema"])

        result = runtime.run(
            "temporary task",
            agent_id="alpha",
            overrides={"model": "temporary-model"},
            persistence="ephemeral",
            on_progress=progress.append,
        )

        assert result.status == "succeeded"
        assert result.persistence == "ephemeral"
        assert isinstance(result.session_id, str)
        assert result.session_id
        assert result.output_text == "SYS= | USER=temporary task"
        assert runtime.list_sessions(apply_filter_defaults=False) == {"sessions": []}
        assert not list(session_root.glob("*.json"))

    assert [item.kind for item in progress].count("request_completed") == 1


def test_run_supplies_its_overrides_to_the_session_it_creates(tmp_path: Path) -> None:
    config = write_model_required_config(tmp_path / "config.json")
    session_root = tmp_path / "sessions"

    with open_runtime(config_path=config, session_root=session_root) as runtime:
        # Without a model anywhere the failure is the provider's own message.
        with pytest.raises(ValueError, match="model is required"):
            runtime.run("no model anywhere", agent_id="alpha")

        result = runtime.run(
            "temporary task", agent_id="alpha", overrides={"model": "from-override"}
        )
        assert result.status == "succeeded"
        assert result.output_text == "SYS= | USER=temporary task"

        # The override stayed request-scoped: the stored session has no model.
        stored = json.loads(
            (session_root / f"{result.session_id}.json").read_text(encoding="utf-8")
        )
        assert "model" not in (stored["metadata"].get("overrides") or {})


def test_ephemeral_run_cannot_continue_a_persisted_session(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        first = runtime.run("persisted", agent_id="alpha")
        with pytest.raises(
            ValueError,
            match="ephemeral runs cannot continue",
        ):
            runtime.run(
                "follow up",
                session_id=first.session_id,
                persistence="ephemeral",
            )


def test_open_runtime_discovers_local_config_and_dotenv(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = _write_config(
        tmp_path / ".crystal" / "config.json",
        model="${env:HEADLESS_TEST_MODEL}",
    )
    (config.parent / ".env").write_text(
        "HEADLESS_TEST_MODEL=dotenv-model\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("HEADLESS_TEST_MODEL", raising=False)

    with open_runtime(session_root=tmp_path / "sessions") as runtime:
        assert runtime.config_path == config.resolve()
        assert (
            runtime.application.get_resolved_env()["HEADLESS_TEST_MODEL"]
            == "dotenv-model"
        )
        result = runtime.run("dotenv task", agent_id="alpha")
        assert result.status == "succeeded"


def test_open_runtime_requires_an_existing_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))

    with pytest.raises(FileNotFoundError, match="Crystal Lattice config not found"):
        open_runtime(runtime_layout=None)


def test_distinct_sessions_run_concurrently(tmp_path: Path) -> None:
    config = _write_config(
        tmp_path / "config.json",
        delay_ms=30,
    )
    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(runtime.run, "task one", agent_id="alpha")
            second = executor.submit(runtime.run, "task two", agent_id="beta")
            results = [first.result(timeout=5), second.result(timeout=5)]

    assert [result.status for result in results] == ["succeeded", "succeeded"]
    assert results[0].session_id != results[1].session_id


def test_runtime_lists_full_and_projected_sessions_and_messages(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / "config.json")

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        first = runtime.run("first task", agent_id="alpha")
        second = runtime.run("second task", agent_id="beta")

        full_sessions = runtime.list_sessions(apply_filter_defaults=False)
        assert {item["session_id"] for item in full_sessions["sessions"]} == {
            first.session_id,
            second.session_id,
        }
        projected_sessions = runtime.list_sessions(
            apply_filter_defaults=False,
            include=["$.sessions[*].session_id"],
        )
        assert projected_sessions == {
            "sessions": [
                {"session_id": item["session_id"]} for item in full_sessions["sessions"]
            ]
        }

        full_messages = runtime.list_messages(first.session_id)
        assert [item["index"] for item in full_messages["messages"]] == [0, 1]
        projected_messages = runtime.list_messages(
            first.session_id,
            include=[
                "$.messages[*].index",
                "$.messages[*].message.role",
                "$.messages[*].message.content",
            ],
            exclude=['$.messages[?(@.message.role == "assistant")]'],
        )
        assert projected_messages == {
            "messages": [
                {
                    "index": 0,
                    "message": {"role": "user", "content": "first task"},
                }
            ],
            "view": {
                "kind": "live",
                "snapshot_id": None,
                "readonly": False,
            },
        }


def test_runtime_reads_selected_live_and_explicit_snapshot_without_mutation(
    tmp_path: Path,
) -> None:
    config = _write_config(tmp_path / "config.json")

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        first = runtime.run("before snapshot", agent_id="alpha")
        snapshot = runtime.application.create_session_snapshot(
            first.session_id,
            reason="test snapshot",
            metadata={"purpose": "read-view"},
        )
        runtime.run("live tail", session_id=first.session_id)
        runtime.application.select_session_snapshot(
            first.session_id,
            snapshot.snapshot_id,
        )

        inventory = runtime.list_snapshots(first.session_id)
        summary = runtime.get_session_summary(first.session_id)
        selected = runtime.list_messages(first.session_id)
        live = runtime.list_messages(first.session_id, source="live")
        explicit = runtime.list_messages(
            first.session_id,
            source="snapshot",
            snapshot_id=snapshot.snapshot_id,
        )
        live_history = runtime.history(first.session_id, source="live")
        explicit_message = runtime.get_message(
            first.session_id,
            -1,
            source="snapshot",
            snapshot_id=snapshot.snapshot_id,
        )

        assert summary["session_id"] == first.session_id
        assert isinstance(inventory, SessionSnapshotInventory)
        assert inventory.selected_snapshot_id == snapshot.snapshot_id
        assert inventory.snapshots[0].selected is True
        assert inventory.snapshots[0].metadata == {"purpose": "read-view"}
        assert inventory.snapshots[0].message_count == 2
        assert len(selected["messages"]) == 2
        assert selected["view"]["kind"] == "selected_snapshot"
        assert len(live["messages"]) == 4
        assert live["view"] == {
            "kind": "live",
            "snapshot_id": None,
            "readonly": False,
        }
        assert explicit["view"]["kind"] == "explicit_snapshot"
        assert live_history.view is not None
        assert isinstance(live_history.view, SessionReadView)
        assert live_history.view.kind == "live"
        assert explicit_message["index"] == 1
        assert explicit_message["view"]["kind"] == "explicit_snapshot"
        assert (
            runtime.application.get_selected_session_snapshot(first.session_id)
            == snapshot.snapshot_id
        )
        with pytest.raises(ValueError, match="snapshot_id is required"):
            runtime.history(first.session_id, source="snapshot")
        with pytest.raises(ValueError, match="valid only"):
            runtime.list_messages(
                first.session_id,
                source="live",
                snapshot_id=snapshot.snapshot_id,
            )


def test_same_session_rejection_does_not_append_losing_prompt(
    tmp_path: Path,
) -> None:
    config = _write_config(
        tmp_path / "config.json",
        delay_ms=100,
    )
    started = threading.Event()

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        _core, _base, session = runtime.application.create_session("alpha")

        def observe(progress: RunProgress) -> None:
            if progress.kind == "request_started":
                started.set()

        with ThreadPoolExecutor(max_workers=1) as executor:
            running = executor.submit(
                runtime.run,
                "winning prompt",
                session_id=session.session_id,
                on_progress=observe,
            )
            assert started.wait(timeout=2)
            with pytest.raises(SessionRequestAlreadyRunningError):
                runtime.run(
                    "losing prompt",
                    session_id=session.session_id,
                )
            assert running.result(timeout=5).status == "succeeded"

        stored = runtime.application.load_session_record(session.session_id)
        assert stored is not None
        assert "losing prompt" not in [message.content for message in stored.messages]


def test_timeout_returns_cancelled_result(tmp_path: Path) -> None:
    config = _write_config(
        tmp_path / "config.json",
        delay_ms=100,
    )

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        result = runtime.run(
            "slow task",
            agent_id="alpha",
            timeout=0.02,
        )

    assert result.status == "cancelled"
    assert result.error is not None
    assert result.error.category == "timeout"


def test_ephemeral_timeout_leaves_no_session(tmp_path: Path) -> None:
    config = _write_config(
        tmp_path / "config.json",
        delay_ms=100,
    )
    session_root = tmp_path / "sessions"

    with open_runtime(
        config_path=config,
        session_root=session_root,
    ) as runtime:
        result = runtime.run(
            "slow temporary task",
            agent_id="alpha",
            timeout=0.02,
            persistence="ephemeral",
        )

    assert result.status == "cancelled"
    assert result.error is not None
    assert result.error.category == "timeout"
    assert not list(session_root.glob("*.json"))


def test_caller_can_cancel_an_active_request(tmp_path: Path) -> None:
    config = _write_config(
        tmp_path / "config.json",
        delay_ms=100,
    )
    started = threading.Event()
    request_id: list[str] = []

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:

        def observe(progress: RunProgress) -> None:
            if progress.kind == "request_started":
                request_id.append(progress.request_id)
                started.set()

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(
                runtime.run,
                "cancel task",
                agent_id="alpha",
                on_progress=observe,
            )
            assert started.wait(timeout=2)
            runtime.cancel_request(request_id[0])
            result = future.result(timeout=5)

    assert result.status == "cancelled"
    assert result.error is None


def test_runtime_returns_structured_provider_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent / "fixtures"))
    config = _write_failure_config(tmp_path / "config.json")
    progress: list[RunProgress] = []

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        result = runtime.run(
            "fail",
            agent_id="failure-agent",
            on_progress=progress.append,
        )

    assert result.status == "failed"
    assert result.output_text == ""
    assert result.error is not None
    assert result.error.category == "request_failed"
    assert result.error.message == "deterministic provider failure"
    assert "request_failed" in [item.kind for item in progress]


def test_progress_normalization_omits_long_tool_output() -> None:
    long_output = "secret tool output " * 1000
    progress = normalize_run_progress(
        {
            "type": "tool_results",
            "session_id": "session",
            "request_id": "request",
            "messages": [
                {
                    "role": "tool",
                    "content": long_output,
                    "metadata": {
                        "tool_name": "shell",
                        "tool_call_id": "call",
                        "display": {
                            "single_line": "Command completed",
                            "content": long_output,
                        },
                    },
                }
            ],
        }
    )

    assert len(progress) == 1
    assert progress[0].message == "Tool completed: shell — Command completed"
    assert long_output not in repr(progress[0])
    assert len(progress[0].message) <= 240
    assert progress[0].message_index is None


def test_runtime_tool_progress_and_result_omit_persisted_long_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent / "fixtures"))
    config = _write_long_tool_config(tmp_path / "config.json")
    progress: list[RunProgress] = []

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        result = runtime.run(
            "use the deterministic tool",
            agent_id="tool-agent",
            on_progress=progress.append,
        )
        stored = runtime.application.load_session_record(result.session_id)
        history = runtime.history(result.session_id)

    assert result.status == "succeeded"
    assert result.output_text == "Long tool workflow completed"
    assert "long-result-" not in repr(result)
    assert [item.kind for item in progress].count("tool_started") == 1
    assert [item.kind for item in progress].count("tool_completed") == 1
    assistant_activity = [item for item in progress if item.kind == "assistant_message"]
    assert [item.message_index for item in assistant_activity] == [1, 3]
    assert assistant_activity[-1].message == "Long tool workflow completed"
    tool_call_activity = next(item for item in progress if item.kind == "tool_started")
    assert tool_call_activity.message_index == 1
    tool_activity = next(item for item in progress if item.kind == "tool_completed")
    assert tool_activity.message_index == 2
    assert tool_activity.content_truncated is True
    assert result.final_message_indices == (3,)
    assert [item.sequence for item in progress] == list(range(1, len(progress) + 1))
    assert "long-result-" not in repr(progress)
    assert "Generated deterministic long output" in repr(progress)
    assert stored is not None
    tool_messages = [message for message in stored.messages if message.role == "tool"]
    assert len(tool_messages) == 1
    assert len(tool_messages[0].content) > 20_000
    compact_tool = next(
        message for message in history.messages if message.role == "tool"
    )
    assert compact_tool.content == "Generated deterministic long output"
    assert compact_tool.content_truncated is True


def test_run_result_has_exact_and_bounded_serializations(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    prompt = "x" * 10_000

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        result = runtime.run(prompt, agent_id="alpha")

    exact = result.to_dict()
    compact = result.to_compact_dict()
    assert exact["output_text"] == result.output_text
    assert exact["final_messages"] == list(result.final_messages)
    assert compact["output_text_length"] == len(result.output_text)
    assert compact["output_text_truncated"] is True
    assert len(json.dumps(compact["output_text"])) <= 6_000
    assert "final_messages" not in compact
    assert compact["final_message_indices"] == list(result.final_message_indices)

    control_heavy = replace(result, output_text="\x00" * 10_000).to_compact_dict()
    assert len(json.dumps(control_heavy["output_text"])) <= 6_000
    assert control_heavy["output_text_truncated"] is True


def test_ephemeral_run_uses_tool_loop_without_persisting_tool_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent / "fixtures"))
    config = _write_long_tool_config(tmp_path / "config.json")
    session_root = tmp_path / "sessions"
    progress: list[RunProgress] = []

    with open_runtime(
        config_path=config,
        session_root=session_root,
    ) as runtime:
        result = runtime.run(
            "use the deterministic tool",
            agent_id="tool-agent",
            persistence="ephemeral",
            on_progress=progress.append,
        )

    assert result.status == "succeeded"
    assert result.output_text == "Long tool workflow completed"
    assert [item.kind for item in progress].count("tool_started") == 1
    assert [item.kind for item in progress].count("tool_completed") == 1
    assert not list(session_root.glob("*.json"))


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"agent_id": "alpha", "session_id": "session"},
    ],
)
def test_run_requires_exactly_one_agent_or_session(
    tmp_path: Path,
    kwargs: dict[str, Any],
) -> None:
    config = _write_config(tmp_path / "config.json")

    with open_runtime(
        config_path=config,
        session_root=tmp_path / "sessions",
    ) as runtime:
        with pytest.raises(ValueError, match="exactly one"):
            runtime.run("task", **kwargs)


def test_invalid_timeout_does_not_create_a_session(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "config.json")
    session_root = tmp_path / "sessions"

    with open_runtime(
        config_path=config,
        session_root=session_root,
    ) as runtime:
        with pytest.raises(ValueError, match="finite positive"):
            runtime.run("task", agent_id="alpha", timeout=0)
        assert runtime.application.list_session_summaries() == []
