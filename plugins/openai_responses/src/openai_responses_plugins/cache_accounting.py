"""Prompt-cache accounting terms shared by usage reporting and statistics.

Vocabulary for request *k* of a session with input ``I_k`` (backend
``input_tokens``), cached ``C_k`` (backend ``cached_tokens``) and the previous
request of the same session with input ``I_{k-1}``:

- ``uncached``: ``I_k - C_k`` — tokens processed at the full input price.
- ``cache write`` (``new_tokens``): the tokens this request added; what a
  cache must write. Normally ``I_k - I_{k-1}``.
- ``cacheable``: ``I_{k-1}`` — the maximum cacheable prefix.
- ``waste``: ``I_{k-1} - C_k`` — tokens re-sent uncached although the same
  session had already sent them.
- ``efficiency``: ``new / uncached`` — the share of uncached processing that
  was genuinely new (``1.0`` when nothing was wasted).

``uncached = cache write + waste`` always holds. A baseline reset (the first
request of a session, a model switch, an input shrink after compaction or
history editing, or a gap longer than the cache TTL) means the whole uncached
input is new to the cache: cache write equals uncached, waste is ``0`` and
cacheable is ``None``. The estimated cache write assumes the implicit
cache's 30-minute TTL: input last sent more than 30 minutes earlier is new
input again, not waste.
"""

import datetime as dt
from typing import Any, Callable, Dict, List, Optional, Sequence, TypeGuard, Union

# Lifetime of an implicit prompt-cache entry; a request that arrives later
# than this after the previous request of its session cannot have hit it.
DEFAULT_TTL_MINUTES = 30.0

UNCACHED_TOKENS = "uncached_tokens"
NEW_TOKENS = "new_tokens"
CACHEABLE_TOKENS = "cacheable_tokens"
WASTE_TOKENS = "waste_tokens"
CACHE_EFFICIENCY = "cache_efficiency"

ACCOUNTING_FIELDS = (
    UNCACHED_TOKENS,
    NEW_TOKENS,
    CACHEABLE_TOKENS,
    WASTE_TOKENS,
    CACHE_EFFICIENCY,
)

TOKEN_FIELDS: Sequence[str] = (
    "input_tokens",
    "cached_tokens",
    UNCACHED_TOKENS,
    NEW_TOKENS,
    CACHEABLE_TOKENS,
    WASTE_TOKENS,
)


