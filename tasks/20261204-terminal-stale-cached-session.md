# Terminal: session commands no longer overwrite the stored turn

After a request sent from the terminal, `/append` stored the new message at
index 2, directly after the prompt, and removed the assistant reply and tool
results from the stored session. The terminal keeps a cached copy of the
active session; the copy is taken when a request starts, nothing refreshed it
when the request ended, and session commands built their update on that copy
and saved it unconditionally. The stored session is now authoritative: the
terminal reloads it when a request ends and before every session update.

## Requirements checklist

- [x] `/append` and the `c-x a` shortcut load the latest stored session before
  appending, so the appended message follows the stored turn.
- [x] Once a background request has ended, the terminal's cached session
  matches the stored session without an intervening `/list` or `/session`,
  also when the end-of-request event is lost. The request is then no longer
  shown as running. A reload that fails is reported and event polling
  continues. *(Tightened 2026-12-04 after review; see Post-completion
  follow-up.)*
- [x] Every other command that changes the active session in place (`/delete`,
  `/modify`, `/agent`, `/set`, `/plugins`) and `/fork` start from the latest
  stored session, so a turn stored since the copy was cached is never dropped.
  A deletion selects and removes its messages against that same stored
  session, so indices such as `-1` cannot shift under it. `/modify` refuses and
  leaves the session untouched when the message the user opened is no longer
  at its index. *(Tightened 2026-12-04 after review; see Post-completion
  follow-up.)*
- [x] Sessions that were never stored (ephemeral) and sessions whose agent is
  no longer configured keep working as before.
- [x] Regression tests cover the points above, and the ones for the bug fail
  without the fix.
- [x] The default application test suite passes.
- [x] The maintainer page for request execution states the rule for the
  terminal's cached session.

## Open requirement questions

None open. The user approved two corrections on 2026-12-04: (1) `add_message`
loads the latest stored session; (2) after any background request, refresh the
in-memory session, or make every mutating method reload before saving.
Correction 2 was implemented as both variants (see Design). After the
independent review the user approved tightening three requirements the same
day (see Post-completion follow-up).

## Supporting facts

Facts marked "reproduced" come from the read-only investigation of
2026-11-30 and from the regression tests run against the pre-fix code on
2026-12-04.

- Reproduced: after one request the cached session held `[system, user]`
  while the stored session held `[system, user, assistant, tool, assistant]`.
  `/append` then stored `[system, user, user]`. Switching the agent and
  changing an override stored `[system, user]`. Sending another message kept
  the stored turn.
- Fact: `append_user_message_and_start_request` reloads the session right
  after starting the background request, so the copy is a snapshot taken while
  the model is still answering. The poll loop cleared its active-request
  state on `request_completed` but did not reload.
- Fact: terminal commands used `require_session()` (the cached copy) and
  `save_session()` (an unconditional overwrite). The HTTP routes for the same
  operations take the session lock, load the stored session, then mutate and
  save.
- Fact: sending another message was not affected. The request coordinator
  loads the stored session itself.
- Fact: the overwritten turn had no backup. Terminal events live in an
  in-memory store, and the terminal's save path wrote none, unlike the request
  path, which writes a conflict backup.
- Fact: the request path does not merge message changes made while a request
  runs. It reports "Concurrent session modification detected" and saves a
  backup of its in-flight session.
- Fact: the session lock (`InMemoryEventStore.acquire_session_lock`) is a
  non-reentrant `threading.Lock`. `save_session` does not take it by default.
