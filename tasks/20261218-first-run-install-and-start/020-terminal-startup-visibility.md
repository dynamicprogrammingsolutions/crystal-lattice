# Terminal startup visibility

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On: tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md

Make Crystal Lattice readable in the terminal while it starts: a friendly
message with progress when plugins are installed, a visible sign when one
process waits for another that is installing, and a clean error for an
impossible port. These are independent improvements of the CLI.

## Requirements checklist

- [ ] **TRM-101 — Foreground plugin installation.** When Crystal Lattice
      starts in the foreground and plugins have to be installed, the terminal
      shows a readable message for each plugin and its progress, for example
      which plugin and how many, in place of the raw installer output.
- [ ] **TRM-102 — Visible wait.** A process that waits for another Crystal
      Lattice process that is installing the same plugin shows that it is
      waiting. The wait behaves the same on every system: it continues until
      the other installation finishes, within a limit.
- [ ] **TRM-103 — Impossible port.** A port outside 0 to 65535 given on the
      command line is refused with a short usage message and a non-zero exit
      code.

## Open requirement questions

- **Q-20-1 — Installer output.** Should pip's own output still be shown in
      the terminal after the friendly message, or only written to the log?
  Not specified.
- **Q-8** (parent task) Which startup phases are reported. On the developer
  machine the slow part was plugin preparation, not installation.
- **Q-20-2 — Limit of the wait.** TRM-102 needs a limit; its value is not
  specified. It should agree with Q-11 of the 010 subtask.

## Why this depends on 010

The application needs the server to publish its startup phase and progress.
That event source is built in 010 (STA-101). This subtask renders those events
in the terminal and should not create a second source. If this subtask must
run first, ownership of the event source moves here; that is your decision.

## Supporting details

### Facts: behavior today

- **F-1 — Raw output.** Plugin installation runs `pip install --upgrade
  --target` and sends pip's output to stderr with no message of its own
  (`core/python/agent_app/plugin_sources/install.py:93-109`).
- **F-2 — Silent or short wait.** The per-install lock is taken without a
  message. On macOS and Linux it is a blocking `fcntl.flock`
  (`install.py:164`). On Windows `msvcrt.locking` with `LK_LOCK` retries for
  about ten seconds and then raises (`install.py:159`), so a waiter there
  fails instead of waiting. The Python documentation describes this retry
  behavior; it was not exercised in this work.
- **F-3 — Terminal mode.** The terminal UI patches stdout only
  (`application/python/agent_terminal_app/terminal.py:3352`). pip's stderr
  output is not redirected. Whether it collides with the terminal UI was not
  checked.
- **F-4 — A progress convention exists.** Headless runs print
  `[<kind>] <message>` to stderr through `_render_progress_to_stderr`
  (`application/python/agent_terminal_app/__main__.py:1076`).
- **F-5 — Port.** `--port 70000` ends in an `OverflowError` traceback from
  `application/python/agent_terminal_app/project_profile.py:92`.
- **F-6 — Cache leases.** The plugin cache keeps process leases and a
  per-install lock. They are described in
  `core/python/docs/development/plugin-cache.md`, which also states that
  Python plugin installation sends pip diagnostics to stderr to keep stdout
  clean for structured results. That contract must be kept.

### Documentation owned by this subtask

The startup sections of `application/python/docs/quickstart.md` and the
terminal guide, and `core/python/docs/development/plugin-cache.md` if its
statement about pip diagnostics changes.
