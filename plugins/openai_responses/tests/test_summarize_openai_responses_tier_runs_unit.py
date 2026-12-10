from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List


def _load_module():
    root = Path(__file__).resolve().parents[3]
    path = (
        root
        / "plugins"
        / "openai_responses"
        / "benchmark"
        / "summarize_openai_responses_tier_runs.py"
    )
    spec = importlib.util.spec_from_file_location(
        "summarize_openai_responses_tier_runs", path
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _run(
    case_name: str, durations: List[float], *, status: str = "ok"
) -> Dict[str, Any]:
    records = [
        {
            "model": "gpt-6.2-sol",
            "case_name": case_name,
            "status": status,
            **({"duration_seconds": duration} if status == "ok" else {}),
        }
        for duration in durations
    ]
    return records


def test_speedup_check_passes_when_higher_tiers_are_fast_enough() -> None:
    module = _load_module()

    runs = [
        *_run("chatgpt-default", [10.0, 10.0]),
        *_run("chatgpt-priority", [8.0, 8.0]),
        *_run("chatgpt-ultrafast", [4.0, 4.0]),
    ]

    lines = module._speedup_check_lines(
        runs, model="gpt-6.2-sol", min_speedup=0.20, profiles=None
    )

    assert any(
        line.endswith("\tPASS")
        for line in lines
        if "default -> chatgpt-priority" in line
    )
    assert any(
        line.endswith("\tPASS")
        for line in lines
        if "priority -> chatgpt-ultrafast" in line
    )
    assert lines[-1] == "tier speedup check: OK"


def test_speedup_check_fails_when_higher_tier_is_too_slow() -> None:
    module = _load_module()

    runs = [
        *_run("chatgpt-default", [10.0, 10.0]),
        # Only 5% faster than default: below the 20% threshold.
        *_run("chatgpt-priority", [9.5, 9.5]),
    ]

    lines = module._speedup_check_lines(
        runs, model="gpt-6.2-sol", min_speedup=0.20, profiles=None
    )

    assert "tier speedup check: FAIL" in lines
    assert any("only 5% faster" in line for line in lines)


def test_speedup_check_reports_rejected_tier_without_failing() -> None:
    module = _load_module()

    runs = [
        *_run("chatgpt-default", [10.0, 10.0]),
        *_run("chatgpt-priority", [8.0, 8.0]),
        # Every ultrafast run errored (for example a 400 unsupported tier).
        *_run("chatgpt-ultrafast", [0.0], status="error"),
    ]

    lines = module._speedup_check_lines(
        runs, model="gpt-6.2-sol", min_speedup=0.20, profiles=None
    )

    assert any("chatgpt-ultrafast rejected/unavailable" in line for line in lines)
    assert "tier speedup check: FAIL" not in lines
