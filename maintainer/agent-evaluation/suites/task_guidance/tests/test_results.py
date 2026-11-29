from __future__ import annotations

import json
from pathlib import Path

from ..results import consolidate_results, render_summary
from ..stages import STAGES


def _write_record(
    root: Path,
    name: str,
    value: dict[str, object],
    *,
    record: str = "task-guidance-producer.json",
    run_id: str | None = None,
) -> None:
    path = root / name / "records" / record
    if run_id is not None:
        path = root / name / "runs" / run_id / "records" / record
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def test_consolidation_separates_invalid_and_missing_records(
    tmp_path: Path,
) -> None:
    _write_record(
        tmp_path,
        "glm",
        {
            "scenario_id": "tg01-eleventy-archive-handoff",
            "producer": {"profile": "glm", "reasoning_effort": "max"},
            "run_attempt": "r1",
            "valid": True,
            "invalid_reasons": [],
            "task_files": {"tasks/demo.md": "# Demo\n"},
        },
    )
    _write_record(
        tmp_path,
        "gpt",
        {
            "scenario_id": "tg01-eleventy-archive-handoff",
            "producer": {"profile": "gpt", "reasoning_effort": "high"},
            "run_attempt": "r1",
            "valid": False,
            "invalid_reasons": ["provider errors: provider limit"],
            "task_files": {},
        },
    )

    from ..evaluation.matrix import fresh_agent_plan_cases, same_agent_plan_cases

    fresh_cases = fresh_agent_plan_cases()
    same_cases = same_agent_plan_cases()
    for case in (*fresh_cases, *same_cases):
        record: dict[str, object] = {
            "scenario_id": case.scenario_id,
            "producer": {
                "profile": case.agent,
                "reasoning_effort": case.effort,
            },
            "run_attempt": "r1",
            "valid": True,
            "invalid_reasons": [],
            "task_files": {"tasks/demo.md": "# Demo\n"},
        }
        if case.thinking != "default":
            record["thinking"] = case.thinking
        if case.source != "one-shot":
            record["source"] = case.source
            record["planning_variant"] = case.parent_variant
        _write_record(
            tmp_path,
            case.agent,
            record,
            record=(
                STAGES["fresh-agent-plan"].record
                if case.stage == "fresh-agent-plan"
                else STAGES["same-agent-plan"].record
            ),
            run_id=f"{case.id}",
        )

    value = consolidate_results(tmp_path, labels=["r1"])

    status = value["status"]["producers"]
    assert status["valid"] == 1
    assert status["invalid"] == 1
    assert status["present"] == 2
    assert value["producer_records"][0]["task_tree"]["implementation_task_count"] in {
        0,
        1,
    }
    # Per-subject handoff assessments: reference plans per variant and
    # cell, same-agent continuations and fresh-agent plans per source and
    # thinking cell, plus the designated control.
    from ..evaluation.matrix import handoff_assessment_cases

    assert value["status"]["handoff_semantics"]["expected"] == len(
        handoff_assessment_cases()
    )
    assert value["status"]["fresh_agent_plans"] == {
        "expected": len(fresh_cases),
        "invalid": 0,
        "missing": [],
        "present": len(fresh_cases),
        "valid": len(fresh_cases),
    }
    assert value["status"]["same_agent"] == {
        "expected": len(same_cases),
        "invalid": 0,
        "missing": [],
        "present": len(same_cases),
        "valid": len(same_cases),
    }
    assert value["status"]["negative_controls"]["expected"] == 1
    assert value["status"]["provider_blockers"]["present"] == 1
    assert "provider limit" in render_summary(value)
