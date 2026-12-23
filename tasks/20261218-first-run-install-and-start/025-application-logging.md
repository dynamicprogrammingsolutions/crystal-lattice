# Application logging: two outputs, their levels, rotation, and a level per application

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md
Depends On: tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md

Crystal Lattice writes to two places, the console and the application log,
without a rule for what goes where. Plugin installation prints everything to
the console and nothing to the log, the log grows without limit, and the
level cannot be set for one application. This subtask gives the two outputs
their jobs, puts in the log what belongs there, bounds both files, and makes
the log level a property of a service.

## Requirements checklist

- [x] **LOG-101 — Two outputs, two jobs.** The console shows what a person
      needs: warnings and errors by default, plus the deliberate progress
      lines, and never the raw output of a child process. The application
      log shows what diagnosis needs: information and above by default, debug
      on request, and everything the console shows.
- [x] **LOG-102 — Plugin installation is logged.** Each plugin's preparation
      and installation is recorded with the plugin's name and position when
      it starts, when it finishes, and when it fails. The output of pip, git,
      and npm is captured into the log at debug level. The console shows one
      line per plugin.
- [x] **LOG-103 — Recurring records are summarized.** A failure that repeats
      is logged with its traceback the first time and as a count afterwards.
      A warning about a plugin's authoring is reported once per plugin and
      key.
- [x] **LOG-104 — Both logs are bounded.** The application log is rotated by
      size. The service log is rotated at each start of the service.
- [x] **LOG-105 — Log level per application.** The level is a property of the
      service: set when the service is installed, changed later with one
      command, passed to the server, reported by `crystal-lattice service
      status`, and applied by a restart.
- [x] **LOG-106 — In the management application.** Each workspace has a log
      level choice and says that a restart applies it. The log view offers
      the service log and the application log.

## Open requirement questions

- **Q-25-1 — Does `--log-level` raise the file level too?** Recommended: it
  lowers the file level when it is set below the file's default, so that
  asking for debug gives debug in both places; `--log-file-level` sets the
  file alone. Implemented as recommended until you decide.
- **Q-25-2 — Should the level also be settable in a workspace's config
      file?** Not here: it would make the management application edit a
      workspace's files, which its specification forbids. It would still be
      the natural place for terminal runs; revisit when that is wanted.

## Decisions recorded

- **D-25-1** The console level keeps its name and meaning (`LOG_LEVEL`,
  `--log-level`, default WARNING in the terminal application). The file
  level is new (`LOG_FILE_LEVEL`, `--log-file-level`, default INFO when a
  file is written). Q-25-1 is implemented as recommended.
- **D-25-2** The application log stays readable text, without colour codes.
  A JSON form is offered when something needs to read it.
- **D-25-3** The log level of a service is stored in its definition and
  reaches the server as `LOG_LEVEL` in the environment the service already
  records. It applies at the next start.

## Scope

In:

- `agent_core.utils.configure_logging`: two destinations with two levels,
  a rotating file, and no colour codes in files.
- `agent_app`: plugin installation events and captured child-process output.
- `agent_terminal_app`: the flags `--log-file-level`; the startup phase
  record that `service status` reads (with 010); the service's log level;
  rotation of the service log at start.
- The recurring records in the bridge client and in the context helper.
- The management application: the level choice and the log view (with 010).

Out:

- A JSON file format.
- A level in a workspace's config file.
- Changing a running server's level without a restart.
- The logs of the mobile, desktop, and bridge applications.

## Supporting details

### Facts

Verified on 2026-12-18 from the code and from the six services on the
development machine (counts and event names only).

- **Label:** fact. Two destinations exist: the console stream and a file, by
  default `.crystal/crystal.log` in the workspace
  (`application/python/agent_terminal_app/__main__.py:174-194`).
- **Label:** fact. The framework is structlog, but the file is not
  structured: the processor chain ends in `ConsoleRenderer` for every
  destination (`core/python/agent_core/utils.py:379-407`).
- **Label:** fact. One level filters both destinations before rendering
  (`utils.py:403`): `--log-level`, then `LOG_LEVEL`, else WARNING
  (`__main__.py:57-69`).
- **Label:** fact. Plugin installation writes nothing to the log. pip's
  output goes to stderr (`core/python/agent_app/plugin_sources/install.py:109`);
  git and npm output is inherited. Other sources emit INFO events such as
  `plugin_git_resolved`, which the default level drops.
- **Label:** fact. The six application logs on the machine range from 7 MB
  to 343 MB with no rotation. The largest holds 137 thousand ERROR records
  from `agent_terminal_app.bridge_client` with tracebacks and 323 thousand
  structlog warnings, 240 thousand of them `context_reserved_key_clash_external`
  (`core/python/agent_core/plugin/context_helper.py:71`).
