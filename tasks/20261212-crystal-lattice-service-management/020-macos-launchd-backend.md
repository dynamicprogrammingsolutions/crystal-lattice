# macOS launchd backend

Implement the macOS backend of `crystal-lattice service` on launchd: a
per-service LaunchAgent that starts at login, is kept alive after crashes,
and is controlled through the `service` verbs. Prove the full lifecycle with
a native macOS integration test against the real `launchd` domain of the
current user, and prove the start-at-login behavior with a manual reboot
check.

Parent Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`
Depends On: `tasks/20261212-crystal-lattice-service-management/010-port-fix-and-service-core.md`

## Requirements checklist

- [x] **MA-001** `service install` on macOS writes a LaunchAgent plist at
      `~/Library/LaunchAgents/dev.crystallattice.server.<name>.plist` with
      absolute paths only, `WorkingDirectory` set to the recorded project
      directory, `ProgramArguments` running the recorded executable with
      `service run --name <name>`, `RunAtLoad`, `KeepAlive`, a restart
      throttle, and `StandardOutPath`/`StandardErrorPath` pointing at the
      service log; it then loads the agent (`launchctl bootstrap gui/<uid>`)
      and the server answers `GET /api/health`.
- [x] **MA-002** `start`, `stop`, and `restart` map to
      `launchctl kickstart`/`bootout` + `bootstrap`/`kickstart -k`; `stop`
      terminates the server process and `start` brings it back without a
      reload of the definition file.
- [x] **MA-003** `status` combines `launchctl print`/`list` state with the
      shared pid and health checks; `--json` reports the launchd state,
      last exit status, and pid.
- [x] **MA-004** `uninstall` boots the agent out, removes the plist, and
      stops the server; the definition and service-owned files are deleted,
      per-workspace configuration is kept (SVC-014, D-3).
- [x] **MA-005** The server is restarted by launchd after an abnormal exit
      (for example `kill -9` of the server pid) and serves again on the
      recorded port.
- [x] **MA-006** The agent starts at login after a reboot (launchd
      `RunAtLoad` in the user's `gui` domain).
      *Closed by the user on 2026-12-16 without the reboot check; the
      plist assertions and the native lifecycle are the evidence. To be
      reopened if a service is not running after a reboot.*
- [x] **MA-007** Bonjour and bridge integrations work from the service
      session when enabled in the definition (Bonjour advertisement visible
      on the LAN; bridge registration succeeds when a bridge URL is
      configured).
      *Closed by the user on 2026-12-16 without a dedicated check. The
      user's own services run with `--enable-bridge` under the service
      supervisor without a reported problem, which is not a verification.
      To be reopened if Bonjour or the bridge misbehaves in a service.*
- [x] **MA-008** User documentation has a macOS section: install, login
      start, logs, environment/secret handling, upgrade note (restart the
      service after a CLI upgrade), uninstall.
- [x] **MA-009** No regression: default `pytest application/python/tests -q`
      stays green; the lifecycle test is gated by `integration` and
      `service` and cleans up its launchd label, plist, and files on
      failure.

## Supporting details

### Facts

- launchd user domain: `launchctl bootstrap gui/$(id -u) <plist>`,
  `launchctl bootout gui/$(id -u)/<label>`, `launchctl print
  gui/$(id -u)/<label>`, `launchctl kickstart [-k] gui/$(id -u)/<label>`,
  `launchctl list <label>`. `launchctl load/unload` are legacy.
- Plists do not expand `~` or `$HOME`; `WorkingDirectory` and all paths must
  be absolute. launchd sends SIGTERM on `bootout`; uvicorn shuts down
  gracefully on SIGTERM.
- launchd agents get a minimal environment (no shell profile). PATH for
  Node/Bash tools must come from the recorded environment (see `010`).
- Host is macOS 26 arm64; Homebrew-style `homebrew.mxcl.*` LaunchAgents are
  present on the machine as reference examples.
- The native lifecycle test registers a real agent in the developer's
  launchd domain; it must use a unique label prefix and remove it in
  `finally`/fixture teardown.

## Execution plan

Status: Approved

### Design

`agent_terminal_app/service/backends/launchd.py` implements the
`ServiceBackend` protocol from `010`:

- `install` writes the plist to `~/Library/LaunchAgents/<label>.plist` with
  `plistlib` (absolute paths, `WorkingDirectory`, `ProgramArguments` =
  `[executable, service, run, --name, <name>]`, `RunAtLoad`, `KeepAlive`,
  `ThrottleInterval`, `StandardOutPath`/`StandardErrorPath` = service log),
  then `launchctl bootstrap gui/<uid> <plist>` and waits for health.
- `start` = `launchctl bootstrap` (plist still present after `stop`);
  `stop` = `launchctl bootout gui/<uid>/<label>`; `restart` =
  `launchctl kickstart -k gui/<uid>/<label>` when loaded, otherwise
  `bootstrap`.
- `inspect` parses `launchctl print gui/<uid>/<label>` (state, pid, last
  exit status) and falls back to `launchctl list <label>` to tell
  not-loaded from running.
- `uninstall` = `bootout` (ignore "not loaded") and delete the plist.

`launchctl` is invoked through a small injectable runner so unit tests use
recorded output; the integration test uses the real binary.

### Steps

1. Backend module with plist generation and command construction; unit
   tests on plist content (parse with `plistlib`) and on command vectors.
2. `inspect` parser against captured `launchctl print` output samples.
3. Native integration test using the shared lifecycle body; run it on the
   host; fix product issues it exposes (do not weaken the test).
4. Documentation: verify and unmark the macOS section of `docs/service.md`;
   update the specification (macOS **Not resolved** items: none expected).
5. Human verification pass for MA-006 and MA-007; record results.

### Implementation decisions and open questions

- `ThrottleInterval` value (recommendation: 5 seconds).
- Whether `install` fails or rolls back when the server does not become
  healthy within the wait window (recommendation: roll back the launchd
  registration, keep the definition and log, and report the log path).
- Wait window for health after `install`/`start` (recommendation: 30 s).

### Documentation

- `application/python/docs/service.md` macOS section (remove
  `Not implemented`).
- Specification `technical-spec.md`: macOS subsection marked as current.

### Task checklist

- [x] launchd backend module + unit tests
- [x] `inspect` parser tests
- [x] `test_service_macos_integration.py` with shared lifecycle body
- [x] Run lifecycle test natively; resolve findings
- [x] `docs/service.md` macOS section; specification update
- [x] Human verification MA-006 (reboot) and MA-007 (Bonjour/bridge)
      *Waived by the user on 2026-12-16: the macOS part is closed as it
      stands and will be reopened if an issue appears.*

### Requirement verification

- **MA-001, MA-002, MA-003, MA-004, MA-005, MA-009**: one native macOS
  integration test (`application/python/tests/
  test_service_macos_integration.py`, markers `integration`, `service`) that
  runs the shared lifecycle body from `010` against the real `launchctl` of
  the current user with a throwaway service name and a temporary project
  directory: install → plist content asserted → health OK → `status --json`
  running → `kill -9` the server pid → health OK again with a new pid →
  `stop` → health refused → `start` → health OK → `uninstall` → plist gone,
  process gone, definition directory gone, project `.crystal/profile.json`
  and `projects.json` entry untouched. Cleanup of label, plist, and files in
  teardown even on failure.
- **MA-006**: plist content asserted in the test (`RunAtLoad`, `KeepAlive`,
  `gui` domain registration); actual login start is **human verification**:
  reboot, log in, run `crystal-lattice service status --name <name>` and
  `curl http://127.0.0.1:<port>/api/health`. Record in completion notes.
