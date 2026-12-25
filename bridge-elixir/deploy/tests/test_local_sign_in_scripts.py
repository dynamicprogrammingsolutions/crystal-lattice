"""The local sign-in environment's own rules, without starting it."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import local_sign_in_env as environment  # noqa: E402 - the module under test


def test_this_machine_alone_passes():
    assert (
        environment.foreign_hosts({"localhost:5173", "127.0.0.1:9500", "[::1]:4000"})
        == []
    )


def test_a_page_that_talked_to_the_hosted_demo_is_named():
    # What happened once: a served build pointed at the demonstration bridge
    # and the hosted provider, and the page looked right until "Sign in".
    hosts = {
        "localhost:5173",
        "bridgedemo.crystallattice.dev",
        "authdemo.crystallattice.dev:443",
    }
    assert environment.foreign_hosts(hosts) == [
        "authdemo.crystallattice.dev:443",
        "bridgedemo.crystallattice.dev",
    ]


def test_nothing_talked_is_nothing_foreign():
    assert environment.foreign_hosts(set()) == []
