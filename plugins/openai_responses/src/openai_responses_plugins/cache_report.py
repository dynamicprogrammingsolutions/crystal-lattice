"""Shared rendering of the prompt-cache accounting terms.

Both prompt-cache statistics entry points — the OpenAI Responses request
debug log (``scripts/cache_stats.py``) and the ChatGPT usage journal
(``scripts/reconstruct_chatgpt_api_equivalent_usage.py``) — account requests
with :mod:`cache_accounting` and render the same six values with this module:
three raw values per request (input, cached, new) and three derived ones
(uncached, waste, efficiency). Reports and the markdown statistics carry only
these six values; the priced waste and the amplification stay in the CSVs.

Period arguments (``NAME=FROM=TO``) are parsed here as well so both scripts
accept the same boundaries (``chatgpt_usage_cost.parse_boundary``).
"""

from __future__ import annotations

import collections
import datetime as dt
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import cache_accounting

# Prompts below this size are rarely served from the cache; sessions whose
# largest request is smaller are left out of the coverage figures.
DEFAULT_MIN_INPUT_TOKENS = 10_000

TABLE_HEADER: Tuple[str, ...] = (
    "requests",
    "input",
    "cached",
    "new",
    "uncached",
    "waste",
    "efficiency",
)

# Columns of the per-period comparison CSV (one row per period and model).
PERIOD_CSV_COLUMNS: Tuple[str, ...] = (
    "period",
    "key",
    "requests",
    "input_tokens",
    "cached_tokens",
    "cached_fraction",
    "uncached_tokens",
    "new_tokens",
    "waste_tokens",
    "cache_efficiency",
    "amplification",
)


# --------------------------------------------------------------------------- #
# Period arguments
# --------------------------------------------------------------------------- #


def parse_period_args(values: Sequence[str]) -> List[Tuple[str, str, str]]:
    """Parse ``name=from=to`` period arguments (exits with a usage error when malformed)."""

    periods: List[Tuple[str, str, str]] = []
    for value in values:
        parts = value.split("=")
        if len(parts) != 3 or not all(part.strip() for part in parts):
            raise SystemExit(
                f"--period expects name=from=to (got {value!r}); boundaries accept "
                "start/end/now, end-24h, ISO dates or datetimes"
            )
        periods.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
    return periods


def slugify(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")
    return slug or "period"


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #


def int_text(value: Any) -> str:
    return f"{value:,}" if isinstance(value, int) else "-"


def percent_text(value: Any, *, digits: int = 0) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value * 100:.{digits}f}%"
    return "-"


def ttl_text(ttl_minutes: Optional[float], *, disabled: str = "the cache TTL") -> str:
    if ttl_minutes is None:
        return disabled
    return f"{ttl_minutes:g} minutes"


def markdown_table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def row_values(entry: Dict[str, Any]) -> Tuple[str, ...]:
    """The six values of one accounting table row."""

    return (
        str(entry["requests"]),
        int_text(entry["input_tokens"]),
        int_text(entry["cached_tokens"]),
        int_text(entry["new_tokens"]),
        int_text(entry["uncached_tokens"]),
        int_text(entry["waste_tokens"]),
        percent_text(entry.get("cache_efficiency")),
    )


def accounting_table(table: Sequence[Dict[str, Any]], *, key_label: str) -> str:
    rows = [(str(entry["key"]),) + row_values(entry) for entry in table]
    return markdown_table((key_label, *TABLE_HEADER), rows)


def totals_sentence(totals: Dict[str, Any]) -> str:
    return (
        f"Across {totals['requests']:,} requests with {totals['input_tokens']:,} "
        f"input tokens, the backend served {totals['cached_tokens']:,} tokens "
        f"from the prompt cache. The requests added {totals['new_tokens']:,} "
        f"tokens of new input, yet {totals['uncached_tokens']:,} tokens were "
        f"processed without the cache; {totals['waste_tokens']:,} of those had "
        f"already been sent in an earlier request of the same session with an "
        f"identical prefix (cache efficiency "
        f"{percent_text(totals.get('cache_efficiency'))})."
    )


# --------------------------------------------------------------------------- #
# Explanations
# --------------------------------------------------------------------------- #

HOW_TO_READ = (
    "Each request is compared with the previous request of the same session. "
    "**Input** is the request's input tokens and **cached** the tokens the "
    "backend served from the prompt cache. **New** is the input the request "
    "added — everything beyond the previous request's input, or beyond the "
    "cached tokens when the previous input is no longer the baseline — and it "
    "is what a working cache has to process once. **Uncached** is input minus "
    "cached: the tokens processed at the full input price. **Waste** is "
    "uncached minus new: input the same session had already sent earlier, "
    "processed again because the cached prefix was not found. **Efficiency** "
    "is new over uncached; 100 % means nothing was processed twice."
)


