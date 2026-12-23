# Port fix and service core

Make project port resolution honor a configured port, and deliver the
platform-independent core of `crystal-lattice service`: the service definition
store, the foreground `service run` supervisor that OS service managers
execute, the verb framework (`install`, `uninstall`, `list`, `start`, `stop`,
`restart`, `status`, `logs`) with `--json` output, a `GET /api/health`
endpoint, the backend interface the per-OS subtasks implement, and the shared
cross-platform lifecycle test harness.

Parent Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`

Specification: `application/python/docs/development/specifications/service-management/technical-spec.md`.
This subtask decides the **Not resolved** items it owns (listed under the
plan) and updates the specification in the same change.

## Requirements checklist

### Port resolution

- [x] **PT-001** A port from any explicit or persisted source (`--port`,
      `.crystal/profile.json`, `~/.crystal/projects.json`) is the port the
      server binds to; it is never replaced by another port.
- [x] **PT-002** When a configured port cannot be bound, startup fails with
      a clear error naming the port and its source (D-1); a user-level stored
      port is never overwritten because the port was busy.
- [x] **PT-003** First-run auto-selection still picks and persists a free
      port, and the availability probe uses the server's real bind options.
- [x] **PT-004** The reported "port in `projects.json` is ignored" symptom is
      reproduced by a failing test before the fix; the fix makes it pass.

### Service core

- [x] **SC-001** `crystal-lattice service` is a builtin, reserved command
      group (not contributable or shadowable by application plugins) with
      the verbs `install`, `uninstall`, `list`, `start`, `stop`, `restart`,
      `status`, `logs`, and `run`.
- [x] **SC-002** Every verb except `run` supports `--json` and emits stable
      JSON including the combined state, service name, pids, port, log path,
      and error message where applicable.
- [x] **SC-003** A definition is stored per service at
      `~/.crystal/services/<name>/definition.json` with schema version,
      name, resolved project directory, executable wrapper path, server
      flags, resolved port, backend kind, and allowlisted environment.
- [x] **SC-004** `install` requires `--project-dir <path>` or `--here`
      (SVC-013, D-4); the default service name is the slug of the project
      profile name; `--name` overrides it; a name already used for another
      directory is rejected.
- [x] **SC-005** `service run --name` changes into the recorded directory,
      applies the recorded environment, starts the server as a child with
      output to the service log, records supervisor and server pids in
      `run.json`, removes it on SIGTERM/SIGINT after terminating the child,
      and exits with the child's status.
- [x] **SC-006** `status` reports definition presence, backend state (from
      the backend interface), supervisor and server liveness, and
      `GET /api/health` reachability; exit code `0` only for `running`.
- [x] **SC-007** `service logs [--follow] [--lines N]` prints or follows the
      service log.
- [x] **SC-008** `install` accepts the server flags the user passes today
      (`--port`, `--host`, `--enable-bridge`, `--enable-bonjour`, and the
      Bonjour/bridge overrides) and records them; `list` shows every defined
      service with backend and combined state.
- [x] **SC-009** Only an allowlisted set of non-secret environment values is
      recorded; secret-looking names are never written; `install` output
      tells the user where secrets must live.
- [x] **SC-010** The server exposes `GET /api/health` (HTTP 200, small JSON
      body) once serving.
- [x] **SC-011** `uninstall` removes the definition directory (definition,
      `run.json`, service log) after the backend removed its unit; it does not
      touch per-workspace configuration (SVC-014, D-3).
- [x] **SC-015** On a platform whose backend is not implemented yet, verbs
      other than `list`, `status`, and `uninstall` report clearly that the
      backend is unsupported and exit non-zero.

### Shared verification harness

- [x] **SC-012** A shared service-test helper provides: platform/backend
      detection, a throwaway service name and isolated services root, the
      full lifecycle body (install → start → health OK → forced kill →
      restart → stop → start → uninstall), and cleanup guarantees. The same
      body runs natively on each OS and when invoked remotely from macOS.
      *Evidence (2026-12-14): `application/python/tests/service_harness.py`
      (`make_env`, `reserve_port`, health waits, `run_lifecycle`, the
      platform-specific kill); run by the macOS, Linux and Windows
      lifecycle tests, the last two from this Mac through Docker and the
      VM harness. Platform detection is the CLI's `backend_for_platform`,
      which every lifecycle goes through; the harness needs none itself.*
- [x] **SC-013** A `service` marker is registered in `pyproject.toml`;
      lifecycle tests are gated by `integration` and `service`; default
      package runs are unchanged.

### Documentation requirements

- [x] **DOC-001 (core part)** `application/python/docs/service.md` exists,
      is linked from `application/python/docs/index.md`, and documents the
      command group, workspace selection, environment and secret handling,
      and the port behavior. Backend sections carry a visible
      `Not implemented` marker until `020`/`030`/`040` verify them.

### Non-functional

- [x] **SC-014** No regression: default `pytest application/python/tests -q`
      passes; non-service startup and headless commands are unchanged.

## Supporting details

### Facts

- Resolver: `application/python/agent_terminal_app/project_profile.py`
  (`resolve`, `_try_bind`, `_find_free_port`); tests in
  `application/python/tests/test_project_profile.py`, including
  `test_port_occupied_falls_back_and_updates` and
  `test_port_local_override_occupied_no_persist`, which encode the fallback
  behavior that D-1 replaces.
- `main()` in `__main__.py` calls `profile_manager.resolve()` directly and
  then uses `effective_port = profile.port`; a raised error currently
  surfaces as a traceback unless caught.
- Builtin command wiring: `bundle` is handled before plugin-contributed
  commands in `__main__.py`, and its path is reserved through
  `reserved_paths` in `get_application_command_ui_elements`.
- Project name/port/bridge id resolution is cwd-based; `service run` must
  `chdir` into the recorded directory before the server starts so the
  project profile resolves exactly as a manual start.
- Executable recording: the stable command wrapper (`~/.local/bin/
  crystal-lattice`, `crystal-lattice-cli-dev`, Windows
  `crystal-lattice.cmd`), not the versioned runtime bundle. `install.sh`
  deletes the same-version bundle on reinstall.
- A pid lockfile pattern exists in `bridge_client.py:1272-1385`
  (JSON with pid/started_at/argv; liveness via `os.kill(pid, 0)`).

### Root-cause hypothesis for the port symptom (to confirm in PT-004)

- `_try_bind` binds without `SO_REUSEADDR`; a port with lingering
  `TIME_WAIT` connections from the previous run therefore appears occupied,
  the resolver picks a new port and persists it for user-level entries, and
  the configured port is gone. Auto-selected ports also sit in the
  ephemeral range, where any outbound connection can briefly take the port.
- Deterministic reproduction candidate: listen on the configured port,
  connect a client, close the listening socket (active close leaves a
  `TIME_WAIT` tuple on that local port), then bind again without
  `SO_REUSEADDR`.

## Execution plan

Status: Approved

### Design

**Port resolution (`project_profile.py`).** The resolver gains a single
notion of a *configured* port (CLI, local override, or user entry). A
configured port is probed with the same socket options the server uses on
that platform; if the probe fails, `resolve()` raises a dedicated error
carrying the port, its source, and the owning process when a best-effort
lookup finds one. No configured port → auto-select and persist as today.
The user-level file is written only for auto-selected values, never to
replace a configured port. `main()` turns the error into a one-line message
with a non-zero exit code instead of a traceback.

**Service core (`agent_terminal_app/service/`).** A small package with one
module per responsibility:

- `definition.py`: `ServiceDefinition` (frozen dataclass), schema version,
  validation, slug/name rules, load/save/list/delete under the services
  root.
- `env.py`: allowlist capture of the install-time environment and rejection
  of secret-looking names.
- `backend.py`: a `ServiceBackend` protocol (`install`, `start`, `stop`,
  `restart`, `uninstall`, `inspect → BackendState`) plus platform selection
  and an explicit "unsupported on this platform" backend (SC-015). `020`,
  `030`, `040` each add one implementation.
- `runner.py`: the `service run` supervisor (child server, `run.json`,
  signal handling, exit with child status).
- `status.py`: combined state from backend state, pid liveness, and the
  health request.
- `cli.py`: argparse for the group, verb dispatch, text and `--json`
  rendering.

`__main__.py` routes `service` like `bundle` and reserves its path.
`server.py` adds `GET /api/health`. The services root is resolved from
`~/.crystal/services` with an environment-variable override so tests and the
remote harnesses can isolate state (see open question Q-1).

**Test harness (`tests/service_harness.py`).** Backend detection, an
isolated services root, a throwaway name, the lifecycle body as a function
taking the CLI invocation, and cleanup. `020`/`030`/`040` call the body against their real backend. The harness is
proven end-to-end by its first real consumer, the macOS backend in `020`;
here it is exercised only for install/list/status/uninstall on the
unsupported-backend path.

### Steps

1. Port fix: write the failing regression tests (TIME_WAIT reproduction;
   busy configured port from each source; stored port not overwritten;
   first-run auto-select), implement, update the two fallback tests, update
   `main()` error reporting, add a CLI-level subprocess check for a busy
   `--port`.
2. `GET /api/health` in `server.py`.
3. Service package: definition, env allowlist, backend protocol +
   unsupported backend, status, runner, CLI; wire `service` into
   `__main__.py` with a reserved path; register the `service` marker.
4. Component tests: definition round-trip and name rules; env allowlist
   rejects secrets; `service run` supervising a real server subprocess and
   `status --json` reaching it through `/api/health`; `logs --lines`;
   `uninstall` leaving per-workspace files untouched; unsupported-backend
   messages.
5. Shared harness module.
6. `docs/service.md` (port behavior and command group without markers;
   backend sections marked `Not implemented`), link from `docs/index.md`,
   update the specification with the decisions made here.

### Implementation decisions and open questions

Decided by the parent: D-1 (fail on busy port), D-3 (uninstall scope), D-4
(explicit project directory).

Open, to decide at the start of execution (recommendation in parentheses):

- **Q-1 Services-root override.** Which override lets tests and remote
  harnesses isolate `~/.crystal/services` (recommendation: a documented
  `CRYSTAL_SERVICES_DIR` environment variable, like the existing
  `CRYSTAL_RUNTIME_LAYOUT` override).
- **Q-2 Reinstall over an existing definition.** Error or replace
  (recommendation: error and point to `uninstall`; no `--replace` in v1).
- **Q-3 Proxy and TLS variables.** Whether `HTTP_PROXY`/`HTTPS_PROXY`/
  `NO_PROXY` and `SSL_CERT_FILE`/`SSL_CERT_DIR` are recorded
  (recommendation: record TLS variables and `NO_PROXY`; record proxies only
  when the value has no embedded credentials).
- **Q-4 `status` without `--name`.** Error or list all (recommendation:
  behave like `list`).
- **Q-5 Occupying-process lookup.** Which best-effort lookup identifies the
  holder of a busy port on each OS (recommendation: `lsof` on macOS/Linux
  when present, `netstat -ano` on Windows; omitted when unavailable).
- **Q-6 Health body.** Exact JSON fields (recommendation: `{"status": "ok"}`).

### Documentation

- `application/python/docs/service.md` (new) + link in
  `application/python/docs/index.md`.
- Specification: decide Q-1…Q-6 and remove them from **Not resolved**;
  keep the backend sections as targets.
- `application/python/docs/development/index.md` already links the
  specification.

### Task checklist

- [x] Decide Q-1…Q-6; record in Implementation Notes and the specification
- [x] PT-004 failing regression tests first
- [x] Port fix in `project_profile.py` and `main()`; PT-001…PT-003 tests
- [x] `/api/health`
- [x] Service package (definition, env, backend protocol, status, runner, CLI)
- [x] `service` wiring in `__main__.py`, reserved path, `service` marker
- [x] Component tests
- [x] Shared harness module
- [x] `docs/service.md` + index link; specification update
- [x] `ruff check`, `black`, `pyright` on touched code; full default test run

### Requirement verification

- **PT-001, PT-002, PT-003, PT-004**: unit tests in
  `test_project_profile.py` with real sockets: the TIME_WAIT reproduction
  (fails before the fix), a listening socket on a configured port from each
  source → error names port and source and the user file is unchanged, and
  no-source auto-selection persists. Plus one CLI subprocess test:
  `crystal-lattice --server --port <busy>` exits non-zero with the message
  and no traceback.
- **SC-001, SC-002, SC-004, SC-008, SC-009, SC-011, SC-015**: CLI tests
  invoking the `service` group in-process (argparse wiring) and as a
  subprocess with an isolated services root: install requires
  `--project-dir`/`--here`; default name is the slug; duplicate name for a
  different directory rejected; `--json` parses and contains the documented
  keys; env allowlist drops secret-looking values; uninstall removes the
  definition directory and leaves `.crystal/profile.json` and the
  `projects.json` entry; unsupported backend message on a non-backend
  platform (asserted by forcing the platform selector, since the real
  backend lands in `020`).
- **SC-005, SC-006, SC-007, SC-010**: a component test that runs
  `service run` as a subprocess against a definition pointing at a temporary
  project directory, then asserts `run.json` pids, `GET /api/health` on the
  recorded port from a real HTTP client, `status --json` = `running`,
  `logs --lines`, and clean `run.json` removal on SIGTERM. The health
  endpoint is proven by this real request, not by a route-function call.
- **SC-012, SC-013**: the harness module is exercised by the unsupported
  backend path here and proven end-to-end by its first consumer in `020`;
  marker registration verified by `pytest -m "service" --collect-only`.
- **SC-014, DOC-001**: `pytest application/python/tests -q`; documentation
  reviewed against the implemented behavior.

### Additional implementation verification

- Port probe parity: one test binds with the probe and then starts a real
  uvicorn server on the same port to show the probe does not reject a port
  the server can use (and vice versa on the busy case).

## Implementation Notes

Started 2026-12-12 in worktree
`/Users/ferenci84/Dev/Mine/ai-agent-platform-worktrees/20261212-service-management`
(branch `task/20261212-service-management`, based on `develop` `11b5d09d`).

### Decisions (Q-1 … Q-6, recommendations adopted)

- **Q-1** `CRYSTAL_SERVICES_DIR` overrides the services root (also recorded in
  the definition so the supervised process resolves the same directory).
- **Q-2** Installing over an existing definition for the same directory is an
  error that points to `uninstall`; no `--replace` in this version.
- **Q-3** `SSL_CERT_FILE`, `SSL_CERT_DIR`, `NO_PROXY` are recorded; proxy
  variables only when the value has no embedded credentials.
- **Q-4** `status` without `--name` lists every service like `list`.
- **Q-5** `lsof -nP -iTCP:<port> -sTCP:LISTEN -t` on macOS/Linux,
  `netstat -ano -p TCP` on Windows; omitted when unavailable.
- **Q-6** Health body is `{"status": "ok"}`.

### Findings

- **Port probe (confirms the root cause and changes the fix).** A `TIME_WAIT`
  port fails the old probe (errno 48) but binds with `SO_REUSEADDR`, and
  `asyncio.start_server` binds it too. On macOS, however, a wildcard bind
  with `SO_REUSEADDR` succeeds next to a loopback-only listener, so a probe
  with `SO_REUSEADDR` alone would miss that listener. The probe therefore
  binds `0.0.0.0` **and** `127.0.0.1`; both must succeed. Windows does not set
  the option (different semantics there). Existing test
  `test_cli_values_not_persisted` used the literal port 7000, which is
  occupied on the developer's Mac (Control Center); it now reserves a port.
- **Definition stores a launch command, not a wrapper path.** When the CLI
  runs through `python -m agent_terminal_app` the wrapper path is unknown,
  and a dev wrapper (`crystal-lattice-cli-dev`) must not resolve to the
  release wrapper. The definition records `[sys.executable, -m,
  agent_terminal_app]` plus the launcher variables the wrapper exported
  (`PYTHONPATH`, `CRYSTAL_RUNTIME_LAYOUT`, `CRYSTAL_PLUGIN_PYTHON`, …),
  which reproduces the installing installation exactly. The specification's
  `executable` field became `launch_command`.
- **`--cloud-orchestrator-url/--cloud-orchestrator-token`** were initially
  swept into the shared server-flag module when the flag definitions were
  extracted from `__main__`; the token is a secret, so both were moved back
  to the main parser and are never recorded.
- **Supervisor robustness.** A supervisor that is `SIGKILL`ed leaves its
  server running; the next supervisor terminates such a stale server before
  starting (proved by `test_supervisor_replaces_stale_server_from_killed_supervisor`).
  The signal handler must accept `(signum, frame)`; the first version raised
  inside the handler and the supervisor exited `1` on `SIGTERM`.
- **`os.kill(pid, 0)` terminates the process on Windows**; `pid_alive` uses
  the Win32 API there.
- Pre-existing, unrelated: `test_cli_e2e.py::
  test_server_only_startup_and_profile_persistence` assumes the real
  `~/.crystal/projects.json` has exactly one entry (it has 258 on this
  machine) and fails on `develop` too.

### Verification environment

- Worktree venv `.venv` (Python 3.11.12) with editable `core/python`,
  `application/python`, and all `plugins/*` (`--no-deps`), plus the main
  checkout venv's third-party packages. Tests that spawn `python` literally
  need `PATH="$WT/.venv/bin:$PATH"`.

## Completion Notes

Completed 2026-12-13 (commit `9f575de8`; SC-012 verified through its first
consumer in `020`).

- Outcome: configured ports are honored (busy → clear failure, stored port
  never replaced, probe with `SO_REUSEADDR` on wildcard and loopback);
  `/api/health`; `crystal-lattice service` command group with `--json`;
  definition store; `service run` supervisor; backend protocol with
  unsupported-platform reporting; shared test harness; user documentation.
- Evidence: `test_project_profile.py` (47), `test_cli_port_resolution.py`
  (3, integration), `test_service_core.py` (58), `test_service_runner.py`
  (5, integration + service), `test_launchd_service_lifecycle` (harness
  body). Full default suite 759 passed; 6 pre-existing failures on
  `develop` unrelated (`feature-system-message` imports the untracked
  `agent_core.config_scripts`).
- Deviations: definition stores `launch_command` instead of a wrapper path;
  `HOME`/`USERPROFILE` added to the recorded environment (found in `020`);
  failed installs roll back the OS registration (decided in `020`, applied
  generically).
- Deferred: ephemeral-range preference for auto-selected ports (spec, Not
  resolved); `test_server_only_startup_and_profile_persistence` assumes a
  single real `projects.json` entry (pre-existing, not touched).
