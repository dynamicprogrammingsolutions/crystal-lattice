"""Concurrent claims against AWS's real local DynamoDB service, not Moto."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from waitlist import digest, suppression_key

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("workers", [2, 8])
def test_same_revision_can_be_claimed_only_once(local_store, workers):
    store = local_store
    now = 1800000000
    for _ in range(20):
        key = "email#" + uuid4().hex
        previous = digest(uuid4().hex)
        row = {
            "pk": key, "kind": "recipient", "revision": 2,
            "withdrawAt": now + 3600, "confirmationState": "failed",
            "retryAfter": now, "withdrawalTokenHash": previous,
        }
        store.create(row)
        store.create({
            "pk": "token#" + previous, "kind": "token", "recipientKey": key,
        })
        start = Barrier(workers)
        tokens = [digest(uuid4().hex) for _ in range(workers)]
        def claim(token, snapshot=row, barrier=start):
            barrier.wait(timeout=10)
            return store.claim(snapshot, token, now)
        with ThreadPoolExecutor(max_workers=workers) as executor:
            results = list(executor.map(claim, tokens))
        assert sorted(results) == [False] * (workers - 1) + [True]
        winner = tokens[results.index(True)]
        record = store.get(key)
        assert record["withdrawalTokenHash"] == winner
        assert record["revision"] == row["revision"] + 1
        assert store.get("token#" + previous) is None
        for token, succeeded in zip(tokens, results):
            pointer = store.get("token#" + token)
            assert (pointer is not None) is succeeded
            if pointer:
                assert pointer["recipientKey"] == key


def test_separate_withdrawal_blocks_new_claim_and_late_completion(local_store):
    key = "email#" + uuid4().hex
    row = {
        "pk": key, "kind": "recipient", "revision": 0, "email": "fixture@example.com",
        "withdrawAt": 1800003600, "confirmationState": "ready",
    }
    local_store.create(row)
    token = digest(uuid4().hex)
    assert local_store.claim(row, token, 1800000000)
    original = local_store.get(key)
    assert local_store.suppress(original, "withdrawn", 1800000001)
    assert not local_store.complete(key, token, "sent", 1800000002)
    assert not local_store.claim(row, digest(uuid4().hex), 1800000002)
    assert local_store.get(key) == original
    assert local_store.get(suppression_key(key))["recipientKey"] == key