- **Label:** fact. A service definition records `HOME`, `LANG`, `PATH`,
  `TMPDIR` (some also `LC_CTYPE`, `PYTHONPATH`, `CRYSTAL_PLUGIN_PYTHON`,
  `CRYSTAL_RUNTIME_LAYOUT`) and no `LOG_*` variable.
- **Label:** fact. The service log is the server's stdout and stderr, opened
  for append by the supervisor (`service/runner.py:177`); nothing rotates it.

## Execution plan

Status: Approved

You approved the contract on 2026-12-18 and asked for this subtask and its
execution.

### Design

**Two destinations, two levels.** `configure_logging` keeps the processors
it has (time, level, scope, data and filter options) and sends what they
produce through the standard library's handlers: one for the console on the
stream the caller gives (today's output, colors as today, filtered at the
console level) and one for the file (the same rendering without colors, a
rotating file handler of 10 MB with 5 kept, filtered at the file level). The
root logger's level is the lower of the two. Records of standard-library
loggers, such as uvicorn's, take the same road, so each destination holds one
format. `get_logger` keeps its interface.

**What the terminal application passes.** `_configure_logging` stops adding
a handler of its own and passes levels and paths to the core. The file level
comes from `--log-file-level`, then `LOG_FILE_LEVEL`, else INFO; a
`--log-level` below that lowers it too (Q-25-1, recommended).

**Plugin events.** `PluginContext` gains a `progress` callback, and
`PluginManager` a `progress` argument it hands to the context. The manager
reports each plugin around its resolution (`plugin_resolve_started`,
`plugin_resolve_finished`, `plugin_resolve_failed` with the plugin's name and
its position). The pip installer reports `plugin_install_started`, every
line of pip's output at debug (`plugin_install_output`), and
`plugin_install_finished` or `plugin_install_failed` with the tail of the
output. git and npm installations are captured the same way. The default
reporter logs each event.

**The startup phase record (with 010).** The supervisor tells the server
where to write the record through `CRYSTAL_SERVICE_STARTUP_RECORD`. The
server writes `preparing_plugins` with the plugin's name, position, and
action, then `starting`. `service status` reads the record when its pid is
the running server's, reports it, and calls a server with a live record
`starting` for as long as the record changes, instead of `degraded` after
thirty seconds. `install`, `start`, and `restart` wait while the server is
alive, for at most one hour, and print each change in text mode.

**Log level per service.** `ServiceDefinition.log_level`, set by
`service install --log-level`, changed by `service set-log-level <name>
<level>`, passed as `LOG_LEVEL`, reported by `status`.

**Rotation of the service log.** At each start, a service log above 10 MB is
moved aside as `<name>.log.1`, replacing the previous one.

**Recurring records.** The context helper warns once per key at WARNING and
then at DEBUG. The bridge client logs the first failure with its traceback
and later failures as a count, and the recovery once.

### Implementation decisions and open questions

- **M-25-1** The two-destination structure uses structlog's standard-library
  integration (`ProcessorFormatter` with one handler per destination). The
  alternative, a second structlog chain for the file, would have needed a
  wrapper around every logger. The chosen route also gives uvicorn records
  the same format as the rest.
- **M-25-2** The record of the startup phase is a small file next to `run.json`
  that the server writes. Reading the server's log for progress was rejected:
  it couples status to the wording of log lines.
- **M-25-3** A stale record is ignored: the record's pid must equal the
  server pid in `run.json`.
- **Q-25-1, Q-25-2** See above.

### Documentation

| What | Where | Audience |
|---|---|---|
| The two outputs, their levels, the file's place and rotation, `LOG_FILE_LEVEL` | `core/python/docs/development/logging.md` | Developers |
| `--log-file-level`, `service install --log-level`, `service set-log-level`, the phase in `status`, the one-hour wait | `application/python/docs/service.md`, the CLI reference, the service-management specification's requirements | Users and maintainers |
| The log level choice and the two logs in the window | The management application's user page and specification | Users |

No new specification is created: the behavior is current behavior of the
owning packages once implemented, and this task tracks its requirements.

### Task checklist

#### Stage A: the two outputs

- [x] Split `configure_logging` into a console and a file destination with
      their own levels; rotate the file; no colors in files.
- [x] Pass the file level from the terminal application; remove its own
      file handler.
- [x] Tests: the file holds INFO when the console shows WARNING; a debug
      console level lowers the file level; no color codes in the file;
      rotation.

#### Stage B: plugin events

- [x] `PluginContext.progress` and `PluginManager(progress=...)`; resolve
      events with name and position; the pip installer captures its output.
- [x] The terminal shows one line per plugin; pip's output is no longer
      printed.
- [x] Tests: events and their fields; captured output on failure.

#### Stage C: the startup phase (010 STA-101, STA-102, STA-105)

