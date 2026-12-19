"""Account selection after issuer-side provider validation."""

from pathlib import Path
import runpy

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
        ("alice@example.org", False, Proof.CONFIRM),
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
