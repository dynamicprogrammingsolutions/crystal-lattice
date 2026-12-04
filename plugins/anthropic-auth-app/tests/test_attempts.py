from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from anthropic_auth_app import (
    AttemptLifecycleError,
    AttemptRegistry,
    AuthorizationRequest,
    parse_manual_completion,
)


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def authorization(suffix: str = "1") -> AuthorizationRequest:
    return AuthorizationRequest(
        authorize_url=f"https://claude.test/authorize?state=state-{suffix}",
        state=f"state-{suffix}",
        verifier=f"verifier-{suffix}",
        challenge=f"challenge-{suffix}",
        redirect_uri="http://localhost:53692/callback",
    )


def test_browser_attempt_status_is_redacted_and_callback_is_one_shot() -> None:
    registry = AttemptRegistry()
    status = registry.start(authorization(), method="browser", now=NOW, ttl_seconds=60)

    assert status.state == "pending_callback"
    assert registry.authorization_url(status.login_id).endswith("state=state-1")
    public = registry.status(status.login_id, now=NOW).to_dict()
    assert set(public) == {
        "state",
        "login_id",
        "method",
        "started_at",
        "expires_at",
        "safe_error_code",
    }
    assert "state-1" not in repr(public)
    assert "verifier-1" not in repr(public)

    context = registry.claim_callback(
        status.login_id,
        callback_state="state-1",
        now=NOW,
    )
    assert context.verifier == "verifier-1"
    assert "verifier-1" not in repr(context)
    with pytest.raises(AttemptLifecycleError, match="callback_already_claimed"):
        registry.claim_callback(
            status.login_id,
            callback_state="state-1",
            now=NOW,
        )

    assert registry.complete(status.login_id).state == "authenticated"


def test_manual_attempt_requires_state_and_rejects_mismatch() -> None:
    registry = AttemptRegistry()
    status = registry.start(authorization(), method="manual", now=NOW)

    assert status.state == "manual_input_required"
    with pytest.raises(AttemptLifecycleError, match="state_mismatch"):
        registry.claim_callback(
            status.login_id,
            callback_state="",
            now=NOW,
        )
    assert registry.status(status.login_id, now=NOW).state == "manual_input_required"


def test_new_attempt_supersedes_old_attempt_and_old_callback_is_stale() -> None:
    registry = AttemptRegistry()
    first = registry.start(authorization("1"), method="browser", now=NOW)
    second = registry.start(authorization("2"), method="browser", now=NOW)

    assert registry.status(first.login_id, now=NOW).state == "superseded"
    assert registry.status(second.login_id, now=NOW).state == "pending_callback"
    with pytest.raises(AttemptLifecycleError, match="stale_attempt"):
        registry.claim_callback(
            first.login_id,
            callback_state="state-1",
            now=NOW,
        )


def test_attempt_expiry_cancellation_and_failure_are_terminal() -> None:
    registry = AttemptRegistry()
    expired = registry.start(
        authorization("expired"), method="browser", now=NOW, ttl_seconds=1
    )
    assert (
        registry.status(expired.login_id, now=NOW + timedelta(seconds=1)).state
        == "expired"
    )
    with pytest.raises(AttemptLifecycleError, match="stale_attempt"):
        registry.claim_callback(
            expired.login_id,
            callback_state="state-expired",
            now=NOW + timedelta(seconds=1),
        )

    canceled = registry.start(authorization("cancel"), method="browser", now=NOW)
    assert registry.cancel(canceled.login_id).state == "canceled"
    with pytest.raises(AttemptLifecycleError, match="stale_attempt"):
        registry.complete(canceled.login_id)

    failed = registry.start(authorization("failed"), method="manual", now=NOW)
    failed_status = registry.fail(failed.login_id, "exchange_rejected")
    assert failed_status.state == "failed"
    assert failed_status.safe_error_code == "exchange_rejected"
    assert "state-failed" not in repr(failed_status)
    assert "verifier-failed" not in repr(registry)


def test_invalid_attempt_inputs_fail_safely() -> None:
    registry = AttemptRegistry()
    with pytest.raises(AttemptLifecycleError, match="invalid_method"):
        registry.start(authorization(), method="device", now=NOW)
    with pytest.raises(AttemptLifecycleError, match="invalid_ttl"):
        registry.start(authorization(), method="browser", now=NOW, ttl_seconds=0)
    with pytest.raises(AttemptLifecycleError, match="attempt_not_found"):
        registry.status("missing", now=NOW)


@pytest.mark.parametrize(
    ("value", "code", "state"),
    [
        (
            "http://localhost:53692/callback?code=code-1&state=state-1",
            "code-1",
            "state-1",
        ),
        ("code-2#state-2", "code-2", "state-2"),
        ("code=code-3&state=state-3", "code-3", "state-3"),
    ],
)
def test_manual_completion_accepts_only_state_bearing_forms(
    value: str,
    code: str,
    state: str,
) -> None:
    completion = parse_manual_completion(
        value,
        expected_redirect_uri="http://localhost:53692/callback",
    )

    assert completion.code == code
    assert completion.state == state
    assert code not in repr(completion)
    assert state not in repr(completion)


@pytest.mark.parametrize(
    ("value", "classification"),
    [
        ("bare-code", "bare_code_rejected"),
        ("code=code-only", "manual_input_malformed"),
        ("code#state#extra", "manual_input_malformed"),
        ("code=&state=state", "manual_input_missing_state"),
        (
            "http://127.0.0.1:53692/callback?code=code&state=state",
            "callback_target_mismatch",
        ),
        (
            "http://localhost:53692/other?code=code&state=state",
            "callback_target_mismatch",
        ),
        ("code=a&code=b&state=s", "manual_input_malformed"),
        ("code=a&state=s&error=denied", "callback_conflicting_results"),
        ("error=denied&state=s", "authorization_denied"),
    ],
)
def test_manual_completion_rejects_bare_or_malformed_input(
    value: str,
    classification: str,
) -> None:
    with pytest.raises(AttemptLifecycleError) as error:
        parse_manual_completion(
            value,
            expected_redirect_uri="http://localhost:53692/callback",
        )

    assert error.value.classification == classification
