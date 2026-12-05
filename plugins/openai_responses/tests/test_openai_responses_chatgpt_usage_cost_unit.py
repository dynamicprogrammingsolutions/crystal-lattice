"""Unit tests for the ChatGPT usage cost reconstruction helpers and their CLI wrappers."""

from __future__ import annotations

import csv
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from openai_responses_plugins import chatgpt_usage_cost as cost

UTC = dt.timezone.utc
TZ = dt.timezone(dt.timedelta(hours=1))

SNAPSHOT: Dict[str, Any] = {
    "version": 2,
    "models": {
        "m1": {
            "model": "m1",
            "pricing": {
                "input_per_1m": 4.0,
                "cached_input_per_1m": 0.4,
                "cache_write_per_1m": 5.0,
                "output_per_1m": 20.0,
            },
            "service_tiers": {
                "standard": {
                    "input_per_1m": 4.0,
                    "cached_input_per_1m": 0.4,
                    "cache_write_per_1m": 5.0,
                    "output_per_1m": 20.0,
                },
                "fast": {
                    "input_per_1m": 8.0,
                    "cached_input_per_1m": 0.8,
                    "cache_write_per_1m": 10.0,
                    "output_per_1m": 40.0,
                },
            },
        },
        "m2": {
            "model": "m2",
            "pricing": {
                "input_per_1m": 2.0,
                "cached_input_per_1m": 0.2,
                "cache_write_per_1m": 2.5,
                "output_per_1m": 10.0,
            },
            "service_tiers": {
                "standard": {
                    "input_per_1m": 2.0,
                    "cached_input_per_1m": 0.2,
                    "cache_write_per_1m": 2.5,
                    "output_per_1m": 10.0,
                },
            },
        },
    },
}


def _ts(
    minutes: float, base: dt.datetime = dt.datetime(2026, 10, 1, 10, 0, tzinfo=UTC)
) -> str:
    return (base + dt.timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def _record(
    minutes: float,
    *,
    session: str = "s1",
    input_tokens: int = 100_000,
    output_tokens: int = 1_000,
    est_cached: Optional[int] = 0,
    used_percent: Optional[float] = None,
    window: Optional[int] = 10080,
    resets_at: Optional[int] = 1_800_000_000,
    secondary_percent: Optional[float] = None,
    # ``None`` omits ``usage.input_tokens_details`` entirely, like the oldest
    # journal records that predate backend cache reporting.
    reported_cached: Optional[int] = 0,
) -> Dict[str, Any]:
    primary: Dict[str, Any] = {"used_percent": used_percent, "window_minutes": window}
    if resets_at is not None:
        primary["resets_at"] = resets_at
    secondary: Dict[str, Any] = {
        "used_percent": secondary_percent or 0.0,
        "window_minutes": 10080 if secondary_percent is not None else 0,
    }
    usage: Dict[str, Any] = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }
    if reported_cached is not None:
        usage["input_tokens_details"] = {
            "cached_tokens": reported_cached,
            "cache_write_tokens": 0,
        }
    return {
        "type": "request_usage",
        "timestamp": _ts(minutes),
        "response_id": f"resp_{minutes}",
        "model": "m1",
        "session_id": session,
        "service_tier": "default",
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cached_tokens": est_cached,
        "estimated_cached_tokens": est_cached,
        "estimated_cost": 0.0,
        "usage": usage,
        "rate_limits": {
            "plan_type": "pro",
            "snapshots": [
                {
                    "limit_id": "codex",
                    "primary": primary,
                    "secondary": secondary,
                }
            ],
        },
    }


def _rows(records: List[Dict[str, Any]], **kwargs: Any) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"tz": TZ, "cache_gap_minutes": 10}
    params.update(kwargs)
    return cost.build_request_rows(records, SNAPSHOT, **params)


# --------------------------------------------------------------------------- #
# Correction model
# --------------------------------------------------------------------------- #