def efficiency_example(ttl_minutes: Optional[float]) -> str:
    ttl = ttl_text(ttl_minutes)
    return (
        "Example: a session whose three requests have 100k, 103k and 106k input "
        "tokens adds 100k + 3k + 3k of new input. When every prefix is served "
        "from the cache, the cached tokens are 0, 100k and 103k, the uncached "
        "tokens are 100k + 3k + 3k, nothing is processed twice and the "
        "efficiency is 100 %. If the second request is served without its "
        "prefix (0 cached tokens instead of 100k), those 100k input tokens are "
        "processed a second time and the efficiency drops to 106k / 206k ≈ 52 %. "
        "The recorded sessions sit far below that: a few thousand new tokens per "
        "request against 200k–400k input tokens processed again."
        " The first request of a session counts all of its uncached input as "
        f"new, and so does a request more than {ttl} after the previous one: by "
        "then the cache entry is presumed expired and the earlier input is new "
        "input again."
    )


def details_block(ttl_minutes: Optional[float]) -> str:
    ttl = ttl_text(ttl_minutes, disabled="disabled")
    return (
        "Values per request — raw: input, cached, new; derived: uncached, waste, "
        "efficiency.\n\n"
        "- `input` — the request's input tokens.\n"
        "- `cached` — the backend-reported `cached_tokens`.\n"
        "- `new = input − max(baseline, cached)` where the baseline is the input "
        "of the previous request of the same session, or 0 for the first request "
        "of a session, after a model switch, after an input shrink (compaction or "
        f"history edit) and when more than {ttl} passed since the previous request.\n"
        "- `uncached = input − cached`.\n"
        "- `waste = input − new − cached` (never negative, because `new` is at "
        "most `input − cached`).\n"
        "- `efficiency = new / uncached` (undefined when nothing is uncached).\n\n"
        "Table rows sum the per-request values of their group; the row's "
        "efficiency is summed new over summed uncached. The `cache write` shown "
        "in the application's message footer is `new` whenever the backend "
        "reports no write charge of its own; the backend's `cache_write_tokens` "
        "is not part of these tables."
    )


# --------------------------------------------------------------------------- #
# Evidence helpers
# --------------------------------------------------------------------------- #