- **MA-007**: manual check with `--enable-bonjour` (discover from another
  device or the mobile app) and `--enable-bridge` (server appears in the
  bridge). Human verification; record in completion notes.
- **MA-008**: documentation review against the implemented behavior.

### Additional implementation verification

- `launchctl print` output differs between macOS versions; capture samples
  on the current host and keep the parser tolerant of missing keys.

## Implementation Notes

Started 2026-12-13 after `010` (commit `9f575de8`).

### Decisions (recommendations adopted)

- `ThrottleInterval` 5 s; `KeepAlive` true; `RunAtLoad` true.
- A failed install (server never healthy within 30 s) removes the launchd
  registration again and keeps the definition and log. Implemented
  generically in the CLI for every backend.
- `stop` boots the agent out, keeps the plist, and waits until launchd has
  dropped the agent.

### Findings

- **launchd gives agents no shell environment.** The supervisor is started as
  `<python> -m agent_terminal_app`; in a bundled runtime that import needs
  the `PYTHONPATH` the launcher exports. The recorded environment is
  therefore written to the plist's `EnvironmentVariables`. `HOME` (and
  `USERPROFILE`) were added to the recorded allowlist so the application's
  user-level files resolve identically under a service.
- **`bootout` returns before the agent is gone.** launchd keeps the entry
  with `state = SIGTERMed` and the pid for a few seconds. The first lifecycle
  run read `status` in that window and saw "running". `_bootout` now polls
  `launchctl print` until the entry is gone or its pid is dead, and
  `inspect` counts only `state = running` as running. The shared lifecycle
  body now also waits until no supervisor/server pid is alive after `stop`.
