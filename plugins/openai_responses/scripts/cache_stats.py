#!/usr/bin/env python3
"""Prompt-cache accounting statistics from the OpenAI Responses request debug log.

Joins the ``request`` / ``response`` records of the request debug log, applies
the prompt-cache accounting terms per session — cache write is the new tokens
of a request, waste the previously sent tokens that were re-sent uncached,
efficiency cache write over uncached — and writes:

* ``cache_requests.csv`` — one row per request with its terms;
* ``cache_sessions.csv`` / ``cache_models.csv`` / ``cache_days.csv`` — totals
  per session, model and local day, with the waste priced at the input price
  instead of the cached price;
* ``cache_stats.md`` — the same tables as markdown plus the prefix-stability
  evidence recorded by the log (tools, instructions and parameter changes).

``--report openai`` additionally writes ``openai_prompt_cache_report.md``, an
evidence report assembled from the tables.

The debug log only reaches back as far as it exists. ``--period`` compares
the debug-log period with earlier periods reconstructed from the ChatGPT
usage journal (the backend's cached-token counter is on every journal
record; the prefix stability of those requests is not verified by content)
and writes ``cache_periods.csv``; ``--client-change`` measures the step at
the date of a dated client-side change in the same journal rows. Both appear
in the evidence report.

Examples:

    python scripts/cache_stats.py --out-dir out/cache --since 2026-12-01
    python scripts/cache_stats.py --out-dir out/cache --report openai \\
        --period "p2_window_0924_1024=2026-09-24T00:00:00+02:00=2026-10-24T00:00:00+02:00" \\
        --client-change "2026-12-02T00:00:00+01:00=system prompt sent as a developer message in the input instead of instructions"
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from openai_responses_plugins import cache_accounting  # noqa: E402
from openai_responses_plugins import cache_report  # noqa: E402
from openai_responses_plugins import chatgpt_usage_cost as cost  # noqa: E402
from openai_responses_plugins.chatgpt_usage_journal import (  # noqa: E402
    resolve_usage_journal_path,
)
from openai_responses_plugins.openai_responses_pricing import (  # noqa: E402
    resolve_pricing_entry,
)
from openai_responses_plugins.openai_responses_request_debug_extension import (  # noqa: E402
    iter_request_debug_rows,
    resolve_request_debug_log_path,
)

REQUEST_COLUMNS = (
    "timestamp_utc",
    "timestamp_local",
    "session_id",
    "model",
    "debug_id",
    "prefix_kind",
    "attempts",
    "input_tokens",
    "cached_tokens",
    *cache_accounting.ACCOUNTING_FIELDS,
    "waste_cost",
)

TABLE_COLUMNS = cost.CACHE_TABLE_COLUMNS
JOURNAL_CACHED_FIELD = "cached_tokens_corrected"


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #


def build_entries(
    path: str | Path,
    *,
    tz: dt.tzinfo = dt.timezone.utc,
    models: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """Return one chronological accounting entry per joined request/response.

    Requests without a backend input-token count are skipped. Every entry
    records its local calendar day (``local_day``) so a reporting window can
    be applied after the accounting, keeping the baseline of sessions that
    started before the window. ``cached_tokens`` is the backend-reported
    count; when the backend did not report one the entry carries ``None`` and
    the accounting terms stay undefined.
    """

    entries: List[Dict[str, Any]] = []
    for row in iter_request_debug_rows(path):
        response = row.get("response") or {}
        usage = response.get("usage") or {}
        input_tokens = usage.get("input_tokens")
        if not isinstance(input_tokens, int) or isinstance(input_tokens, bool):
            continue
        timestamp = dt.datetime.fromtimestamp(float(row["ts"]), tz=dt.timezone.utc)
        local_day = timestamp.astimezone(tz).date()
        model = str(row.get("model") or "")
        if models and model not in models:
            continue
        cached = usage.get("cached_tokens_backend")
        prefix = row.get("prefix") or {}
        entries.append(
            {
                "debug_id": row.get("debug_id"),
                "timestamp": timestamp,
                "timestamp_utc": cost.format_utc(timestamp),
                "timestamp_local": cost.to_local(timestamp, tz),
                "session_id": row.get("session_id"),
                "model": model,
                "input_tokens": input_tokens,
                "cached_tokens": cached if isinstance(cached, int) else None,
                "prefix_kind": prefix.get("kind"),
                "prefix_changes": _prefix_changes(prefix),
                "attempts": int(response.get("attempts") or 1),
                "local_day": local_day.isoformat(),
            }
        )
    entries.sort(key=lambda entry: entry["timestamp"])
    return entries


def _prefix_changes(prefix: Dict[str, Any]) -> List[str]:
    changes: List[str] = []
    if prefix.get("tools_changed"):
        changes.append("tools")
    if prefix.get("instructions_changed"):
        changes.append("instructions")
    changes.extend(
        str(value) for value in (prefix.get("params_changed") or []) if value
    )
    return changes


def price_entries(
    entries: Sequence[Dict[str, Any]],
    snapshot: Dict[str, Any],
    *,
    service_tier: str = "standard",
) -> List[Dict[str, Any]]:
    """Add the input and cached prices of each entry's model to every entry."""

    priced: List[Dict[str, Any]] = []
    for entry in entries:
        model_entry = resolve_pricing_entry(entry["model"], snapshot=snapshot)
        block = (
            cost.pricing_block_for(model_entry, service_tier) if model_entry else None
        )
        priced.append(
            {
                **entry,
                "price_input_per_1m": cost._number((block or {}).get("input_per_1m")),
                "price_cached_per_1m": cost._number((block or {}).get("cached_per_1m")),
            }
        )
    return priced


