#!/usr/bin/env python3
"""Reconstruct API-equivalent usage cost per request from the ChatGPT usage journal.

Reads ``request_usage`` records from the append-only ChatGPT usage journal,
applies the cached-token gap correction and the cache-write model, prices every
request with the checked-in OpenAI pricing snapshot, tracks plan-limit percent
levels, and writes:

* ``requests_all.csv`` — one row per request for the whole journal (with
  whole-journal drop attribution);
* ``<period>.requests.csv`` — the same rows sliced per requested period, with
  the percent-drop attribution recomputed for the period;
* ``cache_sessions.csv`` / ``cache_models.csv`` / ``cache_days.csv`` — the
  prompt-cache accounting (cache write, waste, efficiency, priced waste) per
  session, model and local day over the whole journal, rendered in
  ``cache_stats.md``;
* per ``--period``: ``<period>.cache_sessions.csv`` / ``<period>.cache_models.csv``
  / ``<period>.cache_days.csv`` / ``<period>.cache_totals.csv`` and
  ``<period>.cache_stats.md`` — the same accounting for the period. The rows
  are accounted over the whole journal before the period is cut, so a session
  that started earlier keeps its baseline at the period boundary. The journal
  carries the backend's cached-token counter but no request content, so the
  prefix stability of these rows is not verified by content.

Every parameter is a CLI option; nothing about a particular journal, period,
or pricing choice is hard-coded. Use ``report_chatgpt_usage_per_percent.py``
to turn a per-period CSV into per-1% reports.

Examples:

    python scripts/reconstruct_chatgpt_api_equivalent_usage.py \
        --out-dir out/usage --period "sep_oct=2026-09-24=2026-10-24" \
        --period "last24h=end-24h=end"

    python scripts/reconstruct_chatgpt_api_equivalent_usage.py \
        --journal ~/.crystal/auth/chatgpt-usage-journal.ndjson \
        --time-zone Europe/Budapest --cache-gap-minutes 10 \
        --cache-write-model non_cached_input --cache-write-min-tokens 1024 \
        --period "p1=start=2026-09-24T14:18:44" --out-dir out/usage
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from openai_responses_plugins import cache_accounting  # noqa: E402
from openai_responses_plugins import cache_report  # noqa: E402
from openai_responses_plugins import chatgpt_usage_cost as cost  # noqa: E402
from openai_responses_plugins.chatgpt_usage_journal import (  # noqa: E402
    resolve_usage_journal_path,
)

# Period arguments are shared with ``scripts/cache_stats.py``.
parse_period_args = cache_report.parse_period_args
slugify = cache_report.slugify

DEFAULT_PRICING_SNAPSHOT = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "openai_responses_plugins"
    / "data"
    / "openai_model_pricing.json"
)

CACHED_FIELD = "cached_tokens_corrected"
CACHE_FILE_NAMES = {
    "by_session": "cache_sessions.csv",
    "by_model": "cache_models.csv",
    "by_day": "cache_days.csv",
    "totals": "cache_totals.csv",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Reconstruct per-request API-equivalent cost from the ChatGPT usage journal."
    )
    parser.add_argument(
        "--journal",
        default=None,
        help="Path to the usage journal NDJSON (default: the resolved default journal path).",
    )
    parser.add_argument(
        "--pricing-snapshot",
        default=str(DEFAULT_PRICING_SNAPSHOT),
        help="Path to the OpenAI pricing snapshot JSON.",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Directory for requests_all.csv and <period>.requests.csv.",
    )
    parser.add_argument(
        "--period",
        action="append",
        default=[],
        metavar="NAME=FROM=TO",
        help="Period to slice (repeatable). Boundaries: start, end, now, end-24h, "
        "ISO date (midnight in --time-zone) or ISO datetime.",
    )
    parser.add_argument(
        "--time-zone", default="local", help="local, utc, or an IANA zone name."
    )
    parser.add_argument(
        "--service-tier",
        default="standard",
        help="Pricing tier to apply to every request (default: standard).",
    )
    parser.add_argument(
        "--cache-gap-minutes",
        type=float,
        default=10.0,
        help="Zero the estimated cached tokens of records without a backend-"
        "reported cached-token counter when the previous request of the same "
        "session is older than this many minutes (default: 10).",
    )
    parser.add_argument(
        "--cache-write-model",
        choices=list(cost.CACHE_WRITE_MODELS),
        default="non_cached_input",
        help="Model non-cached input tokens as billable cache writes (default) or keep "
        "only the reported cache-write counter.",
    )
    parser.add_argument(
        "--cache-write-min-tokens",
        type=int,
        default=1024,
        help="Minimum input tokens for the cache-write model to apply (default: 1024).",
    )
    parser.add_argument(
        "--cache-ttl-minutes",
        type=float,
        default=30.0,
        help="Prompt-cache lifetime assumed by the cache accounting: a request more "
        "than this after the previous request of its session counts as new input "
        "(default: 30).",
    )
    parser.add_argument(
        "--window-reset-threshold",
        type=float,
        default=10.0,
        help="A percent drop of at least this many points starts a new plan window (default: 10).",
    )
    parser.add_argument(
        "--requests-csv-name",
        default="requests_all.csv",
        help="File name for the whole-journal per-request CSV (default: requests_all.csv).",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Suppress per-period summary lines."
    )
    return parser


def _cache_summary(table: Sequence[Dict[str, Any]]) -> str:
    """Render the per-model prompt-cache accounting table as text.

    Six values per row: input, cached and new (raw); uncached, waste and
    efficiency (derived). The CSV files carry the priced waste as well.
    """

    lines = [
        "prompt-cache accounting per model "
        "(new = input the request added, uncached = input - cached, "
        "waste = input - new - cached, eff = new / uncached):",
        f"  {'model':16} {'reqs':>6} {'input':>14} {'cached':>14} {'new':>10} "
        f"{'uncached':>14} {'waste':>14} {'eff':>5}",
    ]
    for row in table:
        efficiency = row.get("cache_efficiency")
        lines.append(
            f"  {str(row['key']):16} {row['requests']:6d} {row['input_tokens']:14,d} "
            f"{row['cached_tokens']:14,d} {row['new_tokens']:10,d} "
            f"{row['uncached_tokens']:14,d} {row['waste_tokens']:14,d} "
            f"{(efficiency if efficiency is not None else 0) * 100:4.0f}%"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    periods = parse_period_args(args.period)
    tz = cost.resolve_time_zone(args.time_zone)
    journal_path = (
        Path(args.journal) if args.journal else Path(resolve_usage_journal_path({}))
    )
    if not journal_path.exists():
        print(f"journal not found: {journal_path}", file=sys.stderr)
        return 2

    snapshot = cost.load_snapshot(args.pricing_snapshot)
    records = cost.load_request_usage_records(journal_path)
    if not records:
        print(f"no request_usage records in {journal_path}", file=sys.stderr)
        return 2
    rows = cost.build_request_rows(
        records,
        snapshot,
        tz=tz,
        cache_gap_minutes=args.cache_gap_minutes,
        cache_write_model=args.cache_write_model,
        cache_write_min_tokens=args.cache_write_min_tokens,
        service_tier=args.service_tier,
        window_reset_threshold=args.window_reset_threshold,
        cache_ttl_minutes=args.cache_ttl_minutes,
    )
    journal_start = rows[0]["timestamp"]
    journal_end = rows[-1]["timestamp"] + dt.timedelta(seconds=1)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Whole-journal attribution first so the all-requests CSV carries event ids.
    cost.attribute_percent_drops(rows)
    cost.write_csv(out_dir / args.requests_csv_name, cost.REQUEST_CSV_COLUMNS, rows)
    if not args.quiet:
        print(
            f"{len(rows)} requests -> {out_dir / args.requests_csv_name} "
            f"({cost.format_utc(journal_start)} .. {cost.format_utc(rows[-1]['timestamp'])})"
        )

    # Prompt-cache accounting per session / model / day over the whole journal.
    tables = cost.cache_tables(rows, tz, cached_field=CACHED_FIELD)
    tables["totals"] = cache_accounting.summarize(rows, cached_field=CACHED_FIELD)
    write_cache_outputs(
        out_dir, "", tables, rows, tz=tz, ttl_minutes=args.cache_ttl_minutes
    )
    if not args.quiet:
        print(_cache_summary(tables["by_model"]))

    for name, raw_start, raw_end in periods:
        start = cost.parse_boundary(
            raw_start, tz, journal_start=journal_start, journal_end=journal_end
        )
        end = cost.parse_boundary(
            raw_end, tz, journal_start=journal_start, journal_end=journal_end
        )
        if end <= start:
            raise SystemExit(
                f"period {name!r}: end boundary must be after start boundary"
            )
        slice_rows = cost.slice_rows(rows, start, end)
        events, unassigned = cost.attribute_percent_drops(slice_rows)
        events = cost.finalize_events(events, slice_rows)
        summary = cost.summarize_period(
            name, slice_rows, events, unassigned, start, end, tz
        )
        cost.write_csv(
            out_dir / f"{slugify(name)}.requests.csv",
            cost.REQUEST_CSV_COLUMNS,
            slice_rows,
        )
        # The same prompt-cache accounting for the period; the rows keep the
        # baseline of sessions that started before the period.
        period_tables = cost.cache_tables(slice_rows, tz, cached_field=CACHED_FIELD)
        period_tables["totals"] = cache_accounting.summarize(
            slice_rows, cached_field=CACHED_FIELD
        )
        write_cache_outputs(
            out_dir,
            f"{slugify(name)}.",
            period_tables,
            slice_rows,
            tz=tz,
            ttl_minutes=args.cache_ttl_minutes,
            period=(
                f"{start.astimezone(tz):%Y-%m-%d %H:%M} .. {end.astimezone(tz):%Y-%m-%d %H:%M}"
            ),
        )
        if not args.quiet:
            print(
                f"  {name}: {len(slice_rows)} requests, {summary['points_counted']:.0f} points counted, "
                f"${summary['cost_assigned']:.2f} assigned, ${summary['cost_per_point']:.3f}/1% "
                f"-> {out_dir / f'{slugify(name)}.requests.csv'}"
            )
    return 0


def write_cache_outputs(
    out_dir: Path,
    prefix: str,
    tables: Dict[str, List[Dict[str, Any]]],
    rows: Sequence[Dict[str, Any]],
    *,
    tz: dt.tzinfo,
    ttl_minutes: float,
    period: str = "whole journal",
) -> None:
    """Write the cache table CSVs and ``cache_stats.md`` (journal data basis)."""

    for name, file_name in CACHE_FILE_NAMES.items():
        cost.write_csv(
            out_dir / f"{prefix}{file_name}", cost.CACHE_TABLE_COLUMNS, tables[name]
        )
    meta = [
        "source: the ChatGPT usage journal (`request_usage` records)",
        f"period: {period}",
        f"time zone: {tz}",
        f"cache TTL assumed for the estimated cache write: {cache_report.ttl_text(ttl_minutes)}",
    ]
    (out_dir / f"{prefix}cache_stats.md").write_text(
        cache_report.render_stats(
            tables,
            title=f"Prompt-cache accounting — {period}",
            meta=meta,
            basis=cache_report.journal_basis(rows, cached_field=CACHED_FIELD),
            ttl_minutes=ttl_minutes,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    sys.exit(main())