def _is_int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_timestamp(value: Any) -> Optional[dt.datetime]:
    """Return ``value`` as an aware UTC datetime or ``None``.

    Accepts ``datetime`` objects (naive values are read as UTC), ISO 8601
    strings and epoch seconds.
    """

    if isinstance(value, dt.datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            parsed = dt.datetime.fromtimestamp(float(value), tz=dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def gap_seconds(previous_timestamp: Any, timestamp: Any) -> Optional[float]:
    """Seconds between two timestamps, or ``None`` when either is unknown."""

    start = _as_timestamp(previous_timestamp)
    end = _as_timestamp(timestamp)
    if start is None or end is None:
        return None
    return (end - start).total_seconds()


def cache_accounting(
    *,
    input_tokens: Any,
    cached_tokens: Any,
    previous_input_tokens: Any = None,
    previous_model: Any = None,
    model: Any = None,
    gap_seconds: Any = None,
    ttl_minutes: Optional[float] = DEFAULT_TTL_MINUTES,
) -> Dict[str, Optional[Union[int, float]]]:
    """Return the per-request accounting terms.

    ``uncached_tokens`` is ``None`` when the input or cached count is unknown.
    Without a usable baseline (no previous request of the session, a model
    switch, an input shrink, or a ``gap_seconds`` longer than ``ttl_minutes``)
    the uncached input counts as cache write and nothing is waste;
    ``cacheable_tokens`` stays ``None``. ``ttl_minutes=None`` disables the
    TTL rule; an unknown gap never resets.
    """
    result: Dict[str, Optional[Union[int, float]]] = {
        field: None for field in ACCOUNTING_FIELDS
    }
    if not _is_int(input_tokens) or not _is_int(cached_tokens):
        return result
    input_tokens = int(input_tokens)
    cached_tokens = int(cached_tokens)
    uncached = max(0, input_tokens - cached_tokens)
    result[UNCACHED_TOKENS] = uncached

    reset = (
        not _is_int(previous_input_tokens)
        or int(previous_input_tokens) <= 0
        or input_tokens < int(previous_input_tokens)
        or (
            model is not None and previous_model is not None and model != previous_model
        )
        or (
            ttl_minutes is not None
            and isinstance(gap_seconds, (int, float))
            and not isinstance(gap_seconds, bool)
            and float(gap_seconds) > float(ttl_minutes) * 60.0
        )
    )
    new_tokens: int = uncached
    if reset:
        result[NEW_TOKENS] = uncached
        result[WASTE_TOKENS] = 0
    else:
        previous_input_tokens = int(previous_input_tokens)
        waste = max(0, previous_input_tokens - cached_tokens)
        # Derived from the identity so it also holds when the backend served
        # more than the previous input from the cache (shared prefixes).
        new_tokens = uncached - waste
        result[NEW_TOKENS] = new_tokens
        result[CACHEABLE_TOKENS] = previous_input_tokens
        result[WASTE_TOKENS] = waste

    if uncached == 0:
        result[CACHE_EFFICIENCY] = 1.0
    else:
        result[CACHE_EFFICIENCY] = new_tokens / uncached
    return result


def annotate_sequence(
    entries: Sequence[Any],
    *,
    input_field: str = "input_tokens",
    cached_field: str = "cached_tokens",
    timestamp_field: Optional[str] = None,
    ttl_minutes: Optional[float] = DEFAULT_TTL_MINUTES,
) -> List[Any]:
    """Return new entry dicts carrying the accounting terms, in order.

    Entries are chronological mappings with ``session_id``, ``model`` and the
    input / cached token fields (``input_tokens`` and ``cached_tokens`` by
    default). The previous entry of the same session is the baseline;
    sessions may interleave. Entries without a session id never get a
    baseline. With ``timestamp_field`` the gap to the previous entry of the
    session is measured and a gap longer than ``ttl_minutes`` (default 30)
    resets the baseline; entries without a usable timestamp never reset on
    time.
    """
    previous: Dict[Any, Dict[str, Any]] = {}
    annotated: List[Any] = []
    for entry in entries:
        if not isinstance(entry, dict):
            annotated.append(entry)
            continue
        session_id = entry.get("session_id")
        prev = previous.get(session_id) if session_id is not None else None
        terms = cache_accounting(
            input_tokens=entry.get(input_field),
            cached_tokens=entry.get(cached_field),
            previous_input_tokens=prev.get(input_field) if prev else None,
            previous_model=prev.get("model") if prev else None,
            model=entry.get("model"),
            gap_seconds=(
                gap_seconds(prev.get(timestamp_field), entry.get(timestamp_field))
                if prev and timestamp_field
                else None
            ),
            ttl_minutes=ttl_minutes,
        )
        annotated.append({**entry, **terms})
        if session_id is not None and _is_int(entry.get(input_field)):
            previous[session_id] = entry
    return annotated


def summarize(
    entries: Sequence[Dict[str, Any]],
    key: Optional[Union[str, Callable[[Dict[str, Any]], Any]]] = None,
    *,
    cached_field: str = "cached_tokens",
) -> List[Dict[str, Any]]:
    """Group entries by ``key`` (a field name, a callable, or ``None`` for one
    total row) and sum the token terms.

    ``cached_field`` selects the entry field that carries the cached count
    (``cached_tokens`` by default).
    Each row carries ``key``, ``requests``, the summed token fields,
    ``cached_fraction`` (cached / input), ``cache_efficiency``
    (cache write / uncached) and ``amplification`` (its inverse). Groups keep
    first-seen order.
    """
    groups: Dict[Any, Dict[str, Any]] = {}
    order: List[Any] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if callable(key):
            label = key(entry)
        elif key is None:
            label = "all"
        else:
            label = entry.get(key)
        group = groups.get(label)
        if group is None:
            group = groups[label] = {
                "key": label,
                "requests": 0,
                "input_tokens": 0,
                "cached_tokens": 0,
                UNCACHED_TOKENS: 0,
                NEW_TOKENS: 0,
                CACHEABLE_TOKENS: 0,
                WASTE_TOKENS: 0,
            }
            order.append(label)
        group["requests"] += 1
        for field in TOKEN_FIELDS:
            source = cached_field if field == "cached_tokens" else field
            value = entry.get(source)
            if _is_int(value):
                group[field] = int(group[field]) + value
    rows: List[Dict[str, Any]] = []
    for label in order:
        group = groups[label]
        uncached = int(group[UNCACHED_TOKENS])
        new = int(group[NEW_TOKENS])
        efficiency = (new / uncached) if uncached else 1.0
        group["cached_fraction"] = (
            group["cached_tokens"] / group["input_tokens"]
            if group["input_tokens"]
            else None
        )
        group[CACHE_EFFICIENCY] = efficiency
        group["amplification"] = (1.0 / efficiency) if efficiency else None
        rows.append(group)
    return rows