def test_gap_rule_and_cache_write_model_split_input_buckets() -> None:
    # Records without backend cache details fall back to the journal-time
    # estimate, guarded by the gap rule.
    rows = _rows(
        [
            _record(0, est_cached=0, used_percent=10, reported_cached=None),
            _record(
                5,
                input_tokens=120_000,
                est_cached=100_000,
                used_percent=11,
                reported_cached=None,
            ),
            _record(
                40,
                input_tokens=120_000,
                est_cached=100_000,
                used_percent=12,
                reported_cached=None,
            ),
        ]
    )

    first, second, third = rows
    # First request of a session: nothing cached, everything modeled as a cache write.
    assert (
        first["cached_tokens_corrected"],
        first["cache_write_tokens_modeled"],
        first["ordinary_input_tokens"],
    ) == (0, 100_000, 0)
    assert first["cost_total"] == pytest.approx(
        100_000 * 5.0 / 1e6 + 1_000 * 20.0 / 1e6
    )
    assert first["cache_gap_rule_applied"] is False
    assert first["cached_tokens_source"] == "estimated"
    # Five minutes later: estimate kept, only the non-cached remainder is a write.
    assert (
        second["cached_tokens_corrected"],
        second["cache_write_tokens_modeled"],
        second["ordinary_input_tokens"],
    ) == (100_000, 20_000, 0)
    assert second["cost_cached"] == pytest.approx(100_000 * 0.4 / 1e6)
    assert second["cost_cache_write"] == pytest.approx(20_000 * 5.0 / 1e6)
    assert second["cache_gap_minutes"] == pytest.approx(5.0)
    # Forty minutes later: cache expired, zero cached tokens.
    assert (
        third["cached_tokens_corrected"],
        third["cache_write_tokens_modeled"],
        third["cache_gap_rule_applied"],
    ) == (0, 120_000, True)
    # The no-model variant keeps the reported (zero) cache writes as ordinary input.
    assert third["cost_total_without_cache_write_model"] == pytest.approx(
        120_000 * 4.0 / 1e6 + 1_000 * 20.0 / 1e6
    )
    assert third["cost_total"] > third["cost_total_without_cache_write_model"]


def test_backend_reported_cached_tokens_override_estimate_and_gap_rule() -> None:
    rows = _rows(
        [
            _record(0, est_cached=0, used_percent=10),
            # The estimate assumes the whole previous prompt was cached; the
            # backend only served part of it.
            _record(
                5, input_tokens=120_000, est_cached=100_000, reported_cached=38_000
            ),
            # A gap longer than ``cache_gap_minutes`` does not expire a hit the
            # backend actually reported.
            _record(
                40,
                input_tokens=150_000,
                est_cached=100_000,
                reported_cached=90_000,
            ),
        ]
    )

    first, second, third = rows
    assert first["cached_tokens_source"] == "backend"
    assert first["cached_tokens_corrected"] == 0
    assert (
        second["cached_tokens_source"],
        second["cached_tokens_corrected"],
        second["cache_write_tokens_modeled"],
        second["ordinary_input_tokens"],
    ) == ("backend", 38_000, 82_000, 0)
    assert second["cost_cached"] == pytest.approx(38_000 * 0.4 / 1e6)
    assert second["cost_cache_write"] == pytest.approx(82_000 * 5.0 / 1e6)
    assert (
        third["cached_tokens_source"],
        third["cache_gap_minutes"] > 10,
        third["cache_gap_rule_applied"],
        third["cached_tokens_corrected"],
        third["cache_write_tokens_modeled"],
    ) == ("backend", True, False, 90_000, 60_000)


def test_record_without_backend_details_or_estimate_reports_none_source() -> None:
    rows = _rows(
        [_record(0, input_tokens=100_000, est_cached=None, reported_cached=None)]
    )
    assert rows[0]["cached_tokens_source"] == "none"
    assert rows[0]["cached_tokens_corrected"] == 0
    assert rows[0]["cached_tokens_backend_reported"] == 0
    assert rows[0]["cache_write_tokens_modeled"] == 100_000


def test_small_requests_stay_ordinary_input_and_sessions_are_independent() -> None:
    rows = _rows(
        [
            _record(0, session="a", input_tokens=500, used_percent=10),
            _record(
                1,
                session="b",
                input_tokens=50_000,
                est_cached=50_000,
                used_percent=10,
                reported_cached=None,
            ),
        ]
    )
    assert (
        rows[0]["cache_write_tokens_modeled"],
        rows[0]["ordinary_input_tokens"],
    ) == (0, 500)
    # A different session has no previous request: no gap, estimate kept.
    assert rows[1]["cache_gap_minutes"] is None
    assert rows[1]["cached_tokens_corrected"] == 50_000


