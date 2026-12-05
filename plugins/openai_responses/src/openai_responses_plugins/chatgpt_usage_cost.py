"""Reconstruct API-equivalent usage cost from the ChatGPT usage journal.

The journal appended by ``chatgpt_usage_journal`` records every ChatGPT-backed
response with its token usage, the journal-time cached-token estimate, and the
plan-limit snapshot observed on the same response. This module turns those
records into per-request cost rows and attributes the rows to observed
plan-limit percentage drops so an API-equivalent cost per 1% of plan usage can
be reported for arbitrary periods.

Everything here is generic and side-effect free: callers pass the journal
path, the pricing snapshot, the correction parameters, and the periods. The
maintainer scripts in ``scripts/`` are thin CLI wrappers around these helpers.

Correction model
----------------

* Cached-read tokens use the backend-reported
  ``usage.input_tokens_details.cached_tokens`` whenever the journal record
  carries it; that counter is what the prompt cache actually served and is
  trusted as is. Only records without it fall back to the journal-time
  ``estimated_cached_tokens`` (the previous request's input size), and for
  those the estimate is treated as expired and set to ``0`` when the previous
  request of the same session is older than ``cache_gap_minutes``. The
  ``cached_tokens_source`` column records which of ``backend``, ``estimated``,
  or ``none`` applied.
* ChatGPT-backed usage never reports ``cache_write_tokens``. With
  ``cache_write_model="non_cached_input"`` the non-cached input tokens of
  requests with at least ``cache_write_min_tokens`` input tokens are modeled
  as billable cache writes (priced at the published cache-write rate, falling
  back to the input rate like the runtime estimator). ``"none"`` keeps only the
  reported cache-write counter.
* Requests made while a plan window was already exhausted (``used_percent >=
  100`` on the primary or secondary window before the request) are excluded
  from the per-percent statistics; they were funded by credits or rejected.

Percent-drop attribution
------------------------

``used_percent`` is an integer reading that jitters by a point under
concurrency and resets when the plan window rolls over. Within one window the
running maximum is tracked; a reading at least ``window_reset_threshold``
points below the running maximum (or a window-identity change) starts a new
window. A drop event is the first request whose reading raises the running
maximum; every request since the previous event, including the triggering one,
is assigned to that event. Trailing requests after the last event of a window
(plateaus at 100%, credit-funded bursts) stay unassigned.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import statistics
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

from .cache_accounting import (
    ACCOUNTING_FIELDS,
    DEFAULT_TTL_MINUTES,
    WASTE_TOKENS,
    annotate_sequence,
    summarize,
)
from .openai_responses_pricing import (
    load_pricing_snapshot,
    normalize_service_tier,
    resolve_pricing_entry,
)

CACHE_WRITE_MODELS = ("none", "non_cached_input")

REQUEST_CSV_COLUMNS: Tuple[str, ...] = (
    "timestamp_utc",
    "timestamp_local",
    "session_id",
    "working_directory",
    "response_id",
    "model",
    "service_tier_reported",
    "reasoning_mode",
    "plan_type",
    "window_minutes_primary",
    "window_minutes_secondary",
    "used_percent_reading",
    "used_percent_secondary_reading",
    "resets_at_primary",
    "level_before",
    "level_after",
    "window_reset",
    "excluded_at_zero_remaining",
    "event_id",
    "event_points",
    "input_tokens",
    "output_tokens",
    "reasoning_tokens",
    "cached_tokens_journal",
    "estimated_cached_tokens_journal",
    "cached_tokens_backend_reported",
    "cached_tokens_source",
    "cache_write_tokens_reported",
    "cache_gap_minutes",
    "cache_gap_rule_applied",
    "cached_tokens_corrected",
    "cache_write_tokens_modeled",
    *ACCOUNTING_FIELDS,
    "ordinary_input_tokens",
    "price_input_per_1m",
    "price_cached_per_1m",
    "price_cache_write_per_1m",
    "price_output_per_1m",
    "cost_input",
    "cost_cached",
    "cost_cache_write",
    "cost_output",
    "cost_total",
    "cost_total_without_cache_write_model",
    "estimated_cost_journal",
)

EVENT_CSV_COLUMNS: Tuple[str, ...] = (
    "event_id",
    "timestamp_utc",
    "timestamp_local",
    "from_level",
    "to_level",
    "points",
    "event_kind",
    "cost_assigned",
    "requests_assigned",
    "requests_excluded",
    "input_tokens_assigned",
    "output_tokens_assigned",
    "dominant_model",
    "model_purity",
    "models",
    "avg_context_tokens",
    "cost_per_point",
    "requests_per_point",
    "cost_assigned_without_cache_write_model",
)

POINT_CSV_COLUMNS: Tuple[str, ...] = (
    "point_index",
    "event_id",
    "timestamp_utc",
    "timestamp_local",
    "from_level",
    "to_level",
    "points_in_event",
    "event_kind",
    "cost_share",
    "requests_share",
    "dominant_model",
    "models",
    "avg_context_tokens",
)

SUMMARY_CSV_COLUMNS: Tuple[str, ...] = (
    "period",
    "start_local",
    "end_local",
    "plan_types",
    "requests",
    "requests_excluded",
    "requests_assigned",
    "cost_total",
    "cost_excluded",
    "cost_assigned",
    "cost_unassigned_trailing",
    "window_resets",
    "events",
    "points_total",
    "points_counted",
    "points_credit_funded",
    "cost_per_point",
    "median_event_cost_per_point",
    "requests_per_point",
    "tokens_per_point",
    "cost_per_point_without_cache_write_model",
    "top_models_by_assigned_cost",
)


# --------------------------------------------------------------------------- #
# Loading and time helpers
# --------------------------------------------------------------------------- #


def load_snapshot(snapshot_path: str | Path | None = None) -> Dict[str, Any]:
    """Load the pricing snapshot (checked-in snapshot by default)."""
    return load_pricing_snapshot(str(snapshot_path) if snapshot_path else None)


def iter_request_usage_records(journal_path: str | Path) -> Iterator[Dict[str, Any]]:
    """Yield ``request_usage`` journal records in file order."""
    with Path(journal_path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and record.get("type") == "request_usage":
                yield record


def load_request_usage_records(journal_path: str | Path) -> List[Dict[str, Any]]:
    """Return chronological ``request_usage`` records without exact duplicates."""
    seen: set[Tuple[Any, Any]] = set()
    records: List[Dict[str, Any]] = []
    for record in iter_request_usage_records(journal_path):
        key = (record.get("response_id"), record.get("timestamp"))
        if key in seen:
            continue
        seen.add(key)
        records.append(record)
    records.sort(key=lambda item: parse_timestamp(item.get("timestamp")))
    return records


def parse_timestamp(value: Any) -> dt.datetime:
    """Parse a journal timestamp (UTC ``Z`` suffix or offset-aware ISO)."""
    if not isinstance(value, str) or not value:
        raise ValueError("timestamp must be a non-empty string")
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = dt.datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def resolve_time_zone(name: str | None) -> dt.tzinfo:
    """Resolve ``local``/``utc``/IANA name; defaults to the system zone."""
    if not name or name == "local":
        return dt.datetime.now().astimezone().tzinfo
    if name.lower() == "utc":
        return dt.timezone.utc
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception as exc:  # pragma: no cover - defensive
        raise ValueError(f"unknown time zone: {name}") from exc


def to_local(timestamp: dt.datetime, tz: dt.tzinfo) -> str:
    return timestamp.astimezone(tz).isoformat(timespec="seconds")


def format_utc(timestamp: dt.datetime) -> str:
    return (
        timestamp.astimezone(dt.timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def parse_boundary(
    text: str,
    tz: dt.tzinfo,
    *,
    journal_start: dt.datetime,
    journal_end: dt.datetime,
    now: Optional[dt.datetime] = None,
) -> dt.datetime:
    """Parse a period boundary.

    Accepts ``start``/``end`` (journal bounds), ``now``, ``end-24h`` style
    offsets (``end-<N>h``/``end-<N>d`` on any of those anchors), ISO
    datetimes, ISO dates (midnight in ``tz``), and ``YYYY-MM-DDTHH:MM``.
    Naive values are interpreted in ``tz``.
    """
    raw = (text or "").strip()
    if not raw:
        raise ValueError("empty period boundary")
    anchor: Optional[dt.datetime] = None
    offset: Optional[dt.timedelta] = None
    body = raw
    for candidate in ("start", "end", "now"):
        if body == candidate or body.startswith(candidate + "-"):
            anchor = {
                "start": journal_start,
                "end": journal_end,
                "now": now or dt.datetime.now(dt.timezone.utc),
            }[candidate]
            if body != candidate:
                offset = _parse_offset(body[len(candidate) + 1 :])
            break
    if anchor is not None:
        if not anchor.tzinfo:
            anchor = anchor.replace(tzinfo=dt.timezone.utc)
        return anchor - offset if offset else anchor
    normalized = raw.replace(" ", "T")
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"invalid period boundary: {text!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed


def _parse_offset(text: str) -> dt.timedelta:
    if (
        len(text) < 2
        or text[-1] not in "hd"
        or not text[:-1].replace(".", "", 1).isdigit()
    ):
        raise ValueError(f"invalid anchor offset: {text!r}")
    amount = float(text[:-1])
    return dt.timedelta(hours=amount if text[-1] == "h" else amount * 24)


# --------------------------------------------------------------------------- #
# Pricing
# --------------------------------------------------------------------------- #


def pricing_block_for(
    entry: Dict[str, Any], service_tier: str = "standard"
) -> Optional[Dict[str, Any]]:
    """Return the tier block for ``service_tier`` (standard, then top-level fallback)."""
    tiers = entry.get("service_tiers") if isinstance(entry, dict) else None
    tiers = tiers if isinstance(tiers, dict) else {}
    normalized = normalize_service_tier(service_tier) or "standard"
    block = tiers.get(normalized)
    if not isinstance(block, dict) and normalized in {"default", "auto"}:
        block = tiers.get("standard")
    if not isinstance(block, dict):
        block = entry.get("pricing") if isinstance(entry, dict) else None
    return block if isinstance(block, dict) else None


def _int(value: Any) -> int:
    return (
        int(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else 0
    )


def _number(value: Any) -> Optional[float]:
    return (
        float(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else None
    )


def _codex_windows(record: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    rate_limits = record.get("rate_limits")
    for snapshot in (
        rate_limits.get("snapshots") if isinstance(rate_limits, dict) else []
    ) or []:
        if isinstance(snapshot, dict) and snapshot.get("limit_id") == "codex":
            primary = (
                snapshot.get("primary")
                if isinstance(snapshot.get("primary"), dict)
                else {}
            )
            secondary = (
                snapshot.get("secondary")
                if isinstance(snapshot.get("secondary"), dict)
                else {}
            )
            return primary, secondary
    return {}, {}


class _LevelTracker:
    """Running-max tracker for one plan window with reset detection."""

    def __init__(self, threshold: float) -> None:
        self.threshold = threshold
        self.level: Optional[float] = None
        self.window_minutes: Optional[float] = None
        self.resets_at: Optional[float] = None

    def observe(
        self, window: Dict[str, Any]
    ) -> Tuple[Optional[float], Optional[float], bool]:
        """Return ``(level_before, level_after, reset)`` after observing ``window``."""
        before = self.level
        window_minutes = _number(window.get("window_minutes"))
        if not window_minutes:
            # Headers without a usable window (for example ``window_minutes: 0``
            # with ``used_percent: 0``) carry no level information.
            return before, self.level, False
        reading = _number(window.get("used_percent"))
        resets_at = _number(window.get("resets_at"))
        reset = False
        if reading is not None:
            if self.level is None:
                self.level = reading
                before = reading
            else:
                identity_change = (
                    window_minutes is not None
                    and self.window_minutes is not None
                    and window_minutes != self.window_minutes
                )
                resets_jump = (
                    resets_at is not None
                    and self.resets_at is not None
                    and resets_at - self.resets_at > 6 * 3600
                    and reading < self.level
                )
                if (
                    self.level - reading >= self.threshold
                    or identity_change
                    or resets_jump
                ):
                    reset = True
                    self.level = reading
                elif reading > self.level:
                    self.level = reading
        if window_minutes is not None:
            self.window_minutes = window_minutes
        if resets_at is not None:
            self.resets_at = resets_at
        return before, self.level, reset


# --------------------------------------------------------------------------- #
# Per-request reconstruction
# --------------------------------------------------------------------------- #


def build_request_rows(
    records: Sequence[Dict[str, Any]],
    snapshot: Dict[str, Any],
    *,
    tz: dt.tzinfo,
    cache_gap_minutes: float = 10.0,
    cache_write_model: str = "non_cached_input",
    cache_write_min_tokens: int = 1024,
    service_tier: str = "standard",
    window_reset_threshold: float = 10.0,
    cache_ttl_minutes: Optional[float] = DEFAULT_TTL_MINUTES,
) -> List[Dict[str, Any]]:
    """Build chronological per-request rows with corrected cost and percent levels.

    ``cache_ttl_minutes`` is the prompt-cache lifetime assumed by the
    cache-accounting terms (``None`` disables the TTL rule).
    """
    if cache_write_model not in CACHE_WRITE_MODELS:
        raise ValueError(
            f"cache_write_model must be one of {CACHE_WRITE_MODELS}, got {cache_write_model!r}"
        )
    last_seen_by_session: Dict[str, dt.datetime] = {}
    primary_tracker = _LevelTracker(window_reset_threshold)
    secondary_tracker = _LevelTracker(window_reset_threshold)
    rows: List[Dict[str, Any]] = []

    for record in records:
        timestamp = parse_timestamp(record.get("timestamp"))
        model = str(record.get("model") or "")
        usage = record.get("usage") if isinstance(record.get("usage"), dict) else {}
        raw_details = usage.get("input_tokens_details")
        details: Dict[str, Any] = raw_details if isinstance(raw_details, dict) else {}

        input_tokens = max(0, _int(record.get("input_tokens")))
        output_tokens = max(0, _int(record.get("output_tokens")))
        reasoning_tokens = max(0, _int(record.get("reasoning_tokens")))
        journal_cached = record.get("cached_tokens")
        journal_estimated = record.get("estimated_cached_tokens")
        backend_cached: Optional[int] = (
            max(0, _int(details.get("cached_tokens")))
            if isinstance(details.get("cached_tokens"), (int, float))
            and not isinstance(details.get("cached_tokens"), bool)
            else None
        )
        reported_cache_write = max(
            0,
            _int(details.get("cache_write_tokens"))
            or _int(record.get("cache_write_tokens")),
        )

        session_id = (
            record.get("session_id")
            if isinstance(record.get("session_id"), str)
            else ""
        )
        gap_minutes: Optional[float] = None
        rule_applied = False
        if session_id:
            previous = last_seen_by_session.get(session_id)
            if previous is not None:
                gap_minutes = round((timestamp - previous).total_seconds() / 60.0, 3)
            last_seen_by_session[session_id] = timestamp
        rule_applied = gap_minutes is not None and gap_minutes > cache_gap_minutes
        if backend_cached is not None:
            # Backend-reported cache hits are the ground truth; the gap rule
            # only guards the journal-time estimate used as the fallback.
            corrected_cached = backend_cached
            cached_source = "backend"
            rule_applied = False
        elif journal_estimated is not None:
            corrected_cached = 0 if rule_applied else _int(journal_estimated)
            cached_source = "estimated"
        else:
            corrected_cached = 0
            cached_source = "none"
        corrected_cached = max(0, min(corrected_cached, input_tokens))

        if (
            cache_write_model == "non_cached_input"
            and input_tokens >= cache_write_min_tokens
        ):
            cache_write_modeled = max(
                reported_cache_write, input_tokens - corrected_cached
            )
        else:
            cache_write_modeled = reported_cache_write
        cache_write_modeled = max(
            0, min(cache_write_modeled, input_tokens - corrected_cached)
        )
        ordinary_input = max(0, input_tokens - corrected_cached - cache_write_modeled)
        reported_writes_clamped = max(
            0, min(reported_cache_write, input_tokens - corrected_cached)
        )
        ordinary_without_model = max(
            0, input_tokens - corrected_cached - reported_writes_clamped
        )

        rate_limits = (
            record.get("rate_limits")
            if isinstance(record.get("rate_limits"), dict)
            else {}
        )
        plan_type = (
            rate_limits.get("plan_type")
            if isinstance(rate_limits.get("plan_type"), str)
            else ""
        )
        primary, secondary = _codex_windows(record)

        # ---- percent levels (before the request → zero-remaining exclusion rule)
        level_before, level_after, window_reset = primary_tracker.observe(primary)
        secondary_before, _, _ = secondary_tracker.observe(secondary)
        reading = (
            _number(primary.get("used_percent"))
            if _number(primary.get("window_minutes"))
            else None
        )
        reading_secondary = (
            _number(secondary.get("used_percent"))
            if _number(secondary.get("window_minutes"))
            else None
        )
        excluded = (secondary_before is not None and secondary_before >= 100) or (
            not window_reset and level_before is not None and level_before >= 100
        )

        # ---- pricing
        entry = resolve_pricing_entry(model, snapshot=snapshot)
        block = pricing_block_for(entry, service_tier) if entry else None
        if block is None:
            raise RuntimeError(
                f"no pricing entry for model {model!r} (tier {service_tier!r})"
            )
        price_input = float(block["input_per_1m"])
        price_output = float(block["output_per_1m"])
        cached_price = _number(block.get("cached_input_per_1m"))
        price_cached = cached_price if cached_price is not None else 0.0
        write_price = _number(block.get("cache_write_per_1m"))
        price_write = write_price if write_price is not None else price_input

        cost_input = ordinary_input * price_input / 1e6
        cost_cached = corrected_cached * price_cached / 1e6
        cost_write = cache_write_modeled * price_write / 1e6
        cost_output = output_tokens * price_output / 1e6
        cost_total = cost_input + cost_cached + cost_write + cost_output
        cost_without_model = (
            ordinary_without_model * price_input / 1e6
            + corrected_cached * price_cached / 1e6
            + reported_writes_clamped * price_write / 1e6
            + output_tokens * price_output / 1e6
        )

        rows.append(
            {
                "timestamp": timestamp,
                "timestamp_utc": format_utc(timestamp),
                "timestamp_local": to_local(timestamp, tz),
                "session_id": session_id,
                "working_directory": record.get("working_directory") or "",
                "response_id": record.get("response_id") or "",
                "model": model,
                "service_tier_reported": record.get("service_tier") or "",
                "reasoning_mode": record.get("reasoning_mode") or "",
                "plan_type": plan_type,
                "window_minutes_primary": _fmt_number(
                    _number(primary.get("window_minutes"))
                ),
                "window_minutes_secondary": _fmt_number(
                    _number(secondary.get("window_minutes"))
                ),
                "used_percent_reading": _fmt_number(reading),
                "used_percent_secondary_reading": _fmt_number(reading_secondary),
                "resets_at_primary": _fmt_number(_number(primary.get("resets_at"))),
                "level_before": _fmt_number(level_before),
                "level_after": _fmt_number(level_after),
                "window_reset": window_reset,
                "excluded_at_zero_remaining": excluded,
                "event_id": "",
                "event_points": "",
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "reasoning_tokens": reasoning_tokens,
                "cached_tokens_journal": _fmt_number(_number(journal_cached)),
                "estimated_cached_tokens_journal": _fmt_number(
                    _number(journal_estimated)
                ),
                "cached_tokens_backend_reported": backend_cached or 0,
                "cached_tokens_source": cached_source,
                "cache_write_tokens_reported": reported_cache_write,
                "cache_gap_minutes": gap_minutes,
                "cache_gap_rule_applied": rule_applied,
                "cached_tokens_corrected": corrected_cached,
                "cache_write_tokens_modeled": cache_write_modeled,
                "ordinary_input_tokens": ordinary_input,
                "price_input_per_1m": price_input,
                "price_cached_per_1m": price_cached,
                "price_cache_write_per_1m": price_write,
                "price_output_per_1m": price_output,
                "cost_input": cost_input,
                "cost_cached": cost_cached,
                "cost_cache_write": cost_write,
                "cost_output": cost_output,
                "cost_total": cost_total,
                "cost_total_without_cache_write_model": cost_without_model,
                "estimated_cost_journal": record.get("estimated_cost"),
            }
        )
    # Prompt-cache accounting (uncached / cache write / cacheable / waste /
    # efficiency) against the previous request of the same session, using the
    # corrected cached count that also drives the cost model. A request more
    # than ``cache_ttl_minutes`` after the previous one counts as new input.
    return annotate_sequence(
        rows,
        cached_field="cached_tokens_corrected",
        timestamp_field="timestamp",
        ttl_minutes=cache_ttl_minutes,
    )


def _fmt_number(value: Optional[float]) -> str:
    if value is None:
        return ""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.3f}".rstrip("0").rstrip(".")


# --------------------------------------------------------------------------- #
# Drop attribution
# --------------------------------------------------------------------------- #


def slice_rows(
    rows: Sequence[Dict[str, Any]], start: dt.datetime, end: dt.datetime
) -> List[Dict[str, Any]]:
    """Return rows with ``start <= timestamp < end``."""
    return [row for row in rows if start <= row["timestamp"] < end]


def attribute_percent_drops(
    rows: Sequence[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[int]]:
    """Attribute rows to the percent-drop event they caused.

    Level tracking must already be present on the rows (``level_before``,
    ``level_after``, ``window_reset``). Returns the events (with private
    ``_assigned``/``_excluded`` row-index lists) and the indexes of rows left
    unassigned (plateau or trailing rows after the last event of a window).
    ``event_id``/``event_points`` are filled in place on assigned rows.
    """
    events: List[Dict[str, Any]] = []
    unassigned: List[int] = []
    bucket: List[int] = []
    level: Optional[float] = None

    for index, row in enumerate(rows):
        row["event_id"] = ""
        row["event_points"] = ""
        after = _level(row.get("level_after"))
        if after is None:
            bucket.append(index)
            continue
        if row.get("window_reset"):
            unassigned.extend(bucket)
            bucket = [index]
            level = after
            continue
        before = level if level is not None else _level(row.get("level_before"))
        if before is None:
            before = after
        bucket.append(index)
        if after > before:
            assigned = [i for i in bucket if not rows[i]["excluded_at_zero_remaining"]]
            excluded = [i for i in bucket if rows[i]["excluded_at_zero_remaining"]]
            events.append(
                {
                    "event_id": f"ev{len(events):05d}",
                    "timestamp": row["timestamp"],
                    "timestamp_utc": row["timestamp_utc"],
                    "timestamp_local": row["timestamp_local"],
                    "from_level": before,
                    "to_level": after,
                    "points": after - before,
                    "_assigned": assigned,
                    "_excluded": excluded,
                }
            )
            for i in assigned:
                rows[i]["event_id"] = events[-1]["event_id"]
                rows[i]["event_points"] = events[-1]["points"]
            bucket = []
        level = after
    unassigned.extend(bucket)
    return events, unassigned


def _level(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def finalize_events(
    events: List[Dict[str, Any]], rows: Sequence[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Fill cost/token/model aggregates on events produced by ``attribute_percent_drops``."""
    finalized: List[Dict[str, Any]] = []
    for event in events:
        assigned = event["_assigned"]
        excluded = event["_excluded"]
        cost = sum(rows[i]["cost_total"] for i in assigned)
        input_tokens = sum(rows[i]["input_tokens"] for i in assigned)
        output_tokens = sum(rows[i]["output_tokens"] for i in assigned)
        by_model: Dict[str, float] = {}
        for i in assigned:
            by_model[rows[i]["model"]] = (
                by_model.get(rows[i]["model"], 0.0) + rows[i]["cost_total"]
            )
        dominant, purity = _dominant_model(by_model, cost)
        # Comma-separated model list of the assigned requests, dominant first.
        models = ", ".join(
            model
            for model, _ in sorted(
                by_model.items(), key=lambda item: (-item[1], item[0])
            )
        )
        if not assigned:
            kind = "credit_funded"
        elif event["points"] >= 2:
            kind = "multi_point_jump"
        elif excluded:
            kind = "mixed_with_excluded"
        else:
            kind = "normal"
        points = event["points"]
        finalized.append(
            {
                **{k: v for k, v in event.items() if not k.startswith("_")},
                "event_kind": kind,
                "cost_assigned": cost,
                "cost_assigned_without_cache_write_model": sum(
                    rows[i]["cost_total_without_cache_write_model"] for i in assigned
                ),
                "requests_assigned": len(assigned),
                "requests_excluded": len(excluded),
                "input_tokens_assigned": input_tokens,
                "output_tokens_assigned": output_tokens,
                "dominant_model": dominant,
                "model_purity": round(purity, 3),
                "models": models,
                # Average context = mean input tokens per assigned request.
                "avg_context_tokens": (
                    (input_tokens / len(assigned)) if assigned else 0.0
                ),
                "cost_per_point": (cost / points) if points else 0.0,
                "requests_per_point": (len(assigned) / points) if points else 0.0,
            }
        )
    return finalized


