"""The terminal's cached session against the stored session.

A background request persists its answer without going through the
terminal's cached copy of the active session, and other clients of the same
application can write the session too. These tests pin that the terminal
never builds an update on an older cached copy: one request stores a turn
(assistant tool call, tool result, assistant answer), and every later
terminal command must leave that turn in place.

The fixture provider can hold either turn of a request, which puts a
background request at a known point instead of relying on timing.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
import json
from pathlib import Path
import threading
import time
from typing import (
    Any,
    AsyncIterator,
    Awaitable,
    Callable,
    Dict,
    Iterator,
    List,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
)

import pytest

from agent_app.application_future import AgentApplication
from agent_app.application_notifications import InMemoryApplicationNotificationStore
from agent_app.events import InMemoryEventStore
from agent_core import Session
from agent_terminal_app import server as server_mod
from agent_terminal_app import terminal as term_mod
from agent_terminal_app.terminal_app import TerminalApplication
from agent_terminal_app.terminal_progress import IDLE_PROGRESS

from fixtures import terminal_tool_calling_plugins as fixture_plugins

SYSTEM_PROMPT = "You are a helpful assistant."
USER_PROMPT = "Please use the tool."

# Message roles stored for [system, user] once one request has run.
ANSWER_TURN = ["assistant", "tool", "assistant"]
BEFORE_REQUEST = ["system", "user"]
AFTER_REQUEST = BEFORE_REQUEST + ANSWER_TURN
# What is left of the turn when only its final answer is deleted.
WITHOUT_ANSWER = BEFORE_REQUEST + ["assistant", "tool"]

PLUGIN_IDS = [fixture_plugins.PROVIDER_NAME, fixture_plugins.TOOL_NAME]


def _write_config(
    path: Path,
    *,
    agents: Sequence[str] = ("default", "alt"),
    **provider_config: Any,
) -> None:
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "fixture": {
                        "provider": fixture_plugins.PROVIDER_NAME,
                        "model": "fixture-model",
                        **provider_config,
                    }
                },
                "plugins": [
                    "fixtures.terminal_tool_calling_plugins.ToolCallingTerminalProvider",
                    "fixtures.terminal_tool_calling_plugins.TerminalEchoTool",
                ],
                "agents": {agent_id: {"provider": "fixture"} for agent_id in agents},
            }
        ),
        encoding="utf-8",
    )


def _application(
    config_path: Path,
    session_root: Path,
    *,
    event_store_events: Optional[int] = None,
) -> AgentApplication:
    return AgentApplication(
        str(config_path),
        str(session_root),
        event_store=(
            InMemoryEventStore(max_events_global=event_store_events)
            if event_store_events is not None
            else InMemoryEventStore()
        ),
        application_notification_store=InMemoryApplicationNotificationStore(),
    )


@contextmanager
def _fixture_terminal(
    tmp_path: Path,
    *,
    event_store_events: Optional[int] = None,
    **provider_config: Any,
) -> Iterator[Tuple[TerminalApplication, AgentApplication]]:
    """Yield a terminal whose application runs the fixture provider."""

    fixture_plugins.reset_terminal_fixture_provider()
    config_path = tmp_path / "config.json"
    _write_config(config_path, **provider_config)
    session_root = tmp_path / "sessions"
    agent_app = _application(
        config_path, session_root, event_store_events=event_store_events
    )
    term_app = TerminalApplication(
        config_path=str(config_path),
        session_root=str(session_root),
        agent_app=agent_app,
    )
    try:
        yield term_app, agent_app
    finally:
        term_app.close()
        fixture_plugins.reset_terminal_fixture_provider()


def _start_session(term_app: TerminalApplication) -> str:
    """Start a session the way the terminal does, with a system message."""

    session = term_app.start_new_session(agent_id="default", persist=False)
    term_app.add_message(
        session.session_id, role="system", content=SYSTEM_PROMPT, metadata=None
    )
    return session.session_id


def _send(term_app: TerminalApplication) -> None:
    started = term_app.append_user_message_and_start_request(USER_PROMPT, stream=True)
    assert started.status == "started"


def _wait_for_request_end(agent_app: AgentApplication, session_id: str) -> None:
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        if agent_app.get_active_session_request_id(session_id) is None:
            return
        time.sleep(0.02)
    raise AssertionError("timed out waiting for the background request to end")


async def _wait_until(
    condition: Callable[[], bool], what: str, timeout: float = 20.0
) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(f"timed out waiting for {what}")
        await asyncio.sleep(0.01)


def _roles(session: Optional[Session]) -> List[str]:
    assert session is not None, "session is not stored"
    return [message.role for message in session.messages]


def _stored(agent_app: AgentApplication, session_id: str) -> Session:
    session = agent_app.load_session_record(session_id)
    assert session is not None, f"session {session_id!r} is not stored"
    return session


class _LaggingTerminal(NamedTuple):
    terminal: TerminalApplication
    app: AgentApplication
    session_id: str


@contextmanager
def _terminal_lagging_one_turn(tmp_path: Path) -> Iterator[_LaggingTerminal]:
    """Yield a terminal whose cached session is one stored turn behind.

    The request is held in its first turn while the terminal caches the
    session, then it runs to the end with no poll loop observing it. The
    terminal is in that state whenever the end of a request was not polled,
    and for every command issued while a request is still running.
    """

    with _fixture_terminal(tmp_path, block_first_turn=True) as (
        term_app,
        agent_app,
    ):
        session_id = _start_session(term_app)
        _send(term_app)
        try:
            # Cached while the model was still working on the request.
            assert _roles(term_app.session) == BEFORE_REQUEST
            fixture_plugins.release_turn("first")
            _wait_for_request_end(agent_app, session_id)
            assert _roles(_stored(agent_app, session_id)) == AFTER_REQUEST
            assert _roles(term_app.session) == BEFORE_REQUEST
            yield _LaggingTerminal(term_app, agent_app, session_id)
        finally:
            fixture_plugins.release_turn("first")
            _wait_for_request_end(agent_app, session_id)


@asynccontextmanager
async def _poll_loop(
    term_app: TerminalApplication,
    outputs: List[str],
    ui_state: Optional[Dict[str, Any]] = None,
) -> AsyncIterator[Dict[str, Any]]:
    """Run the terminal's event poll loop for the duration of the block."""

    if ui_state is None:
        ui_state = {"running": True}
    poll_task = asyncio.create_task(
        term_mod._poll_events(term_app, outputs.append, ui_state, poll_interval=0.01)
    )
    try:
        yield ui_state
    finally:
        ui_state["running"] = False
        poll_task.cancel()
        await asyncio.gather(poll_task, return_exceptions=True)


