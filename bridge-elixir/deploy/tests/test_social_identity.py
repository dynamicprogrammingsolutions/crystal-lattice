"""Account selection after issuer-side provider validation."""

from pathlib import Path
import runpy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

policy = runpy.run_path(
    str(Path(__file__).parents[1] / "authentik/portal/social/policy.py")
)
Identity, Proof, mailbox_stamp = (
    policy[k] for k in ("Identity", "Proof", "mailbox_stamp")
)


@pytest.mark.parametrize(
    "address,extra,expected",
    [
        ("alice@gmail.com", {}, Proof.AUTOMATIC),
        ("alice@gmail.com", {"hd": "example.org"}, Proof.MAILBOX),
        ("alice@gmail.com", {"verified_email": False}, Proof.MAILBOX),
        ("alice@gmail.com", {"verified_email": "true"}, Proof.MAILBOX),
        ("alice@other.example", {}, Proof.MAILBOX),
        ("alice@gmail.com.example", {}, Proof.MAILBOX),
        ("alice@work.example", {"hd": "work.example"}, Proof.MAILBOX),
    ],
)
def test_first_google_link(address, extra, expected):
    identity = Identity.from_profile(
        "google", {"id": "g1", "email": address, "verified_email": True, **extra}
    )
    assert (
        identity.proof(address=address.upper(), verified=True, privileged=False)
        == expected
    )
    assert (
        identity.proof(address=address, verified=False, privileged=False)
        == Proof.MAILBOX
    )
    assert (
        identity.proof(address="other@example.org", verified=True, privileged=False)
        == Proof.MAILBOX
    )
    assert (
        identity.proof(address=address, verified=True, privileged=True)
        == Proof.PASSWORD
    )


@pytest.mark.parametrize(
    "address,private,expected",
    [
        ("alice@example.org", False, Proof.AUTOMATIC),
        ("alice@example.org", "true", Proof.MAILBOX),
        ("alice@privaterelay.appleid.com", False, Proof.MAILBOX),
    ],
)
def test_first_apple_link(address, private, expected):
    identity = Identity.from_profile(
        "apple",
        {
            "iss": "https://appleid.apple.com",
            "sub": "a1",
            "email": address,
            "email_verified": "true",
            "is_private_email": private,
        },
    )
    assert identity.proof(address=address, verified=True, privileged=False) == expected
    assert identity.relay == (expected == Proof.MAILBOX)
    assert (
        identity.proof(address=address, verified=False, privileged=False)
        == Proof.MAILBOX
    )
    assert (
        identity.proof(address="other@example.org", verified=True, privileged=False)
        == Proof.MAILBOX
    )
    assert (
        identity.proof(address=address, verified=True, privileged=True)
        == Proof.PASSWORD
    )


def test_provider_subject_and_mailbox_binding():
    with pytest.raises(ValueError):
        Identity.from_profile("apple", {"sub": "a1", "iss": "https://other.invalid"})
    with pytest.raises(ValueError):
        Identity.from_profile("google", {"email": "a@gmail.com"})
    stamp = mailbox_stamp(b"private", "first", "a@example.org")
    assert stamp == mailbox_stamp(b"private", "first", "A@example.org")
    assert stamp != mailbox_stamp(b"private", "second", "a@example.org")
    assert stamp != mailbox_stamp(b"private", "first", "changed@example.org")


NOW = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)


def password_login(**overrides):
    fields = dict(
        action="login",
        user={"pk": 11, "email": "admin@example.org"},
        context={"auth_method": "password"},
        created=NOW - timedelta(seconds=299),
    )
    return SimpleNamespace(**(fields | overrides))


@pytest.mark.parametrize(
    "event,expected",
    [
        (password_login(), True),
        (password_login(created=NOW - timedelta(minutes=5)), False),
        (password_login(created=NOW + timedelta(seconds=1)), False),
        (password_login(action="login_failed"), False),
        (password_login(context={"auth_method": "token"}), False),
        (password_login(context={"source": "google"}), False),
        (
            password_login(context={"auth_method": "password", "is_user_switch": True}),
            False,
        ),
        (None, False),
    ],
)
def test_recent_login_requires_completed_direct_password_authentication(
    event, expected
):
    user = SimpleNamespace(
        pk=11, email="admin@example.org", password_change_date=NOW - timedelta(hours=1)
    )
    assert policy["recent_password"](event, user, NOW) is expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"pk": 12},
        {"email": "other@example.org"},
        {"on_behalf_of": {"pk": 12}},
        {"authenticated_as": {"pk": 12}},
    ],
)
def test_recent_password_requires_same_identity(overrides):
    user = SimpleNamespace(
        pk=11, email="admin@example.org", password_change_date=NOW - timedelta(hours=1)
    )
    event = password_login(user={"pk": 11, "email": user.email, **overrides})
    assert not policy["recent_password"](event, user, NOW)


def test_password_change_invalidates_recent_login():
    user = SimpleNamespace(
        pk=11,
        email="admin@example.org",
        password_change_date=NOW - timedelta(seconds=1),
    )
    assert not policy["recent_password"](password_login(), user, NOW)


@pytest.mark.parametrize(
    "username", ["Alice", "alice.smith", "john_doe-2", "Ági+3", "a" * 150]
)
def test_assignable_username(username):
    assert policy["valid_alias"](username)
    assert not policy["generated_username"](username)


@pytest.mark.parametrize(
    "username",
    [
        "",
        "user@example.org",
        "a b",
        "a\n",
        "x" * 151,
        "Pending-alias",
        "bridge-" + "a" * 32,
    ],
)
def test_invalid_or_internal_username(username):
    assert not policy["valid_alias"](username)


@pytest.mark.parametrize(
    "generation,alias,password,allowed",
    [
        ("a" * 32, False, False, True),
        ("cl-portal-" + "a" * 32, False, False, False),
        ("reissued-" + "a" * 32, False, False, False),
        ("a" * 32, True, False, False),
        ("a" * 32, False, True, False),
        (None, False, False, False),
    ],
)
def test_public_reservation(generation, alias, password, allowed):
    attributes = {"crystal_reservation": generation}
    if alias:
        attributes["crystal_invited_username"] = "invited"
    user = SimpleNamespace(attributes=attributes, has_usable_password=lambda: password)
    assert policy["public_reservation"](user) is allowed
