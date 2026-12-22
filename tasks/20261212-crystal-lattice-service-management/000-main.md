# Crystal Lattice service management

Run a per-project Crystal Lattice HTTP server (with optional bridge and
Bonjour) as a managed operating-system service: install it once for a
project directory, have it start at login/boot and restart after a crash, and
control it from the command line (`install`, `start`, `stop`, `restart`,
`status`, `logs`, `uninstall`, `list`) with machine-readable output so a
desktop app can drive the same CLI. The first version uses the native service
manager of each OS (macOS launchd, Linux systemd user units, Windows Task
Scheduler). This task also fixes project port resolution so a configured port
is honored instead of being silently replaced.

Behavior and design are specified in
`application/python/docs/development/specifications/service-management/`
(`index.md`, `technical-spec.md`, `requirements.md`). The specification is a
living document for this task: it is updated in the same change as the code
it describes, and items it marks **Not resolved** are decided in the owning
subtask before the affected part is implemented.

## Requirements checklist

### Functional requirements

- [x] **SVC-001** A configured project port (from `--port`, project
      `.crystal/profile.json`, or `~/.crystal/projects.json`) is the port the
      server binds to; a busy configured port is a clear failure, never a
      silent substitution. Owned by `010`.
- [x] **SVC-002** `crystal-lattice service <verb>` is a builtin, reserved
      command group offering `install`, `uninstall`, `list`, `start`, `stop`,
      `restart`, `status`, `logs`, and `run`, with `--json` output on every
      verb except `run`. Owned by `010`.
- [x] **SVC-003** A service definition persists, per named service under
      `~/.crystal/services/<name>/definition.json`, the project directory,
      the `crystal-lattice` command wrapper, server flags, resolved port,
      backend, and an allowlist of non-secret environment. Secrets are never
      recorded. Owned by `010`.
- [x] **SVC-004** The server exposes `GET /api/health`; `service status`
      reports installed state, OS-manager state, process liveness, and HTTP
      reachability, and sets its exit code from the combined state.
      Owned by `010`.
- [x] **SVC-005** `service logs` shows and can follow the service log.
      Owned by `010`.
- [x] **SVC-006** macOS: install creates and loads a launchd LaunchAgent that
      starts at login and is kept alive; start/stop/restart/status/uninstall
      work through launchd. Owned by `020`.
      *Closed by the user on 2026-12-16; the reboot and Bonjour/bridge checks
      were waived (see `020`, Completion Notes).*
- [x] **SVC-007** Linux: install creates and enables a systemd user unit that
      starts at boot (linger) and restarts on failure; all verbs work through
      `systemctl --user`. Owned by `030`.
- [x] **SVC-008** Windows: install creates a scheduled task that runs at
      logon with restart-on-failure; all verbs work through Task Scheduler.
      Owned by `040`.
      *Evidence (2026-12-16): lifecycle test in the Windows VM; a service
      installed under the VM profile started at sign-in after a restart.*
- [x] **SVC-009** Several project directories can run as separate services
      simultaneously; the default service name is the slug of the project
      profile name and names are unique across services. Owned by `010`,
      consumed by `020`/`030`/`040`.
- [x] **SVC-013** `service install` requires an explicit project directory
      (`--project-dir <path>` or `--here`); the current directory is never
      assumed, so an accidental install cannot register an unwanted project.
      Owned by `010`.
- [x] **SVC-014** `service uninstall` stops the service, removes the OS unit
      and the service definition with its service-owned files (pid file,
      service log); per-workspace configuration (project `.crystal/`,
      `.crystal/profile.json`, the `projects.json` entry, `.crystal/crystal.log`)
      is untouched. Owned by `010` (core), `020`/`030`/`040` (unit removal).
      *Evidence: the uninstall step of each lifecycle test (macOS, Linux,
      Windows) asserts unit and directory removal and the kept workspace
      configuration.*

### Non-functional requirements

- [x] **SVC-010** Cross-platform verification from macOS: the same service
      lifecycle tests can be run against Linux (Docker) and Windows (UTM VM
      over SSH) from a macOS host, and natively on each OS. Owned by `010`
      (shared harness), `030` (Linux), `040` (Windows).
      *Evidence (2026-12-14): one lifecycle body; macOS native 2 passed,
      Docker 1 passed, Windows VM 1 passed, all from this Mac.*
