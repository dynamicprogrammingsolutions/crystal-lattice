"""Tests for the prompt-cache statistics script (``scripts/cache_stats.py``)."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "plugins" / "openai_responses" / "scripts" / "cache_stats.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("cache_stats", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    src = str(SCRIPT.parents[1] / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    spec.loader.exec_module(module)
    return module


def _write_log(path: Path, sessions: Dict[str, List[Tuple[float, int, int]]]) -> None:
    """Write a debug log: session -> [(ts, input, cached), ...]."""

    with open(path, "w", encoding="utf-8") as handle:
        for session_id, requests in sessions.items():
            for index, (ts, input_tokens, cached) in enumerate(requests, start=1):
                debug_id = f"{session_id}-{index}"
                handle.write(
                    json.dumps(
                        {
                            "event": "request",
                            "ts": ts,
                            "debug_id": debug_id,
                            "session_id": session_id,
                            "model": "m",
                            "prefix": {
                                "kind": "first" if index == 1 else "append_only",
                                "tools_changed": False,
                                "params_changed": [],
                            },
                        }
                    )
                    + "\n"
                )
                handle.write(
                    json.dumps(
                        {
                            "event": "response",
                            "ts": ts + 1,
                            "debug_id": debug_id,
                            "usage": {
                                "input_tokens": input_tokens,
                                "cached_tokens_backend": cached,
                            },
                            "attempts": 1,
                        }
                    )
                    + "\n"
                )


DAY_1 = 1_700_000_000.0
DAY_2 = DAY_1 + 86_400

# a, ab, abc, abcd, abcde (100 tokens per letter) served as -, -, a, ab, -.
COLD_SHARDS: List[Tuple[float, int, int]] = [
    (DAY_1, 100, 0),
    (DAY_1 + 60, 200, 0),
    (DAY_2, 300, 100),
    (DAY_2 + 60, 400, 200),
    (DAY_2 + 120, 500, 0),
]
# A 100k prefix cached everywhere; one request adds 100 tokens that are then
# re-processed by four further requests.
SHARED_PREFIX: List[Tuple[float, int, int]] = [
    (DAY_1 + 10, 100_100, 100_000),
    (DAY_1 + 20, 100_100, 100_000),
    (DAY_1 + 30, 100_100, 100_000),
    (DAY_1 + 40, 100_100, 100_000),
    (DAY_1 + 50, 100_100, 100_000),
]


def _log(tmp_path: Path) -> Path:
    path = tmp_path / "requests.ndjson"
    _write_log(path, {"s1": COLD_SHARDS, "s2": SHARED_PREFIX})
    return path


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_build_entries_joins_requests_with_responses(tmp_path: Path) -> None:
    module = _load_module()

    entries = module.build_entries(_log(tmp_path))

    # Chronological across the interleaved sessions.
    assert [entry["debug_id"] for entry in entries] == [
        "s1-1",
        "s2-1",
        "s2-2",
        "s2-3",
        "s2-4",
        "s2-5",
        "s1-2",
        "s1-3",
        "s1-4",
        "s1-5",
    ]
    assert entries[1]["session_id"] == "s2"
    assert entries[1]["input_tokens"] == 100_100
    assert entries[1]["cached_tokens"] == 100_000
    assert entries[1]["prefix_kind"] == "first"


def test_accounting_reproduces_the_reference_patterns(tmp_path: Path) -> None:
    module = _load_module()

    rows = module.account(module.build_entries(_log(tmp_path)))
    by_id = {row["debug_id"]: row for row in rows}

    # -, -, a, ab, -: every miss re-processes the prefix an earlier request
    # sent. The third request comes a day later (beyond the 30-minute TTL),
    # so its whole uncached input is new input again.
    assert [by_id[f"s1-{i}"]["new_tokens"] for i in range(1, 6)] == [
        100,
        100,
        200,
        100,
        100,
    ]
    assert [by_id[f"s1-{i}"]["waste_tokens"] for i in range(1, 6)] == [
        0,
        100,
        0,
        100,
        400,
    ]
    # 100 new tokens processed five times -> 20 % efficiency.
    assert [by_id[f"s2-{i}"]["new_tokens"] for i in range(1, 6)] == [100, 0, 0, 0, 0]
    assert [by_id[f"s2-{i}"]["waste_tokens"] for i in range(2, 6)] == [100] * 4
    assert by_id["s2-3"]["cache_efficiency"] == 0.0


def test_main_writes_tables_and_reports(tmp_path: Path) -> None:
    module = _load_module()
    out_dir = tmp_path / "out"

    code = module.main(
        [
            "--log",
            str(_log(tmp_path)),
            "--out-dir",
            str(out_dir),
            "--time-zone",
            "utc",
            "--report",
            "openai",
        ]
    )

    assert code == 0
    requests = _read_csv(out_dir / "cache_requests.csv")
    assert len(requests) == 10
    assert set(requests[0]) == set(module.REQUEST_COLUMNS)
    sessions = _read_csv(out_dir / "cache_sessions.csv")
    by_key = {row["key"]: row for row in sessions}
    assert by_key["s1"]["new_tokens"] == "600"
    assert by_key["s1"]["waste_tokens"] == "600"
    assert by_key["s2"]["cache_efficiency"] == "0.2"
    assert by_key["s2"]["amplification"] == "5.0"
    models = _read_csv(out_dir / "cache_models.csv")
    assert [row["key"] for row in models] == ["m"]
    assert models[0]["requests"] == "10"
    stats = (out_dir / "cache_stats.md").read_text(encoding="utf-8")
    assert "| all | 10 |" in stats
    assert "| s2 | 5 | 500,500 | 500,000 | 100 | 500 | 400 | 20% |" in stats
    assert "| all | 10 | 502,000 | 500,300 | 700 | 1,700 | 1,000 | 41% |" in stats
    # Only the six values (three raw, three derived) appear in the tables.
    assert "amplification" not in stats
    assert "waste cost" not in stats
    assert "cached %" not in stats
    assert "## Details" in stats
    # Prefix evidence: two first requests, everything else append-only and stable.
    assert "append_only 8" in stats
    assert "unchanged tools, instructions and parameters: 8" in stats
    report = (out_dir / "openai_prompt_cache_report.md").read_text(encoding="utf-8")
    assert report.startswith("# Prompt cache misses")
    assert (
        "Across 10 requests with 502,000 input tokens, the backend served 500,300 "
        "tokens from the prompt cache. The requests added 700 tokens of new input, "
        "yet 1,700 tokens were processed without the cache; 1,000 of those" in report
    )
    # The simplified example explains 100 % efficiency and the TTL rule; the
    # exact definitions follow under Details; there is no per-session table.
    assert "nothing is processed twice and the efficiency is 100 %" in report
    assert "efficiency drops to 106k / 206k ≈ 52 %" in report
    assert "more than 30 minutes after the previous one" in report
    assert "## Details" in report
    assert "`waste = input − new − cached`" in report
    assert "## Per session" not in report
    assert "## Ask" in report


def test_reporting_window_keeps_the_session_baseline(tmp_path: Path) -> None:
    module = _load_module()
    out_dir = tmp_path / "out"
    import datetime as dt

    day_2 = dt.datetime.fromtimestamp(DAY_2, tz=dt.timezone.utc).date()

    code = module.main(
        [
            "--log",
            str(_log(tmp_path)),
            "--out-dir",
            str(out_dir),
            "--time-zone",
            "utc",
            "--since",
            day_2.isoformat(),
        ]
    )

    assert code == 0
    requests = _read_csv(out_dir / "cache_requests.csv")
    assert [row["debug_id"] for row in requests] == ["s1-3", "s1-4", "s1-5"]
    # The day-2 request comes a day after its baseline (beyond the TTL): its
    # whole uncached input is new input again, the next one re-compares.
    assert requests[0]["waste_tokens"] == "0"
    assert requests[0]["new_tokens"] == "200"
    assert requests[1]["waste_tokens"] == "100"


def test_ttl_rule_counts_input_after_a_long_pause_as_cache_write(
    tmp_path: Path,
) -> None:
    module = _load_module()
    path = tmp_path / "requests.ndjson"
    # 100k, then 103k two minutes later (waste), then 106k after a 45-minute
    # pause (new input again), then 109k one minute after that (waste again).
    _write_log(
        path,
        {
            "s1": [
                (DAY_1, 100_000, 0),
                (DAY_1 + 120, 103_000, 3_712),
                (DAY_1 + 120 + 45 * 60, 106_000, 3_712),
                (DAY_1 + 120 + 45 * 60 + 60, 109_000, 3_712),
            ]
        },
    )
    entries = module.build_entries(path)

    rows = module.account(entries, ttl_minutes=30)
    assert [row["waste_tokens"] for row in rows] == [
        0,
        100_000 - 3_712,
        0,
        106_000 - 3_712,
    ]
    assert rows[2]["new_tokens"] == 106_000 - 3_712

    rows = module.account(entries, ttl_minutes=None)
    assert rows[2]["waste_tokens"] == 103_000 - 3_712

    out_dir = tmp_path / "out"
    assert (
        module.main(
            ["--log", str(path), "--out-dir", str(out_dir), "--time-zone", "utc"]
        )
        == 0
    )
    stats = (out_dir / "cache_stats.md").read_text(encoding="utf-8")
    assert "cache TTL assumed for the estimated cache write: 30 minutes" in stats
    assert "| all | 4 | 418,000 | 11,136 | 208,288 | 406,864 | 198,576 | 51% |" in stats


def test_records_without_backend_usage_are_skipped(tmp_path: Path) -> None:
    module = _load_module()
    path = tmp_path / "requests.ndjson"
    _write_log(path, {"s1": COLD_SHARDS})
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "event": "request",
                    "ts": DAY_2 + 200,
                    "debug_id": "s1-6",
                    "session_id": "s1",
                    "model": "m",
                    "prefix": {"kind": "append_only"},
                }
            )
            + "\n"
        )
        handle.write(
            json.dumps(
                {
                    "event": "response",
                    "ts": DAY_2 + 201,
                    "debug_id": "s1-6",
                    "usage": {},
                }
            )
            + "\n"
        )

    entries: List[Dict[str, Any]] = module.build_entries(path)

    assert [entry["debug_id"] for entry in entries] == [f"s1-{i}" for i in range(1, 6)]