async def _send_through_terminal(
    term_app: TerminalApplication,
    outputs: List[str],
    ui_state: Dict[str, Any],
) -> None:
    """Send like Enter does, then wait until the poll loop saw the request end.

    The request is held in its first turn until the loop has reported it as
    running, so the terminal caches the session before any answer exists.
    """

    await term_mod._handle_user_message(term_app, USER_PROMPT, outputs.append, ui_state)
    await _wait_until(
        lambda: ui_state.get("active_request_id") is not None,
        "the poll loop to report the running request",
    )
    assert _roles(term_app.session) == BEFORE_REQUEST
    fixture_plugins.release_turn("first")
    await _wait_until(
        lambda: ui_state.get("active_request_id") is None,
        "the poll loop to report the ended request",
    )


@pytest.mark.asyncio
async def test_cached_session_matches_stored_session_once_request_ends(
    tmp_path: Path,
) -> None:
    with _fixture_terminal(tmp_path, block_first_turn=True) as (term_app, agent_app):
        session_id = _start_session(term_app)
        outputs: List[str] = []
        try:
            async with _poll_loop(term_app, outputs) as ui_state:
                await _send_through_terminal(term_app, outputs, ui_state)
        finally:
            fixture_plugins.release_turn("first")

        # The next command starts from the history the request stored.
        assert _roles(term_app.session) == AFTER_REQUEST
        assert _roles(_stored(agent_app, session_id)) == AFTER_REQUEST
        # The status bar reads the last assistant message from this copy.
        last_assistant = term_app.get_last_assistant_message()
        assert last_assistant is not None
        assert last_assistant["content"] == fixture_plugins.FINAL_ANSWER


async def _settle_handler(result: Awaitable[None] | None) -> None:
    """Await a command handler's result the way the terminal dispatch does."""

    if asyncio.iscoroutine(result):
        await result