def test_request_rows_apply_the_cache_ttl_rule() -> None:
    rows = _rows(
        [
            _record(0, input_tokens=100_000, reported_cached=0),
            _record(1, input_tokens=103_000, reported_cached=3_712),
            _record(32, input_tokens=106_000, reported_cached=3_712),
            _record(33, input_tokens=109_000, reported_cached=3_712),
        ]
    )

    assert rows[1]["waste_tokens"] == 100_000 - 3_712
    # 31 minutes after the previous request: the uncached input is new again.
    assert rows[2]["waste_tokens"] == 0
    assert rows[2]["new_tokens"] == 106_000 - 3_712
    assert rows[3]["waste_tokens"] == 106_000 - 3_712

    # The gap correction (10 minutes) is independent of the TTL rule; with the
    # rule disabled the 30-minute gap stays waste.
    rows = _rows(
        [
            _record(0, input_tokens=100_000, reported_cached=0),
            _record(32, input_tokens=106_000, reported_cached=3_712),
        ],
        cache_ttl_minutes=None,
    )
    assert rows[1]["waste_tokens"] == 100_000 - 3_712


def test_request_rows_carry_cache_accounting_and_tables() -> None:
    rows = _rows(
        [
            _record(0, input_tokens=100_000, reported_cached=0),
            _record(1, input_tokens=103_000, reported_cached=3_712),
            _record(2, input_tokens=106_000, reported_cached=3_712),
            _record(0.5, session="s2", input_tokens=50_000, reported_cached=0),
        ]
    )
    by_id = {row["response_id"]: row for row in rows}

    first = by_id["resp_0"]
    assert first["uncached_tokens"] == 100_000
    assert first["new_tokens"] == 100_000
    assert first["waste_tokens"] == 0
    assert "cacheable_tokens" not in first
    assert first["cache_efficiency"] == 1.0

    second = by_id["resp_1"]
    assert second["uncached_tokens"] == 103_000 - 3_712
    assert second["new_tokens"] == 3_000
    assert second["waste_tokens"] == 100_000 - 3_712
    assert second["cache_efficiency"] == 3_000 / (103_000 - 3_712)
    # The interleaved session never serves as a baseline.
    assert by_id["resp_0.5"]["waste_tokens"] == 0

    tables = cost.cache_tables(rows, TZ, cached_field="cached_tokens_corrected")
    session = {entry["key"]: entry for entry in tables["by_session"]}["s1"]
    assert session["requests"] == 3
    assert session["input_tokens"] == 309_000
    assert session["cached_tokens"] == 7_424
    assert session["new_tokens"] == 106_000
    assert session["waste_tokens"] == (100_000 - 3_712) + (103_000 - 3_712)
    assert session["cache_efficiency"] == 106_000 / (309_000 - 7_424)
    # Waste priced at input (4.0) instead of cached (0.4) per 1M tokens.
    assert session["waste_cost"] == pytest.approx(session["waste_tokens"] * 3.6 / 1e6)
    assert [entry["key"] for entry in tables["by_model"]] == ["m1"]
    assert [entry["key"] for entry in tables["by_day"]] == ["2026-10-01"]

    for field in cost.ACCOUNTING_FIELDS:
        assert field in cost.REQUEST_CSV_COLUMNS
    assert cost.waste_cost(
        {
            "waste_tokens": 1_000_000,
            "price_input_per_1m": 4.0,
            "price_cached_per_1m": 0.4,
        }
    ) == pytest.approx(3.6)
    assert cost.waste_cost({"waste_tokens": None, "price_input_per_1m": 4.0}) == 0.0


def test_cache_write_model_none_keeps_reported_counter_only() -> None:
    rows = _rows([_record(0, input_tokens=100_000)], cache_write_model="none")
    assert (
        rows[0]["cache_write_tokens_modeled"],
        rows[0]["ordinary_input_tokens"],
    ) == (0, 100_000)


def test_service_tier_selects_fast_prices() -> None:
    rows = _rows(
        [_record(0, input_tokens=1_000_000, output_tokens=0)], service_tier="priority"
    )
    assert rows[0]["price_input_per_1m"] == 8.0
    # Everything is a modeled cache write here, priced at the fast cache-write rate.
    assert rows[0]["price_cache_write_per_1m"] == 10.0
    assert rows[0]["cost_cache_write"] == pytest.approx(10.0)


