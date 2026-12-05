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

Examples:

    python scripts/cache_stats.py --out-dir out/cache --since 2026-12-01
    python scripts/cache_stats.py --out-dir out/cache --report openai
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from openai_responses_plugins import cache_accounting  # noqa: E402
from openai_responses_plugins import chatgpt_usage_cost as cost  # noqa: E402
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


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #


def _int(value: Any) -> str:
    return f"{value:,}" if isinstance(value, int) else "-"


def _percent(value: Any) -> str:
    if isinstance(value, (int, float)):
        return f"{value * 100:.0f}%"
    return "-"


def _money(value: Any) -> str:
    return f"${value:,.2f}" if isinstance(value, (int, float)) else "-"


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def accounting_table(table: Sequence[Dict[str, Any]], *, key_label: str) -> str:
    header = (
        key_label,
        "requests",
        "input",
        "cached",
        "cached %",
        "uncached",
        "cache write",
        "waste",
        "eff",
        "ampl.",
        "waste cost",
    )
    rows = [
        (
            str(entry["key"]),
            str(entry["requests"]),
            _int(entry["input_tokens"]),
            _int(entry["cached_tokens"]),
            _percent(entry.get("cached_fraction")),
            _int(entry["uncached_tokens"]),
            _int(entry["new_tokens"]),
            _int(entry["waste_tokens"]),
            _percent(entry.get("cache_efficiency")),
            (
                f"{entry['amplification']:.1f}x"
                if isinstance(entry.get("amplification"), (int, float))
                else "-"
            ),
            _money(entry.get("waste_cost")),
        )
        for entry in table
    ]
    return _table(header, rows)


