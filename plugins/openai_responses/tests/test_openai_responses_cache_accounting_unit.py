"""Unit tests for the shared prompt-cache accounting terms."""

import random

from openai_responses_plugins import cache_accounting
from openai_responses_plugins.cache_accounting import (
    CACHE_EFFICIENCY,
    NEW_TOKENS,
    UNCACHED_TOKENS,
    WASTE_TOKENS,
)


def _sequence(inputs, cached, model="m", session_id="s"):
    return [
        {
            "session_id": session_id,
            "model": model,
            "input_tokens": i,
            "cached_tokens": c,
        }
        for i, c in zip(inputs, cached)
    ]


def test_optimal_sequence_has_no_waste():
    # a, ab, abc, abcd, abcde: every request reuses the whole previous input.
    rows = cache_accounting.annotate_sequence(
        _sequence([100, 200, 300, 400, 500], [0, 100, 200, 300, 400])
    )
    assert [r[NEW_TOKENS] for r in rows] == [100, 100, 100, 100, 100]
    assert [r[WASTE_TOKENS] for r in rows] == [0, 0, 0, 0, 0]
    assert [r[CACHE_EFFICIENCY] for r in rows] == [1.0, 1.0, 1.0, 1.0, 1.0]
    total = cache_accounting.summarize(rows)[0]
    assert total["cache_efficiency"] == 1.0
    assert total["amplification"] == 1.0


def test_cold_shard_pattern_counts_reprocessed_prefix_as_waste():
    # -, -, a, ab, -: requests 1 and 3 share a shard, 2 and 4 another, 5 a third.
    rows = cache_accounting.annotate_sequence(
        _sequence([100, 200, 300, 400, 500], [0, 0, 100, 200, 0])
    )
    assert [r[NEW_TOKENS] for r in rows] == [100, 100, 100, 100, 100]
    assert [r[WASTE_TOKENS] for r in rows] == [0, 100, 100, 100, 400]
    assert [r[UNCACHED_TOKENS] for r in rows] == [100, 200, 200, 200, 500]
    total = cache_accounting.summarize(rows)[0]
    assert total["cache_efficiency"] == 500 / 1200


def test_new_tokens_processed_five_times_is_twenty_percent():
    # A shared 100k prefix is cached everywhere; one request adds 100 tokens
    # that are then re-processed by four further requests.
    rows = cache_accounting.annotate_sequence(_sequence([100100] * 5, [100000] * 5))
    assert [r[NEW_TOKENS] for r in rows] == [100, 0, 0, 0, 0]
    assert [r[WASTE_TOKENS] for r in rows] == [0, 100, 100, 100, 100]
    total = cache_accounting.summarize(rows)[0]
    assert total[NEW_TOKENS] == 100
    assert total[UNCACHED_TOKENS] == 500
    assert total["cache_efficiency"] == 0.2
    assert total["amplification"] == 5.0


def test_first_request_counts_uncached_input_as_cache_write():
    terms = cache_accounting.cache_accounting(
        input_tokens=1000, cached_tokens=372, previous_input_tokens=None
    )
    assert terms == {
        UNCACHED_TOKENS: 628,
        NEW_TOKENS: 628,
        WASTE_TOKENS: 0,
        CACHE_EFFICIENCY: 1.0,
    }


def test_reset_with_cached_tokens_counts_only_the_rest_as_new():
    # 100k request after a pause, baseline 0, backend still serves 50k:
    # new input is 50k (not 100k) and waste is exactly 0; the next request
    # continues from the 100k baseline.
    terms = cache_accounting.cache_accounting(
        input_tokens=100_000,
        cached_tokens=50_000,
        previous_input_tokens=200_000,
        gap_seconds=45 * 60,
    )
    assert terms == {
        UNCACHED_TOKENS: 50_000,
        NEW_TOKENS: 50_000,
        WASTE_TOKENS: 0,
        CACHE_EFFICIENCY: 1.0,
    }
    terms = cache_accounting.cache_accounting(
        input_tokens=103_000,
        cached_tokens=60_000,
        previous_input_tokens=100_000,
        gap_seconds=60,
    )
    assert terms == {
        UNCACHED_TOKENS: 43_000,
        NEW_TOKENS: 3_000,
        WASTE_TOKENS: 40_000,
        CACHE_EFFICIENCY: 3_000 / 43_000,
    }