def test_unknown_model_or_model_name_raises() -> None:
    record = _record(0)
    record["model"] = "unknown-model"
    with pytest.raises(RuntimeError):
        _rows([record])
    with pytest.raises(ValueError):
        _rows([_record(0)], cache_write_model="bogus")


# --------------------------------------------------------------------------- #
# Percent levels and drop attribution
# --------------------------------------------------------------------------- #


def test_level_tracker_jitter_is_ignored_and_resets_are_detected() -> None:
    tracker = cost._LevelTracker(10)
    window = lambda pct, resets_at=1_800_000_000, minutes=10080: {  # noqa: E731
        "used_percent": pct,
        "window_minutes": minutes,
        "resets_at": resets_at,
    }
    assert tracker.observe(window(10)) == (10, 10, False)
    assert tracker.observe(window(11)) == (10, 11, False)
    assert tracker.observe(window(10)) == (11, 11, False)  # concurrency dip
    assert tracker.observe(window(12)) == (11, 12, False)
    assert tracker.observe(window(0, resets_at=1_800_000_000 + 7 * 86400)) == (
        12,
        0,
        True,
    )
    assert tracker.observe(window(1)) == (0, 1, False)
    # Window identity change (weekly -> 5h) is a reset even for a small drop.
    assert tracker.observe(window(1, resets_at=1_800_000_000 + 3600, minutes=300)) == (
        1,
        1,
        True,
    )


def test_window_minutes_zero_readings_are_ignored() -> None:
    rows = _rows(
        [
            _record(0, used_percent=50),
            _record(1, used_percent=0, window=0, resets_at=None),
            _record(2, used_percent=51),
        ]
    )
    assert [r["used_percent_reading"] for r in rows] == ["50", "", "51"]
    assert [r["level_after"] for r in rows] == ["50", "50", "51"]
    assert [r["window_reset"] for r in rows] == [False, False, False]


def test_attribution_assigns_buckets_excludes_credit_rows_and_expands_points() -> None:
    rows = _rows(
        [
            _record(0, used_percent=10),
            _record(1, used_percent=11),  # event 10->11: rows 0,1
            _record(2, used_percent=11),  # trailing in bucket
            _record(3, used_percent=13),  # event 11->13 (2 points): rows 2,3
            _record(4, used_percent=99),  # event 13->99 (86 points): row 4
            _record(5, used_percent=100),  # event 99->100: row 5
            _record(6, used_percent=100),  # plateau -> excluded (level before is 100)
            _record(7, used_percent=100),  # plateau -> excluded
            _record(
                8, used_percent=0, resets_at=1_800_000_000 + 7 * 86400
            ),  # reset row starts a new bucket
            _record(9, used_percent=1),  # event 0->1: rows 8,9
            _record(10, used_percent=1),  # trailing
        ]
    )
    events, unassigned = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)

    assert [e["event_id"] for e in events] == [
        "ev00000",
        "ev00001",
        "ev00002",
        "ev00003",
        "ev00004",
    ]
    assert [(e["from_level"], e["to_level"], e["points"]) for e in events] == [
        (10, 11, 1),
        (11, 13, 2),
        (13, 99, 86),
        (99, 100, 1),
        (0, 1, 1),
    ]
    assert [r["event_id"] for r in rows[:6]] == [
        "ev00000",
        "ev00000",
        "ev00001",
        "ev00001",
        "ev00002",
        "ev00003",
    ]
    assert [r["excluded_at_zero_remaining"] for r in rows] == [False] * 6 + [
        True,
        True,
    ] + [False] * 3
    assert rows[8]["event_id"] == "ev00004" and rows[9]["event_id"] == "ev00004"
    assert unassigned == [6, 7, 10]
    assert [e["event_kind"] for e in events] == [
        "normal",
        "multi_point_jump",
        "multi_point_jump",
        "normal",
        "normal",
    ]

    points = cost.expand_points(events)
    assert len(points) == 91
    assert [(p["from_level"], p["to_level"], p["event_id"]) for p in points[:4]] == [
        (10, 11, "ev00000"),
        (11, 12, "ev00001"),
        (12, 13, "ev00001"),
        (13, 14, "ev00002"),
    ]
    assert points[-1]["event_id"] == "ev00004"
    two_point_cost = rows[2]["cost_total"] + rows[3]["cost_total"]
    assert points[1]["cost_share"] == pytest.approx(two_point_cost / 2)