- **`launchctl print` repeats keys in nested sections** (`state = active`
  under `events`); only one-tab-indented top-level fields are parsed.
- A busy port never reaches registration (refused earlier with exit 2), so
  the rollback test uses a project with an invalid local config instead:
  every launchd start fails, install reports the failure, unloads the agent,
  and the kept definition still answers `status` and `uninstall`.
- The integration test runs against the developer's real `gui` domain with a
  unique `cl-svc-test-<id>` label and a temporary `HOME`, so the plist lands
  in the temporary `Library/LaunchAgents`; nothing is written to the real
  `~/Library/LaunchAgents`. Verified afterwards: no `cl-svc` entries in
  `launchctl list`.
- The Python 3.10 target rejects quoted parameterized generics in type
  aliases; the backend uses `subprocess.CompletedProcess[str]` directly.
- 2026-12-14, follow-up from `040`: every backend unit now passes the
  services root explicitly (`service run --name <name> --services-dir
  <root>`), because Task Scheduler starts the supervisor without an
  environment. The plist's `ProgramArguments` gained the two arguments; the
  native lifecycle test was updated and re-run: 2 passed. The supervisor
  also passed its pid to the server and the server exits when the supervisor
  is gone (Windows needed this; on macOS it only shortens the orphan window
  after a `SIGKILL`ed supervisor).

## Completion Notes

Closed on 2026-12-16. The user closed the macOS part of the task without
the two human checks and will reopen it if an issue appears.

### Outcome

- `crystal-lattice service` on macOS is implemented on launchd LaunchAgents
  and verified natively: the lifecycle test against the real launchd passes
  (install → running and healthy → status → forced crash → restart by
  launchd → stop → start → uninstall; last run 2026-12-14, 2 passed).
- The agent starts at login through `RunAtLoad` in the user's `gui` domain
  and is kept alive by launchd; the plist carries the recorded environment
  because launchd starts agents without the shell profile.
- The user runs two services on this machine with the feature (`crystal`
  from the development install, `iocharts` from the bundled runtime).

### Requirement evidence

- MA-001 to MA-005, MA-008, MA-009: automated, by
  `application/python/tests/test_service_macos_integration.py` and the unit
  tests in `application/python/tests/test_service_launchd_backend.py`.
- MA-006, MA-007: closed by user decision; not human-verified. The plist
  content (`RunAtLoad`, `KeepAlive`) is asserted by the lifecycle test.

### Verification performed or waived

Performed: the native lifecycle test, repeated after every later change to
the service code (2026-12-14 and 2026-12-15). Waived by the user: the start
after a real reboot (MA-006) and Bonjour/bridge from a service session
(MA-007).

### Deviations and findings

- `bootout` returns before launchd has dropped the agent (it stays listed
  as `SIGTERMed` for a moment): `stop` waits until the agent is gone, and
  only `state = running` counts as running.
- The services root travels in the plist's program arguments
  (`--services-dir`), not only in its environment.
- A collected application closes its async runtime (a core change made on
  this branch), which the service code does not depend on.

### Unresolved or deferred

- Nothing deferred within this subtask. The two waived checks are the
  user's to reopen.