- [x] **SVC-011** Default `pytest application/python/tests -q` stays
      green; service lifecycle tests are marker-gated and excluded from the
      default run. Owned by `010`–`040`.
      *Evidence (2026-12-14): 816 passed, 1 skipped, 195 deselected in
      139 s, under the default macOS descriptor limit, without API keys.*
- [x] **SVC-012** User documentation (`application/python/docs/service.md`,
      linked from `docs/index.md`) describes workspace selection, install,
      login/boot start, environment and secret handling, port behavior, logs,
      and uninstall, with one section per OS; development documentation
      describes the verification routes. Owned by `010`–`040`.
      *All three OS sections are current as of 2026-12-14; the not yet
      observed login/logon starts are stated as such. Human read-through
      not yet done.*

## Subtasks

- [x] `tasks/20261212-crystal-lattice-service-management/010-port-fix-and-service-core.md`
- [x] `tasks/20261212-crystal-lattice-service-management/020-macos-launchd-backend.md`
- [x] `tasks/20261212-crystal-lattice-service-management/030-linux-systemd-backend.md`
- [x] `tasks/20261212-crystal-lattice-service-management/040-windows-task-scheduler-backend.md`
- [ ] (optional, not planned) `tasks/20261212-crystal-lattice-service-management/050-windows-pre-logon-service.md`

`020`, `030`, and `040` are independent of each other and all depend on
`010`. `050` is optional, depends on `040`, and has no plan until
start-before-logon on Windows is requested.

## Decisions

Approved by the user on 2026-12-12:

- **D-1 Busy configured port.** Startup fails with a clear error naming the
  port and its source (and the occupying process when identifiable). No
  automatic fallback.
- **D-2 Windows verification from macOS.** UTM with a Windows 11 ARM guest
  and OpenSSH, driven by a harness script.
- **D-3 Uninstall scope.** The definition and service-owned files are
  deleted; per-workspace configuration is kept.
- **D-4 Project selection at install.** Explicit only: `--project-dir <path>`
  or `--here`. Projects are identified by directory, not by name.
- **D-5 Specification.** A package specification under
  `application/python/docs/development/specifications/service-management/`
  is created with the plans and kept current during implementation; it
  records only what is known and marks open items as **Not resolved**.

## Supporting details

### Facts (verified 2026-12-12)

- `crystal-lattice` with no flags runs the HTTP server via
  `uvicorn.run()` (`application/python/agent_terminal_app/__main__.py`,
  `run_api` in `server.py:3110`). The interactive console modes are not
  service-relevant; a service runs server mode only.
- Project identity is the working directory: `ProjectProfileManager.resolve()`
  (`project_profile.py`) keys `~/.crystal/projects.json` on the resolved
  `Path.cwd()` and resolves name, port, and bridge server id with priority
  CLI > `.crystal/profile.json` > user file > default. A service must
  therefore persist and restore the project directory.
- Port resolution facts: `_find_free_port()` asks the OS for a free port, so
  every auto-selected port lies in the ephemeral range (macOS:
  `net.inet.ip.portrange.first=49152`). `_try_bind()` binds `0.0.0.0:<port>`
  without `SO_REUSEADDR`, unlike uvicorn. When the probe fails for a
  user-level entry, a new port is chosen and persisted
  (`test_port_occupied_falls_back_and_updates` in
  `application/python/tests/test_project_profile.py`).
- The resolver honors a configured port when the probe succeeds (verified
  against the user's real file: local override and user entry 59190 →
  59190). See `010` for the root-cause hypothesis.
- Installed commands are absolute-path wrappers: release
  `~/.local/bin/crystal-lattice` →
  `~/.local/opt/crystal-lattice-cli/crystal-lattice-python-runtime-<version>-<platform>/bin/crystal-lattice`
  (a `sh` script exporting `CRYSTAL_RUNTIME_LAYOUT`, `CRYSTAL_PLUGIN_PYTHON`,
  `PYTHONPATH` and `exec`ing a bundled Python); dev
  `crystal-lattice-cli-dev` → `~/.crystal/dev-cli-venv/bin/crystal-lattice`
  (`application/python/scripts/install_dev.py`). Windows installs a
  `crystal-lattice.cmd` launcher (`application/python/scripts/install.ps1`).