@pytest.mark.asyncio
@pytest.mark.parametrize("entry_point", ["append_command", "append_shortcut"])
async def test_append_after_request_stores_message_after_the_answer(
    tmp_path: Path, entry_point: str
) -> None:
    with _fixture_terminal(tmp_path, block_first_turn=True) as (term_app, agent_app):
        session_id = _start_session(term_app)
        outputs: List[str] = []
        try:
            async with _poll_loop(term_app, outputs) as ui_state:
                await _send_through_terminal(term_app, outputs, ui_state)
                # Compose the reply while the answered request is on screen.
                if entry_point == "append_command":
                    await term_mod._handle_slash_command(
                        term_app, "/append my composed answer", outputs.append, ui_state
                    )
                else:
                    await _settle_handler(
                        term_mod._shortcut_append_current_input(
                            term_app, "my composed answer", outputs.append, ui_state
                        )
                    )
        finally:
            fixture_plugins.release_turn("first")

        stored = _stored(agent_app, session_id)
        assert _roles(stored) == AFTER_REQUEST + ["user"]
        assert stored.messages[4].content == fixture_plugins.FINAL_ANSWER
        assert stored.messages[5].content == "my composed answer"
        assert "[append] appended user message without sending" in outputs


@pytest.mark.asyncio
async def test_poll_loop_keeps_polling_when_stored_session_cannot_be_read(
    tmp_path: Path,
) -> None:
    with _fixture_terminal(tmp_path) as (term_app, agent_app):
        session_id = _start_session(term_app)
        _send(term_app)
        _wait_for_request_end(agent_app, session_id)

        # The stored copy becomes unreadable, for example after a damaged
        # write.
        (tmp_path / "sessions" / f"{session_id}.json").write_text("{", encoding="utf-8")

        outputs: List[str] = []
        served_request_ids: List[str] = []
        poll_new_events = term_app.poll_new_events

        def recording_poll(limit: int = 50) -> List[Dict[str, Any]]:
            events = poll_new_events(limit=limit)
            served_request_ids.extend(
                str(event.get("request_id"))
                for event in events
                if event.get("type") == "request_started"
            )
            return events

        term_app.poll_new_events = recording_poll  # type: ignore[method-assign]
        async with _poll_loop(term_app, outputs):
            # The request's end is reached and the failed reload reported.
            await _wait_until(
                lambda: any("[session] unable to reload" in line for line in outputs),
                "the terminal to report the failed reload",
            )

            # The loop is still polling: an event published afterwards is
            # picked up like any other.
            agent_app.publish_event(
                {
                    "type": "request_started",
                    "session_id": session_id,
                    "request_id": "later-request",
                    "stream": True,
                }
            )
            await _wait_until(
                lambda: "later-request" in served_request_ids,
                "the poll loop to pick up the later event",
            )


@pytest.mark.asyncio
async def test_terminal_recovers_when_the_request_end_event_is_lost(
    tmp_path: Path,
) -> None:
    with _fixture_terminal(tmp_path, block_second_turn=True, event_store_events=50) as (
        term_app,
        agent_app,
    ):
        session_id = _start_session(term_app)
        outputs: List[str] = []
        ui_state: Dict[str, Any] = {"running": True}
        event_types: List[str] = []
        poll_new_events = term_app.poll_new_events

        def recording_poll(limit: int = 50) -> List[Dict[str, Any]]:
            events = poll_new_events(limit=limit)
            event_types.extend(str(event.get("type")) for event in events)
            return events

        term_app.poll_new_events = recording_poll  # type: ignore[method-assign]
        try:
            async with _poll_loop(term_app, outputs, ui_state):
                await _wait_until(
                    lambda: "session_created" in event_types,
                    "the poll loop to pick up the first events",
                )
                await term_mod._handle_user_message(
                    term_app, USER_PROMPT, outputs.append, ui_state
                )
                await _wait_until(
                    lambda: ui_state.get("active_request_id") is not None,
                    "the poll loop to report the running request",
                )
                assert fixture_plugins.wait_for_turn("second", timeout=20.0)

                # Other sessions fill the shared store until this session's
                # events up to the terminal's cursor are dropped, then the
                # request ends before the loop polls again.
                for index in range(400):
                    agent_app.publish_event(
                        {
                            "type": "noise",
                            "session_id": f"other-session-{index % 3}",
                        }
                    )
                fixture_plugins.release_turn("second")
                _wait_for_request_end(agent_app, session_id)

                await _wait_until(
                    lambda: "events_cursor_expired" in event_types,
                    "the poll loop to hit the expired cursor",
                )
                # The cursor jumped past the end of the request.
                assert "request_completed" not in event_types
                await _wait_until(
                    lambda: ui_state.get("active_request_id") is None,
                    "the terminal to notice that the request ended",
                    timeout=5.0,
                )
                assert ui_state.get("progress_state") == IDLE_PROGRESS
        finally:
            fixture_plugins.release_turn("second")
            _wait_for_request_end(agent_app, session_id)

        assert _roles(term_app.session) == AFTER_REQUEST
        assert _roles(_stored(agent_app, session_id)) == AFTER_REQUEST


