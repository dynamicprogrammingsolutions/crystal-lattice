# Windows Task Scheduler backend

Implement the Windows backend of `crystal-lattice service` as a per-user
scheduled task that runs at logon with restart-on-failure, controlled through
the `service` verbs. Prove the full lifecycle natively on Windows and from a
macOS host through a Windows 11 ARM VM under UTM driven over SSH (D-2); prove
the at-logon start with a manual VM check.

Parent Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`
Depends On: `tasks/20261212-crystal-lattice-service-management/010-port-fix-and-service-core.md`

Specification: `application/python/docs/development/specifications/service-management/technical-spec.md`.
This subtask decides the **Not resolved** items it owns and updates the
specification in the same change.

## Requirements checklist

- [x] **WI-001** `service install` on Windows creates a scheduled task
      `Crystal Lattice\<name>` (current user, no administrator rights) that
      runs at logon, with restart-on-failure and run-only-while-logged-on,
      executing the recorded launcher with `service run --name <name>`; it
      starts the task and the server answers `GET /api/health`.
      *Verified in the Windows 11 ARM VM (lifecycle test, 2026-12-14).*
- [ ] **WI-002** The task is started automatically when the user logs on.
- [ ] **WI-003** The task is restarted by Task Scheduler after an abnormal
      exit and the server serves again on the recorded port.
      *Outcome verified in the VM (server serves again with a new pid), but
      the mechanism differs: Task Scheduler does not restart a task whose
      program exits non-zero; the supervisor restarts the server. Wording
      change needs user approval (see Implementation Notes).*
- [x] **WI-004** `start`, `stop`, and `status` map to `schtasks /run`,
      `/end`, and `/query`; `status --json` includes the task state, last
      run result, pids, and the shared health check; `restart` is stop then
      start.
- [x] **WI-005** `uninstall` ends and deletes the task and deletes the
      definition directory; per-workspace configuration is kept (SVC-014,
      D-3).
- [x] **WI-006** `service run` works on Windows: the recorded launcher is
      invoked with the recorded environment and cwd, `run.json` is written,
      and termination through Task Scheduler or `taskkill` (without `/F`)
      shuts the supervisor and server down cleanly.
- [x] **WI-007** From macOS, one documented command runs the Windows
      service lifecycle in a UTM Windows 11 ARM VM over SSH: install the CLI
      with the existing `install.ps1`, run the lifecycle test, return the
      exit code and output. The same test body runs natively on a Windows
      machine or CI runner.
      *Deviation: the harness installs the CLI from the synced tree into a
      venv (`pip install -e`), not with `install.ps1`; see Implementation
      Notes.*
- [x] **DOC-002 (Windows part)** User documentation has a Windows section
      (install, logon start, logs, environment/secret handling, limits of a
      scheduled task versus a Windows service, uninstall); the development
      documentation describes the VM and native verification routes.
- [x] **WI-009** No regression: default `pytest application/python/tests -q`
      stays green; the Windows lifecycle test is gated by `integration` and
      `service` and skips on other OSes.

## Supporting details

### Facts

- Windows installs a `crystal-lattice.cmd` launcher under the bundle's
  `Scripts\` directory and a command shim in a user command directory
  (`application/python/scripts/install.ps1`); the release runtime layout
  mirrors macOS (bundle `python\`, `core`, `application`, `plugins`).
- `schtasks /create /sc onlogon /tn ... /tr ... /rl limited` creates a
  per-user logon task without admin rights. Restart-on-failure is not
  exposed by the `schtasks` flags; it requires creating from task XML
  (`/xml`). `schtasks /query /tn <name> /xml` returns the definition and
  `/fo LIST /v` the state and last result.
- Scheduled tasks do not set a working directory; `service run` changes
  into the recorded directory (see `010`).
- The user environment variables of the account are inherited by tasks run
  as that user; the recorded non-secret environment is applied by
  `service run`.
- A per-user logon task cannot start before sign-in; that is optional
  subtask `050`.
- Host: macOS arm64; UTM is not installed yet (to be installed for this
  subtask). UTM is scriptable through `utmctl`; Windows 11 ARM evaluation
  ISOs are publicly available; VirtualBox on Apple Silicon is not a
  suitable Windows host.
- GitHub Actions release workflow already uses `windows-latest` and
  `windows-11-arm` runners; workflow changes pass
  `scripts/check_github_actions_security.py`.

## Execution plan

Status: Approved

### Design

`agent_terminal_app/service/backends/task_scheduler.py` implements the
`ServiceBackend` protocol from `010`:

- `install` renders task XML (logon trigger for the current user, action
  `cmd.exe /c "<launcher>" service run --name <name>`, `RestartOnFailure`
  with interval and count, `Hidden`, least-privilege run level,
  `ExecutionTimeLimit` unlimited) and creates the task with
  `schtasks /create /tn "Crystal Lattice\<name>" /xml <file> /f`, then
  `schtasks /run` and waits for health.
- `start` = `/run`; `stop` = `/end`; `restart` = `/end` then `/run`.
- `inspect` parses `schtasks /query /tn <name> /fo LIST /v` (status, last
  run time, last result) and `run.json` for pids.
- `uninstall` = `/end` (ignore "not running"), `/delete /f`.

`schtasks` is invoked through the injectable runner from `010`. The exact
action command line (launcher via `cmd.exe /c` versus the bundle Python
directly) is decided in execution and recorded in the specification.

**VM verification route.** A harness script under
`application/python/scripts/` (e.g. `service_vm_test.py`) with subcommands:
`vm-up` (start or create the UTM VM via `utmctl`), `run` (wait for SSH,
sync the checkout, install the CLI with `install.ps1` or the source
installation, run `pytest -m 'integration and service'` on Windows, stream
output, return exit code), `vm-down`. VM provisioning (ISO import, OpenSSH
server enablement, key auth) is documented once and is a manual setup step;
the script automates the per-run flow.

**Native route.** `test_service_windows_integration.py` runs the shared
lifecycle body when the platform is Windows; otherwise it skips with a
reason. Candidate CI addition: a `windows-latest` job running the same test
on source installation.

### Steps

1. Backend module + unit tests (task XML content, `schtasks` command
   vectors, `/query` parser).
2. Native lifecycle test file (shared body, platform-gated).
3. Set up the UTM Windows 11 ARM VM with OpenSSH (manual, documented);
   write the harness script; run from macOS; resolve findings — in
   particular confirm WI-006 termination behavior.
4. Documentation: Windows section, verification page; specification update.
5. Optional: CI job on `windows-latest`.
6. Human verification in the VM for WI-002.

### Implementation decisions and open questions

- Restart interval and count (recommendation: 1 minute, unlimited count,
  bounded by the `service run` exit code).
- Action command line (recommendation: `cmd.exe /c "<launcher>" ...` so the
  `.cmd` launcher's environment setup is used).
- How the checkout reaches the VM (recommendation: `git clone` of the
  working branch pushed to a remote, or `scp`/`rsync` of a working-tree
  archive when the branch is not pushed) and how the CLI is installed
  (recommendation: source installation `pip install -e` for iteration,
  `install.ps1` against a built archive for the release-layout check).
- Whether a CI job is added in this subtask (recommendation: yes for the
  native lifecycle test, after the local VM route passes).
- Whether `schtasks /end` ends the whole process tree; if it does not,
  decide how `stop` reaches the server (to be observed in the VM).

### Documentation

- `application/python/docs/service.md` Windows section (remove
  `Not implemented`).
- `application/python/docs/development/service-verification.md`: Windows VM
  setup and the harness command (shared page with `030`).
- Specification `technical-spec.md`: Windows subsections marked as current.

### Task checklist

- [x] Task Scheduler backend module + unit tests
- [x] `test_service_windows_integration.py` (native, platform-gated)
- [x] UTM Windows 11 ARM VM with OpenSSH (manual setup, documented) — created by the user
- [x] Harness script; run from macOS; resolve findings
- [x] Documentation (user Windows section, verification page); specification update
- [ ] Optional CI job on `windows-latest`
- [ ] Human verification WI-002 in the VM

### Requirement verification

- **WI-001, WI-003, WI-004, WI-005, WI-006, WI-009**: one Windows lifecycle
  test (`application/python/tests/test_service_windows_integration.py`,
  markers `integration`, `service`) that runs the shared lifecycle body
  from `010` against the real Task Scheduler of the current user: install →
  exported task XML asserted (logon trigger, restart-on-failure, action) →
  health OK → `status --json` running → terminate the server process
  forcibly → health OK again → `stop` → health refused and `run.json` gone
  → `start` → health OK → `uninstall` → task gone, process gone, definition
  directory gone, per-workspace files untouched. It skips unless on Windows.
- **WI-002**: task XML asserted in the test; actual logon start is **human
  verification** in the VM: reboot (or sign out and sign in), then
  `crystal-lattice service status --name <name>` and `curl
  http://127.0.0.1:<port>/api/health` without starting anything. Record in
  completion notes.