- Environment: the application loads secrets through the dotenv chain
  (`runtime_environment.py`: config-dir `.env`, `./.crystal/.env`,
  `~/.crystal/.env`, `find_dotenv`). launchd and systemd user units do not
  source shell profiles, so `PATH` and profile-exported variables are absent
  in a service session.
- Logging defaults to `./.crystal/crystal.log` plus stdout; there is no
  `/api/health` on the main app (only `/api/hello`, `/api/data`). A pid
  lockfile pattern (JSON with pid, started_at, argv; liveness via
  `os.kill(pid, 0)`) exists in `bridge_client.py:1272-1385`.
- No launchd/systemd/Task Scheduler code exists in the repository.
- `install.sh` removes an existing bundle of the same version before
  reinstalling (`rm -rf "$target_bundle"`), which would delete the runtime
  under a running service until it restarts.
- Test infrastructure: package markers live in
  `application/python/pyproject.toml` (`integration`, `docker`,
  `terminal_ui`, ...); Docker-based tests exist
  (`tests/test_cli_bonjour_docker.py` with `tests/fixtures/bonjour-docker/`).
  CI runs on `ubuntu-24.04` (`.github/workflows/public-ci.yml`) and
  `windows-latest` (release workflow); workflow changes pass
  `scripts/check_github_actions_security.py`.
- Host: macOS 26 arm64; Docker Desktop daemon available; VirtualBox present;
  no UTM, Lima/Colima, Tart, Vagrant, or Parallels installed (UTM is to be
  installed for `040`).

### Assumptions

- launchd LaunchAgent (not LaunchDaemon) is the right macOS scope: the
  service needs the user session (`~/.crystal`, user credentials, network).
  "Start at boot" therefore means "start at login" on macOS.
- Windows Task Scheduler at-logon tasks cover the per-user, no-admin case; a
  true pre-logon Windows service needs admin plus a service wrapper and is
  deferred to optional `050`.

### Out of scope

- Desktop/mobile UI for service management (they will consume `--json`).
- Custom supervisor/daemon, third-party supervisors (supervisord, pm2), and
  Docker-based deployment of the service itself.
- Log rotation.

## Execution plan

Status: Approved

### Approach

`010` lands the port fix and the platform-independent core, including the
shared lifecycle test body and the backend interface. Each OS backend then
implements that interface and proves the same lifecycle through its real
service manager, natively and from macOS. The specification is updated in
every subtask's change; its **Not resolved** items are decided at the start
of the subtask that owns them and recorded in that subtask's
implementation notes.

Order: `010` → (`020`, `030`, `040` in any order). `050` stays unplanned.

### Implementation decisions and open questions

Decided: D-1 to D-5 above. Per-subtask open questions are listed in each
subtask's plan and mirrored as **Not resolved** in the specification.

### Documentation

- Specification: `application/python/docs/development/specifications/service-management/`
  (created with these plans; kept current by every subtask).
- User documentation: `application/python/docs/service.md` (created in `010`
  with `Not implemented` markers where behavior is still a target; each
  backend subtask verifies and unmarks its section).
- Development documentation: verification routes for Docker and VM under
  `application/python/docs/development/` (`030`, `040`).

### Task checklist

- [x] `010` port fix and service core
- [x] `020` macOS launchd backend
- [x] `030` Linux systemd backend
- [x] `040` Windows Task Scheduler backend
- [x] Specification and user documentation reviewed against the final
      behavior; no stale **Not resolved** items remain for shipped behavior
      *Reviewed 2026-12-16 (inspection): the logon start and the CI and VM
      route questions are resolved in the specification; the one open item
      left concerns ports that are selected automatically, which is not
      part of the service behavior.*

### Requirement verification

Each subtask's plan maps its requirements to decisive evidence. Parent-level
checks that no single automated test can provide:

- Start at login on macOS after a real reboot: human verification (MA-006).
- Start at logon on Windows after a real sign-in: human verification in the
  VM (WI-002).
