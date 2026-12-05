"""Unit tests for the shared prompt-cache report rendering (``cache_report``)."""

from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Sequence

import pytest

from openai_responses_plugins import cache_accounting, cache_report

UTC = dt.timezone.utc
TZ = dt.timezone(dt.timedelta(hours=1))


def _row(
    day: int,
    hour: int,
    *,
    model: str,
    session: str = "s",
    input_tokens: int,
    cached: int,
    new: int,
    source: str = "backend",
) -> Dict[str, Any]:
    uncached = input_tokens - cached
    return {
        "timestamp": dt.datetime(2026, 12, day, hour, tzinfo=UTC),
        "session_id": session,
        "model": model,
        "input_tokens": input_tokens,
        "cached_tokens_corrected": cached,
        "cached_tokens_source": source,
        "uncached_tokens": uncached,
        "new_tokens": new,
        "waste_tokens": input_tokens - new - cached,
        "cache_efficiency": new / uncached if uncached else None,
    }


def _tables(rows: Sequence[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    totals = cache_accounting.summarize(rows, cached_field="cached_tokens_corrected")
    by_model = cache_accounting.summarize(
        rows, "model", cached_field="cached_tokens_corrected"
    )
    return {
        "totals": totals,
        "by_model": by_model,
        "by_day": [],
        "by_session": [],
    }


# --------------------------------------------------------------------------- #
# Statistics document
# --------------------------------------------------------------------------- #


def test_render_stats_lists_totals_basis_and_models_with_the_six_values() -> None:
    rows = [
        _row(1, 10, model="a", input_tokens=100_000, cached=0, new=100_000),
        _row(1, 11, model="a", input_tokens=103_000, cached=100_000, new=3_000),
    ]
    markdown = cache_report.render_stats(
        _tables(rows),
        title="T",
        meta=["source: x"],
        basis=["first basis line", "second basis line"],
        basis_heading="Data basis",
        sessions=False,
    )
    assert markdown.startswith("# T\n\n- source: x\n")
    assert "## Totals" in markdown
    assert "| all | 2 | 203,000 | 100,000 | 103,000 | 103,000 | 0 | 100% |" in markdown
    assert "## Data basis\n\n- first basis line\n- second basis line\n" in markdown
    assert "## Per model" in markdown and "| a | 2 |" in markdown
    assert "## Per session" not in markdown
    assert "## Details" in markdown
    # Only the six values: no priced waste, no amplification, no cached share.
    assert "waste cost" not in markdown
    assert "amplification" not in markdown


def test_render_stats_orders_sessions_by_waste() -> None:
    rows = [
        _row(1, 10, model="a", session="s1", input_tokens=1_000, cached=0, new=1_000),
        _row(1, 11, model="a", session="s1", input_tokens=2_000, cached=0, new=500),
        _row(1, 12, model="a", session="s2", input_tokens=5_000, cached=0, new=1_000),
    ]
    tables = {
        "totals": cache_accounting.summarize(rows),
        "by_model": [],
        "by_day": [],
        "by_session": cache_accounting.summarize(rows, "session_id"),
    }
    markdown = cache_report.render_stats(tables, title="T", meta=[])
    session_section = markdown.split("## Per session")[1]
    assert session_section.index("| s2 |") < session_section.index("| s1 |")


def test_int_and_percent_text() -> None:
    assert cache_report.int_text(1234) == "1,234"
    assert cache_report.int_text(None) == "-"
    assert cache_report.percent_text(0.5123) == "51%"
    assert cache_report.percent_text(0.5, digits=1) == "50.0%"
    assert cache_report.percent_text(None) == "-"
    assert cache_report.ttl_text(30.0) == "30 minutes"
    assert cache_report.ttl_text(None) == "the cache TTL"
    assert cache_report.ttl_text(None, disabled="off") == "off"


# --------------------------------------------------------------------------- #
# Data basis
# --------------------------------------------------------------------------- #


def test_journal_basis_counts_sources_and_cached_sessions() -> None:
    rows = [
        _row(1, 10, model="a", session="s1", input_tokens=10_000, cached=0, new=10_000),
        _row(
            1,
            11,
            model="a",
            session="s1",
            input_tokens=11_000,
            cached=10_000,
            new=1_000,
        ),
        _row(1, 12, model="a", session="s2", input_tokens=10_000, cached=0, new=10_000),
        _row(
            1,
            13,
            model="a",
            session="s2",
            input_tokens=10_500,
            cached=0,
            new=500,
            source="estimated",
        ),
        _row(1, 14, model="a", session="s3", input_tokens=10_000, cached=0, new=10_000),
    ]
    lines = cache_report.journal_basis(rows, cached_field="cached_tokens_corrected")
    assert lines[0].startswith("source: the ChatGPT usage journal")
    assert "backend 4" in lines[1] and "estimated 1" in lines[1]
    assert "not verified by content" in lines[2]
    # s3 has a single request and is not counted; s1 was served cached tokens.
    assert lines[3] == (
        "1 of 2 multi-request sessions with at least 10,000 input tokens received "
        "cached tokens at least once (a 1 of 2) (a session's model is its most frequent model)"
    )
    assert cache_report.session_cache_coverage(
        rows, cached_field="cached_tokens_corrected"
    ) == [{"model": "a", "sessions": 2, "served": 1}]
    # Sessions whose largest request stays below the floor are left out.
    small = [
        _row(1, 10, model="a", session="t", input_tokens=9_999, cached=0, new=9_999),
        _row(1, 11, model="a", session="t", input_tokens=9_999, cached=0, new=0),
    ]
    assert (
        cache_report.session_cache_coverage(
            small, cached_field="cached_tokens_corrected"
        )
        == []
    )
    mixed = [
        _row(1, 10, model="a", session="x", input_tokens=50_000, cached=0, new=50_000),
        _row(1, 11, model="b", session="x", input_tokens=50_000, cached=0, new=0),
        _row(1, 12, model="b", session="x", input_tokens=50_000, cached=0, new=0),
        _row(
            1,
            10,
            model="a",
            session="y",
            input_tokens=50_000,
            cached=20_000,
            new=30_000,
        ),
    ]
    # x is a session with three requests, dominated by model b; y has one request.
    assert cache_report.session_cache_coverage(
        mixed, cached_field="cached_tokens_corrected"
    ) == [{"model": "b", "sessions": 1, "served": 0}]


# --------------------------------------------------------------------------- #
# Period comparison
# --------------------------------------------------------------------------- #


def test_period_rows_and_table_carry_an_all_row_per_period_then_models() -> None:
    periods = {
        "early": [
            _row(1, 10, model="a", input_tokens=100_000, cached=40_000, new=60_000),
            _row(1, 11, model="b", input_tokens=10_000, cached=0, new=10_000),
        ],
        "late": [
            _row(2, 10, model="a", input_tokens=200_000, cached=150_000, new=50_000),
        ],
    }
    result = cache_report.period_model_rows(
        periods, cached_field="cached_tokens_corrected"
    )
    assert [(entry["period"], entry["key"]) for entry in result] == [
        ("early", "all"),
        ("early", "a"),
        ("early", "b"),
        ("late", "all"),
        ("late", "a"),
    ]
    assert result[0]["input_tokens"] == 110_000
    assert result[0]["uncached_tokens"] == 70_000
    assert result[0]["waste_tokens"] == 0
    markdown = cache_report.period_table(
        periods, cached_field="cached_tokens_corrected"
    )
    assert markdown.splitlines()[0] == (
        "| period | model | requests | input | cached | new | uncached | waste | efficiency |"
    )
    assert (
        "| early | all | 2 | 110,000 | 40,000 | 70,000 | 70,000 | 0 | 100% |"
        in markdown
    )
    assert (
        "| early | a | 1 | 100,000 | 40,000 | 60,000 | 60,000 | 0 | 100% |" in markdown
    )
    assert (
        "| late | a | 1 | 200,000 | 150,000 | 50,000 | 50,000 | 0 | 100% |" in markdown
    )
    # Models below the request threshold are left out; the all row stays.
    filtered = cache_report.period_model_rows(
        periods, cached_field="cached_tokens_corrected", min_requests=2
    )
    assert [(entry["period"], entry["key"]) for entry in filtered] == [
        ("early", "all"),
        ("late", "all"),
    ]


def test_earlier_periods_paragraph_states_journal_reach_and_session_coverage() -> None:
    periods = {
        "early": [
            _row(
                1,
                10,
                model="a",
                session="s1",
                input_tokens=10_000,
                cached=0,
                new=10_000,
            ),
            _row(
                1,
                11,
                model="a",
                session="s1",
                input_tokens=11_000,
                cached=10_000,
                new=1_000,
            ),
        ]
    }
    paragraph = cache_report.earlier_periods_paragraph(
        periods, cached_field="cached_tokens_corrected"
    )
    assert "The usage journal reaches back to 2026-12-01" in paragraph
    assert (
        "1 of 1 multi-request sessions with at least 10,000 input tokens received "
        "cached tokens at least once (a 1 of 1)" in paragraph
    )
    assert "not verified by content" in paragraph


# --------------------------------------------------------------------------- #
# Dated client-side changes
# --------------------------------------------------------------------------- #


def test_change_step_rows_compare_the_windows_before_and_after() -> None:
    change_at = dt.datetime(2026, 12, 2, tzinfo=UTC)
    rows = [
        # before: model a served 40 % of its input, model b a single request
        _row(1, 1, model="a", input_tokens=100_000, cached=40_000, new=60_000),
        _row(1, 2, model="a", input_tokens=100_000, cached=40_000, new=60_000),
        _row(1, 3, model="b", input_tokens=100_000, cached=0, new=100_000),
        # after: model a served 80 %
        _row(2, 1, model="a", input_tokens=100_000, cached=80_000, new=20_000),
        _row(2, 23, model="a", input_tokens=100_000, cached=80_000, new=20_000),
        # outside both windows
        _row(4, 1, model="a", input_tokens=100_000, cached=0, new=100_000),
    ]
    step = cache_report.change_step_rows(
        rows, change_at, hours=24, cached_field="cached_tokens_corrected"
    )
    assert [(entry["side"], entry["key"], entry["requests"]) for entry in step] == [
        ("before", "a", 2),
        ("before", "b", 1),
        ("after", "a", 2),
    ]
    assert step[0]["cached_tokens"] == 80_000 and step[0]["waste_tokens"] == 0
    assert cache_report.change_step_sentence(step) == (
        "Cached share of the input before → after the change: a 40 % → 80 %."
    )
    markdown = cache_report.change_step_table(step)
    assert markdown.splitlines()[0] == (
        "| model | window | requests | input | cached | new | uncached | waste | efficiency |"
    )
    assert (
        "| a | before | 2 | 200,000 | 80,000 | 120,000 | 120,000 | 0 | 100% |"
        in markdown
    )
    assert (
        "| a | after | 2 | 200,000 | 160,000 | 40,000 | 40,000 | 0 | 100% |" in markdown
    )
    # Small windows drop models below the request threshold.
    filtered = cache_report.change_step_rows(
        rows,
        change_at,
        hours=24,
        cached_field="cached_tokens_corrected",
        min_requests=2,
    )
    assert [(entry["side"], entry["key"]) for entry in filtered] == [
        ("before", "a"),
        ("after", "a"),
    ]
    assert cache_report.change_step_sentence([]) == (
        "No model has requests on both sides of the change."
    )


def test_render_change_sections() -> None:
    change_at = dt.datetime(2026, 12, 2, tzinfo=UTC)
    step = cache_report.change_step_rows(
        [
            _row(1, 18, model="a", input_tokens=100_000, cached=40_000, new=60_000),
            _row(2, 1, model="a", input_tokens=100_000, cached=80_000, new=20_000),
        ],
        change_at,
        hours=12,
        cached_field="cached_tokens_corrected",
    )
    sections = cache_report.render_change(
        {
            "at": change_at,
            "description": "Developer message in the input.",
            "hours": 12,
            "step_rows": step,
        }
    )
    assert sections[0] == "## Client-side change on 2026-12-02"
    assert sections[2] == "Developer message in the input."
    assert "12 hours before (2026-12-01 12:00 .. 2026-12-02 00:00)" in sections[4]
    assert "after (2026-12-02 00:00 .. 2026-12-02 12:00)" in sections[4]
    assert (
        "| a | after | 1 | 100,000 | 80,000 | 20,000 | 20,000 | 0 | 100% |"
        in sections[6]
    )
    assert (
        sections[-2]
        == "Cached share of the input before → after the change: a 40 % → 80 %."
    )


# --------------------------------------------------------------------------- #
# Evidence report
# --------------------------------------------------------------------------- #


def test_openai_report_includes_earlier_periods_and_client_changes() -> None:
    debug_rows = [
        {
            "timestamp": dt.datetime(2026, 12, 4, 10, tzinfo=UTC),
            "session_id": "s9",
            "model": "a",
            "input_tokens": 100_000,
            "cached_tokens": 0,
            "new_tokens": 100_000,
            "uncached_tokens": 100_000,
            "waste_tokens": 0,
            "cache_efficiency": 1.0,
            "prefix_kind": "first",
            "prefix_changes": [],
        }
    ]
    tables = {
        "totals": cache_accounting.summarize(debug_rows),
        "by_model": cache_accounting.summarize(debug_rows, "model"),
        "by_day": [],
        "by_session": [],
    }
    periods = {
        "early": [
            _row(1, 10, model="a", input_tokens=100_000, cached=40_000, new=60_000)
        ],
    }
    change_at = dt.datetime(2026, 12, 2, tzinfo=UTC)
    report = cache_report.render_openai_report(
        tables,
        cache_report.prefix_evidence(debug_rows),
        debug_rows,
        meta=["source: x"],
        period_rows=periods,
        period_cached_field="cached_tokens_corrected",
        period_basis=["journal basis line"],
        changes=[
            {
                "at": change_at,
                "description": "Developer message in the input.",
                "hours": 24,
                "step_rows": cache_report.change_step_rows(
                    periods["early"]
                    + [
                        _row(
                            2,
                            10,
                            model="a",
                            input_tokens=100_000,
                            cached=80_000,
                            new=20_000,
                        )
                    ],
                    change_at,
                    cached_field="cached_tokens_corrected",
                ),
            }
        ],
    )
    assert report.startswith("# Prompt cache misses")
    assert "## Earlier periods (usage journal)" in report
    assert "reaches back to 2026-12-01" in report
    assert "- journal basis line" in report
    assert (
        "| early | all | 1 | 100,000 | 40,000 | 60,000 | 60,000 | 0 | 100% |" in report
    )
    assert "## Client-side change on 2026-12-02" in report
    assert "a 40 % → 80 %" in report
    assert (
        report.index("## Earlier periods")
        < report.index("## Client-side change")
        < report.index("## Details")
    )
    # The instructions placement is part of the ask.
    assert "where the `instructions` parameter is placed" in report
    assert "## Per session" not in report


def test_openai_report_without_journal_data_has_no_period_sections() -> None:
    rows: List[Dict[str, Any]] = []
    tables = {"totals": [], "by_model": [], "by_day": [], "by_session": []}
    # A totals entry is required for the summary sentence.
    rows = [
        {
            "timestamp": dt.datetime(2026, 12, 4, 10, tzinfo=UTC),
            "session_id": "s9",
            "model": "a",
            "input_tokens": 100,
            "cached_tokens": 0,
            "new_tokens": 100,
            "uncached_tokens": 100,
            "waste_tokens": 0,
            "cache_efficiency": 1.0,
        }
    ]
    tables = {
        "totals": cache_accounting.summarize(rows),
        "by_model": [],
        "by_day": [],
        "by_session": [],
    }
    report = cache_report.render_openai_report(
        tables,
        {
            "requests": 1,
            "stable_prefix_requests": 1,
            "prefix_kinds": {},
            "changed_aspects": {},
        },
        rows,
        meta=[],
    )
    assert "## Earlier periods" not in report
    assert "## Client-side change" not in report


# --------------------------------------------------------------------------- #
# Period arguments
# --------------------------------------------------------------------------- #


def test_parse_period_args_and_slugify() -> None:
    assert cache_report.parse_period_args(["p1=start=end", "x = a = b "]) == [
        ("p1", "start", "end"),
        ("x", "a", "b"),
    ]
    with pytest.raises(SystemExit):
        cache_report.parse_period_args(["bad"])
    assert cache_report.slugify("p2 window 9/24") == "p2_window_9_24"
    assert cache_report.slugify("///") == "period"