def test_model_switch_resets_the_baseline():
    entries = _sequence([1000, 1200, 1400], [0, 1000, 0])
    entries[2]["model"] = "other"
    rows = cache_accounting.annotate_sequence(entries)
    assert rows[1][WASTE_TOKENS] == 0
    assert rows[2][NEW_TOKENS] == 1400
    assert rows[2][WASTE_TOKENS] == 0


def test_input_shrink_resets_the_baseline():
    # Compaction: 400k -> 130k -> 131k. The compacted prompt is new to the cache.
    rows = cache_accounting.annotate_sequence(
        _sequence([400000, 130000, 131000], [300000, 3712, 3712])
    )
    assert rows[1][NEW_TOKENS] == 130000 - 3712
    assert rows[1][WASTE_TOKENS] == 0
    assert rows[2][WASTE_TOKENS] == 130000 - 3712
    assert rows[2][NEW_TOKENS] == 1000


def test_interleaved_sessions_keep_their_own_baseline():
    a = _sequence([100, 200], [0, 100], session_id="a")
    b = _sequence([50, 60], [0, 50], session_id="b")
    rows = cache_accounting.annotate_sequence([a[0], b[0], a[1], b[1]])
    assert [r[NEW_TOKENS] for r in rows] == [100, 50, 100, 10]
    assert [r[WASTE_TOKENS] for r in rows] == [0, 0, 0, 0]


def _stamp(base, minutes: float):
    return base + __import__("datetime").timedelta(minutes=minutes)


def test_gap_longer_than_the_ttl_resets_the_baseline():
    # 100k sent 40 minutes ago is new input again: cache write, not waste.
    terms = cache_accounting.cache_accounting(
        input_tokens=103_000,
        cached_tokens=3_712,
        previous_input_tokens=100_000,
        gap_seconds=40 * 60,
        ttl_minutes=30,
    )
    assert terms[NEW_TOKENS] == 103_000 - 3_712
    assert terms[WASTE_TOKENS] == 0
    assert terms[CACHE_EFFICIENCY] == 1.0

    # Exactly at the TTL, inside it, and with the rule disabled: no reset.
    for gap in (30 * 60, 29 * 60, None):
        terms = cache_accounting.cache_accounting(
            input_tokens=103_000,
            cached_tokens=3_712,
            previous_input_tokens=100_000,
            gap_seconds=gap,
            ttl_minutes=30,
        )
        assert terms[WASTE_TOKENS] == 100_000 - 3_712
    terms = cache_accounting.cache_accounting(
        input_tokens=103_000,
        cached_tokens=3_712,
        previous_input_tokens=100_000,
        gap_seconds=40 * 60,
        ttl_minutes=None,
    )
    assert terms[WASTE_TOKENS] == 100_000 - 3_712


