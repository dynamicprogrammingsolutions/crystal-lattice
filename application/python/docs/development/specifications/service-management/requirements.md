# Service management requirements

Status vocabulary follows the Crystal Lattice documentation conventions:
implementation (`Not started`, `In progress`, `Implemented`, `Deferred`,
`Removed`), verification (`Unverified`, `Automated`, `Human verified`,
`Not applicable`), documentation (`Pending`, `Documented`, `Not applicable`).
The requirement identifiers are the same ones used in the owning task's
checklists; this table is the status record, the task owns execution.

Behavior is defined in the [technical specification](technical-spec.md).
Rows whose behavior depends on an item marked **Not resolved** there stay
`Not started` until that item is decided.

## Port resolution (PT)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| PT-001 | A port from `--port`, `.crystal/profile.json`, or `~/.crystal/projects.json` is the port the server binds to; it is never replaced. | Not started | Unverified | Pending | — |
| PT-002 | A busy configured port is a clear failure naming the port and its source; a stored user-level port is never overwritten because it was busy. | Not started | Unverified | Pending | — |
| PT-003 | First-run auto-selection still picks and persists a free port; the availability probe uses the server's real bind options. | Not started | Unverified | Pending | — |
| PT-004 | The reported "stored port is ignored" symptom is reproduced by a failing regression test before the fix. | Not started | Unverified | Not applicable | — |

## Service core (SC)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| SC-001 | `crystal-lattice service` is a builtin, reserved command group with `install`, `uninstall`, `list`, `start`, `stop`, `restart`, `status`, `logs`, and `run`. | Not started | Unverified | Pending | — |
| SC-002 | Every verb except `run` supports `--json` with stable output. | Not started | Unverified | Pending | — |
| SC-003 | A definition is stored per service under `~/.crystal/services/<name>/definition.json` with name, project directory, executable, server flags, port, backend, and allowlisted environment. | Not started | Unverified | Pending | — |
| SC-004 | `install` requires `--project-dir <path>` or `--here`; the project directory is never assumed. The default service name is the slug of the project profile name; names are unique across services. | Not started | Unverified | Pending | — |
| SC-005 | `service run --name` supervises the server in the recorded directory and environment, records pids, removes them on termination, and exits with the server's status. | Not started | Unverified | Pending | — |
| SC-006 | `status` reports definition, backend state, process liveness, and health reachability, and sets its exit code from the combined state. | Not started | Unverified | Pending | — |
| SC-007 | `service logs [--follow] [--lines N]` prints or follows the service log. | Not started | Unverified | Pending | — |
| SC-008 | `install` accepts the server integration flags and records them; `list` shows every defined service with backend and state. | Not started | Unverified | Pending | — |
| SC-009 | Only allowlisted non-secret environment values are recorded; secret-looking values are never written; secrets come from the dotenv chain. | Not started | Unverified | Pending | — |
| SC-010 | The server exposes `GET /api/health` returning HTTP 200 with a small JSON body once serving. | Not started | Unverified | Pending | — |
| SC-011 | `uninstall` stops the service, removes the backend unit and the service directory, and leaves per-workspace configuration untouched. | Not started | Unverified | Pending | — |
| SC-012 | A shared lifecycle test body runs natively on each OS and when invoked remotely from macOS. | Not started | Unverified | Pending | — |
| SC-013 | Service lifecycle tests are gated by `integration` and `service` (plus `docker` or the VM harness where used); default package runs are unchanged. | Not started | Unverified | Pending | — |

## macOS launchd backend (MA)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| MA-001 | `install` creates and loads a LaunchAgent that starts the server in the recorded directory with `RunAtLoad`, `KeepAlive`, throttle, and log paths. | Not started | Unverified | Pending | — |
| MA-002 | `start`, `stop`, and `restart` work through launchd without rewriting the plist. | Not started | Unverified | Pending | — |
| MA-003 | `status` includes the launchd state, last exit status, and pid. | Not started | Unverified | Pending | — |
| MA-004 | `uninstall` boots the agent out and removes the plist. | Not started | Unverified | Pending | — |
| MA-005 | launchd restarts the server after an abnormal exit. | Not started | Unverified | Pending | — |
| MA-006 | The agent starts at login after a reboot. | Not started | Unverified | Pending | — |
| MA-007 | Bonjour and bridge integrations work from the service session when enabled. | Not started | Unverified | Pending | — |

## Linux systemd backend (LI)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| LI-001 | `install` writes and enables a user unit with `WorkingDirectory`, `Restart=on-failure`, recorded environment, and log output, then starts it. | Not started | Unverified | Pending | — |
| LI-002 | `install` enables lingering so the unit starts at boot without login, or reports why it cannot. | Not started | Unverified | Pending | — |
| LI-003 | `start`, `stop`, `restart`, and `status` work through `systemctl --user`; `status` includes active state, substate, and main pid. | Not started | Unverified | Pending | — |
| LI-004 | systemd restarts the server after an abnormal exit. | Not started | Unverified | Pending | — |
| LI-005 | `uninstall` stops and disables the unit, removes it, and reloads the daemon. | Not started | Unverified | Pending | — |
| LI-006 | The unit starts automatically on boot (container restart or VM reboot) without a manual start. | Not started | Unverified | Pending | — |
| LI-007 | From macOS, one command runs the Linux lifecycle in Docker; the same body runs natively on Linux. | Not started | Unverified | Pending | — |

## Windows Task Scheduler backend (WI)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| WI-001 | `install` creates a per-user logon task with restart-on-failure that runs `service run`, and starts it. | Not started | Unverified | Pending | — |
| WI-002 | The task starts automatically when the user logs on. | Not started | Unverified | Pending | — |
| WI-003 | Task Scheduler restarts the server after an abnormal exit. | Not started | Unverified | Pending | — |
| WI-004 | `start`, `stop`, `restart`, and `status` work through `schtasks`; `status` includes task state, last result, pid, and health. | Not started | Unverified | Pending | — |
| WI-005 | `uninstall` ends and deletes the task. | Not started | Unverified | Pending | — |
| WI-006 | `service run` works on Windows including clean termination. | Not started | Unverified | Pending | — |
| WI-007 | From macOS, one command runs the Windows lifecycle in a UTM Windows 11 ARM VM over SSH; the same body runs natively on Windows. | Not started | Unverified | Pending | — |

## Documentation (DOC)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| DOC-001 | `application/python/docs/service.md` documents the command group, workspace selection, environment and secret handling, port behavior, and one section per OS; it is linked from `application/python/docs/index.md`. | Not started | Unverified | Pending | — |
| DOC-002 | The development documentation describes the native, Docker, and VM verification routes. | Not started | Unverified | Pending | — |

## Optional: Windows pre-logon service (WO)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| WO-001…007 | See the optional subtask `050-windows-pre-logon-service.md`. Not planned until start-before-logon on Windows is requested. | Not started | Unverified | Pending | — |

Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`