def _dominant_model(by_model: Dict[str, float], total: float) -> Tuple[str, float]:
    if not by_model:
        return "", 0.0
    model, cost = max(by_model.items(), key=lambda item: item[1])
    return model, (cost / total if total > 0 else 0.0)


def expand_points(events: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Expand multi-point events into one row per percentage point (even split)."""
    points: List[Dict[str, Any]] = []
    index = 0
    for event in events:
        count = int(round(event["points"]))
        if count <= 0:
            continue
        for step in range(count):
            index += 1
            points.append(
                {
                    "point_index": index,
                    "event_id": event["event_id"],
                    "timestamp": event["timestamp"],
                    "timestamp_utc": event["timestamp_utc"],
                    "timestamp_local": event["timestamp_local"],
                    "from_level": event["from_level"] + step,
                    "to_level": event["from_level"] + step + 1,
                    "points_in_event": count,
                    "event_kind": event["event_kind"],
                    "cost_share": event["cost_assigned"] / count,
                    "requests_share": event["requests_assigned"] / count,
                    "dominant_model": event["dominant_model"],
                    "models": event["models"],
                    "avg_context_tokens": event["avg_context_tokens"],
                }
            )
    return points


# --------------------------------------------------------------------------- #
# Summaries
# --------------------------------------------------------------------------- #


def summarize_period(
    name: str,
    rows: Sequence[Dict[str, Any]],
    events: Sequence[Dict[str, Any]],
    unassigned: Sequence[int],
    start: dt.datetime,
    end: dt.datetime,
    tz: dt.tzinfo,
) -> Dict[str, Any]:
    """Compute the per-period headline figures from attributed rows and events."""
    counted = [event for event in events if event["requests_assigned"] > 0]
    credit_funded = [event for event in events if event["requests_assigned"] == 0]
    points_counted = sum(event["points"] for event in counted)
    assigned_rows = [row for row in rows if row["event_id"]]
    excluded_rows = [row for row in rows if row["excluded_at_zero_remaining"]]
    cost_assigned = sum(row["cost_total"] for row in assigned_rows)
    cost_assigned_without = sum(
        row["cost_total_without_cache_write_model"] for row in assigned_rows
    )
    tokens_assigned = sum(
        row["input_tokens"] + row["output_tokens"] for row in assigned_rows
    )
    per_event_costs = [event["cost_per_point"] for event in counted]
    by_model: Dict[str, Dict[str, float]] = {}
    for row in rows:
        entry = by_model.setdefault(
            row["model"],
            {
                "cost": 0.0,
                "cost_assigned": 0.0,
                "requests": 0,
                "excluded": 0,
                "tokens": 0,
            },
        )
        entry["cost"] += row["cost_total"]
        entry["requests"] += 1
        entry["excluded"] += 1 if row["excluded_at_zero_remaining"] else 0
        entry["tokens"] += row["input_tokens"] + row["output_tokens"]
        if row["event_id"]:
            entry["cost_assigned"] += row["cost_total"]
    top_models = sorted(by_model.items(), key=lambda item: -item[1]["cost_assigned"])
    return {
        "period": name,
        "start_local": to_local(start, tz),
        "end_local": to_local(end, tz),
        "plan_types": "|".join(
            sorted({row["plan_type"] for row in rows if row["plan_type"]})
        ),
        "requests": len(rows),
        "requests_excluded": len(excluded_rows),
        "requests_assigned": len(assigned_rows),
        "cost_total": sum(row["cost_total"] for row in rows),
        "cost_excluded": sum(row["cost_total"] for row in excluded_rows),
        "cost_assigned": cost_assigned,
        "cost_unassigned_trailing": sum(
            rows[i]["cost_total"]
            for i in unassigned
            if not rows[i]["excluded_at_zero_remaining"]
        ),
        "window_resets": sum(1 for row in rows if row["window_reset"]),
        "events": len(events),
        "points_total": sum(event["points"] for event in events),
        "points_counted": points_counted,
        "points_credit_funded": sum(event["points"] for event in credit_funded),
        "cost_per_point": (cost_assigned / points_counted) if points_counted else 0.0,
        "median_event_cost_per_point": (
            statistics.median(per_event_costs) if per_event_costs else 0.0
        ),
        "requests_per_point": (
            (len(assigned_rows) / points_counted) if points_counted else 0.0
        ),
        "tokens_per_point": (
            (tokens_assigned / points_counted) if points_counted else 0.0
        ),
        "cost_per_point_without_cache_write_model": (
            cost_assigned_without / points_counted if points_counted else 0.0
        ),
        "top_models_by_assigned_cost": "; ".join(
            f"{model}={data['cost_assigned']:.2f}"
            for model, data in top_models[:3]
            if data["cost_assigned"] > 0
        ),
        "_by_model": by_model,
    }


def per_day_table(
    rows: Sequence[Dict[str, Any]], events: Sequence[Dict[str, Any]], tz: dt.tzinfo
) -> List[Dict[str, Any]]:
    """Aggregate requests, assigned cost, and points per local calendar day."""
    days: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        day = row["timestamp"].astimezone(tz).date().isoformat()
        entry = days.setdefault(
            day, {"requests": 0, "cost_assigned": 0.0, "points": 0.0, "events": 0}
        )
        entry["requests"] += 1
        if row["event_id"]:
            entry["cost_assigned"] += row["cost_total"]
    for event in events:
        if event["requests_assigned"] == 0:
            continue
        day = event["timestamp"].astimezone(tz).date().isoformat()
        entry = days.setdefault(
            day, {"requests": 0, "cost_assigned": 0.0, "points": 0.0, "events": 0}
        )
        entry["points"] += event["points"]
        entry["events"] += 1
    table = []
    for day in sorted(days):
        entry = days[day]
        table.append(
            {
                "day": day,
                **entry,
                "cost_per_point": (
                    (entry["cost_assigned"] / entry["points"])
                    if entry["points"]
                    else None
                ),
            }
        )
    return table


CACHE_TABLE_COLUMNS: Tuple[str, ...] = (
    "key",
    "requests",
    "input_tokens",
    "cached_tokens",
    "cached_fraction",
    "uncached_tokens",
    "new_tokens",
    "cacheable_tokens",
    "waste_tokens",
    "cache_efficiency",
    "amplification",
    "waste_cost",
)


def waste_cost(row: Dict[str, Any]) -> float:
    """Price the waste of one request at input price instead of cached price.

    This is the cost punishment of the misses on top of a working cache: the
    previously sent tokens that were re-sent uncached, times the difference
    between the input and the cached price.
    """

    waste = row.get(WASTE_TOKENS)
    price_input = _number(row.get("price_input_per_1m"))
    price_cached = _number(row.get("price_cached_per_1m"))
    if not isinstance(waste, (int, float)) or price_input is None:
        return 0.0
    delta = max(0.0, price_input - (price_cached or 0.0))
    return float(waste) * delta / 1e6


def cache_tables(
    rows: Sequence[Dict[str, Any]],
    tz: dt.tzinfo,
    *,
    cached_field: str = "cached_tokens",
) -> Dict[str, List[Dict[str, Any]]]:
    """Session, model and local-day prompt-cache accounting tables.

    Every table sums the per-request terms (``cache_accounting``): cache write
    is the sum of new tokens, waste the sum of previously sent tokens that
    were re-sent uncached, efficiency cache write over uncached. ``waste_cost``
    adds the priced waste (``waste_cost`` of each row). ``cached_field`` is
    the row field that carries the cached count.
    """

    def day_key(row: Dict[str, Any]) -> str:
        return row["timestamp"].astimezone(tz).date().isoformat()

    specs: Dict[str, Any] = {
        "by_session": "session_id",
        "by_model": "model",
        "by_day": day_key,
    }
    tables: Dict[str, List[Dict[str, Any]]] = {}
    for name, key in specs.items():
        table = summarize(rows, key, cached_field=cached_field)
        by_key = {entry["key"]: entry for entry in table}
        for entry in table:
            entry["waste_cost"] = 0.0
        for row in rows:
            label = key(row) if callable(key) else row.get(key)
            entry = by_key.get(label)
            if entry is not None:
                entry["waste_cost"] += waste_cost(row)
        tables[name] = table
    return tables


def model_point_table(
    events: Sequence[Dict[str, Any]], purity: float = 0.8
) -> List[Dict[str, Any]]:
    """Group (near-)single-model events by dominant model for a per-model burn comparison."""
    groups: Dict[str, Dict[str, float]] = {}
    for event in events:
        if event["requests_assigned"] == 0 or event["model_purity"] < purity:
            continue
        entry = groups.setdefault(
            event["dominant_model"],
            {"events": 0, "points": 0.0, "cost": 0.0, "requests": 0, "input_tokens": 0},
        )
        entry["events"] += 1
        entry["points"] += event["points"]
        entry["cost"] += event["cost_assigned"]
        entry["requests"] += event["requests_assigned"]
        entry["input_tokens"] += event["input_tokens_assigned"]
    table = []
    for model, entry in sorted(groups.items(), key=lambda item: -item[1]["cost"]):
        points = entry["points"] or 1.0
        requests = entry["requests"] or 1
        table.append(
            {
                "model": model,
                **entry,
                "cost_per_point": entry["cost"] / points,
                "requests_per_point": entry["requests"] / points,
                "input_tokens_per_point": entry["input_tokens"] / points,
                "avg_input_tokens": entry["input_tokens"] / requests,
            }
        )
    return table


# --------------------------------------------------------------------------- #
# CSV helpers
# --------------------------------------------------------------------------- #


def write_csv(
    path: str | Path, columns: Sequence[str], rows: Iterable[Dict[str, Any]]
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(_csv_safe(row))


def read_csv(path: str | Path) -> List[Dict[str, str]]:
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


_INT_COLUMNS = (
    "input_tokens",
    "output_tokens",
    "reasoning_tokens",
    "cached_tokens_backend_reported",
    "cache_write_tokens_reported",
    "cached_tokens_corrected",
    "cache_write_tokens_modeled",
    "uncached_tokens",
    "new_tokens",
    "cacheable_tokens",
    "waste_tokens",
    "ordinary_input_tokens",
    "event_points",
)
_FLOAT_COLUMNS = (
    "cache_gap_minutes",
    "cache_efficiency",
    "price_input_per_1m",
    "price_cached_per_1m",
    "price_cache_write_per_1m",
    "price_output_per_1m",
    "cost_input",
    "cost_cached",
    "cost_cache_write",
    "cost_output",
    "cost_total",
    "cost_total_without_cache_write_model",
    "estimated_cost_journal",
    "level_before",
    "level_after",
)
_BOOL_COLUMNS = ("window_reset", "excluded_at_zero_remaining", "cache_gap_rule_applied")


def rows_from_csv(path: str | Path) -> List[Dict[str, Any]]:
    """Load a per-request CSV written by ``write_csv`` back into typed rows.

    Only the columns consumed by the attribution and summary helpers are
    typed; the remaining columns are kept as strings. ``event_id`` and
    ``event_points`` are reset so the caller can re-run the attribution for a
    different period slice.
    """
    rows: List[Dict[str, Any]] = []
    for raw in read_csv(path):
        row: Dict[str, Any] = dict(raw)
        row["timestamp"] = parse_timestamp(raw["timestamp_utc"])
        for column in _INT_COLUMNS:
            row[column] = (
                int(float(raw[column])) if raw.get(column) not in (None, "") else 0
            )
        for column in _FLOAT_COLUMNS:
            row[column] = (
                float(raw[column]) if raw.get(column) not in (None, "") else None
            )
        for column in _BOOL_COLUMNS:
            row[column] = raw.get(column) == "true"
        for column in ("cached_tokens_journal", "estimated_cached_tokens_journal"):
            row[column] = (
                int(float(raw[column])) if raw.get(column) not in (None, "") else None
            )
        row["event_id"] = ""
        row["event_points"] = ""
        rows.append(row)
    rows.sort(key=lambda item: item["timestamp"])
    return rows


def write_summary_csv(path: str | Path, summary: Dict[str, Any]) -> None:
    """Upsert one period row in the shared summary CSV (keyed by ``period``)."""
    path = Path(path)
    existing = read_csv(path) if path.exists() else []
    kept = [row for row in existing if row.get("period") != summary["period"]]
    kept.append({k: v for k, v in _csv_safe(summary).items() if not k.startswith("_")})
    kept.sort(key=lambda row: row.get("start_local", ""))
    write_csv(path, SUMMARY_CSV_COLUMNS, kept)


def _csv_safe(row: Dict[str, Any]) -> Dict[str, Any]:
    safe: Dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, bool):
            safe[key] = "true" if value else "false"
        elif isinstance(value, dt.datetime):
            safe[key] = format_utc(value)
        else:
            safe[key] = value
    return safe
