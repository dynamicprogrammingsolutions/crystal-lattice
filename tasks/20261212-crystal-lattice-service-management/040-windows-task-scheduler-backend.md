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

- [ ] **WI-001** `service install` on Windows creates a scheduled task
      `Crystal Lattice\<name>` (current user, no administrator rights) that
      runs at logon, with restart-on-failure and run-only-while-logged-on,
      executing the recorded launcher with `service run --name <name>`; it
      starts the task and the server answers `GET /api/health`.
- [ ] **WI-002** The task is started automatically when the user logs on.
- [ ] **WI-003** The task is restarted by Task Scheduler after an abnormal
      exit and the server serves again on the recorded port.
- [ ] **WI-004** `start`, `stop`, and `status` map to `schtasks /run`,
      `/end`, and `/query`; `status --json` includes the task state, last
      run result, pids, and the shared health check; `restart` is stop then
      start.
- [ ] **WI-005** `uninstall` ends and deletes the task and deletes the
      definition directory; per-workspace configuration is kept (SVC-014,
      D-3).
- [ ] **WI-006** `service run` works on Windows: the recorded launcher is
      invoked with the recorded environment and cwd, `run.json` is written,
      and termination through Task Scheduler or `taskkill` (without `/F`)
      shuts the supervisor and server down cleanly.
- [ ] **WI-007** From macOS, one documented command runs the Windows
      service lifecycle in a UTM Windows 11 ARM VM over SSH: install the CLI
      with the existing `install.ps1`, run the lifecycle test, return the
      exit code and output. The same test body runs natively on a Windows
      machine or CI runner.
- [ ] **DOC-002 (Windows part)** User documentation has a Windows section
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
- [ ] UTM Windows 11 ARM VM with OpenSSH (manual setup, documented)
- [ ] Harness script; run from macOS; resolve findings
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

- `RestartOnFailure`: every minute, 999 times.
- Action: `cmd.exe /c "<launch_command> service run --name <name>"` with
  `WorkingDirectory` in the task XML (schema 1.2), so the `.cmd`/python
  launcher's environment is used; the program path is always quoted.
- Task state is read through PowerShell `Get-ScheduledTask` /
  `Get-ScheduledTaskInfo`, not `schtasks /query`: the latter prints localized
  column names and status words, which would make parsing locale-dependent.
- VM harness: `application/python/scripts/service_vm_test.py` syncs the
  working tree as a tar stream over SSH (Windows ships `tar.exe`), builds a
  venv from the synced tree with `--python` (default `python` on PATH), and
  runs the native test remotely.

### State

- Implemented: backend, 13 unit tests (task XML content, `schtasks`
  commands, PowerShell state parsing, failure messages), native lifecycle
  test file, VM harness script, Linux/Windows documentation and
  verification page, specification updates.
- **Not verified on Windows yet.** No Windows machine or VM was available;
  the backend section of `docs/service.md` keeps the `Not implemented`
  marker until the VM route runs. Open items to settle there: whether
  `RestartOnFailure` restarts after a non-zero supervisor exit (vs. only on
  a failed task start), whether `schtasks /end` ends the whole process tree,
  and whether a console window appears at logon.

### Next step (needs the user)

Create the UTM Windows 11 ARM VM with OpenSSH (manual setup in
`docs/development/service-verification.md`), or provide a Windows host;
then:

    python application/python/scripts/service_vm_test.py vm-up --vm "Windows 11"
    python application/python/scripts/service_vm_test.py run --host <ip> --user <user>