def account(
    entries: Sequence[Dict[str, Any]],
    *,
    ttl_minutes: Optional[float] = cache_accounting.DEFAULT_TTL_MINUTES,
) -> List[Dict[str, Any]]:
    """Annotate chronological entries with the accounting terms and waste cost.

    A request more than ``ttl_minutes`` after the previous request of its
    session counts its whole uncached input as cache write (the cache entry
    is presumed expired); ``None`` disables the rule.
    """

    rows = cache_accounting.annotate_sequence(
        entries, timestamp_field="timestamp", ttl_minutes=ttl_minutes
    )
    return [{**row, "waste_cost": cost.waste_cost(row)} for row in rows]


def filter_window(
    rows: Sequence[Dict[str, Any]],
    *,
    since: Optional[dt.date] = None,
    until: Optional[dt.date] = None,
) -> List[Dict[str, Any]]:
    """Keep the rows whose local calendar day lies inside the window."""

    return [
        row
        for row in rows
        if (since is None or dt.date.fromisoformat(row["local_day"]) >= since)
        and (until is None or dt.date.fromisoformat(row["local_day"]) <= until)
    ]


def load_journal_rows(
    journal_path: str | Path,
    snapshot: Dict[str, Any],
    *,
    tz: dt.tzinfo,
    ttl_minutes: Optional[float] = cache_accounting.DEFAULT_TTL_MINUTES,
    service_tier: str = "standard",
) -> List[Dict[str, Any]]:
    """Accounting rows of every journal request (accounted over the whole journal)."""

    records = cost.load_request_usage_records(journal_path)
    return cost.build_request_rows(
        records,
        snapshot,
        tz=tz,
        service_tier=service_tier,
        cache_ttl_minutes=ttl_minutes,
    )


def journal_period_rows(
    journal_rows: Sequence[Dict[str, Any]],
    periods: Sequence[Tuple[str, str, str]],
    *,
    tz: dt.tzinfo,
) -> Dict[str, List[Dict[str, Any]]]:
    """Slice accounted journal rows per ``name=from=to`` period (baselines kept)."""

    if not journal_rows:
        return {}
    journal_start = journal_rows[0]["timestamp"]
    journal_end = journal_rows[-1]["timestamp"] + dt.timedelta(seconds=1)
    result: Dict[str, List[Dict[str, Any]]] = {}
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
        result[name] = cost.slice_rows(journal_rows, start, end)
    return result