def prefix_evidence(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize what the debug log recorded about client-side prefix stability."""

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


def prefix_evidence_lines(evidence: Dict[str, Any]) -> List[str]:
    kinds = evidence["prefix_kinds"]
    return [
        f"requests: {evidence['requests']}; append-only with unchanged tools, "
        f"instructions and parameters: {evidence['stable_prefix_requests']}",
        "prefix kinds: "
        + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())),
        "changed aspects (deliberate edits, model switches, compaction): "
        + (
            ", ".join(
                f"{aspect} {count}"
                for aspect, count in sorted(evidence["changed_aspects"].items())
            )
            or "none"
        ),
    ]


def session_cache_coverage(
    rows: Sequence[Dict[str, Any]],
    *,
    cached_field: str = "cached_tokens",
    min_input_tokens: int = DEFAULT_MIN_INPUT_TOKENS,
) -> List[Dict[str, Any]]:
    """Per model: multi-request sessions and those served cached tokens at least once.

    A session counts when it has more than one request and its largest
    request has at least ``min_input_tokens`` input tokens — smaller prompts
    are rarely served from the cache and would dilute the figure. The model
    of a session is its most frequent model.
    """

    sizes: Dict[Any, int] = collections.Counter(
        row.get("session_id") for row in rows if row.get("session_id") is not None
    )
    largest: Dict[Any, int] = {}
    served: set = set()
    models: Dict[Any, collections.Counter] = collections.defaultdict(
        collections.Counter
    )
    for row in rows:
        session_id = row.get("session_id")
        if session_id is None:
            continue
        largest[session_id] = max(
            largest.get(session_id, 0), int(row.get("input_tokens") or 0)
        )
        models[session_id][str(row.get("model") or "")] += 1
        if (row.get(cached_field) or 0) > 0:
            served.add(session_id)
    result: Dict[str, Dict[str, int]] = {}
    for session_id, count in sizes.items():
        if count < 2 or largest[session_id] < min_input_tokens:
            continue
        model = models[session_id].most_common(1)[0][0]
        entry = result.setdefault(model, {"sessions": 0, "served": 0})
        entry["sessions"] += 1
        if session_id in served:
            entry["served"] += 1
    return [
        {"model": model, **entry}
        for model, entry in sorted(
            result.items(), key=lambda item: -item[1]["sessions"]
        )
    ]


def coverage_sentence(
    coverage: Sequence[Dict[str, Any]], *, min_input_tokens: int
) -> str:
    sessions = sum(entry["sessions"] for entry in coverage)
    served = sum(entry["served"] for entry in coverage)
    per_model = ", ".join(
        f"{entry['model']} {entry['served']} of {entry['sessions']}"
        for entry in coverage
    )
    return (
        f"{served} of {sessions} multi-request sessions with at least "
        f"{min_input_tokens:,} input tokens received cached tokens at least once"
        + (f" ({per_model})" if per_model else "")
    )


def journal_basis(
    rows: Sequence[Dict[str, Any]], *, cached_field: str = "cached_tokens_corrected"
) -> List[str]:
    """Data-basis lines for accounting rows reconstructed from the usage journal."""

    sources: Dict[str, int] = collections.Counter(
        str(row.get("cached_tokens_source") or "unknown") for row in rows
    )
    coverage = session_cache_coverage(rows, cached_field=cached_field)
    return [
        "source: the ChatGPT usage journal (`request_usage` records); `cached` is "
        "the backend-reported `cached_tokens` of the record, or the gap-corrected "
        "estimate for records without a backend counter",
        "cached-token source of the rows: "
        + ", ".join(f"{source} {count}" for source, count in sorted(sources.items())),
        "prefix stability is not verified by content for journal rows (no request "
        "debug log); `new` and `waste` rely on the session id and the TTL rule",
        coverage_sentence(
            coverage, min_input_tokens=DEFAULT_MIN_INPUT_TOKENS
        ).capitalize()
        + " (a session's model is its most frequent model)",
    ]


# --------------------------------------------------------------------------- #
# Statistics document
# --------------------------------------------------------------------------- #


def render_stats(
    tables: Dict[str, List[Dict[str, Any]]],
    *,
    title: str,
    meta: Sequence[str],
    basis: Sequence[str] = (),
    basis_heading: str = "Data basis",
    ttl_minutes: Optional[float] = cache_accounting.DEFAULT_TTL_MINUTES,
    sessions: bool = True,
) -> str:
    """Markdown statistics: how to read, totals, data basis, per model/day/session."""

    sections = [f"# {title}", ""]
    sections.extend(f"- {line}" for line in meta)
    sections.append("")
    sections.append(HOW_TO_READ)
    sections.append("")
    sections.append(efficiency_example(ttl_minutes))
    sections.append("")
    sections.append("## Totals")
    sections.append("")
    sections.append(accounting_table(tables["totals"], key_label="scope"))
    sections.append("")
    if basis:
        sections.append(f"## {basis_heading}")
        sections.append("")
        sections.extend(f"- {line}" for line in basis)
        sections.append("")
    sections.append("## Per model")
    sections.append("")
    sections.append(accounting_table(tables["by_model"], key_label="model"))
    sections.append("")
    sections.append("## Per day")
    sections.append("")
    sections.append(accounting_table(tables["by_day"], key_label="day"))
    sections.append("")
    if sessions:
        sections.append("## Per session")
        sections.append("")
        ordered = sorted(tables["by_session"], key=lambda e: -(e["waste_tokens"] or 0))
        sections.append(accounting_table(ordered, key_label="session"))
        sections.append("")
    sections.append("## Details")
    sections.append("")
    sections.append(details_block(ttl_minutes))
    sections.append("")
    return "\n".join(sections)


def example_session_table(
    rows: Sequence[Dict[str, Any]],
    *,
    tz: dt.tzinfo,
    limit: int,
    cached_field: str = "cached_tokens",
) -> str:
    """The first ``limit`` requests of the session with the most waste.

    Times are in ``tz``; ``gap`` is the minutes since the previous request of
    the session. The complete sequence of every session is in the requests CSV.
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
    header = ("#", "time", "gap", "input", "cached", "new")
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
                int_text(row["input_tokens"]),
                int_text(row.get(cached_field)),
                int_text(row["new_tokens"]),
            )
        )
    if len(session_rows) > limit:
        body.append((f"… ({len(session_rows) - limit} more)", "", "", "", "", ""))
    return (
        f"Session `{str(session_id)[:8]}` ({session_rows[0]['model']}, "
        f"{len(session_rows)} requests):\n\n" + markdown_table(header, body)
    )