def test_annotate_sequence_measures_gaps_from_the_timestamp_field():
    import datetime as dt

    base = dt.datetime(2026, 12, 4, 8, 0, tzinfo=dt.timezone.utc)
    entries = [
        {
            "session_id": "s",
            "model": "m",
            "input_tokens": 100_000,
            "cached_tokens": 0,
            "ts": base,
        },
        {
            "session_id": "s",
            "model": "m",
            "input_tokens": 103_000,
            "cached_tokens": 3_712,
            "ts": _stamp(base, 5),
        },
        {
            "session_id": "s",
            "model": "m",
            "input_tokens": 106_000,
            "cached_tokens": 3_712,
            "ts": _stamp(base, 5 + 45).isoformat(),
        },
        {
            "session_id": "s",
            "model": "m",
            "input_tokens": 109_000,
            "cached_tokens": 3_712,
            "ts": (_stamp(base, 5 + 46)).timestamp(),
        },
    ]

    rows = cache_accounting.annotate_sequence(entries, timestamp_field="ts")
    assert rows[1][WASTE_TOKENS] == 100_000 - 3_712
    # 45 minutes later: the whole uncached input is new, then the compact
    # baseline applies again.
    assert rows[2][WASTE_TOKENS] == 0
    assert rows[2][NEW_TOKENS] == 106_000 - 3_712
    assert rows[3][WASTE_TOKENS] == 106_000 - 3_712

    # Without a timestamp field the gap is unknown and nothing resets on time.
    rows = cache_accounting.annotate_sequence(entries)
    assert rows[2][WASTE_TOKENS] == 103_000 - 3_712

    # Unusable timestamps never reset on time.
    entries[2]["ts"] = "not a date"
    rows = cache_accounting.annotate_sequence(entries, timestamp_field="ts")
    assert rows[2][WASTE_TOKENS] == 103_000 - 3_712
    assert cache_accounting.gap_seconds("garbage", entries[0]["ts"]) is None


def test_missing_counts_yield_no_terms():
    terms = cache_accounting.cache_accounting(
        input_tokens=None, cached_tokens=0, previous_input_tokens=100
    )
    assert all(value is None for value in terms.values())


def test_fully_cached_input_leaves_efficiency_undefined():
    # Not expected in practice (the backend would have to serve every input
    # token); the accounting must not divide by zero.
    terms = cache_accounting.cache_accounting(
        input_tokens=1_000, cached_tokens=1_000, previous_input_tokens=500
    )
    assert terms == {
        UNCACHED_TOKENS: 0,
        NEW_TOKENS: 0,
        WASTE_TOKENS: 0,
        CACHE_EFFICIENCY: None,
    }


def test_identity_uncached_equals_write_plus_waste():
    rng = random.Random(7)
    entries = []
    previous = 0
    for _ in range(200):
        # Sometimes compaction shrinks the input, otherwise it grows.
        current = (
            rng.randint(1000, 5000)
            if rng.random() < 0.1
            else previous + rng.randint(1, 900)
        )
        cached = rng.randint(0, current) if previous else 0
        entries.extend(_sequence([current], [cached]))
        previous = current
    rows = cache_accounting.annotate_sequence(entries)
    for row in rows:
        # input - cached = new + waste, nothing negative, efficiency in [0, 1].
        assert row[UNCACHED_TOKENS] == row[NEW_TOKENS] + row[WASTE_TOKENS]
        assert row[NEW_TOKENS] >= 0
        assert row[WASTE_TOKENS] >= 0
        assert 0.0 <= row[CACHE_EFFICIENCY] <= 1.0
    total = cache_accounting.summarize(rows)[0]
    assert total[UNCACHED_TOKENS] == total[NEW_TOKENS] + total[WASTE_TOKENS]


def test_summarize_groups_by_field_and_callable():
    entries = _sequence([100, 200], [0, 100], model="m1") + _sequence(
        [300], [0], model="m2"
    )
    rows = cache_accounting.annotate_sequence(entries)
    by_model = cache_accounting.summarize(rows, "model")
    assert [row["key"] for row in by_model] == ["m1", "m2"]
    assert by_model[0]["requests"] == 2
    assert by_model[0]["cached_fraction"] == 100 / 300
    assert by_model[1]["waste_tokens"] == 0
    by_initial = cache_accounting.summarize(rows, lambda row: row["model"][0])
    assert len(by_initial) == 1 and by_initial[0]["requests"] == 3
    everything = cache_accounting.summarize(rows)
    assert everything[0]["key"] == "all"
    assert everything[0]["input_tokens"] == 600