def parse_client_change_args(
    values: Sequence[str], tz: dt.tzinfo
) -> List[Tuple[dt.datetime, str]]:
    """Parse ``DATETIME=DESCRIPTION`` client-change arguments."""

    changes: List[Tuple[dt.datetime, str]] = []
    for value in values:
        raw_when, _, description = value.partition("=")
        raw_when = raw_when.strip()
        description = description.strip()
        normalized = raw_when.replace(" ", "T")
        try:
            if normalized in {"start", "end", "now"}:
                raise ValueError("relative anchors are not supported here")
            parsed = dt.datetime.fromisoformat(
                normalized[:-1] + "+00:00" if normalized.endswith("Z") else normalized
            )
        except ValueError as exc:
            raise SystemExit(
                f"--client-change expects DATETIME=DESCRIPTION (got {value!r}); "
                "the date-time is an ISO date (midnight in --time-zone) or datetime"
            ) from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=tz)
        if not description:
            raise SystemExit(
                f"--client-change expects DATETIME=DESCRIPTION (got {value!r})"
            )
        changes.append((parsed, description))
    return changes


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prompt-cache accounting statistics from the request debug log."
    )
    parser.add_argument(
        "--log",
        default=None,
        help="Path to the request debug log NDJSON (default: the resolved default path).",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Directory for cache_requests.csv, the table CSVs and the markdown report.",
    )
    parser.add_argument(
        "--since", default=None, help="First local calendar day to include (ISO date)."
    )
    parser.add_argument(
        "--until", default=None, help="Last local calendar day to include (ISO date)."
    )
    parser.add_argument(
        "--time-zone", default="local", help="local, utc, or an IANA zone name."
    )
    parser.add_argument(
        "--model",
        action="append",
        default=[],
        dest="models",
        help="Restrict to one model (repeatable).",
    )
    parser.add_argument(
        "--pricing-snapshot",
        default=None,
        help="Path to the OpenAI pricing snapshot JSON (default: the packaged snapshot).",
    )
    parser.add_argument(
        "--service-tier",
        default="standard",
        help="Pricing tier for the waste cost (default: standard).",
    )
    parser.add_argument(
        "--report",
        choices=["openai"],
        default=None,
        help="Also write an evidence report (openai_prompt_cache_report.md).",
    )
    parser.add_argument(
        "--journal",
        default=None,
        help="Usage journal for earlier periods and client changes (default: the "
        "resolved default journal; 'none' disables the journal).",
    )
    parser.add_argument(
        "--period",
        action="append",
        default=[],
        metavar="NAME=FROM=TO",
        help="Earlier period compared in the evidence report, from the usage journal "
        "(repeatable). Boundaries: start, end, now, end-24h, ISO dates or datetimes.",
    )
    parser.add_argument(
        "--period-min-requests",
        type=int,
        default=1,
        help="Leave models with fewer requests than this out of the period table "
        "(default: 1).",
    )
    parser.add_argument(
        "--client-change",
        action="append",
        default=[],
        metavar="DATETIME=DESCRIPTION",
        help="Dated client-side change that may affect caching; the report measures "
        "the step at that date from the journal (repeatable).",
    )
    parser.add_argument(
        "--client-change-window-hours",
        type=float,
        default=24.0,
        help="Hours before and after a client change compared in the report "
        "(default: 24).",
    )
    parser.add_argument(
        "--client-change-min-requests",
        type=int,
        default=50,
        help="Leave models with fewer requests than this in a change window out of "
        "the step table (default: 50).",
    )
    parser.add_argument(
        "--ttl-minutes",
        type=float,
        default=cache_accounting.DEFAULT_TTL_MINUTES,
        help="Prompt-cache lifetime assumed by the estimated cache write: a request "
        "more than this after the previous request of its session counts as new "
        "input (default: 30).",
    )
    parser.add_argument(
        "--example-rows",
        type=int,
        default=20,
        help="Requests listed in the evidence report's example section (default: 20).",
    )
    return parser