# --------------------------------------------------------------------------- #
# Period comparison
# --------------------------------------------------------------------------- #


def period_model_rows(
    period_rows: Mapping[str, Sequence[Dict[str, Any]]],
    *,
    cached_field: str = "cached_tokens",
    min_requests: int = 1,
) -> List[Dict[str, Any]]:
    """Per-period accounting rows: a ``period`` row for all requests, then one per model."""

    result: List[Dict[str, Any]] = []
    for name, rows in period_rows.items():
        # The period's own total is kept regardless of the request threshold.
        for entry in cache_accounting.summarize(rows, cached_field=cached_field):
            result.append({"period": name, **entry})
        for entry in cache_accounting.summarize(
            rows, "model", cached_field=cached_field
        ):
            if entry["requests"] >= min_requests:
                result.append({"period": name, **entry})
    return result


def period_table(
    period_rows: Mapping[str, Sequence[Dict[str, Any]]],
    *,
    cached_field: str = "cached_tokens",
    min_requests: int = 1,
) -> str:
    rows = [
        (str(entry["period"]), str(entry["key"])) + row_values(entry)
        for entry in period_model_rows(
            period_rows, cached_field=cached_field, min_requests=min_requests
        )
    ]
    return markdown_table(("period", "model", *TABLE_HEADER), rows)


def earlier_periods_paragraph(
    period_rows: Mapping[str, Sequence[Dict[str, Any]]],
    *,
    cached_field: str = "cached_tokens",
) -> str:
    first = min(
        (row["timestamp"] for rows in period_rows.values() for row in rows),
        default=None,
    )
    since = f"reaches back to {first:%Y-%m-%d}" if first else "is empty"
    compared = [row for rows in period_rows.values() for row in rows]
    coverage = session_cache_coverage(compared, cached_field=cached_field)
    return (
        f"The request debug log covers only the period above. The usage journal "
        f"{since} with the backend's cached-token counter on every request, so "
        "the same accounting can be run per earlier period. Prefix stability is "
        "not verified by content for those requests — the debug log did not "
        "exist — but the client sent the same growing history per session. "
        "Whether the cache served those sessions differs by model line: "
        + coverage_sentence(coverage, min_input_tokens=DEFAULT_MIN_INPUT_TOKENS)
        + "."
    )


# --------------------------------------------------------------------------- #
# Dated client-side changes
# --------------------------------------------------------------------------- #


def change_step_rows(
    rows: Sequence[Dict[str, Any]],
    change_at: dt.datetime,
    *,
    hours: float = 24.0,
    cached_field: str = "cached_tokens",
    min_requests: int = 1,
) -> List[Dict[str, Any]]:
    """Per-model accounting for the ``hours`` before and after a change.

    The step in the cached share of the input across the change is the part
    of the misses the change accounts for.
    """

    window = dt.timedelta(hours=hours)
    sides = (
        (
            "before",
            [r for r in rows if change_at - window <= r["timestamp"] < change_at],
        ),
        (
            "after",
            [r for r in rows if change_at <= r["timestamp"] < change_at + window],
        ),
    )
    result: List[Dict[str, Any]] = []
    for side, side_rows in sides:
        for entry in cache_accounting.summarize(
            side_rows, "model", cached_field=cached_field
        ):
            if entry["requests"] >= min_requests:
                result.append({"side": side, **entry})
    return result


def change_step_table(step_rows: Sequence[Dict[str, Any]]) -> str:
    rows = [
        (str(entry["key"]), str(entry["side"])) + row_values(entry)
        for entry in step_rows
    ]
    return markdown_table(("model", "window", *TABLE_HEADER), rows)


def change_step_sentence(step_rows: Sequence[Dict[str, Any]]) -> str:
    """Cached share of the input before → after, for models measured on both sides."""

    shares: Dict[str, Dict[str, Tuple[int, int]]] = {}
    for entry in step_rows:
        shares.setdefault(str(entry["key"]), {})[entry["side"]] = (
            entry["cached_tokens"],
            entry["input_tokens"],
        )
    parts = []
    for model, sides in shares.items():
        if (
            "before" in sides
            and "after" in sides
            and sides["before"][1]
            and sides["after"][1]
        ):
            parts.append(
                f"{model} {100 * sides['before'][0] / sides['before'][1]:.0f} % → "
                f"{100 * sides['after'][0] / sides['after'][1]:.0f} %"
            )
    if not parts:
        return "No model has requests on both sides of the change."
    return (
        "Cached share of the input before → after the change: " + ", ".join(parts) + "."
    )


