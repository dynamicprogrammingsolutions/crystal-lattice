from __future__ import annotations

import argparse
import sys
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional, Sequence


REPO_ROOT = Path(__file__).resolve().parents[3]
BENCHMARK_DIR = Path(__file__).resolve().parent
if str(BENCHMARK_DIR) not in sys.path:
    sys.path.insert(0, str(BENCHMARK_DIR))

from openai_responses_tier_matrix_store import (  # noqa: E402
    DEFAULT_RESULTS_JSON_PATH,
    aggregate_records,
    load_results_store,
    render_summary_lines,
)


# Adjacent-tier case pairs per auth scope, ordered from lowest to highest
# tier. The speedup check verifies that each higher tier is at least
# ``--min-speedup`` faster than the tier below it.
_TIER_PAIRS: Sequence[tuple[str, str, str]] = (
    ("api", "api-default", "api-priority"),
    ("api", "api-priority", "api-ultrafast"),
    ("chatgpt", "chatgpt-default", "chatgpt-priority"),
    ("chatgpt", "chatgpt-priority", "chatgpt-ultrafast"),
)


def _parse_csv(raw: Optional[str]) -> Optional[set[str]]:
    if not isinstance(raw, str) or not raw.strip():
        return None
    return {item.strip() for item in raw.split(",") if item.strip()}


def _mean_success_duration(records: Sequence[Dict[str, Any]]) -> Optional[float]:
    durations = [
        float(record["duration_seconds"])
        for record in records
        if record.get("status") == "ok"
        and isinstance(record.get("duration_seconds"), (int, float))
    ]
    if not durations:
        return None
    return mean(durations)


def _speedup_check_lines(
    runs: Sequence[Dict[str, Any]],
    *,
    model: str,
    min_speedup: float,
    profiles: Optional[set[str]],
) -> List[str]:
    def records_for(case_name: str) -> List[Dict[str, Any]]:
        return [
            record
            for record in runs
            if record.get("model") == model
            and record.get("case_name") == case_name
            and (profiles is None or record.get("profile") in profiles)
        ]

    lines = [
        f"tier speedup check: model={model} min_speedup={min_speedup:.0%}",
        "scope\tpair\tlow_n\thigh_n\tmean_low_s\tmean_high_s\tspeedup\tverdict",
    ]
    failures: List[str] = []
    for scope, low_case, high_case in _TIER_PAIRS:
        low_records = records_for(low_case)
        high_records = records_for(high_case)
        if not low_records and not high_records:
            continue

        low_mean = _mean_success_duration(low_records)
        high_mean = _mean_success_duration(high_records)
        low_ok = sum(1 for r in low_records if r.get("status") == "ok")
        high_ok = sum(1 for r in high_records if r.get("status") == "ok")

        if low_mean is None or high_mean is None:
            # A higher tier whose runs all errored (for example the backend
            # rejecting ``ultrafast`` with 400) is reported as unavailable
            # rather than crashing the check.
            if low_mean is None and low_records:
                lines.append(
                    f"{scope}\t{low_case} -> {high_case}\t{low_ok}\t{high_ok}\t"
                    f"-\t-\t-\t{low_case} has no successful runs"
                )
            elif high_mean is None and high_records:
                lines.append(
                    f"{scope}\t{low_case} -> {high_case}\t{low_ok}\t{high_ok}\t"
                    f"{low_mean if low_mean is not None else '-'}\t-\t-\t"
                    f"{high_case} rejected/unavailable "
                    f"({len(high_records) - high_ok} errors)"
                )
            else:
                lines.append(
                    f"{scope}\t{low_case} -> {high_case}\t{low_ok}\t{high_ok}\t"
                    f"-\t-\t-\tinsufficient data"
                )
            continue

        speedup = (low_mean - high_mean) / low_mean
        if speedup >= min_speedup:
            verdict = "PASS"
        else:
            verdict = (
                f"FAIL (need >= {min_speedup:.0%})"
                if high_ok
                else "rejected/unavailable"
            )
            if high_ok:
                failures.append(
                    f"{scope}: {high_case} only {speedup:.0%} faster than "
                    f"{low_case} (need >= {min_speedup:.0%})"
                )
        lines.append(
            f"{scope}\t{low_case} -> {high_case}\t{low_ok}\t{high_ok}\t"
            f"{low_mean:.3f}\t{high_mean:.3f}\t{speedup:.0%}\t{verdict}"
        )

    if failures:
        lines.append("tier speedup check: FAIL")
        lines.extend(f"- {failure}" for failure in failures)
    else:
        lines.append("tier speedup check: OK")
    return lines


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize cumulative OpenAI Responses tier benchmark runs."
    )
    parser.add_argument(
        "--results-json",
        default=str(DEFAULT_RESULTS_JSON_PATH),
        help="Path to the cumulative JSON results store.",
    )
    parser.add_argument("--profiles", help="Comma-separated profile filter.")
    parser.add_argument("--models", help="Comma-separated model filter.")
    parser.add_argument("--case-names", help="Comma-separated case-name filter.")
    parser.add_argument("--output", help="Optional path to save the summary text.")
    parser.add_argument(
        "--speedup-check",
        metavar="MODEL",
        help=(
            "Verify adjacent tier latency for MODEL: each higher tier "
            "(priority, ultrafast) must be at least --min-speedup faster "
            "than the tier below it, per auth scope with recorded runs."
        ),
    )
    parser.add_argument(
        "--min-speedup",
        type=float,
        default=0.20,
        help=(
            "Minimum required relative latency improvement for a higher "
            "tier in --speedup-check mode (default: 0.20 = 20%%)."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    results_json_path = Path(args.results_json).expanduser()
    payload = load_results_store(results_json_path)
    runs = payload.get("runs") or []

    if args.speedup_check:
        lines = _speedup_check_lines(
            runs,
            model=args.speedup_check,
            min_speedup=args.min_speedup,
            profiles=_parse_csv(args.profiles),
        )
        text = "\n".join(lines)
        if args.output:
            output_path = Path(args.output).expanduser()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(text, encoding="utf-8")
        print(text)
        if any(line.startswith("tier speedup check: FAIL") for line in lines):
            return 1
        return 0

    summaries = aggregate_records(
        runs,
        profiles=_parse_csv(args.profiles),
        models=_parse_csv(args.models),
        case_names=_parse_csv(args.case_names),
    )
    lines = list(render_summary_lines(summaries))
    text = "\n".join(lines)
    if args.output:
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
