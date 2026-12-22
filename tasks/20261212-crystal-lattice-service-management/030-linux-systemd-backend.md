# Linux systemd backend

Implement the Linux backend of `crystal-lattice service` as a systemd user
unit that starts at boot (linger) and restarts on failure, controlled through
the `service` verbs. Prove the full lifecycle natively on Linux and from a
macOS host through a Docker container that runs systemd as PID 1, where a
container restart stands in for a machine boot.

Parent Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`
Depends On: `tasks/20261212-crystal-lattice-service-management/010-port-fix-and-service-core.md`

Specification: `application/python/docs/development/specifications/service-management/technical-spec.md`.
This subtask decides the **Not resolved** items it owns and updates the
specification in the same change.

## Requirements checklist

- [x] **LI-001** `service install` on Linux writes a user unit at
      `~/.config/systemd/user/crystal-lattice-<name>.service` with
      `WorkingDirectory`, `ExecStart` running the recorded executable with
      `service run --name <name>`, `Restart=on-failure`, a restart delay,
      `Environment=` lines for the recorded non-secret environment, and the
      service log as output; it runs `systemctl --user daemon-reload`,
      enables and starts the unit, and the server answers
      `GET /api/health`.
- [x] **LI-002** Boot start without login: `install` enables lingering for
      the user (`loginctl enable-linger`) when available and reports clearly
      when it is not possible in the current environment.
- [x] **LI-003** `start`, `stop`, `restart`, and `status` map to
      `systemctl --user`; `status --json` includes the systemd active state,
      substate, main pid, and the shared health check.
- [x] **LI-004** The unit is restarted by systemd after an abnormal exit
      and serves again on the recorded port.
- [x] **LI-005** `uninstall` stops and disables the unit, removes the file,
      reloads the daemon, and deletes the definition directory;
      per-workspace configuration is kept (SVC-014, D-3).
- [x] **LI-006** The unit is started automatically on boot: after a
      container restart (Docker route) or VM reboot (native route) the
      server answers `GET /api/health` without a manual start.
- [x] **LI-007** From macOS, one documented command runs the Linux service
      lifecycle inside Docker (fixture under
      `application/python/tests/fixtures/service-docker/`), and the same
      test body runs natively on a Linux machine or CI runner.
- [x] **DOC-002 (Linux part)** User documentation has a Linux section
      (install, boot start and linger, logs, environment/secret handling,
      uninstall); the development documentation describes the Docker and
      native verification routes.
      *Evidence (2026-12-14, inspection): `application/python/docs/service.md`,
      section "Linux (systemd user units)"; `application/python/docs/development/`
      `service-verification.md`, sections "Native" and "Linux from macOS or
      Windows: Docker".*
- [x] **LI-009** No regression: default `pytest application/python/tests -q`
      stays green; Docker lifecycle tests are gated by `integration`,
      `docker`, and `service`, and native Linux tests skip on other OSes.

## Supporting details

### Facts

- systemd user units: `~/.config/systemd/user/`, `systemctl --user
  daemon-reload|enable|start|stop|restart|status`,
  `systemctl --user show -p ActiveState,SubState,MainPID`. `systemctl
  --user` needs a user manager (`XDG_RUNTIME_DIR=/run/user/<uid>`) and a
  D-Bus session; inside containers this requires systemd as PID 1 with a
  cgroup v2 capable runtime.
- Lingering (`loginctl enable-linger`) starts the user manager at boot
  without login; inside Docker it requires `systemd-logind` running in the
  container.
- Docker Desktop on the macOS host provides cgroup v2; the existing Docker
  test pattern is `application/python/tests/test_cli_bonjour_docker.py` with
  a compose fixture under `tests/fixtures/bonjour-docker/`.
- Alternative to Docker: a Linux VM with a real boot (Lima/Colima via
  Homebrew, or any VM with SSH) and run the native test over SSH. Not
  installed on the host today; Docker is the primary route.
- User-manager units do not inherit the shell environment at boot; PATH
  must come from the recorded environment.

## Execution plan

Status: Approved

### Design

`agent_terminal_app/service/backends/systemd.py` implements the
`ServiceBackend` protocol from `010`:

- `install` writes the unit file (escaped with `systemd-escape` rules for
  `Environment=` values), runs `systemctl --user daemon-reload`,
  `systemctl --user enable`, `systemctl --user start`, waits for health,
  and attempts `loginctl enable-linger` (report when it fails).
- `start`/`stop`/`restart` map to `systemctl --user start|stop|restart`;
  `stop` leaves the unit enabled.
- `inspect` parses `systemctl --user show -p ActiveState,SubState,MainPID,
  ExecMainStatus`.
- `uninstall` stops, disables, removes the file, reloads.

`systemctl`/`loginctl` are invoked through the injectable runner from `010`.

**Docker verification route.** A fixture directory with a `Dockerfile`
(Debian/Ubuntu base with systemd as entrypoint, Python, a non-root user with
a passwordless sudo-less setup, cgroup v2 mounts) and a compose file that
mounts the repository read-only-ish into the container, installs the CLI the
way the source-installation path does, and runs pytest. A pytest wrapper
(`test_service_linux_docker.py`) builds/starts the container, runs the
native lifecycle test inside it with the services root isolated, then
`docker restart`s the container and asserts health without a manual start.

**Native route.** `test_service_linux_integration.py` runs the shared
lifecycle body when the platform is Linux and `systemctl --user` works;
otherwise it skips with a reason.

### Steps

1. Backend module + unit tests (unit file content, command vectors,
   `show` parser).
2. Native lifecycle test file (shared body, platform-gated).
3. Docker fixture and pytest wrapper; run from macOS; resolve findings.
4. Documentation: Linux section, development page for the verification
   routes; specification update.
5. Optional: native run on an `ubuntu-24.04` runner or a Linux VM.

### Implementation decisions and open questions

- `RestartSec` value (recommendation: 3 s) and whether clean stops must not
  trigger a restart (`Restart=on-failure` already covers exit code 0; the
  supervisor exits 0 on SIGTERM).
- Base image and how the CLI is installed inside the container
  (recommendation: source installation via `pip install -e` of `core/python`
  and `application/python`, so the Linux verification covers the source
  layout; the archive layout is covered by the distribution specification).
- Whether to add a CI job that runs the native Linux lifecycle test on
  `ubuntu-24.04` (recommendation: yes, `workflow_dispatch`/PR-gated, after
  checking `scripts/check_github_actions_security.py`).
- Whether a Linux VM route (Lima/Colima) is documented in addition to
  Docker (recommendation: not in this subtask).

### Documentation

- `application/python/docs/service.md` Linux section (remove
  `Not implemented`).
- `application/python/docs/development/service-verification.md` (new): how
  to run the Linux Docker route from macOS and the native route.
- Specification `technical-spec.md`: Linux subsections marked as current.

### Task checklist

- [x] systemd backend module + unit tests
- [x] `test_service_linux_integration.py` (native, platform-gated)
- [x] Docker fixture `tests/fixtures/service-docker/` + `test_service_linux_docker.py`
- [x] Run Docker route from macOS; resolve findings
- [x] Documentation (user Linux section, verification page); specification update
- [x] Optional CI job / native Linux run
      *(Not done, by decision of 2026-12-15: integration tests do not run in
      CI. The Docker route runs the native test file on Linux from any OS.)*

### Requirement verification

- **LI-001, LI-003, LI-004, LI-005, LI-009**: one Linux lifecycle test
  (`application/python/tests/test_service_linux_integration.py`, markers
  `integration`, `service`) that runs the shared lifecycle body from `010`
  against the real `systemctl --user` of the current user: install → unit
  content asserted → health OK → `status --json` active → `kill -9` the
  server pid → health OK again → `stop` → health refused → `start` →
  health OK → `uninstall` → unit gone, process gone, definition directory
  gone, per-workspace files untouched. It skips unless on Linux with a
  working user systemd manager.
- **LI-002**: the lifecycle test asserts `loginctl show-user <user>`
  reports `Linger=yes` after install (Docker route provisions this; the
  native route asserts it when `loginctl` is available).
- **LI-006, LI-007 (Docker route)**: `application/python/tests/
  test_service_linux_docker.py` (markers `integration`, `docker`,
  `service`) runs the lifecycle test inside the container, then
  `docker restart`s the container and asserts `GET /api/health` on the
  recorded port without any manual start. Invoked from macOS with
  `pytest application/python/tests/test_service_linux_docker.py -m
  'integration and docker and service' -q`.
- **LI-007 (native route)**: the same
  `test_service_linux_integration.py` invoked directly on a Linux host or
  CI runner. Boot start on real hardware is optional **human verification**
  (reboot, then `crystal-lattice service status --name <name>` over SSH
  without logging in); the Docker restart is the required proof.
- **DOC-002**: documentation review against the implemented behavior.

### Additional implementation verification

- systemd inside Docker is sensitive to the cgroup driver and mount layout;
  record the working `docker run`/compose settings in the fixture and the
  verification page so a future Docker Desktop change is easy to diagnose.

## Implementation Notes

Started 2026-12-14, in parallel with `040`.

### Decisions (recommendations adopted)

- `RestartSec=3`; clean stops do not restart (`Restart=on-failure`, the
  supervisor exits 0 on `SIGTERM`).
- Base image: Ubuntu 24.04 with systemd as PID 1, built from
  `tests/fixtures/service-docker/` (the prebuilt `jrei/systemd-ubuntu` is
  amd64-only and this host is arm64). The CLI is installed from the mounted
  working tree, so the Docker route covers the source layout.
- A Linux VM route (Lima/Colima) is not documented; Docker is the route.
- CI job on `ubuntu-24.04`: not added in this subtask (see below).

### Findings

- **A user manager only loads units from its own unit path.** Writing the
  unit under an isolated `HOME` (as the tests use) would never be seen by the
  manager. The unit file now lives with the service
  (`~/.crystal/services/<name>/…service`) and is linked into
  `~/.config/systemd/user/` with `systemctl --user link`; the link path is
  derived from the account home (`pwd`), like the manager does.
- **`loginctl enable-linger` for yourself is a polkit decision.** Without a
  polkit daemon logind answers "Access denied"; the fixture image installs
  `polkitd`. When it is denied on a real system, `install` still succeeds and
  `status` reports that the service will not start at boot.
- **The user manager needs `libpam-systemd`**; without it `user@<uid>` fails
  with "`$XDG_RUNTIME_DIR` is not set".
- **Container boot is not a desktop boot.** `systemd-logind` is D-Bus
  activated in the minimal image, so lingering users only started ~50 s after
  boot when something touched the bus; the fixture now starts `dbus` and
  `systemd-logind` at boot like a real system. `/tmp` is emptied on boot, so
  the boot test keeps its state under the account home.
- `MainPID=0` is systemd's "no process"; a unit listed as `deactivating` is
  not running. Both are normalized in `inspect`.
- The wrapper waits for the user session (`systemctl --user show`) after
  starting the user manager; running the inner test immediately raced it.

### Verification

- `test_service_systemd_backend.py`: 20 unit tests (unit content, commands,
  `show` parsing, linger failure).
- `test_service_linux_docker.py` from macOS (arm64): 1 passed in ~2 min —
  `test_systemd_service_lifecycle` inside the container against real systemd
  (install → unit/link/`is-enabled`/`Linger=yes` → health → crash →
  systemd restart with a new pid → stop → start → uninstall), then
  `test_boot_start`: install, `docker restart`, service running and healthy
  with no manual start, `is-active` = active, uninstall.

### Deferred

- CI job running the native Linux test on `ubuntu-24.04` (GitHub runners have
  systemd; the Docker route already covers Linux from any host).

### Follow-up (2026-12-14, from `040`)

- Every backend unit now passes the services root explicitly (`ExecStart`
  ends with `service run --name <name> --services-dir <root>`). The native
  lifecycle test's unit assertion was updated; the Docker route was re-run:
  1 passed (lifecycle and boot start after a container restart).
- systemd still does the crash restart itself (`Restart=on-failure`); the
  supervisor-side restart (`--restart-on-failure`) is used by the Windows
  backend only.

## Completion Notes

Closed on 2026-12-16 (work completed 2026-12-14; the optional CI job was
dropped by decision).

### Outcome

- `crystal-lattice service` on Linux is implemented on systemd user units:
  the unit file lives with the service and is linked into the user's unit
  path; `install` enables it and turns on lingering so the service starts at
  boot without a login; systemd restarts the server after a crash.
- All verbs work through `systemctl --user`; `uninstall` stops, disables and
  removes the unit and its link.

### Requirement evidence

- LI-001 to LI-005, LI-007, LI-009: automated —
  `application/python/tests/test_service_linux_docker.py` from macOS runs
  the native `test_service_linux_integration.py` in a systemd container;
  `application/python/tests/test_service_systemd_backend.py` (20 unit tests).
- LI-006 (boot start): `test_boot_start` — install, `docker restart`, the
  service is running and healthy with no manual start.
- DOC-002 (Linux part): `application/python/docs/service.md`, section
  "Linux (systemd user units)"; `docs/development/service-verification.md`.

### Verification performed

- Docker route last run on 2026-12-14 after the shared service changes:
  1 passed (lifecycle and boot start in about two minutes).

### Deviations and findings

- The user manager loads units only from its own unit path, which is derived
  from the account's home directory: the unit is stored with the service and
  linked with `systemctl --user link`.
- Enabling one's own lingering needs polkit; when it is denied the install
  still succeeds and `status` reports that the service will not start at
  boot.

### Unresolved or deferred

- A boot on real Linux hardware was not performed; the container restart is
  the evidence. Nothing else is deferred.