def _append_user_message(term_app: TerminalApplication, session_id: str) -> None:
    term_app.append_user_message("composed")


def _append_command(term_app: TerminalApplication, session_id: str) -> None:
    term_app.add_message(session_id, role="user", content="composed", metadata=None)


def _modify_prompt(term_app: TerminalApplication, session_id: str) -> None:
    term_app.modify_message(1, "edited prompt")


def _delete_last_message(term_app: TerminalApplication, session_id: str) -> None:
    term_app.delete_messages([-1])


def _delete_last_by_range(term_app: TerminalApplication, session_id: str) -> None:
    _session, removed = term_app.delete_messages_by_range(4, None)
    assert removed == [4]


def _delete_last_by_count(term_app: TerminalApplication, session_id: str) -> None:
    _session, removed = term_app.delete_last_messages(1)
    assert removed == [4]


def _set_override(term_app: TerminalApplication, session_id: str) -> None:
    term_app.update_override("reasoning_effort", "low")


def _switch_agent(term_app: TerminalApplication, session_id: str) -> None:
    term_app.switch_agent("alt")


def _set_plugins(term_app: TerminalApplication, session_id: str) -> None:
    term_app.set_session_plugins(list(PLUGIN_IDS))


def _clear_plugins(term_app: TerminalApplication, session_id: str) -> None:
    term_app.set_session_plugins(list(PLUGIN_IDS))
    term_app.clear_session_plugins()


def _check_appended(stored: Session) -> None:
    assert stored.messages[4].content == fixture_plugins.FINAL_ANSWER
    assert stored.messages[5].content == "composed"


def _check_modified(stored: Session) -> None:
    assert stored.messages[1].content == "edited prompt"
    assert stored.messages[4].content == fixture_plugins.FINAL_ANSWER


def _check_last_deleted(stored: Session) -> None:
    # Only the answer is gone; the prompt the cached copy ended with stays.
    assert stored.messages[1].content == USER_PROMPT
    assert stored.messages[-1].role == "tool"


def _check_override(stored: Session) -> None:
    assert stored.metadata["overrides"]["reasoning_effort"] == "low"


def _check_agent(stored: Session) -> None:
    assert stored.metadata["agent_id"] == "alt"


def _check_plugins(stored: Session) -> None:
    assert stored.metadata["plugins"] == PLUGIN_IDS


def _check_plugins_cleared(stored: Session) -> None:
    assert "plugins" not in stored.metadata


_COMMANDS = [
    pytest.param(
        _append_user_message,
        AFTER_REQUEST + ["user"],
        _check_appended,
        id="append_user_message",
    ),
    pytest.param(
        _append_command, AFTER_REQUEST + ["user"], _check_appended, id="append"
    ),
    pytest.param(_modify_prompt, AFTER_REQUEST, _check_modified, id="modify"),
    pytest.param(
        _delete_last_message, WITHOUT_ANSWER, _check_last_deleted, id="delete_last"
    ),
    pytest.param(
        _delete_last_by_range,
        WITHOUT_ANSWER,
        _check_last_deleted,
        id="delete_last_by_range",
    ),
    pytest.param(
        _delete_last_by_count,
        WITHOUT_ANSWER,
        _check_last_deleted,
        id="delete_last_by_count",
    ),
    pytest.param(_set_override, AFTER_REQUEST, _check_override, id="config_override"),
    pytest.param(_switch_agent, AFTER_REQUEST, _check_agent, id="agent"),
    pytest.param(_set_plugins, AFTER_REQUEST, _check_plugins, id="plugins"),
    pytest.param(
        _clear_plugins, AFTER_REQUEST, _check_plugins_cleared, id="clear_plugins"
    ),
]