def _parse_day(value: Optional[str]) -> Optional[dt.date]:
    if not value:
        return None
    return dt.date.fromisoformat(value)


def write_outputs(
    rows: Sequence[Dict[str, Any]],
    *,
    out_dir: Path,
    tz: dt.tzinfo,
    log_path: Path,
    report: Optional[str],
    example_rows: int,
    since: Optional[dt.date],
    until: Optional[dt.date],
    ttl_minutes: Optional[float] = cache_accounting.DEFAULT_TTL_MINUTES,
    journal_path: Optional[Path] = None,
    period_rows: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    period_basis: Sequence[str] = (),
    changes: Sequence[Dict[str, Any]] = (),
    period_min_requests: int = 1,
) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = cost.cache_tables(rows, tz)
    tables["totals"] = cache_accounting.summarize(rows)
    evidence = cache_report.prefix_evidence(rows)
    period = "all recorded requests"
    if since or until:
        period = f"{since.isoformat() if since else 'start'} .. {until.isoformat() if until else 'end'}"

    outputs: Dict[str, Path] = {}
    cost.write_csv(out_dir / "cache_requests.csv", REQUEST_COLUMNS, rows)
    outputs["requests"] = out_dir / "cache_requests.csv"
    file_names = {
        "by_session": "cache_sessions.csv",
        "by_model": "cache_models.csv",
        "by_day": "cache_days.csv",
        "totals": "cache_totals.csv",
    }
    for name, file_name in file_names.items():
        cost.write_csv(out_dir / file_name, TABLE_COLUMNS, tables[name])
        outputs[name] = out_dir / file_name
    if period_rows:
        cost.write_csv(
            out_dir / "cache_periods.csv",
            cache_report.PERIOD_CSV_COLUMNS,
            cache_report.period_model_rows(
                period_rows,
                cached_field=JOURNAL_CACHED_FIELD,
                min_requests=period_min_requests,
            ),
        )
        outputs["periods"] = out_dir / "cache_periods.csv"

    ttl_note = (
        f"{ttl_minutes:g} minutes"
        if ttl_minutes is not None
        else "disabled (no TTL rule)"
    )
    meta = [
        f"source: `{log_path}`",
        f"period: {period}",
        f"time zone: {tz}",
        f"cache TTL assumed for the estimated cache write: {ttl_note}",
    ]
    if journal_path is not None and (period_rows or changes):
        meta.append(f"earlier periods and client changes: `{journal_path}`")
    markdown = cache_report.render_stats(
        tables,
        title="Prompt-cache accounting",
        meta=meta,
        basis=cache_report.prefix_evidence_lines(evidence),
        basis_heading="Client-side prefix stability (from the debug log)",
        ttl_minutes=ttl_minutes,
    )
    stats_path = out_dir / "cache_stats.md"
    stats_path.write_text(markdown + "\n", encoding="utf-8")
    outputs["stats"] = stats_path
    if report:
        report_path = out_dir / "openai_prompt_cache_report.md"
        report_path.write_text(
            cache_report.render_openai_report(
                tables,
                evidence,
                rows,
                meta=meta,
                tz=tz,
                example_rows=example_rows,
                ttl_minutes=ttl_minutes,
                period_rows=period_rows,
                period_cached_field=JOURNAL_CACHED_FIELD,
                period_min_requests=period_min_requests,
                period_basis=period_basis,
                changes=changes,
            )
            + "\n",
            encoding="utf-8",
        )
        outputs["report"] = report_path
    return outputs


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tz = cost.resolve_time_zone(args.time_zone)
    log_path = Path(args.log) if args.log else resolve_request_debug_log_path({})
    if not log_path.exists():
        print(f"debug log not found: {log_path}", file=sys.stderr)
        return 2
    since, until = _parse_day(args.since), _parse_day(args.until)
    entries = build_entries(log_path, tz=tz, models=args.models or None)
    if not entries:
        print(f"no joined request/response records in {log_path}", file=sys.stderr)
        return 2
    snapshot = cost.load_snapshot(args.pricing_snapshot)
    # Account over the whole log first so sessions that started before the
    # window keep their baseline, then cut the reporting window.
    rows = filter_window(
        account(
            price_entries(entries, snapshot, service_tier=args.service_tier),
            ttl_minutes=args.ttl_minutes,
        ),
        since=since,
        until=until,
    )
    if not rows:
        print("no requests inside the reporting window", file=sys.stderr)
        return 2

    # Earlier periods and dated client changes come from the usage journal.
    journal_path: Optional[Path] = None
    period_rows: Dict[str, List[Dict[str, Any]]] = {}
    period_basis: List[str] = []
    changes: List[Dict[str, Any]] = []
    periods = cache_report.parse_period_args(args.period)
    client_changes = parse_client_change_args(args.client_change, tz)
    if (periods or client_changes) and (args.journal or "").lower() != "none":
        journal_path = (
            Path(args.journal) if args.journal else Path(resolve_usage_journal_path({}))
        )
        if not journal_path.exists():
            print(f"journal not found: {journal_path}", file=sys.stderr)
            return 2
        journal_rows = load_journal_rows(
            journal_path,
            snapshot,
            tz=tz,
            ttl_minutes=args.ttl_minutes,
            service_tier=args.service_tier,
        )
        if not journal_rows:
            print(f"no request_usage records in {journal_path}", file=sys.stderr)
            return 2
        period_rows = journal_period_rows(journal_rows, periods, tz=tz)
        compared = [row for slice in period_rows.values() for row in slice]
        if compared:
            period_basis = cache_report.journal_basis(
                compared, cached_field=JOURNAL_CACHED_FIELD
            )
        for change_at, description in client_changes:
            changes.append(
                {
                    "at": change_at,
                    "description": description,
                    "hours": args.client_change_window_hours,
                    "step_rows": cache_report.change_step_rows(
                        journal_rows,
                        change_at,
                        hours=args.client_change_window_hours,
                        cached_field=JOURNAL_CACHED_FIELD,
                        min_requests=args.client_change_min_requests,
                    ),
                }
            )

    outputs = write_outputs(
        rows,
        out_dir=Path(args.out_dir),
        tz=tz,
        log_path=log_path,
        report=args.report,
        example_rows=args.example_rows,
        since=since,
        until=until,
        ttl_minutes=args.ttl_minutes,
        journal_path=journal_path,
        period_rows=period_rows,
        period_basis=period_basis,
        changes=changes,
        period_min_requests=args.period_min_requests,
    )
    totals = cache_accounting.summarize(rows)[0]
    print(
        f"{len(rows)} requests from {log_path} -> {outputs['stats']}\n"
        f"  input {totals['input_tokens']:,}, cached {totals['cached_tokens']:,}, "
        f"new {totals['new_tokens']:,}, uncached {totals['uncached_tokens']:,}, "
        f"waste {totals['waste_tokens']:,}, "
        f"efficiency {cache_report.percent_text(totals['cache_efficiency'])}"
    )
    for name, slice in period_rows.items():
        totals = cache_accounting.summarize(slice, cached_field=JOURNAL_CACHED_FIELD)[0]
        print(
            f"  {name}: {len(slice)} requests, input {totals['input_tokens']:,}, "
            f"cached {totals['cached_tokens']:,}, new {totals['new_tokens']:,}, "
            f"uncached {totals['uncached_tokens']:,}, waste {totals['waste_tokens']:,}, "
            f"efficiency {cache_report.percent_text(totals['cache_efficiency'])}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
