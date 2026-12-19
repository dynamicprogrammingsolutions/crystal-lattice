"""First-link decisions for an authenticated provider subject, scoped to one issuer."""

from dataclasses import dataclass
from enum import Enum
import hmac


class Proof(str, Enum):
    AUTOMATIC = "automatic"
    CONFIRM = "confirm"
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
            return Proof.CONFIRM
        if (
            not self.workspace
            and self.email.isascii()
            and self.email.endswith("@gmail.com")
        ):
            return Proof.AUTOMATIC
        return Proof.MAILBOX


def mailbox_stamp(key, user_id, email):
    return hmac.digest(
        key, f"verified:{user_id}:{email.casefold()}".encode(), "sha256"
    ).hex()