def test_credit_funded_events_do_not_count_toward_points() -> None:
    rows = _rows(
        [
            _record(0, used_percent=100, secondary_percent=100),
            _record(
                1,
                used_percent=0,
                window=300,
                resets_at=1_800_000_000 + 300,
                secondary_percent=100,
            ),
            _record(
                2,
                used_percent=1,
                window=300,
                resets_at=1_800_000_000 + 300,
                secondary_percent=100,
            ),
            _record(
                3,
                used_percent=2,
                window=300,
                resets_at=1_800_000_000 + 300,
                secondary_percent=100,
            ),
        ]
    )
    events, unassigned = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)
    # The weekly window is exhausted for the whole slice, so every request is credit-funded.
    assert [r["excluded_at_zero_remaining"] for r in rows] == [True, True, True, True]
    assert unassigned == [0]
    assert [
        (e["event_kind"], e["requests_assigned"], e["requests_excluded"])
        for e in events
    ] == [
        ("credit_funded", 0, 2),
        ("credit_funded", 0, 1),
    ]

    summary = cost.summarize_period(
        "p",
        rows,
        events,
        unassigned,
        rows[0]["timestamp"],
        rows[-1]["timestamp"] + dt.timedelta(seconds=1),
        TZ,
    )
    assert (
        summary["points_total"] == 2
        and summary["points_counted"] == 0
        and summary["points_credit_funded"] == 2
    )
    assert summary["cost_assigned"] == 0.0 and summary[
        "cost_excluded"
    ] == pytest.approx(sum(r["cost_total"] for r in rows))


def test_summarize_period_computes_assigned_cost_per_point() -> None:
    rows = _rows(
        [
            _record(0, used_percent=10),
            _record(1, used_percent=12),
            _record(2, used_percent=12),
        ]
    )
    events, unassigned = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)
    summary = cost.summarize_period(
        "p",
        rows,
        events,
        unassigned,
        rows[0]["timestamp"],
        rows[-1]["timestamp"] + dt.timedelta(seconds=1),
        TZ,
    )
    assigned = rows[0]["cost_total"] + rows[1]["cost_total"]
    assert summary["points_counted"] == 2
    assert summary["cost_assigned"] == pytest.approx(assigned)
    assert summary["cost_per_point"] == pytest.approx(assigned / 2)
    assert summary["requests_per_point"] == pytest.approx(1.0)
    assert summary["cost_unassigned_trailing"] == pytest.approx(rows[2]["cost_total"])
    assert summary["median_event_cost_per_point"] == pytest.approx(assigned / 2)
    assert set(summary["_by_model"]) == {"m1"}


def test_model_point_table_filters_by_purity() -> None:
    rows = _rows([_record(0, used_percent=10), _record(1, used_percent=11)])
    events, _ = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)
    table = cost.model_point_table(events, purity=0.8)
    assert [t["model"] for t in table] == ["m1"]
    assert table[0]["cost_per_point"] == pytest.approx(
        rows[0]["cost_total"] + rows[1]["cost_total"]
    )


def test_events_list_models_and_average_context() -> None:
    cheaper = _record(
        1, session="other", input_tokens=40_000, est_cached=40_000, used_percent=10
    )
    cheaper["model"] = "m2"
    rows = _rows(
        [
            _record(0, input_tokens=100_000, used_percent=10),  # m1, first in bucket
            cheaper,  # m2, same level (no event yet)
            _record(
                2, input_tokens=200_000, used_percent=12
            ),  # m1 triggers a 2-point event
        ]
    )
    events, _ = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)
    (event,) = events
    # Dominant (highest assigned cost) first, then the rest; average context over assigned requests.
    assert event["dominant_model"] == "m1" and event["models"] == "m1, m2"
    assert event["avg_context_tokens"] == pytest.approx(
        (100_000 + 40_000 + 200_000) / 3
    )
    points = cost.expand_points(events)
    assert [p["models"] for p in points] == ["m1, m2", "m1, m2"]
    assert points[0]["avg_context_tokens"] == pytest.approx(event["avg_context_tokens"])

    plateau = _rows([_record(0, used_percent=100), _record(1, used_percent=100)])
    plateau_events, _ = cost.attribute_percent_drops(plateau)
    assert (
        cost.finalize_events(plateau_events, plateau) == []
    )  # no event at a flat 100%


