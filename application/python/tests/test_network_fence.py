"""The network fence of the application quick run.

``test/network_fence.py`` is shared test support; these tests exercise it
through its public surface (the fixture) in a real pytest run in a
subprocess, and its rules directly.
"""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Iterator

import pytest

TEST_SUPPORT = Path(__file__).resolve().parents[3] / "test"

pytest_plugins = ["pytester"]


class _Marker:
    def __init__(self, name: str) -> None:
        self.name = name


class _Node:
    """Minimal stand-in for a pytest item: only its markers matter here."""

    def __init__(self, markers: list[str]) -> None:
        self._markers = markers

    def iter_markers(self) -> list[_Marker]:
        return [_Marker(name) for name in self._markers]


def _fence():
    import sys

    if str(TEST_SUPPORT) not in sys.path:
        sys.path.insert(0, str(TEST_SUPPORT))
    import network_fence

    return network_fence


@pytest.fixture
def fence_registry() -> Iterator[object]:
    """The fence module, with its registry isolated from the suite's fence.

    This suite fences its own quick tests, including these tests. Synthetic
    events sent through the hook here must not be reported as network use of
    the test that sent them, so the registry is emptied for the test's
    duration and restored before the suite's fence looks at it.
    """
    network_fence = _fence()
    network_fence._install_hook()
    outer = list(network_fence._active)
    network_fence._active[:] = []
    try:
        yield network_fence
    finally:
        network_fence._active[:] = outer


def test_only_declaring_markers_allow_the_network() -> None:
    network_fence = _fence()

    assert network_fence._may_use_network(_Node(["integration"])) is True
    assert network_fence._may_use_network(_Node(["plugin_install"])) is True
    assert network_fence._may_use_network(_Node(["parametrize"])) is False
    assert network_fence._may_use_network(_Node([])) is False


def test_hook_refuses_and_records_external_hosts_only(fence_registry) -> None:
    network_fence = fence_registry
    attempts: list = []
    network_fence._active.append(attempts)
    try:
        # Never fenced: loopback lookups and connects, Unix sockets and
        # datagram connects (which send nothing).
        socket.getaddrinfo("127.0.0.1", 80)
        socket.getaddrinfo("localhost", 80)
        socket.getaddrinfo(None, 80)
        datagram = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            datagram.connect(("10.255.255.255", 1))
        finally:
            datagram.close()
        assert attempts == []

        for event, args in (
            ("socket.getaddrinfo", ("example.com", 443, 0, 0, 0, 0)),
            ("socket.connect", (socket.socket(socket.AF_INET), ("192.0.2.1", 9))),
        ):
            with pytest.raises(network_fence.NetworkFenceError, match=event):
                network_fence._audit_hook(event, args)
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with pytest.raises(network_fence.NetworkFenceError):
                network_fence._audit_hook(
                    "socket.connect", (raw, ("2001:db8::1", 9, 0, 0))
                )
        finally:
            raw.close()
    finally:
        network_fence._active.remove(attempts)

    assert [(attempt.event, attempt.host) for attempt in attempts] == [
        ("socket.getaddrinfo", "example.com"),
        ("socket.connect", "192.0.2.1"),
        ("socket.connect", "2001:db8::1"),
    ]
    assert all(attempt.thread for attempt in attempts)


def test_hook_is_inert_without_a_fenced_test(fence_registry) -> None:
    network_fence = fence_registry
    assert network_fence._active == []

    # Nothing is recorded or refused while no fenced test is running.
    network_fence._audit_hook("socket.getaddrinfo", ("example.com", 443))
    assert network_fence._active == []


def test_nested_fences_keep_the_outer_one_active(fence_registry) -> None:
    """A test that runs pytest inside itself must not switch the outer
    fence off: both record the attempt."""
    network_fence = fence_registry
    outer: list = []
    inner: list = []
    network_fence._active.append(outer)
    network_fence._active.append(inner)
    try:
        with pytest.raises(network_fence.NetworkFenceError):
            network_fence._audit_hook("socket.getaddrinfo", ("example.com", 443))
    finally:
        network_fence._active.remove(inner)
        network_fence._active.remove(outer)

    assert len(outer) == 1 and len(inner) == 1


def _inner_suite(pytester: pytest.Pytester) -> None:
    pytester.makeconftest(
        "import sys\n"
        f"sys.path.insert(0, {str(TEST_SUPPORT)!r})\n"
        "from network_fence import fence_off_external_network  # noqa: F401\n"
    )
    pytester.makepyfile(
        test_inner="""
        import socket

        import pytest


        def _look_up(host):
            try:
                socket.getaddrinfo(host, 443)
            except Exception:
                pass


        def test_swallowed_attempt():
            # Passes its assertions, but the attempt is still reported.
            _look_up("example.com")


        def test_unswallowed_attempt():
            socket.getaddrinfo("example.org", 443)


        @pytest.mark.integration
        def test_declared_network_use():
            # A numeric address: no name to resolve, so this self-test sends
            # nothing even though it is allowed to.
            _look_up("192.0.2.1")


        def test_loopback_is_free():
            socket.getaddrinfo("127.0.0.1", 80)
        """
    )


def test_quick_run_reports_attempted_network_use(pytester: pytest.Pytester) -> None:
    _inner_suite(pytester)

    result = pytester.runpytest_subprocess("-p", "no:cacheprovider", "-q", "-m", "not integration")

    # Both attempting tests pass or fail on their own assertions and are
    # then reported at teardown; the loopback test is untouched.
    result.assert_outcomes(passed=2, failed=1, errors=2)
    result.stdout.fnmatch_lines(
        ["*Quick test tried to reach the network: example.com (1x)*"]
    )
    result.stdout.fnmatch_lines(
        ["*Quick test tried to reach the network: example.org (1x)*"]
    )


def test_declared_network_use_is_not_fenced(pytester: pytest.Pytester) -> None:
    _inner_suite(pytester)

    result = pytester.runpytest_subprocess(
        "-p", "no:cacheprovider", "-q", "-m", "integration"
    )

    result.assert_outcomes(passed=1)