- Inferred from the diff of commit `ad2ce849` (2026-08-02, "Centralize
  application request execution"), not executed: before it, the background
  worker ran `TerminalApplication.send_request`, which reloads the session
  when the request ends.

Status: complete (see Completion Notes).

## Execution plan

Status: Approved

Approved by the user on 2026-12-04 after the read-only investigation, and
executed the same day.

### Design

**`TerminalApplication.reload_active_session()`** loads the stored version of
the active session through `AgentApplication.load_session` and replaces the
cached `(core, base_config, session)`. A session that was never stored keeps
its in-memory copy. If the session's agent is no longer configured
(`KeyError` from `load_session`), it adopts the stored record and keeps the
runtime that is already loaded, as `switch_session` does.

**`TerminalApplication._active_session_update()`** is the context manager for
updates. It takes the session lock, calls `reload_active_session()` and
yields. Callers read the active session, build the updated session and save
it inside the block, so load, mutate and save cannot interleave with a request
checkpoint or another client. This is the sequence the HTTP routes use.

**Commands.** `/append` and `c-x a` (`add_message`), `append_user_message`,
`/delete` (`delete_messages`, `delete_messages_by_range`,
`delete_last_messages`), `/modify`, `/agent`, `/set` (`update_override`) and
`/plugins` (`set_session_plugins`, `clear_session_plugins`) use the context
manager. The two delete wrappers reload because they resolve slice bounds and
"last" before they delegate. `/fork` reloads before it reads the source
session; the fork is written under a new session id, so it needs no lock.

**Poll loop (`terminal.py`).** When the loop clears the UI's active request on
`request_completed` or `request_cancelled`, it calls
`reload_active_session()`. An exception is written to the terminal and
polling continues, because each command reloads again and reports a problem
of its own.

**Not changed.** `agent_core`, `agent_app`, the HTTP routes, and the event
payloads, return values and error types of the commands.

**Tests** (`application/python/tests/test_terminal_session_freshness.py`). A
fixture provider (`fixtures/terminal_tool_calling_plugins.py`) answers the
first turn with a tool call and the next turn with text, so one request stores
`[system, user, assistant, tool, assistant]`. Either turn can be held through
provider configuration and released by the test, which puts a background
request at a known point instead of relying on timing. The tests drive the
real terminal handlers and the real `_poll_events` loop.

### Steps

- [x] Add `reload_active_session()` and `_active_session_update()`.
- [x] Correction 1: `add_message` and `append_user_message` load the stored
  session before appending.
- [x] Correction 2, refresh: reload in the poll loop when the active request
  ends.
- [x] Correction 2, reload before save: the remaining mutating methods.
- [x] Add the fixture provider and the regression tests, and show that the
  tests for the bug fail without the fix.
- [x] Update `application/python/docs/development/request-execution.md`.
- [x] Verify: new tests, default application suite, `ruff`, `pyright` on the
  changed files.

### Implementation decisions and open questions

- Decision: correction 2 is implemented as both variants. Refreshing alone
  leaves every command issued while a request is still running on the stale
  copy; reloading alone leaves the status bar and other reads stale.
- Decision: the session lock is held across load, mutate and save, matching
  the HTTP routes. Without it, a request checkpoint saved between load and
  save would be overwritten.
- Decision: a failed reload in the poll loop does not stop polling. The loop
  renders all streamed output, so an exception there would freeze it until
  restart.
- Decision: `add_message` keeps operating on the active session. Its
  `session_id` argument was not consulted before and still is not; every
  caller passes the active session's id. The docstring now says "active
  session".
- Decision: the request path is not changed. Editing messages while a request
  is running still ends that request with the application's conflict.
- Open question, not a requirement of this task: should commands that edit
  messages be refused while a request is running, or should the request path
  merge them? Today the stored turn survives and the running request stops
  with a backup.

### Documentation

- `application/python/docs/development/request-execution.md`: the Terminal
  section states that the stored session is authoritative for the cached copy,
  and the test map lists the new module.
- The command help for `/append` is unchanged.

### Task checklist

- [x] `reload_active_session()` and `_active_session_update()`
- [x] Correction 1 in `add_message`
- [x] Correction 2: refresh in the poll loop
- [x] Correction 2: reload before save in the remaining mutating methods
- [x] Regression tests and fixture provider
- [x] Documentation
- [x] Verification commands green

### Requirement verification

- `/append` after a request: `test_append_after_request_stores_message_after_the_answer`
  runs both entry points through the real poll loop and handlers and asserts
  the stored roles are `[system, user, assistant, tool, assistant, user]` with
  the answer still at index 4.
  `test_append_keeps_message_stored_by_another_client` covers a message stored
  through the HTTP route in the same process.
- Cached session after a request: `test_cached_session_matches_stored_session_once_request_ends`
  asserts the cached session equals the stored one and that the status-bar
  helper finds the answer.
  `test_poll_loop_keeps_polling_when_stored_session_cannot_be_read` makes the
  stored copy unreadable and asserts the loop still processes a later event.
- Other commands: `test_commands_start_from_stored_session_not_cached_copy`
  (10 cases) asserts for each command the roles of the session it wrote, the
  command's own effect, and that the cached copy equals what was stored.
  `test_fork_includes_answer_missing_from_cached_copy` covers `/fork`.
  `test_append_while_request_runs_keeps_stored_tool_call` holds a request in
  its second turn and asserts the stored tool call and result survive.
- Ephemeral and unknown-agent sessions: every test starts from an ephemeral
  session and appends to it;
  `test_switch_agent_recovers_session_whose_agent_is_not_configured`.
- Fails without the fix, suite, documentation: see Completion Notes.

### Additional implementation verification

- Deadlock risk of the non-reentrant session lock, checked by inspection:
  inside `agent_app` only `patch_session_settings`, `delete_session_setting`,
  `execute_session_action`, the request coordinator, checkpoint saves and
  notification operations take the lock. None is on the `save_session` path,
  and the HTTP routes already hold the lock across `save_session`.
- `pyright` on the new files reports no errors. `terminal_app.py` reports only
  the error that existed before (`_is_config_element`). The repository
  `pyrightconfig.json` does not include `application/python`.

## Implementation Notes

- 2026-12-04, first run of the full suite: 1 failure,
  `test_terminal_progress_pty.py::test_progress_toolbar_redraws_for_request_llm_and_tool_phases`.
  Its stand-in application (`fixtures/terminal_progress_harness.py`) drives
  the production loop and lacked the new `reload_active_session`, so the loop
  raised `AttributeError` and the terminal exited with status 1. The method
  was added to the stand-in; the loop's call was not made optional.
- A review of the first diff found two more methods that read the cached copy
  before delegating: `delete_messages_by_range` and `delete_last_messages`
  resolved slice bounds and "last" against it. They reload now, and two
  parametrized cases cover them.
- The poll-loop reload is wrapped in `try/except` for the reason given under
  decisions, with a test.
- Formatting: the installed black (25.11, also in the repository `.venv`)
  reformats existing lines of `terminal_app.py` that predate it, so it was run
  on the new files only. The production hunks were formatted by hand to match
  the surrounding code.
- The pre-fix comparison did not touch the working tree:
  `git archive HEAD application/python/agent_terminal_app | tar -x -C "$overlay"`,
  then `PYTHONPATH="$overlay/application/python" pytest application/python/tests/test_terminal_session_freshness.py`.

## Completion Notes

Outcome: both corrections are delivered. `/append` after a request stores the
message after the answer, the cached session tracks the stored session once a
request ends, and no terminal command builds an update on an older cached
copy. Nothing committed.

Evidence (2026-12-04):

- `pytest application/python/tests/test_terminal_session_freshness.py`: 18
  passed.
- The same module against the pre-fix package from `895a8f7c` (overlay, see
  Implementation Notes): 16 failed, 2 passed. The two that pass guard behavior
  that must keep working
  (`test_poll_loop_keeps_polling_when_stored_session_cannot_be_read`,
  `test_switch_agent_recovers_session_whose_agent_is_not_configured`).
- `pytest application/python/tests -q`: 673 passed, 1 skipped, 125 deselected.
  The run ended at 11:05 on the final versions of the files below. A later
  commit (`259f584c`, 12:59) does not touch them.
- `ruff check` on the changed files: clean. `pyright`: see Additional
  implementation verification.

Files:

- `application/python/agent_terminal_app/terminal_app.py`: the two new
  methods; 8 methods use the context manager and 3 reload before they read.
- `application/python/agent_terminal_app/terminal.py`: the poll loop.
- `application/python/tests/test_terminal_session_freshness.py` (new).
- `application/python/tests/fixtures/terminal_tool_calling_plugins.py` (new).
- `application/python/tests/fixtures/terminal_progress_harness.py`: one
  method.
- `application/python/docs/development/request-execution.md`.

Deviations from the plan: the stand-in harness, the two delete wrappers and
the poll-loop guard were added during execution (see Implementation Notes).
Correction 1 loads the stored version of the active session; the `session_id`
argument of `add_message` is still not consulted.

Deferred, from code reading and not tested:

- Message edits while a request is running leave the stored turn intact but
  still end the running request with the application's conflict (see the open
  question).