- Boot start on Linux is proven automatically by the Docker restart route
  (LI-006); a real-machine reboot is optional human verification.
- SVC-011: `pytest application/python/tests -q` after each subtask.

## Implementation Notes

### State (2026-12-14)

- `010`, `030` complete. `020` implemented and verified natively; two human
  checks open (MA-006 reboot → running, MA-007 Bonjour/bridge from a
  service session).
- `040` implemented and verified in the user's Windows 11 for ARM VM
  (lifecycle test passed; no process left behind). Open: WI-002 (logon start,
  human), and the WI-003 wording — Task Scheduler does not restart a task
  whose program exits non-zero, so the supervisor restarts the server
  (`--restart-on-failure`); the outcome holds, the mechanism differs from
  the requirement text. Proposed rewording is in `040` and needs approval.
- Shared changes made while verifying Windows (all three backends
  re-verified): the unit passes `--services-dir`; the server exits when its
  supervisor is gone; `uninstall` retries the directory removal.
- VM route facts: the user installed UTM from getutm.app (`utmctl` is in the
  app bundle), created the VM ("Windows", 192.168.64.2, account
  `Zoltan L Ferenci`), and ran `tests/fixtures/service-vm/setup-windows-vm.ps1`.

### State (2026-12-16)

- **macOS closed by the user**, without the reboot and Bonjour/bridge checks
  (see `020`, Completion Notes).
- **Windows: complete.** Verified in the VM again on the current code
  (lifecycle test, 1 passed). A service (`demo`) installed under the VM
  user's profile started at sign-in after the user restarted the VM
  (WI-002). The user approved the WI-003 wording (2026-12-16).
- Two findings from running the real default setup on Windows, recorded in
  `040`: sibling `file://` dependencies broke under paths with a space
  (corrected in the plugin `setup.py` files), and `pywin32` is not importable
  from a `pip install --target` plugin cache (not corrected).

### Why SVC-011 was open, and what else this branch now carries (2026-12-14)

The default application run hung at about 42% in a shell with the default
macOS descriptor limit (256): tests create `AgentApplication` objects and
rarely call `close()`, and each one left an event-loop thread (three
descriptors) behind; the next application then could not create its loop
and its constructor waited forever. Eight tests also failed for reasons
outside this task. At the user's request, and in this worktree, the branch
additionally contains:

- `AgentApplication` releases its async runtime when it is collected, and a
  loop that cannot start is reported instead of waited for forever
  (`core/python/agent_app/application_future.py`, tests in
  `core/python/tests/test_application_async_runtime_lifetime.py`).
- `develop` was merged (the application test isolation fix), and the server
  configuration test supplies a test key and stubs model discovery.
- Tests that resolve a plugin through the installer carry `integration`
  and the new `plugin_install` marker; the application default run
  excludes them. 37 existing tests in 12 files: the 32 that ran pip and
  the 5 that went through the installer's cache and are fast only while
  it is warm (found on 2026-12-16, when a plugin change made them
  reinstall inside the quick run); plus the 20 first-message tests below. The
  network fence (`test/network_fence.py`) fails a quick test that reaches a
  non-loopback host; `test/model_discovery_stub.py` is the opt-in stub.
- Plugin-install tests are integration tests and are not run in CI (user
  decision, 2026-12-14). The unit selections — both CI workflows, the root
  `test:application:unit` script and the README command — name the marker
  explicitly (`not integration and not docker and not plugin_install`), so a
  test marked only `plugin_install` cannot slip into a unit run.
  `AGENTS.md` and the application README describe the marker and the
  offline rule.
- A regression from `develop` commit `3aa1cf9df` is fixed on this branch: the
  terminal handed the core the unresolved base configuration when a message
  was appended, so five default-config agents (`claude-anthropic`,
  `claude-openrouter`, `deepseek-ollama`, `glm-ollama`, `zai`) could not
  accept the first message of a session (`tool_schema_defaults.Bash.description
  must be text`). The terminal now resolves the request configuration first
  (`terminal_app.py`); regression tests:
  `test_terminal_message_config_resolution.py` (default run) and
  `test_terminal_first_message_default_config_agents.py` (all default-config
  agents, `plugin_install`).
