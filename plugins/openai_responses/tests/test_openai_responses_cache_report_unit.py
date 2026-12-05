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
    markdown = cache_report.accounting_table(result, key_label="model")
    assert "| all | 2 | 110,000 | 40,000 | 70,000 | 70,000 | 0 | 100% |" in markdown
    # Models below the request threshold are left out; the all row stays.
    filtered = cache_report.period_model_rows(
        periods, cached_field="cached_tokens_corrected", min_requests=2
    )
    assert [(entry["period"], entry["key"]) for entry in filtered] == [
        ("early", "all"),
        ("late", "all"),
    ]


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