@pytest.mark.parametrize("command, expected_roles, check", _COMMANDS)
def test_commands_start_from_stored_session_not_cached_copy(
    tmp_path: Path,
    command: Callable[[TerminalApplication, str], None],
    expected_roles: List[str],
    check: Optional[Callable[[Session], None]],
) -> None:
    """Each command writes to the stored session, not to the cached copy."""

    with _terminal_lagging_one_turn(tmp_path) as lagging:
        command(lagging.terminal, lagging.session_id)

        # The session the command wrote still holds the stored answer turn.
        stored = _stored(lagging.app, lagging.terminal.session_id)
        assert _roles(stored) == expected_roles
        if check is not None:
            check(stored)
        # The terminal's cached copy is the one it just stored.
        assert _roles(lagging.terminal.session) == expected_roles


def test_fork_includes_answer_missing_from_cached_copy(tmp_path: Path) -> None:
    with _terminal_lagging_one_turn(tmp_path) as lagging:
        forked = lagging.terminal.fork_session(-1)

        assert forked.session_id != lagging.session_id
        assert _roles(_stored(lagging.app, forked.session_id)) == AFTER_REQUEST
        # Forking only reads the source session.
        assert _roles(_stored(lagging.app, lagging.session_id)) == AFTER_REQUEST


@pytest.mark.parametrize("command", ["range", "count"])
def test_delete_selects_and_removes_in_one_locked_step(
    tmp_path: Path, command: str
) -> None:
    """Another client's write during the command cannot shift the selection."""

    with _terminal_lagging_one_turn(tmp_path) as lagging:
        term_app, agent_app, session_id = lagging
        other_client = threading.Thread(
            target=server_mod.delete_messages,
            args=(session_id, {"indices": [1]}),
            kwargs={"app_instance": agent_app},
        )
        reload_active_session = term_app.reload_active_session
        writes: List[int] = []

        def reload_as_another_client_writes() -> Session:
            # The command's reload coincides with another client's write.
            loaded = reload_active_session()
            if not writes:
                writes.append(1)
                other_client.start()
                # Returns at once unless the command holds the session lock.
                other_client.join(timeout=0.3)
            return loaded

        term_app.reload_active_session = (  # type: ignore[method-assign]
            reload_as_another_client_writes
        )
        try:
            if command == "range":
                _session, removed = term_app.delete_messages_by_range(-1, None)
            else:
                _session, removed = term_app.delete_last_messages(1)
        finally:
            if other_client.ident is not None:
                other_client.join(timeout=10.0)

        # The command removed the answer that was last when it ran. The other
        # client's deletion of the prompt landed after that.
        assert removed == [4]
        stored = _stored(agent_app, session_id)
        assert _roles(stored) == ["system", "assistant", "tool"]
        assert stored.messages[0].content == SYSTEM_PROMPT


@pytest.mark.asyncio
async def test_modify_refuses_when_the_opened_message_is_no_longer_there(
    tmp_path: Path,
) -> None:
    with _fixture_terminal(tmp_path) as (term_app, agent_app):
        session_id = _start_session(term_app)
        for text in ("one", "two", "three"):
            term_app.append_user_message(text)

        outputs: List[str] = []
        ui_state: Dict[str, Any] = {}
        await term_mod._handle_slash_command(
            term_app, "/modify 2", outputs.append, ui_state
        )
        assert ui_state["input_prefill"] == "two"

        # Another client removes an earlier message while the user edits.
        server_mod.delete_messages(session_id, {"indices": [1]}, app_instance=agent_app)

        await term_mod._handle_modify_message(
            term_app, "edited two", outputs.append, ui_state
        )

        # "two" moved to index 1. The edit must not land on "three".
        stored = _stored(agent_app, session_id)
        assert [message.content for message in stored.messages] == [
            SYSTEM_PROMPT,
            "two",
            "three",
        ]
        assert (
            "[modify] message 2 changed since it was opened; run /modify 2 again"
            in outputs
        )
        assert ui_state["pending_modify_index"] is None
        assert "pending_modify_message" not in ui_state


