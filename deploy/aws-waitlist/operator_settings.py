"""Default target shared by deployment and private operator commands."""

import os

REGION = "us-west-2"


def stack_name() -> str:
    return os.environ.get("WAITLIST_STACK_NAME") or "crystal-lattice-mobile-waitlist"


def profile_name() -> str:
    return os.environ.get("AWS_PROFILE") or "default"