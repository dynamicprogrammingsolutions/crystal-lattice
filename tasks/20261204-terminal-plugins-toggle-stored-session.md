# Terminal: `/plugins on|off` changes only the named plugin in the stored session

`/plugins on <id>` and `/plugins off <id>` build the whole replacement plugin
list from the terminal's cached session metadata and hand that list to
`set_session_plugins`, which writes it to the latest stored session. A plugin
change that another client stored since the terminal's last refresh is
therefore overwritten.

This is the fourth finding of the independent review of
`tasks/20261204-terminal-stale-cached-session.md`. The user split it out on
2026-12-04 to discuss the change on its own. The plan below is a draft;
nothing is implemented.

## Requirements checklist

Proposed from the finding, not yet approved.

- [ ] `/plugins on <id>` and `/plugins off <id>` change only the named
  plugin. Plugin changes that other clients stored since the terminal's last
  refresh stay in place.
- [ ] The list the command prints afterwards, and its warning about no
  provider remaining, reflect the stored session.
- [ ] A regression test covers the reported case and fails on the current
  code.
- [ ] The default application test suite passes.
- [ ] The Terminal section of `request-execution.md` states the behaviour.

## Open requirement questions

These decide the requirements and are the reason the task is a draft.

1. **What is the toggle applied to?** Recommended: the stored session, so
   the command is a change of one plugin. The alternative keeps computing the
   list from the cached copy and accepts that it can revert other clients.
2. **Should the displayed list be refreshed too?** `/plugins` (without
   arguments) prints the cached state. If the stored session decides the
   toggle, the user may enable a plugin that is already on, or disable one
   that is already off, without being told. Recommended: reload before
   printing the list, and report "already enabled" when the stored session
   already has the requested state.
3. **Is `/plugins reset` in scope?** It removes the session's plugin list
   and is already a change of one kind. Recommended: leave it as it is.
4. **Are the other state displays in scope?** `/set`, `/agent` and the status
   bar also read the cached copy. They only display state. Recommended: leave
   them out of this task.

## Supporting facts

- Fact: `_cmd_plugins` in `application/python/agent_terminal_app/terminal.py`
  reads `app.session.metadata["plugins"]` from the cached copy. Without a
  stored list it falls back to the agent's default plugins, and without
  those to every configured plugin id. It then adds or removes the named
  plugin and calls `app.set_session_plugins(enabled_ids)`.
- Fact: `TerminalApplication.set_session_plugins` reloads the stored session
  under the session lock and replaces `metadata["plugins"]` with the list it
  receives. It cannot know that the list was computed from an older copy.
- Fact: the cached copy is refreshed when a request ends, before each command
  that changes the session, and by `/list`, `/action … <index>` and
  `/session`. A plugin change made through HTTP is not picked up until one
  of those happens.
- Reproduced on 2026-12-04 through the real handler and the real HTTP route
  function, with the session's provider and tool both enabled:
  1. `PUT /sessions/{id}/plugins` with only the provider: the stored list
     became `[provider]`.
  2. The terminal's cached metadata still had no plugin list.
  3. `/plugins on <provider>` stored `[provider, tool]`, re-enabling the
     tool, and printed "enabled plugin".
- Fact: the HTTP route replaces the whole list as well, so two HTTP clients
  have the same last-write-wins behaviour. That is not affected by the
  terminal's cache and is not part of this finding.

## Execution plan

Status: Draft

### Design

Proposed, pending the answers above.

**`TerminalApplication.set_session_plugin_enabled(plugin_id, enabled)`**
opens the locked update like the other session commands, reloads the stored
session, computes the current enabled list from that session with the rules
the handler uses today (session list, else agent defaults, else all plugin
ids), adds or removes the one plugin, saves, and returns the resulting list
next to the session.

**`_cmd_plugins`** keeps resolving the token to a plugin id, which only
depends on the plugin catalog. It passes the intent to the new method and
prints the result from the list the method returns, including the warning
about no provider remaining. The code that builds the list from the cached
copy is removed from the handler.

**Compatibility.** `set_session_plugins` and `clear_session_plugins` keep
their signatures. Their callers in the HTTP layer and in tests are not
affected. Plugin ids, the printed list format and the command syntax stay
the same.

### Steps

- [ ] Add `set_session_plugin_enabled` to `TerminalApplication`.
- [ ] Change `_cmd_plugins` to pass the intent and print the returned state.
- [ ] Add a regression test to
  `application/python/tests/test_terminal_session_freshness.py`: the HTTP
  route disables the tool, then `/plugins on <provider>` must leave it
  disabled.
- [ ] Update the Terminal section of
  `application/python/docs/development/request-execution.md`.
- [ ] Verify: the test module, the default application suite, `ruff`, and
  `pyright` on the changed files.

### Implementation decisions and open questions

- Decision: the toggle becomes a change of one plugin on the stored session.
  Waiting on question 1.
- Decision: the list computation moves from the handler to
  `TerminalApplication`, in line with the package guideline that
  `terminal.py` stays I/O only.
- Open: the four questions above. Question 2 changes the command's output
  and adds a requirement.

### Documentation

- `application/python/docs/development/request-execution.md`: the Terminal
  section states that the plugin toggle changes one plugin of the stored
  session.

### Task checklist

- [ ] `set_session_plugin_enabled`
- [ ] Handler change
- [ ] Regression test
- [ ] Documentation
- [ ] Verification commands green

### Requirement verification

Planned evidence, once the requirements are settled.

- Toggle changes one plugin: the regression test asserts the stored list
  after the HTTP change and the terminal command.
- Printed state: the test asserts the command's output against the stored
  list.
- Fails on the current code: the test is run against the package as it is
  before the change.
- Suite and documentation: see the steps above.

### Additional implementation verification

- `pyright` on the changed files introduces no new errors.