@pytest.mark.asyncio
async def test_modify_edits_the_message_that_was_opened(tmp_path: Path) -> None:
    with _fixture_terminal(tmp_path) as (term_app, agent_app):
        session_id = _start_session(term_app)
        term_app.append_user_message("one")
        term_app.append_user_message("two")

        outputs: List[str] = []
        ui_state: Dict[str, Any] = {}
        await term_mod._handle_slash_command(
            term_app, "/modify -1", outputs.append, ui_state
        )
        await term_mod._handle_modify_message(
            term_app, "edited", outputs.append, ui_state
        )

        stored = _stored(agent_app, session_id)
        assert [message.content for message in stored.messages] == [
            SYSTEM_PROMPT,
            "one",
            "edited",
        ]
        assert outputs[-1] == "[modify] updated message at index 2"


def test_append_while_request_runs_keeps_stored_tool_call(tmp_path: Path) -> None:
    with _fixture_terminal(tmp_path, block_second_turn=True) as (term_app, agent_app):
        session_id = _start_session(term_app)
        _send(term_app)
        try:
            # The tool call and its result are stored before the model is
            # asked for its final answer.
            assert fixture_plugins.wait_for_turn("second", timeout=20.0)
            assert _roles(_stored(agent_app, session_id)) == BEFORE_REQUEST + [
                "assistant",
                "tool",
            ]
            assert _roles(term_app.session) == BEFORE_REQUEST

            term_app.add_message(
                session_id,
                role="user",
                content="composed while running",
                metadata=None,
            )

            stored = _stored(agent_app, session_id)
            assert _roles(stored) == BEFORE_REQUEST + ["assistant", "tool", "user"]
            assert stored.messages[-1].content == "composed while running"
        finally:
            fixture_plugins.release_turn("second")
            _wait_for_request_end(agent_app, session_id)


@pytest.mark.asyncio
async def test_append_keeps_message_stored_by_another_client(tmp_path: Path) -> None:
    with _fixture_terminal(tmp_path) as (term_app, agent_app):
        session_id = _start_session(term_app)

        # The HTTP server shares the application with the terminal.
        server_mod.add_message(
            session_id,
            {"role": "user", "content": "from the http client", "metadata": None},
            app_instance=agent_app,
        )

        outputs: List[str] = []
        await term_mod._handle_slash_command(
            term_app, "/append from the terminal", outputs.append, {}
        )

        stored = _stored(agent_app, session_id)
        assert [message.content for message in stored.messages] == [
            SYSTEM_PROMPT,
            "from the http client",
            "from the terminal",
        ]


def test_switch_agent_recovers_session_whose_agent_is_not_configured(
    tmp_path: Path,
) -> None:
    session_root = tmp_path / "sessions"
    with_alt = tmp_path / "with-alt.json"
    _write_config(with_alt)
    without_alt = tmp_path / "without-alt.json"
    _write_config(without_alt, agents=("default",))

    seeding_app = _application(with_alt, session_root)
    seeding_terminal = TerminalApplication(
        config_path=str(with_alt),
        session_root=str(session_root),
        agent_app=seeding_app,
    )
    seeded = seeding_terminal.start_new_session(agent_id="alt", persist=False)
    seeding_terminal.add_message(
        seeded.session_id, role="system", content=SYSTEM_PROMPT, metadata=None
    )
    seeding_terminal.append_user_message("hello")
    session_id = seeded.session_id
    seeding_terminal.close()

    agent_app = _application(without_alt, session_root)
    term_app = TerminalApplication(
        config_path=str(without_alt),
        session_root=str(session_root),
        agent_app=agent_app,
    )
    try:
        # The stored agent has no runtime in this configuration.
        term_app.switch_session(session_id)
        with pytest.raises(RuntimeError):
            term_app.require_session()

        switched = term_app.switch_agent("default")

        assert switched.session_id == session_id
        assert switched.metadata["agent_id"] == "default"
        assert [message.content for message in switched.messages] == [
            SYSTEM_PROMPT,
            "hello",
        ]
        _core, _base_config, active = term_app.require_session()
        assert active.session_id == session_id
    finally:
        term_app.close()
