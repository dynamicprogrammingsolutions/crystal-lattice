#!/usr/bin/env python3
"""Report API-equivalent ChatGPT usage cost per 1% of plan limit for one period.

Reads a per-request CSV produced by ``reconstruct_chatgpt_api_equivalent_usage.py``,
re-runs the percent-drop attribution for that period, and writes next to it:

* ``<period>.percent_events.csv`` — one row per observed percent-drop event;
* ``<period>.percent_points.csv`` — one row per 1% point (multi-point events
  split evenly), the intermediary report that is easy to interpret;
* ``<period>.report.md`` — headline figures, per-model, per-model burn and
  per-day tables, and the parameters used.

With ``--summary-csv`` the headline row is upserted into a shared summary CSV
so several periods can be compared side by side.

Example:

    python scripts/report_chatgpt_usage_per_percent.py \
        --requests-csv out/usage/sep_oct.requests.csv --period-name sep_oct \
        --out-dir out/usage --summary-csv out/usage/summary.csv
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

from openai_responses_plugins import chatgpt_usage_cost as cost  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Attribute per-request API-equivalent cost to 1% plan-limit drops for one period."
    )
    parser.add_argument(
        "--requests-csv",
        required=True,
        help="Per-period CSV from the reconstruct script.",
    )
    parser.add_argument(
        "--period-name",
        required=True,
        help="Period label used in outputs and the summary.",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Directory for the event/point CSVs and the report.",
    )
    parser.add_argument(
        "--summary-csv",
        default=None,
        help="Shared summary CSV to upsert the period row into.",
    )
    parser.add_argument(
        "--model-purity",
        type=float,
        default=0.8,
        help="Minimum dominant-model cost share for an event to count in the per-model burn table (default: 0.8).",
    )
    parser.add_argument(
        "--parameters",
        default="",
        help="Free-form text recorded in the report (for example the correction parameters used).",
    )
    parser.add_argument(
        "--time-zone",
        default="local",
        help="local, utc, or an IANA zone name (for per-day table).",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Suppress the headline line."
    )
    return parser


def _fmt_money(value: float) -> str:
    return f"${value:,.2f}"


def _fmt_per_point(value: float) -> str:
    return f"${value:,.3f}"


def render_markdown(
    summary: Dict[str, Any],
    events: List[Dict[str, Any]],
    tz: dt.tzinfo,
    *,
    model_purity: float,
    parameters: str,
    requests_csv: Path,
) -> str:
    by_model = summary["_by_model"]
    days = cost.per_day_table(summary["_rows"], events, tz)
    models = cost.model_point_table(events, purity=model_purity)
    lines: List[str] = []
    lines.append(f"# ChatGPT API-equivalent usage per 1% — `{summary['period']}`")
    lines.append("")
    lines.append(
        f"- Period (local): {summary['start_local']} → {summary['end_local']} (end exclusive)"
    )
    lines.append(f"- Plan types: {summary['plan_types'] or 'n/a'}")
    lines.append(f"- Per-request CSV: `{requests_csv.name}`")
    if parameters:
        lines.append(f"- Parameters: {parameters}")
    lines.append("")
    lines.append("## Headline")
    lines.append("")
    lines.append(
        f"- Requests: {summary['requests']:,} (excluded at 0% remaining: {summary['requests_excluded']:,}; "
        f"assigned to a drop: {summary['requests_assigned']:,})"
    )
    lines.append(
        f"- Cost: total {_fmt_money(summary['cost_total'])}, excluded {_fmt_money(summary['cost_excluded'])}, "
        f"assigned {_fmt_money(summary['cost_assigned'])}, trailing unassigned "
        f"{_fmt_money(summary['cost_unassigned_trailing'])}"
    )
    lines.append(
        f"- Plan windows: {summary['window_resets']} resets, {summary['events']} drop events, "
        f"{summary['points_total']:.0f} points observed ({summary['points_counted']:.0f} counted, "
        f"{summary['points_credit_funded']:.0f} credit-funded/excluded)"
    )
    lines.append("")
    lines.append(
        f"- **API-equivalent cost per 1%: {_fmt_per_point(summary['cost_per_point'])}** "
        f"(median event: {_fmt_per_point(summary['median_event_cost_per_point'])}; "
        f"without cache-write model: {_fmt_per_point(summary['cost_per_point_without_cache_write_model'])})"
    )
    lines.append(
        f"- Requests per 1%: {summary['requests_per_point']:.1f}; "
        f"tokens per 1%: {summary['tokens_per_point'] / 1e6:.2f}M"
    )
    lines.append("")
    lines.append("## Per model (all requests in period)")
    lines.append("")
    lines.append(
        "| Model | Requests | Excluded | Input+output tokens | Cost total | Cost assigned |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|")
    for model, data in sorted(by_model.items(), key=lambda item: -item[1]["cost"]):
        lines.append(
            f"| {model} | {int(data['requests']):,} | {int(data['excluded']):,} | "
            f"{data['tokens'] / 1e6:.1f}M | {_fmt_money(data['cost'])} | {_fmt_money(data['cost_assigned'])} |"
        )
    lines.append("")
    lines.append(
        f"## Per-model burn (events with ≥ {model_purity:.0%} dominant-model cost share)"
    )
    lines.append("")
    lines.append(
        "| Model | Events | Points | Cost | $/1% | Requests/1% | Input tokens/1% | Avg input/request |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for entry in models:
        lines.append(
            f"| {entry['model']} | {int(entry['events'])} | {entry['points']:.0f} | {_fmt_money(entry['cost'])} | "
            f"{_fmt_per_point(entry['cost_per_point'])} | {entry['requests_per_point']:.1f} | "
            f"{entry['input_tokens_per_point'] / 1e6:.2f}M | {entry['avg_input_tokens'] / 1e3:.0f}k |"
        )
    if not models:
        lines.append("| _no near-single-model events_ | | | | | | | |")
    lines.append("")
    lines.append("## Per day (local)")
    lines.append("")
    lines.append("| Day | Requests | Cost assigned | Points | $/1% |")
    lines.append("|---|---:|---:|---:|---:|")
    for entry in days:
        per_point = (
            _fmt_per_point(entry["cost_per_point"])
            if entry["cost_per_point"] is not None
            else "—"
        )
        lines.append(
            f"| {entry['day']} | {int(entry['requests']):,} | {_fmt_money(entry['cost_assigned'])} | "
            f"{entry['points']:.0f} | {per_point} |"
        )
    lines.append("")
    lines.append("## Method")
    lines.append("")
    lines.append(
        "Cost per 1% = cost of the requests assigned to counted percent drops ÷ counted points. "
        "A drop event is the first request whose `used_percent` reading raises the running maximum of the "
        "current plan window; every request since the previous event (including the triggering one) is assigned "
        "to it. Requests made while a window was already at 0% remaining are excluded, and drop events whose "
        "requests were all excluded (credit-funded) do not count toward the points. Trailing requests after the "
        "last event of a window stay unassigned. Multi-point events are split evenly across their points in the "
        "points CSV."
    )
    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tz = cost.resolve_time_zone(args.time_zone)
    requests_csv = Path(args.requests_csv)
    if not requests_csv.exists():
        print(f"requests csv not found: {requests_csv}", file=sys.stderr)
        return 2
    rows = cost.rows_from_csv(requests_csv)
    if not rows:
        print(f"no rows in {requests_csv}", file=sys.stderr)
        return 2
    start = rows[0]["timestamp"]
    end = rows[-1]["timestamp"] + dt.timedelta(seconds=1)

    events, unassigned = cost.attribute_percent_drops(rows)
    events = cost.finalize_events(events, rows)
    summary = cost.summarize_period(
        args.period_name, rows, events, unassigned, start, end, tz
    )
    summary["_rows"] = rows

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = (
        requests_csv.name[: -len(".requests.csv")]
        if requests_csv.name.endswith(".requests.csv")
        else requests_csv.stem
    )
    cost.write_csv(
        out_dir / f"{base}.percent_events.csv", cost.EVENT_CSV_COLUMNS, events
    )
    cost.write_csv(
        out_dir / f"{base}.percent_points.csv",
        cost.POINT_CSV_COLUMNS,
        cost.expand_points(events),
    )
    report = render_markdown(
        summary,
        events,
        tz,
        model_purity=args.model_purity,
        parameters=args.parameters,
        requests_csv=requests_csv,
    )
    (out_dir / f"{base}.report.md").write_text(report, encoding="utf-8")
    if args.summary_csv:
        cost.write_summary_csv(args.summary_csv, summary)
    if not args.quiet:
        print(
            f"{args.period_name}: {summary['requests']:,} requests, {summary['points_counted']:.0f} points counted, "
            f"{_fmt_money(summary['cost_assigned'])} assigned -> {_fmt_per_point(summary['cost_per_point'])}/1% "
            f"(median {_fmt_per_point(summary['median_event_cost_per_point'])}); "
            f"report {out_dir / f'{base}.report.md'}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
