"""Lifetime of the application's async runtime (background event loop).

An ``AgentApplication`` owns an ``AsyncRuntimeHost``: an event loop in its
own thread. These tests pin down that the loop cannot outlive the
application and that a loop that cannot start is reported instead of
leaving the constructor waiting forever.
"""

from __future__ import annotations

import asyncio
import gc
import json
import threading
import time
from pathlib import Path

import pytest

from agent_app import application_future
from agent_app.application_future import AgentApplication, AsyncRuntimeHost
from agent_core import AgentCore

from .dummy_app_plugin import DummyAppPlugin  # noqa: F401
from .dummy_provider import DummyProvider  # noqa: F401


LOOP_THREAD_NAME = "agent-application-async-runtime"


def _write_config(tmp_path: Path) -> Path:
    cfg = {
        "providers": {"dummy": {"provider": "dummy_provider", "model": "test-model"}},
        "plugins": [
            "tests.dummy_provider.DummyProvider",
            "tests.dummy_app_plugin.DummyAppPlugin",
        ],
        "agents": {
            "default": {"provider": "dummy"},
        },
        "application": {},
    }
    path = tmp_path / "config_async_runtime.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def _application(tmp_path: Path) -> AgentApplication:
    return AgentApplication(
        str(_write_config(tmp_path)),
        str(tmp_path / "sessions"),
        core_factory=AgentCore,
    )


def _loop_threads() -> set[threading.Thread]:
    return {
        thread
        for thread in threading.enumerate()
        if thread.name == LOOP_THREAD_NAME and thread.is_alive()
    }


def test_collected_application_closes_its_async_runtime(tmp_path: Path) -> None:
    """An application that is dropped without ``close()`` takes its loop
    thread with it; otherwise each one holds a thread and descriptors for the
    life of the process."""
    before = _loop_threads()
    app = _application(tmp_path)
    host = app._async_runtime_host
    thread = host._thread
    assert thread.is_alive()
    assert app._async_runtime_finalizer.alive

    del app
    gc.collect()

    assert host._closed
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert _loop_threads() == before


def test_closed_application_has_nothing_left_to_release(tmp_path: Path) -> None:
    app = _application(tmp_path)
    host = app._async_runtime_host
    thread = host._thread

    app.close()

    assert host._closed
    assert not app._async_runtime_finalizer.alive
    thread.join(timeout=10)
    assert not thread.is_alive()
    app.close()  # idempotent


def test_async_runtime_reports_why_its_thread_did_not_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The loop thread cannot create its loop, for example when the process
    ran out of file descriptors. The constructor raises with that cause."""
    cause = OSError(24, "Too many open files")

    def fail() -> asyncio.AbstractEventLoop:
        raise cause

    monkeypatch.setattr(asyncio, "new_event_loop", fail)
    before = _loop_threads()

    with pytest.raises(RuntimeError, match="did not start") as info:
        AsyncRuntimeHost()

    assert info.value.__cause__ is cause
    assert _loop_threads() == before


def test_async_runtime_does_not_wait_forever_for_a_silent_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(application_future, "ASYNC_RUNTIME_START_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(threading.Thread, "start", lambda self: None)

    with pytest.raises(RuntimeError, match="did not start") as info:
        AsyncRuntimeHost()

    assert info.value.__cause__ is None


def test_async_runtime_thread_that_starts_late_shuts_its_loop_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After the constructor gave up, a loop that still gets created must not
    keep running unowned."""
    monkeypatch.setattr(application_future, "ASYNC_RUNTIME_START_TIMEOUT_SECONDS", 0.2)
    real_start = threading.Thread.start
    late: list[threading.Thread] = []

    def start_late(self: threading.Thread) -> None:
        late.append(self)  # started by the test, after the constructor returned

    monkeypatch.setattr(threading.Thread, "start", start_late)
    with pytest.raises(RuntimeError):
        AsyncRuntimeHost()
    monkeypatch.setattr(threading.Thread, "start", real_start)

    before = _loop_threads()
    for thread in late:
        thread.start()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        # The thread creates its loop, sees that it was closed meanwhile,
        # and exits.
        if all(not thread.is_alive() for thread in late):
            break
        time.sleep(0.01)
    assert all(not thread.is_alive() for thread in late)
    assert _loop_threads() == before
