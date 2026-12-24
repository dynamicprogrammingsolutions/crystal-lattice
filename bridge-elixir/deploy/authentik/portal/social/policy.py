"""First-link decisions for an authenticated provider subject, scoped to one issuer."""

from dataclasses import dataclass
from datetime import timedelta
from enum import Enum
import hmac
import re


class Proof(str, Enum):
    AUTOMATIC = "automatic"
    CONFIRM = "confirm"  # Sessions can contain a serialized pre-upgrade flow.
    MAILBOX = "mailbox"
    PASSWORD = "password"


@dataclass(frozen=True)
class Identity:
    provider: str
    identifier: str
    email: str
    verified: bool
    relay: bool
    workspace: bool

    @classmethod
    def from_profile(cls, provider, claims):
        """Use only the result of the issuer's code redemption and profile validation."""
        if provider not in ("google", "apple"):
            raise ValueError("Unknown provider")
        apple = provider == "apple"
        identifier = claims.get("sub" if apple else "id")
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError("Missing provider identifier")
        if apple and claims.get("iss") != "https://appleid.apple.com":
            raise ValueError("Invalid Apple issuer")
        email = claims.get("email") or ""
        if not isinstance(email, str):
            raise ValueError("Invalid address")
        address = email.strip().lower()
        verified = claims.get("email_verified" if apple else "verified_email")
        verified = verified is True or (apple and verified == "true")
        return cls(
            provider,
            identifier,
            address,
            verified,
            apple
            and (
                claims.get("is_private_email") in (True, "true")
                or address.endswith("@privaterelay.appleid.com")
            ),
            "hd" in claims,
        )

    def proof(self, *, address, verified, privileged):
        if privileged:
            return Proof.PASSWORD
        if (
            self.relay
            or not self.verified
            or not verified
            or self.email != address.lower()
        ):
            return Proof.MAILBOX
        if self.provider == "apple":
            return Proof.AUTOMATIC
        if (
            not self.workspace
            and self.email.isascii()
            and self.email.endswith("@gmail.com")
        ):
            return Proof.AUTOMATIC
        return Proof.MAILBOX


def recent_password(event, user, now):
    """Only a completed, direct password login can authorize another provider."""
    return (
        event is not None
        and event.action == "login"
        and event.context.get("auth_method") == "password"
        and not event.context.get("is_user_switch")
        and "on_behalf_of" not in event.user
        and "authenticated_as" not in event.user
        and event.user.get("pk") == user.pk
        and event.user.get("email") == user.email
        and user.password_change_date <= event.created <= now
        and now - event.created < timedelta(minutes=5)
    )


def mailbox_stamp(key, user_id, email):
    return hmac.digest(
        key, f"verified:{user_id}:{email.casefold()}".encode(), "sha256"
    ).hex()


def public_reservation(user):
    value = user.attributes.get("crystal_reservation")
    return (
        isinstance(value, str)
        and re.fullmatch("[0-9a-f]{32}", value) is not None
        and "crystal_invited_username" not in user.attributes
        and not user.has_usable_password()
    )


def valid_alias(value):
    """Keep generated account identifiers out of the public username space."""
    return (
        isinstance(value, str)
        and re.fullmatch(r"[\w.+-]{1,150}", value) is not None
        and not value.lower().startswith("pending-")
        and not generated_username(value)
    )


def generated_username(value):
    return (
        re.fullmatch(r"(?:bridge-[a-f0-9]{32}|pending-[a-f0-9]{64})", value, re.I)
        is not None
    )


def portal_role(user):
    """Use the same eligibility rules for OIDC and subsequent self lookups."""
    import os

    if (
        not user.is_active
        or user.is_superuser
        or user.type not in ("internal", "external")
        or user.username.startswith("pending-")
    ):
        return None
    if user.groups.filter(name="bridge-administrators").exists():
        return "operator"
    if os.environ["BRIDGE_ADMIN_URL"].rstrip("/") != os.environ[
        "BRIDGE_PUBLIC_URL"
    ].rstrip("/"):
        return None
    if user.all_groups().filter(name="bridge-users").exists():
        return "member"
    if user.type == "external" and user.path == "users/bridge" and user.email:
        key = os.environ["BRIDGE_ADMIN_ACTION_KEY"].encode()
        stamp = mailbox_stamp(key, user.uuid, user.email)
        if hmac.compare_digest(
            stamp, user.attributes.get("crystal_verified_email", "")
        ):
            return "member"
    return None