- **WI-007 (VM route)**: the harness command, run from macOS, exits `0`
  with the lifecycle test output; recorded in completion notes.
- **WI-007 (native route)**: the same test invoked directly on a Windows
  host or a `windows-latest` runner.
- **DOC-002**: documentation review against the implemented behavior.

### Additional implementation verification

- Windows locale affects `schtasks /query` output; parse the CSV format with
  type hints (`/fo CSV /v`) rather than localized list labels, and keep a
  captured sample.

## Implementation Notes

Started 2026-12-14, in parallel with `030`.

### Decisions (recommendations adopted)

- `RestartOnFailure`: every minute, 999 times (kept in the task XML; it
  covers launch failures only).
- Action: `pythonw.exe -m agent_terminal_app service run --name <name>
  --services-dir <services root> --restart-on-failure`, with
  `WorkingDirectory` in the task XML (schema 1.2). Fallback without
  `pythonw.exe`: `cmd.exe /s /c "<command>"` with output in `launcher.log`.
- Task state is read through PowerShell `Get-ScheduledTask` /
  `Get-ScheduledTaskInfo`, not `schtasks /query`: the latter prints localized
  column names and status words, which would make parsing locale-dependent.
- VM harness: `application/python/scripts/service_vm_test.py` syncs the
  working tree as a tar stream over SSH (Windows ships `tar.exe`), builds a
  venv from the synced tree, and runs the native test remotely.