def prefix_evidence(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize what the log recorded about client-side prefix stability."""

    kinds: Dict[str, int] = {}
    changes: Dict[str, int] = {}
    stable = 0
    for entry in entries:
        kind = str(entry.get("prefix_kind") or "unknown")
        kinds[kind] = kinds.get(kind, 0) + 1
        changes_for_entry = entry.get("prefix_changes") or []
        if kind == "append_only" and not changes_for_entry:
            stable += 1
        for change in changes_for_entry:
            changes[change] = changes.get(change, 0) + 1
    return {
        "requests": len(entries),
        "stable_prefix_requests": stable,
        "prefix_kinds": kinds,
        "changed_aspects": changes,
    }


def render_markdown(
    tables: Dict[str, List[Dict[str, Any]]],
    evidence: Dict[str, Any],
    *,
    title: str,
    meta: Sequence[str],
) -> str:
    sections = [f"# {title}", ""]
    sections.extend(f"- {line}" for line in meta)
    sections.append("")
    sections.append(
        "Terms: **cache write** = new tokens of the request (the backend write "
        "where one is reported); **waste** = "
        "previously sent tokens re-sent uncached; **eff** = cache write / "
        "uncached; **ampl.** = 1 / eff (how many times each new token was "
        "processed); **waste cost** = waste priced at input instead of "
        "cached price."
    )
    sections.append("")
    sections.append("## Totals")
    sections.append("")
    sections.append(accounting_table(tables["totals"], key_label="scope"))
    sections.append("")
    sections.append("## Client-side prefix stability (from the debug log)")
    sections.append("")
    kinds = evidence["prefix_kinds"]
    sections.append(
        f"- requests: {evidence['requests']}; append-only with unchanged tools, "
        f"instructions and parameters: {evidence['stable_prefix_requests']}"
    )
    sections.append(
        "- prefix kinds: "
        + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items()))
    )
    changed = evidence["changed_aspects"]
    sections.append(
        "- changed aspects (deliberate edits, model switches, compaction): "
        + (
            ", ".join(f"{aspect} {count}" for aspect, count in sorted(changed.items()))
            or "none"
        )
    )
    sections.append("")
    sections.append("## Per model")
    sections.append("")
    sections.append(accounting_table(tables["by_model"], key_label="model"))
    sections.append("")
    sections.append("## Per day")
    sections.append("")
    sections.append(accounting_table(tables["by_day"], key_label="day"))
    sections.append("")
    sections.append("## Per session")
    sections.append("")
    sessions = sorted(tables["by_session"], key=lambda e: -e["waste_tokens"])
    sections.append(accounting_table(sessions, key_label="session"))
    sections.append("")
    return "\n".join(sections)


def example_session_table(
    rows: Sequence[Dict[str, Any]], *, tz: dt.tzinfo, limit: int
) -> str:
    """The first ``limit`` requests of the session with the most waste.

    Times are in ``tz``; ``gap`` is the minutes since the previous request of
    the session. The complete sequence of every session is in
    ``cache_requests.csv``.
    """

    by_session: Dict[Any, List[Dict[str, Any]]] = {}
    for row in rows:
        by_session.setdefault(row.get("session_id"), []).append(row)
    if not by_session:
        return "_No requests._"
    session_id, session_rows = max(
        by_session.items(),
        key=lambda item: sum(r["waste_tokens"] or 0 for r in item[1]),
    )
    header = (
        "#",
        "time",
        "gap",
        "input",
        "cached",
        "cache write",
        "waste",
    )
    body = []
    previous_timestamp: Optional[dt.datetime] = None
    shown = 0
    for index, row in enumerate(session_rows, start=1):
        timestamp = row["timestamp"]
        gap = (
            f"{(timestamp - previous_timestamp).total_seconds() / 60:.0f}m"
            if previous_timestamp is not None
            else "-"
        )
        previous_timestamp = timestamp
        if shown >= limit:
            continue
        shown += 1
        body.append(
            (
                str(index),
                timestamp.astimezone(tz).strftime("%m-%d %H:%M:%S"),
                gap,
                _int(row["input_tokens"]),
                _int(row["cached_tokens"]),
                _int(row["new_tokens"]),
                _int(row["waste_tokens"]),
            )
        )
    if len(session_rows) > limit:
        body.append((f"… ({len(session_rows) - limit} more)", "", "", "", "", "", ""))
    return (
        f"Session `{str(session_id)[:8]}` ({session_rows[0]['model']}, "
        f"{len(session_rows)} requests):\n\n" + _table(header, body)
    )


def render_openai_report(
    tables: Dict[str, List[Dict[str, Any]]],
    evidence: Dict[str, Any],
    rows: Sequence[Dict[str, Any]],
    *,
    meta: Sequence[str],
    tz: dt.tzinfo = dt.timezone.utc,
    example_rows: int = 20,
    ttl_minutes: Optional[float] = cache_accounting.DEFAULT_TTL_MINUTES,
) -> str:
    totals = tables["totals"][0]
    sections = ["# Prompt cache misses on the Codex ChatGPT backend", ""]
    sections.extend(f"- {line}" for line in meta)
    sections.append("")
    sections.append("## Summary")
    sections.append("")
    sections.append(
        f"Across {totals['requests']:,} requests ({totals['input_tokens']:,} input "
        f"tokens, {totals['cached_tokens']:,} served from the prompt cache), the "
        f"conversation grew by {totals['new_tokens']:,} tokens while "
        f"{totals['uncached_tokens']:,} tokens were processed without the cache. "
        f"{totals['waste_tokens']:,} of those had already been sent in an earlier "
        f"request of the same session with an identical prefix "
        f"(cache efficiency {_percent(totals['cache_efficiency'])}, amplification "
        f"{totals['amplification']:.1f}x). Priced at the input instead of the "
        f"cached rate, the waste amounts to {_money(totals.get('waste_cost'))}."
    )
    sections.append("")
    sections.append("## What the client sends")
    sections.append("")
    kinds = evidence["prefix_kinds"]
    sections.append(
        f"Every request carries a stable per-session `prompt_cache_key`, the same "
        f"tools and the same rendered instructions; history only grows between "
        f"requests. Of {evidence['requests']:,} requests, "
        f"{evidence['stable_prefix_requests']:,} were strictly append-only with "
        f"unchanged tools, instructions and parameters. Prefix kinds recorded: "
        + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items()))
        + ". Deliberate changes (model switches, compaction, edits): "
        + (
            ", ".join(
                f"{aspect} {count}"
                for aspect, count in sorted(evidence["changed_aspects"].items())
            )
            or "none"
        )
        + "."
    )
    sections.append("")
    reset_note = (
        "The first request of a session counts all of its uncached input as "
        "cache write."
    )
    if ttl_minutes is not None:
        reset_note += (
            " So does any request more than "
            f"{ttl_minutes:g} minutes after the previous request of its session: "
            "the earlier input is new input again once the cache entry has "
            "expired."
        )
    sections.append("## How to read the tables")
    sections.append("")
    sections.append(
        "Each request is compared with the previous request of the same session. "
        "**Cached** is what the backend served from the prompt cache and "
        "**uncached** the rest of the input, processed at the full input price. "
        "Uncached processing splits into **cache write** — the tokens this request "
        "added, which a working cache processes exactly once — and **waste**: "
        "tokens the same session had already sent in an earlier request with an "
        "identical prefix, processed again because the cached prefix was not "
        "found. **Eff** is cache write over uncached (100 % means nothing was "
        "re-processed) and **ampl.** its inverse, how many times each new token "
        "was processed. **Waste cost** prices the waste at the input instead of "
        "the cached rate. " + reset_note
    )
    sections.append("")
    sections.append("## Per model")
    sections.append("")
    sections.append(accounting_table(tables["by_model"], key_label="model"))
    sections.append("")
    sections.append("## Per day")
    sections.append("")
    sections.append(accounting_table(tables["by_day"], key_label="day"))
    sections.append("")
    sections.append(f"## Example: the first {example_rows} requests of one session")
    sections.append("")
    sections.append(example_session_table(rows, tz=tz, limit=example_rows))
    sections.append("")
    sections.append("## Ask")
    sections.append("")
    sections.append(
        "- Explain why prompts with an identical, append-only prefix and a stable "
        "`prompt_cache_key` are served without the cached prefix on the affected "
        "model lines, and whether long contexts (300k+ tokens) are excluded from "
        "prompt caching or routed without cache affinity.\n"
        "- Confirm which prompt-cache controls the Codex ChatGPT backend honors "
        "(`prompt_cache_key` is accepted; `prompt_cache_options` and "
        "`prompt_cache_breakpoint` are rejected) and whether a different key or "
        "request shape would restore hits.\n"
        "- Advise whether context compaction thresholds should keep requests below "
        "a size at which caching is reliable."
    )
    sections.append("")
    return "\n".join(sections)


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
) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = cost.cache_tables(rows, tz)
    tables["totals"] = cache_accounting.summarize(rows)
    evidence = prefix_evidence(rows)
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
    markdown = render_markdown(
        tables, evidence, title="Prompt-cache accounting", meta=meta
    )
    stats_path = out_dir / "cache_stats.md"
    stats_path.write_text(markdown + "\n", encoding="utf-8")
    outputs["stats"] = stats_path
    if report:
        report_path = out_dir / "openai_prompt_cache_report.md"
        report_path.write_text(
            render_openai_report(
                tables,
                evidence,
                rows,
                meta=meta,
                tz=tz,
                example_rows=example_rows,
                ttl_minutes=ttl_minutes,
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
    )
    totals = cache_accounting.summarize(rows)[0]
    print(
        f"{len(rows)} requests from {log_path} -> {outputs['stats']}\n"
        f"  input {totals['input_tokens']:,}, cached {totals['cached_tokens']:,}, "
        f"cache write {totals['new_tokens']:,}, waste {totals['waste_tokens']:,}, "
        f"efficiency {_percent(totals['cache_efficiency'])}, "
        f"amplification {totals['amplification']:.1f}x"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