# --------------------------------------------------------------------------- #
# Period boundaries and CSV round trips
# --------------------------------------------------------------------------- #


def test_parse_boundary_variants() -> None:
    start = dt.datetime(2026, 9, 19, 16, 0, tzinfo=UTC)
    end = dt.datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    kw = {"journal_start": start, "journal_end": end, "now": end}

    assert cost.parse_boundary("start", TZ, **kw) == start
    assert cost.parse_boundary("end", TZ, **kw) == end
    assert cost.parse_boundary("end-24h", TZ, **kw) == end - dt.timedelta(hours=24)
    assert cost.parse_boundary("end-1.5d", TZ, **kw) == end - dt.timedelta(hours=36)
    assert cost.parse_boundary("2026-10-24", TZ, **kw) == dt.datetime(
        2026, 10, 24, tzinfo=TZ
    )
    assert cost.parse_boundary("2026-10-24 00:00", TZ, **kw) == dt.datetime(
        2026, 10, 24, tzinfo=TZ
    )
    assert cost.parse_boundary("2026-09-24T14:18:44+02:00", TZ, **kw) == dt.datetime(
        2026, 9, 24, 12, 18, 44, tzinfo=UTC
    )
    with pytest.raises(ValueError):
        cost.parse_boundary("end-x", TZ, **kw)
    with pytest.raises(ValueError):
        cost.parse_boundary("whenever", TZ, **kw)


def test_request_csv_round_trip_preserves_typed_values(tmp_path: Path) -> None:
    rows = _rows(
        [
            _record(0, used_percent=10),
            _record(
                60,
                input_tokens=120_000,
                est_cached=100_000,
                used_percent=11,
                reported_cached=None,
            ),
        ]
    )
    cost.attribute_percent_drops(rows)
    target = tmp_path / "rows.csv"
    cost.write_csv(target, cost.REQUEST_CSV_COLUMNS, rows)

    loaded = cost.rows_from_csv(target)
    assert len(loaded) == 2
    assert loaded[0]["timestamp"] == rows[0]["timestamp"]
    assert loaded[0]["cached_tokens_source"] == "backend"
    assert loaded[1]["cached_tokens_source"] == "estimated"
    assert loaded[1]["cache_gap_rule_applied"] is True
    assert loaded[1]["cached_tokens_corrected"] == 0
    assert loaded[1]["cost_total"] == pytest.approx(rows[1]["cost_total"])
    assert loaded[0]["excluded_at_zero_remaining"] is False
    assert loaded[0]["level_after"] == 10.0
    # Event attribution is recomputed from the CSV rows alone.
    events, _ = cost.attribute_percent_drops(loaded)
    assert [(e["from_level"], e["to_level"]) for e in events] == [(10, 11)]


def test_write_summary_csv_upserts_by_period(tmp_path: Path) -> None:
    rows = _rows([_record(0, used_percent=10), _record(1, used_percent=11)])
    events, unassigned = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)
    summary = cost.summarize_period(
        "p", rows, events, unassigned, rows[0]["timestamp"], rows[-1]["timestamp"], TZ
    )
    cost.write_summary_csv(tmp_path / "summary.csv", {**summary, "cost_assigned": 1.0})
    cost.write_summary_csv(tmp_path / "summary.csv", {**summary, "cost_assigned": 2.0})
    with (tmp_path / "summary.csv").open(newline="") as handle:
        data = list(csv.DictReader(handle))
    assert [row["period"] for row in data] == ["p"]
    assert data[0]["cost_assigned"] == "2.0"


# --------------------------------------------------------------------------- #
# CLI wrappers
# --------------------------------------------------------------------------- #