### Findings in the Windows 11 for ARM VM (all fixed, each re-verified)

The VM was created by the user in UTM (shared network, OpenSSH Server,
Python 3.12 ARM). Every item below was a real failure of the first run.

1. **SSH blocked by the firewall profile.** Windows 11 scopes the
   `OpenSSH-Server-In-TCP` rule to the Private profile; the VM network is
   Public. The setup script now sets the rule to all profiles.
2. **`winget` failed silently** in the setup script (PowerShell does not
   stop on a native exit code). The script checks it now.
3. **Task XML encoding**: the file is UTF-16 but the declaration said
   `utf-8`; `schtasks /create` failed with "unable to switch the encoding".
4. **`UserId`**: `USERDOMAIN` was `WORKGROUP` (rejected with
   `(2,403):UserId`); the account is taken from `whoami`.
5. **The supervisor could not find its definition**: Task Scheduler passes
   no environment, so `CRYSTAL_SERVICES_DIR` was unset. `service run` now
   takes `--services-dir`, and all three backends record it in the unit.
6. **Console programs are slow and visible in the interactive session.**
   An action running `cmd.exe` did not execute its first command for 40+ s
   (Task Scheduler creating the console); the same for the server child
   started as `python.exe` (31 s between launcher and interpreter). The
   action is `pythonw.exe` and the child is started with
   `CREATE_NO_WINDOW`: under a second, no window.
7. **No restart after a crash**: after the server was killed, the supervisor
   exited with 1 and Task Scheduler left the task `Ready` for 150 s.
   `RestartOnFailure` applies to launch failures only. The task passes
   `--restart-on-failure` and the supervisor restarts the server (3 s,
   doubling to 60 s).
8. **`schtasks /end` leaves the server running**: four orphaned servers
   accumulated from earlier runs (their CPU load then caused a later install
   to exceed the 30 s health window). The server now exits when its
   supervisor is gone (`CRYSTAL_SERVICE_SUPERVISOR_PID` watchdog).
9. **`inspect` always reported "not found"**: `Get-ScheduledTask` needs the
   rooted task path `\Crystal Lattice\`. Also `pid_alive` truncated
   64-bit handles (ctypes default), so every supervisor looked dead.
10. **`uninstall` left the service directory**: the exiting server still
    held `service.log`; deletion now retries for up to 10 s and fails
    loudly if the directory survives.

The three open questions are answered by 6, 7, and 8: `RestartOnFailure`
does not restart non-zero exits; `/end` ends only the supervisor; a console
window would appear with a console action (avoided by `pythonw.exe`).

### Open points

- **WI-003 wording.** The requirement says Task Scheduler restarts the
  task; the verified behavior is that the supervisor restarts the server
  while the task keeps running. Proposed wording: "The server is restarted
  after an abnormal exit and serves again on the recorded port." Needs the
  user's approval; the checkbox stays open until then.
- **WI-007 mechanism.** The harness installs from the synced tree into a
  venv, not with `install.ps1` (the bundled runtime layout). The lifecycle
  is proven for the source layout; the bundled layout on Windows is not.
- **WI-002** (logon start) needs a person in the VM.

### State (2026-12-14)

- `python application/python/scripts/service_vm_test.py run --host
  192.168.64.2 --user "Zoltan L Ferenci"`: 1 passed in 54 s (install →
  status → crash → restart → stop → start → uninstall), no process left on
  the VM afterwards.
- After the shared changes: macOS lifecycle 2 passed, Linux Docker 1 passed
  (lifecycle + boot start), unit suites green, ruff/black/pyright clean on
  the touched files.
- `docs/service.md` Windows section is current; specification and
  requirements table updated.

### Next step

Human verification of WI-002 in the VM: sign out and in (or reboot), then
`service status` must report `running` without a manual start.

Started 2026-12-14, in parallel with `030`.