def render_change(change: Dict[str, Any]) -> List[str]:
    """Sections for one dated client-side change (``at``, ``description``, ``step_rows``)."""

    change_at: dt.datetime = change["at"]
    hours = float(change.get("hours") or 24.0)
    window = dt.timedelta(hours=hours)
    step_rows = change["step_rows"]
    sections = [
        f"## Client-side change on {change_at:%Y-%m-%d}",
        "",
        str(change["description"]),
        "",
        f"Accounting for the {hours:g} hours before ({change_at - window:%Y-%m-%d %H:%M} "
        f".. {change_at:%Y-%m-%d %H:%M}) and after ({change_at:%Y-%m-%d %H:%M} .. "
        f"{change_at + window:%Y-%m-%d %H:%M}), per model:",
        "",
    ]
    if step_rows:
        sections.append(change_step_table(step_rows))
        sections.append("")
        sections.append(change_step_sentence(step_rows))
    else:
        sections.append("_No requests in either window._")
    sections.append("")
    return sections


# --------------------------------------------------------------------------- #
# Evidence report
# --------------------------------------------------------------------------- #


def render_openai_report(
    tables: Dict[str, List[Dict[str, Any]]],
    evidence: Dict[str, Any],
    rows: Sequence[Dict[str, Any]],
    *,
    meta: Sequence[str],
    tz: dt.tzinfo = dt.timezone.utc,
    example_rows: int = 20,
    ttl_minutes: Optional[float] = cache_accounting.DEFAULT_TTL_MINUTES,
    period_rows: Optional[Mapping[str, Sequence[Dict[str, Any]]]] = None,
    period_cached_field: str = "cached_tokens",
    period_min_requests: int = 1,
    period_basis: Sequence[str] = (),
    changes: Sequence[Dict[str, Any]] = (),
) -> str:
    totals = tables["totals"][0]
    sections = ["# Prompt cache misses on the Codex ChatGPT backend", ""]
    sections.extend(f"- {line}" for line in meta)
    sections.append("")
    sections.append("## Summary")
    sections.append("")
    sections.append(totals_sentence(totals))
    sections.append("")
    sections.append("## What the client sends")
    sections.append("")
    sections.append(
        "Every request carries a stable per-session `prompt_cache_key`, the same "
        "tools and the same rendered instructions; history only grows between "
        f"requests. Of {evidence['requests']:,} requests, "
        f"{evidence['stable_prefix_requests']:,} were strictly append-only with "
        "unchanged tools, instructions and parameters. Prefix kinds recorded: "
        + ", ".join(
            f"{kind} {count}"
            for kind, count in sorted(evidence["prefix_kinds"].items())
        )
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
    sections.append("## How to read the tables")
    sections.append("")
    sections.append(HOW_TO_READ)
    sections.append("")
    sections.append(efficiency_example(ttl_minutes))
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
    if period_rows:
        sections.append("## Earlier periods (usage journal)")
        sections.append("")
        sections.append(
            earlier_periods_paragraph(period_rows, cached_field=period_cached_field)
        )
        sections.append("")
        sections.extend(f"- {line}" for line in period_basis)
        sections.append("")
        sections.append(
            period_table(
                period_rows,
                cached_field=period_cached_field,
                min_requests=period_min_requests,
            )
        )
        sections.append("")
    for change in changes:
        sections.extend(render_change(change))
    sections.append("## Details")
    sections.append("")
    sections.append(details_block(ttl_minutes))
    sections.append("")
    sections.append("## Ask")
    sections.append("")
    sections.append(
        "- Explain why prompts with an identical, append-only prefix and a stable "
        "`prompt_cache_key` are served without the cached prefix on the affected "
        "model lines, and whether long contexts (300k+ tokens) are excluded from "
        "prompt caching or routed without cache affinity.\n"
        "- Confirm where the `instructions` parameter is placed relative to the "
        "input for each model line, and whether it belongs to the cacheable "
        "prefix.\n"
        "- Confirm which prompt-cache controls the Codex ChatGPT backend honors "
        "(`prompt_cache_key` is accepted; `prompt_cache_options` and "
        "`prompt_cache_breakpoint` are rejected) and whether a different key or "
        "request shape would restore hits.\n"
        "- Advise whether context compaction thresholds should keep requests below "
        "a size at which caching is reliable."
    )
    sections.append("")
    return "\n".join(sections)
