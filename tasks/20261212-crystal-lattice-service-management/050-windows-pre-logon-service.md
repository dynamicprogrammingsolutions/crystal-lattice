# Windows pre-logon service (optional)

Offer a true Windows service so the Crystal Lattice server starts before any
user signs in, using a service wrapper that hosts `crystal-lattice service
run`. This is an optional, administrator-level alternative to the per-user
scheduled task from `040`; it is only worth doing if start-before-logon on
Windows is actually needed. It has no execution plan and is not authorized
to run; a plan is written when it is requested.

Parent Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`
Depends On: `tasks/20261212-crystal-lattice-service-management/040-windows-task-scheduler-backend.md`

## Requirements checklist

- [ ] **WO-001** `service install --pre-logon` (name TBD) installs a Windows
      service with administrator rights, backed by a service wrapper binary
      (WinSW or NSSM; decision below) that runs `service run --name <name>`
      under the current user account, with automatic (delayed) start and
      restart on failure.
- [ ] **WO-002** `start`, `stop`, `restart`, and `status` control the
      Windows service (`sc.exe` / wrapper commands) and `status --json`
      reports the service state, pid, and the shared health check.
- [ ] **WO-003** The service starts after a reboot without any user signing
      in, and the server answers `GET /api/health`.
- [ ] **WO-004** `uninstall` stops and removes the service and the wrapper
      files.
- [ ] **WO-005** Environment and secrets: the service runs without an
      interactive logon session, so the user is told which environment must
      be recorded at install and where secrets must live; the wrapper is
      configured with the service account and working directory.
- [ ] **WO-006** Documentation describes the pre-logon option, its
      administrator requirement, the wrapper dependency and its licensing,
      and how it differs from the scheduled-task backend.
- [ ] **WO-007** Verification runs natively on Windows and from macOS through
      the VM route from `040`; the reboot-without-logon start is verified in
      the VM.

## Requirement verification

- **WO-001, WO-002, WO-004, WO-007**: a Windows integration test (markers
  `integration`, `service`, gated on administrator rights and the wrapper
      being present) running the shared lifecycle body from `010` against
  the real Windows service.
- **WO-003**: in the VM: reboot, do not sign in, connect over SSH or check
  from the host that `GET /api/health` answers on the recorded port. Human
  verification unless the VM harness can be extended to do it; record in
  completion notes.
- **WO-005, WO-006**: documentation review and a manual check that a server
  started pre-logon can run an agent request that needs a provider key from
  the dotenv chain.

## Open questions

- Is start-before-logon on Windows needed at all for the first release? If
  not, this subtask stays unplanned.
- Wrapper choice: WinSW (single .NET executable, MIT license, XML config)
  versus NSSM (Zlib-licensed, long-standing). Material because it adds a
  third-party binary to the Windows distribution and an administrator step.
- How does the wrapper binary ship: bundled in the Windows runtime archive,
  downloaded on demand at install, or user-supplied path?

## Supporting details

- A Windows service runs in session 0 without the user's profile loaded the
  way an interactive logon loads it; user environment variables, mapped
  drives, and per-user credential stores may behave differently. The
  cwd-based project profile still applies (`service run` changes into the
  recorded directory).
- Requires the VM harness from `040` for macOS-driven verification.