- When the event cursor expires and the end event is lost, the cached copy is
  not refreshed, so reads such as the status bar stay stale until a command
  runs. Commands are not affected because they reload.
- Request overrides are read from the cached copy when sending, so an
  override changed by another client applies only after the next refresh.

## Post-completion follow-up

2026-12-04, same day, after an independent review recommended holding the
merge. The reviewer reported four gaps. Each was reproduced here against the
completed work before anything was changed. The user approved fixing three of
them and asked to discuss the fourth on its own; that one is now
`tasks/20261204-terminal-plugins-toggle-stored-session.md` (Draft). The three
tightened requirements are marked in the checklist above.

What was wrong, and what changed:

- **`/delete -1:` could remove the wrong message.**
  `delete_messages_by_range` resolved the range before the lock was taken and
  then delegated to `delete_messages`, which reloaded. A request that saved
  its final answer in between made the command remove the tool result, keep
  the answer, and report index 3 as deleted. Now `_delete_selected_messages`
  selects, removes and saves in one locked update, and the three delete
  methods pass it a selector.
- **`/modify` could overwrite a different message.** The handler remembered
  only the index. When another client deleted an earlier message while the
  user edited, the submission replaced the following message and reported
  success. The handler now also remembers the message that was opened, and
  `modify_message` raises `TerminalUserError` when the stored message at the
  index is no longer the same.
