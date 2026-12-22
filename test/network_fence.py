"""Shared pytest fixture: keep quick tests off the network.

A suite's default ("quick") selection must be able to run offline, without
credentials, and at a predictable speed. A test that opens a connection to
a host other than the loopback interface breaks that, even when it swallows
the failure: offline it waits for a timeout, and online it sends a request
with whatever credentials happen to be in the environment.

This fixture makes such an attempt visible. Unless the test carries a
marker that declares network use, every attempt to resolve or connect to a
non-loopback host is refused at the call, recorded, and fails the test at
teardown with the hosts it tried to reach.

Suites consume this fixture by importing it in their ``conftest.py``:

    from network_fence import fence_off_external_network  # noqa: F401

A test declares that it may use the network with one of the markers in
``NETWORK_MARKERS`` (for example ``@pytest.mark.integration``). Connections
to the loopback interface and to Unix domain sockets are never fenced, and
subprocesses are not fenced: a child process has its own sockets. Connecting
a datagram (UDP) socket is not fenced either: it only records a default
peer and sends nothing (code uses it to learn the preferred local address).

The hook is installed once per process through ``sys.addaudithook`` and only
acts while a fenced test is running.
"""

from __future__ import annotations

import socket
import sys
import threading
from dataclasses import dataclass
from typing import Any, Iterator, List, Optional

import pytest

#: A test with one of these markers may resolve and connect to any host.
NETWORK_MARKERS = ("integration", "api", "slow_integration", "docker", "plugin_install")

_AUDITED_EVENTS = (
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyaddr",
    "socket.connect",
)

_LOOPBACK_HOSTS = frozenset(
    {
        None,
        "",
        "localhost",
        "127.0.0.1",
        "::1",
        "0.0.0.0",
        b"",
        b"localhost",
        b"127.0.0.1",
        b"::1",
        b"0.0.0.0",
    }
)


class NetworkFenceError(RuntimeError):
    """Raised at the call that tried to leave the machine."""


@dataclass(frozen=True)
class NetworkAttempt:
    """One refused attempt to resolve or connect to a non-loopback host."""

    event: str
    host: str
    thread: str


_lock = threading.Lock()
# Recording lists of the fenced tests currently running, outermost first.
# A stack, not a single slot: a test that runs pytest inside itself cannot
# switch an outer fence off.
_active: List[List[NetworkAttempt]] = []
_hook_installed = False


def _decode(host: Any) -> Any:
    return host.decode("utf-8", "replace") if isinstance(host, bytes) else host


def _attempted_host(event: str, args: tuple) -> Optional[str]:
    """The host *event* is about, or ``None`` when it names no host.

    An empty string stands for "no host": a Unix domain socket, an unnamed
    socket or a passive lookup. These are never fenced.
    """
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        return _decode(args[0]) if args else ""
    # socket.connect: (socket, address)
    if getattr(args[0], "type", None) == socket.SOCK_DGRAM:
        return None
    address = args[1] if len(args) > 1 else None
    if isinstance(address, tuple) and address:
        return _decode(address[0])
    return ""


def _audit_hook(event: str, args: tuple) -> None:
    if event not in _AUDITED_EVENTS:
        return
    with _lock:
        active = list(_active)
    if not active:
        return
    host = _attempted_host(event, args)
    if host is None or host in _LOOPBACK_HOSTS:
        return
    attempt = NetworkAttempt(
        event=event, host=str(host), thread=threading.current_thread().name
    )
    with _lock:
        for recorder in active:
            if recorder in _active:
                recorder.append(attempt)
    raise NetworkFenceError(f"quick test tried to reach {host!r} ({event})")


def _install_hook() -> None:
    global _hook_installed
    if not _hook_installed:
        sys.addaudithook(_audit_hook)
        _hook_installed = True


def _may_use_network(node: pytest.Item) -> bool:
    return any(marker.name in NETWORK_MARKERS for marker in node.iter_markers())


@pytest.fixture(autouse=True)
def fence_off_external_network(request: pytest.FixtureRequest) -> Iterator[None]:
    """Refuse and report non-loopback network use by a quick test."""
    if _may_use_network(request.node):
        yield
        return
    _install_hook()
    attempts: List[NetworkAttempt] = []
    with _lock:
        _active.append(attempts)
    try:
        yield
    finally:
        with _lock:
            if attempts in _active:
                _active.remove(attempts)
    if not attempts:
        return
    counts: dict[str, int] = {}
    for attempt in attempts:
        counts[attempt.host] = counts.get(attempt.host, 0) + 1
    reached = ", ".join(f"{host} ({count}x)" for host, count in sorted(counts.items()))
    first = attempts[0]
    pytest.fail(
        f"Quick test tried to reach the network: {reached}; first attempt "
        f"{first.event} on thread {first.thread!r}. Mark the test "
        "`integration` (`plugin_install` too when it installs a plugin), or "
        "stub the call so the quick run stays offline.",
        pytrace=False,
    )