- [x] The supervisor passes the record's path; the server writes the phases.
- [x] `status` reports the phase and does not call a preparing server
      degraded.
- [x] `install`, `start`, `restart` wait while the server is alive, up to one
      hour; text mode shows each change; Ctrl-C leaves the service in place.
- [x] Tests: status with a record; the runner passes the path; a real service
      that prepares for longer than thirty seconds.

#### Stage D: the level per service and rotation of the service log

- [x] `ServiceDefinition.log_level`, `install --log-level`,
      `set-log-level`, `LOG_LEVEL` in the environment, `status` reports it.
- [x] The service log is moved aside at start when above 10 MB.
- [x] Tests for each.

#### Stage E: recurring records

- [x] The context helper warns once per key.
- [x] The bridge client logs the first failure with its traceback and
      repeats as a count.
- [x] Decide the level of the `session` warning from what it reports.
- [x] Tests.

#### Stage F: the management application (LOG-106)

- [x] The state text shows the phase; a log level choice per workspace with
      the restart note; the log view offers both logs.
- [x] Window tests and the Rust integration test.

### Requirement verification

| Requirement | Evidence at the public boundary |
|---|---|
| LOG-101 | A process run with a log file: its console holds WARNING and above, its file INFO and above and everything the console shows, without color codes; unit test in `core/python/tests` |
| LOG-102 | A plugin installation through the real installer with pip's output captured in the log; test in `core/python/tests`; the terminal line in `application/python/tests` |
| LOG-103 | Tests: the first failure carries the traceback, the next ones a count; the warning appears once |
| LOG-104 | Tests: a file above the limit is rotated; a service log above the limit is moved aside at start |
| LOG-105 | `service install --log-level`, `set-log-level`, `status --json`, and the server's environment: unit tests and the macOS service integration test |
| LOG-106 | Window tests; the Rust integration test through a real tool |

### Additional implementation verification

- The default test runs of `core/python/tests` and `application/python/tests`
  stay green: many tests read the console output, and the structure of the
  logging changed.
- The service integration tests on macOS, which register real services.
- The user's own services are read only, never restarted, by this work.

## Implementation Notes

- 2026-12-18: Built in one pass with stage C of 010, which shares the plugin
  events and the startup record. Uncommitted.
- The two destinations are two structlog chains: the console chain as
  before, and a file chain without color codes at its own level, written
  through a rotating handler that the application also uses for the records
  of standard-library loggers (`agent_core.utils.log_file_handler`). Rerouting
  everything through the standard library was considered and set aside: it
  would have changed the console path that many tests read (M-25-1).
- Q-25-1 is implemented as recommended: `--log-level` below the file's
  default lowers the file too; an explicit `--log-file-level` or
  `LOG_FILE_LEVEL` is kept.
- The third recurring record was not a level question: `session list
  contract diagnostic` is a warning about a plugin's authoring, fired on
  every call (5,364 times in one workspace). It is now reported once per
  plugin and code at WARNING, then at DEBUG, like the context-key clash.
- The wait's announcements: each change of what the server does is printed at
  once; while it only waits, at most every ten seconds.

## Completion Notes

- Outcome: every requirement of this subtask is implemented, with tests.
  The console shows warnings and errors by default and one line per plugin;
  the application log holds information and above by default and everything
  the console shows, without color codes, rotated at 10 MB with five kept.
  Plugin installation is logged with its events and pip's output at debug,
  and nothing of it is printed. The bridge client's request failures and two
  plugin-authoring warnings are reported once and then counted or debugged.
  The service log is moved aside above 10 MB at each start. A service has a
  log level, set at `install` or with `set-log-level`, reported by `status`.
  The application shows both logs and sets the level.
- Requirement evidence: `core/python/tests/test_logging_outputs.py` (14),
  `test_plugin_progress.py` (8), `test_context_helper.py` (the once-per-clash
  and diagnostic tests); `application/python/tests/test_logging_configuration.py`
  (10), `test_service_startup_phase.py` (39), `test_log_repeats.py` (6);
  the macOS service integration tests; the window's tests and the
  application's real-tool test. Final runs on the finished state: core 723
  passed and 1 xfailed (698 before this work), application 867 passed and 2
  skipped (812 before), the two macOS service integration tests, the window's
  34 tests with its type, lint, and format checks, and the Rust 33.
- Verification not performed: none of this was tried by hand in the window
  (the two logs and the level choice); Windows and Linux were not run. The
  bridge client's summarised failures are covered by the helper's tests, not
  by a run against a bridge.
- Findings: neither development venv has the `wheel` package, so a plugin
  built from source fails to install offline; the `metatrader` service was
  found stopped during the session, cleanly, by nothing in this task.
- Deferred: a JSON form of the application log (D-25-2), and a level in a
  workspace's config file (Q-25-2).