def _load_script(name: str):
    root = Path(__file__).resolve().parents[3]
    path = root / "plugins" / "openai_responses" / "scripts" / name
    spec = importlib.util.spec_from_file_location(name[:-3], path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_journal(path: Path, records: List[Dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")


def test_reconstruct_and_report_scripts_produce_period_outputs(tmp_path: Path) -> None:
    journal = tmp_path / "journal.ndjson"
    _write_journal(
        journal,
        [
            _record(0, used_percent=10),
            _record(1, used_percent=11),
            _record(2, used_percent=11),
            {
                "type": "rate_limit_snapshot",
                "timestamp": _ts(3),
                "source": "x",
                "snapshots": [],
            },
            _record(1440, used_percent=0, resets_at=1_800_000_000 + 7 * 86400),
            _record(1441, used_percent=1, resets_at=1_800_000_000 + 7 * 86400),
        ],
    )
    snapshot = tmp_path / "pricing.json"
    snapshot.write_text(json.dumps(SNAPSHOT), encoding="utf-8")
    reconstruct = _load_script("reconstruct_chatgpt_api_equivalent_usage.py")
    report = _load_script("report_chatgpt_usage_per_percent.py")

    out_dir = tmp_path / "out"
    code = reconstruct.main(
        [
            "--journal",
            str(journal),
            "--pricing-snapshot",
            str(snapshot),
            "--out-dir",
            str(out_dir),
            "--time-zone",
            "UTC",
            "--period",
            "day1=2026-10-01=2026-10-02",
            "--period",
            "last24h=end-24h=end",
            "--quiet",
        ]
    )
    assert code == 0
    assert (out_dir / "requests_all.csv").exists()
    assert (out_dir / "day1.requests.csv").exists()
    with (out_dir / "day1.requests.csv").open(newline="") as handle:
        day1 = list(csv.DictReader(handle))
    assert [row["event_id"] for row in day1] == ["ev00000", "ev00000", ""]
    assert all(row["plan_type"] == "pro" for row in day1)

    # Each period also gets the prompt-cache accounting: the first request of
    # the session is new input, the two re-sent requests are waste.
    with (out_dir / "day1.cache_models.csv").open(newline="") as handle:
        cache_models = list(csv.DictReader(handle))
    assert [(row["key"], row["requests"]) for row in cache_models] == [("m1", "3")]
    assert cache_models[0]["new_tokens"] == "100000"
    assert cache_models[0]["waste_tokens"] == "200000"
    assert (out_dir / "day1.cache_sessions.csv").exists()
    assert (out_dir / "day1.cache_days.csv").exists()
    assert (out_dir / "day1.cache_totals.csv").exists()
    stats = (out_dir / "day1.cache_stats.md").read_text(encoding="utf-8")
    assert stats.startswith(
        "# Prompt-cache accounting — 2026-10-01 00:00 .. 2026-10-02 00:00"
    )
    assert "| all | 3 | 300,000 | 0 | 100,000 | 300,000 | 200,000 | 33% |" in stats
    assert "## Data basis" in stats
    assert "prefix stability is not verified by content" in stats
    assert "cache TTL assumed for the estimated cache write: 30 minutes" in stats
    # The whole-journal statistics document covers every record instead.
    assert (
        (out_dir / "cache_stats.md")
        .read_text(encoding="utf-8")
        .startswith(
            "# Prompt-cache accounting — whole journal\n\n- source: the ChatGPT usage journal"
        )
    )
    assert (out_dir / "cache_totals.csv").exists()

    assert (
        report.main(
            [
                "--requests-csv",
                str(out_dir / "day1.requests.csv"),
                "--period-name",
                "day1",
                "--out-dir",
                str(out_dir),
                "--summary-csv",
                str(out_dir / "summary.csv"),
                "--time-zone",
                "UTC",
                "--parameters",
                "test",
                "--quiet",
            ]
        )
        == 0
    )
    assert (out_dir / "day1.percent_points.csv").exists()
    assert (out_dir / "day1.percent_events.csv").exists()
    text = (out_dir / "day1.report.md").read_text(encoding="utf-8")
    assert "API-equivalent cost per 1%" in text and "Parameters: test" in text
    with (out_dir / "summary.csv").open(newline="") as handle:
        summary = list(csv.DictReader(handle))
    assert [row["period"] for row in summary] == ["day1"]
    assert summary[0]["points_counted"] == "1.0"


def test_reconstruct_script_rejects_malformed_period() -> None:
    reconstruct = _load_script("reconstruct_chatgpt_api_equivalent_usage.py")
    with pytest.raises(SystemExit):
        reconstruct.main(
            [
                "--journal",
                "/nonexistent/journal.ndjson",
                "--out-dir",
                "x",
                "--period",
                "bad",
            ]
        )
    assert reconstruct.slugify("p2 window 9/24") == "p2_window_9_24"