- **An expired event cursor left the cache stale.** `poll_new_events` jumps to
  the latest event once the cursor has expired, so the loop never saw
  `request_completed`: the request stayed marked as running and the cached
  session was not refreshed. That contradicted the second requirement as it
  was first written, so deferring it in the Completion Notes above was wrong.
  The loop now also checks the application's request state on every poll.
  When the terminal still shows a request that the application is no longer
  running, it clears the request display and reloads. By code reading, the
  application gives up its active request only after the request's events are
  published and its session is saved, which makes this a safe signal.

Also changed for the follow-up:

- `TerminalApplication.active_request_id()` exposes the application's request
  state for the active session.
- The poll loop reloads through one helper on both paths.
- The stand-in in `fixtures/terminal_progress_harness.py` reports the
  scripted request as running between its start and end events, because the
  production loop now asks.
- `request-execution.md` describes the lost-event handling, the locked
  deletion step and the `/modify` refusal.

Evidence (2026-12-04, after the follow-up):

- `pytest application/python/tests/test_terminal_session_freshness.py`: 23
  passed.
- The same module against the package as it was before the follow-up (a copy
  taken before the change, selected through `PYTHONPATH`): 4 failed, 19
  passed. The failures are the two delete cases, the `/modify` refusal and the
  lost end event.
- `pytest application/python/tests -q`: 678 passed, 1 skipped, 125 deselected,
  exit code 0. A first run of the same code ended with 677 passed and 1
  failed, in `test_terminal_progress_pty.py`, with "terminal exited before
  rendering expected text: 'Exiting...'". Repeated on its own, that test failed
  2 times in 12 on this code and once in 13 on the package from before this
  task. Its helper reports end of output before it checks the screen again.
  It is not changed here.
- `ruff check` and `git diff --check`: clean. `pyright`: 0 errors on the new
  test and fixture files; the production files show only the 5 errors that
  existed before this task.

Remaining limits, from code reading and not tested:

- The check starts from what the terminal shows. A request whose every event,
  including its end, is skipped by one cursor jump leaves nothing to notice,
  and the cached copy then stays behind until a command runs. Comparing the
  stored session's file state on each poll would close this. It was not done
  because it goes beyond the approved change.
- The two older deferrals above still stand: message edits while a request is
  running end that request with the application's conflict, and request
  overrides are read from the cached copy when sending.

The Completion Notes above say that nothing was committed. The work, with this
follow-up, was committed on 2026-12-04.
