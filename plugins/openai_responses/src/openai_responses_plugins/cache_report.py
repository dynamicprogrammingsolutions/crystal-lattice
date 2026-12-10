"""Shared rendering of the prompt-cache accounting terms.

Both prompt-cache statistics entry points — the OpenAI Responses request
debug log (``scripts/cache_stats.py``) and the ChatGPT usage journal
(``scripts/reconstruct_chatgpt_api_equivalent_usage.py``) — account requests
with :mod:`cache_accounting` and render the same six values with this module:
three raw values per request (input, cached, new) and three derived ones
(uncached, waste, efficiency). The markdown statistics and the per-period CSV
carry only these six values; the priced waste and the amplification stay in
the other CSVs.

Period arguments (``NAME=FROM=TO``) are parsed here as well so both scripts
accept the same boundaries (``chatgpt_usage_cost.parse_boundary``).
"""

from __future__ import annotations

import collections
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
        "efficiency is summed new over summed uncached. The backend reports no "
        "`cache_write_tokens`; `new` is the input a cache write would have to "
        "cover once."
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