- `tool_partial` end events no longer repeat the tool output a third time
  (`agent_app/tool_loop.py`); the event-size guard test passes again.
- Three environment-dependent tests were made deterministic:
  `test_cli_e2e.py` looks up its own profile entry and pins the log level;
  the Ollama default-config test reports the request's error event.
- `tasks/20261214-developer-machine-test-isolation.md` holds the audit of
  tests that depend on the developer's machine, as a Draft plan. It is not
  approved, not executed, and not part of this branch's commits.

This is test infrastructure and core runtime lifetime, not service
management; it is called out here so that a reader of the branch is not
surprised by it.

## Completion Notes

Completed on 2026-12-16. The port fix and all three service backends are
implemented and verified. Two human checks on macOS were waived by the user;
everything else was verified.

### Outcome

- **Port fix (SVC-001).** A configured port is the port the server binds to;
  a busy one is a clear failure naming the port, its source and, when found,
  the process holding it.
- **Service core (SVC-002 to SVC-005, SVC-009, SVC-013, SVC-014).**
  `crystal-lattice service install|uninstall|list|start|stop|restart|status|logs|run`
  with `--json`; definitions under `~/.crystal/services/<name>/`; an explicit
  project directory at install; no secret recorded; `GET /api/health`.
- **macOS (SVC-006)** on launchd, **Linux (SVC-007)** on systemd user units
  with lingering, **Windows (SVC-008)** on Task Scheduler at logon; each
  restarts the server after a crash through its own mechanism.
- **Verification from one Mac (SVC-010):** one lifecycle test body, run
  natively on each OS and from macOS through Docker (Linux) and a UTM VM
  over SSH (Windows).
- **The default test run stays green (SVC-011)** and is documented (SVC-012).

### Requirement evidence

| Requirement | Evidence |
|---|---|
| SVC-001 | `test_project_profile.py`, `test_cli_port_resolution.py` |
| SVC-002 to 005, 009, 013, 014 | `test_service_core.py`, `test_service_runner.py`, and the uninstall step of each lifecycle test |
| SVC-006 | `test_service_macos_integration.py` (2 passed); login start waived by the user |
| SVC-007 | `test_service_linux_docker.py` (lifecycle and boot start after a container restart) |
| SVC-008 | `test_service_windows_integration.py` in the VM; at-logon start observed after a restart |
| SVC-010 | the three routes above, all run from this Mac |
| SVC-011 | application default run 813 passed, core default run 698 passed |
| SVC-012 | `application/python/docs/service.md`, `docs/development/service-verification.md` |

### Verification performed

- Lifecycle tests against the real service managers: macOS natively, Linux
  in Docker, Windows in the VM; each repeated after later changes, last on
  2026-12-14 to 2026-12-16.
- Boot and logon starts: Linux through a container restart (automated);
  Windows through a VM restart and sign-in (2026-12-16).

### Deviations and findings

- On Windows, Task Scheduler does not restart a task whose program exits
  non-zero and `/end` leaves child processes alive; the supervisor restarts
  the server there and the server exits with its supervisor. WI-003 was
  reworded with the user's approval to say what is required, not how.
- Made on this branch beyond the task, at the user's request and recorded
  under "Why SVC-011 was open": the application's async runtime is released
  with its application; quick tests are fenced off the network and
  plugin-install tests are gated; a regression in the terminal's message
  path (`3aa1cf9df`) is fixed; `tool_partial` events no longer repeat the
  tool output; three environment-dependent tests were made deterministic;
  plugin `setup.py` files tolerate paths with a space.
- The user closed the macOS part without the reboot and Bonjour/bridge
  checks and will reopen it on an issue.

### Unresolved or deferred

- `pywin32` is not importable from a `pip install --target` plugin cache on
  Windows (found in the VM; affects source setups and runtime-installed
  plugins). Recorded in `040`, not fixed.
- Whether automatically selected ports should avoid the OS ephemeral range
  (specification, marked Not resolved).
- An optional pre-logon Windows service (`050`) is not planned.
- The audit of tests that depend on the developer's machine is a separate
  Draft task (`tasks/20261214-developer-machine-test-isolation.md`), not
  approved.
