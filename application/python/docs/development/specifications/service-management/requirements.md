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
| PT-001 | A port from `--port`, `.crystal/profile.json`, or `~/.crystal/projects.json` is the port the server binds to; it is never replaced. | Implemented | Automated | Documented | `application/python/tests/test_project_profile.py`, `application/python/tests/test_cli_port_resolution.py` |
| PT-002 | A busy configured port is a clear failure naming the port and its source; a stored user-level port is never overwritten because it was busy. | Implemented | Automated | Documented | `test_busy_*` in `application/python/tests/test_project_profile.py`; `application/python/tests/test_cli_port_resolution.py` |
| PT-003 | First-run auto-selection still picks and persists a free port; the availability probe uses the server's real bind options. | Implemented | Automated | Documented | `test_probe_*` in `application/python/tests/test_project_profile.py` |
| PT-004 | The reported "stored port is ignored" symptom is reproduced by a failing regression test before the fix. | Implemented | Automated | Not applicable | `test_configured_port_with_only_time_wait_sockets_from_previous_run` |

## Service core (SC)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| SC-001 | `crystal-lattice service` is a builtin, reserved command group with `install`, `uninstall`, `list`, `start`, `stop`, `restart`, `reinstall`, `status`, `logs`, `set-log-level`, and `run`. | Implemented | Automated | Documented | `application/python/tests/test_service_core.py` parser tests; `service` wiring in `__main__.py` |
| SC-002 | Every verb except `run` supports `--json` with stable output. | Implemented | Automated | Documented | `application/python/tests/test_service_core.py` (every verb emits JSON) |
| SC-003 | A definition is stored per service under `~/.crystal/services/<name>/definition.json` with name, project directory, executable, server flags, port, backend, and allowlisted environment. | Implemented | Automated | Documented | `test_definition_round_trip`, install tests in `application/python/tests/test_service_core.py` |
| SC-004 | `install` requires `--project-dir <path>` or `--here`; the project directory is never assumed. The default service name is the slug of the project profile name; names are unique across services. | Implemented | Automated | Documented | `test_install_requires_explicit_project_directory`, name tests in `application/python/tests/test_service_core.py` |
| SC-005 | `service run --name` supervises the server in the recorded directory and environment, records pids, removes them on termination, and exits with the server's status. | Implemented | Automated | Documented | `application/python/tests/test_service_runner.py` |
| SC-006 | `status` reports definition, backend state, process liveness, and health reachability, and sets its exit code from the combined state. | Implemented | Automated | Documented | `test_state_*` in `application/python/tests/test_service_core.py`; `application/python/tests/test_service_runner.py` |
| SC-007 | `service logs [--follow] [--lines N]` prints or follows the service log. | Implemented | Automated | Documented | `test_logs_requires_definition_and_log_file`; `application/python/tests/test_service_runner.py` |
| SC-008 | `install` accepts the server integration flags and records them; `list` shows every defined service with backend and state. | Implemented | Automated | Documented | `test_server_args_from_namespace_records_only_explicit_flags`, `test_install_with_name_override_and_server_flags` |
| SC-009 | Only allowlisted non-secret environment values are recorded; secret-looking values are never written; secrets come from the dotenv chain. | Implemented | Automated | Documented | `test_capture_environment_*` |
| SC-010 | The server exposes `GET /api/health` returning HTTP 200 with a small JSON body once serving. | Implemented | Automated | Documented | `test_check_health_against_real_http_server`; real request in `application/python/tests/test_service_runner.py` |
| SC-011 | `uninstall` stops the service, removes the backend unit and the service directory, and leaves per-workspace configuration untouched. | Implemented | Automated | Documented | `test_uninstall_removes_definition_and_keeps_workspace_configuration`; `application/python/tests/test_service_runner.py` |
| SC-012 | A shared lifecycle test body runs natively on each OS and when invoked remotely from macOS. | Implemented | Automated | Documented | `application/python/tests/service_harness.py`; first consumer `test_launchd_service_lifecycle` |
| SC-013 | Service lifecycle tests are gated by `integration` and `service` (plus `docker` or the VM harness where used); default package runs are unchanged. | Implemented | Automated | Not applicable | `service` marker in `pyproject.toml`; `test_service_runner.py` gated |
| SC-014 | No regression: the default package test run passes and non-service startup and headless commands are unchanged. | Implemented | Automated | Not applicable | `pytest application/python/tests -q`: 759 passed; 6 pre-existing failures unrelated |
| SC-015 | On a platform whose backend is not implemented, verbs other than `list`, `status`, and `uninstall` report clearly that the backend is unsupported and exit non-zero. | Implemented | Automated | Documented | `test_unknown_platform_is_unsupported`, `test_unsupported_backend_is_reported_before_anything_is_written` |
| SC-016 | `install`, `start`, and `restart` wait for health for up to an hour while the server is alive, and end the wait earlier when no process is running or the server was started three times without answering; `Ctrl+C` ends the waiting and leaves the service in place. | Implemented | Automated | Documented | `application/python/tests/test_service_startup_phase.py` |
| SC-017 | `status` reports the running server's startup phase; a server that reports it is preparing plugins is `starting` for as long as it does. | Implemented | Automated | Documented | `application/python/tests/test_service_startup_phase.py` |
| SC-018 | `status` reports a service whose recorded Python no longer exists as `runtime_missing`, and its detail says so. | Implemented | Automated | Documented | `application/python/tests/test_service_startup_phase.py` |
| SC-019 | A service has a log level: `install --log-level`, `set-log-level`, passed to the server as `LOG_LEVEL`, reported by `status`. | Implemented | Automated | Documented | `application/python/tests/test_service_startup_phase.py`; `application/python/tests/test_service_macos_integration.py` |
| SC-020 | A service log above 10 MB is moved aside as `service.log.1` at the next start of the service. | Implemented | Automated | Documented | `application/python/tests/test_service_startup_phase.py` |
| SC-021 | `status` reports how a client can reach the server: `address` (host, port, network, `local_url`, `network_url`), `discovery` (enabled, name, registered while running), and `bridge` (enabled, url, name, state while running; `not_configured` when enabled without an address), from the recorded options and the running server's record; reading them creates nothing. | Implemented | Automated | Documented | `application/python/tests/test_service_reachability.py`; `desktop/crystal-lattice-manage/src-tauri/tests/real_cli.rs` (`a_service_is_reinstalled_with_its_environment_kept_and_its_reach_reported`) |
| SC-022 | When no server of a service runs and something else holds its port, `status` reports `port_in_use` and its detail names the port; the port is not judged while the service's own processes are up. | Implemented | Automated | Documented | `application/python/tests/test_service_reachability.py` (`test_a_port_held_by_another_program_is_reported_when_nothing_runs`) |
| SC-023 | `service reinstall --name` installs a service again from its own definition with the tool in use, changing only what its options name (`--network` or `--local-only`, `--advertise` or `--no-advertise`, `--use-bridge` or `--no-bridge`, the two names, `--bridge-url`, `--port`); the folder, environment, log level, and other options are kept; a running service is started again. | Implemented | Automated | Documented | `application/python/tests/test_service_reinstall.py`; `desktop/crystal-lattice-manage/src-tauri/tests/real_cli.rs` (the same test, through the application's code) |
| SC-024 | Automatic discovery and the bridge each take their name from their own flag, otherwise from the workspace profile's name; neither flag names the other. | Implemented | Automated | Documented | `application/python/tests/test_cli_environment_isolation.py` (`test_a_name_flag_names_only_its_own_service`) |

## macOS launchd backend (MA)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| MA-001 | `install` creates and loads a LaunchAgent that starts the server in the recorded directory with `RunAtLoad`, `KeepAlive`, throttle, and log paths. | Implemented | Automated | Documented | `test_launchd_service_lifecycle` in `application/python/tests/test_service_macos_integration.py` (plist asserted after install) |
| MA-002 | `start`, `stop`, and `restart` work through launchd without rewriting the plist. | Implemented | Automated | Documented | `test_launchd_service_lifecycle` in `application/python/tests/test_service_macos_integration.py`; stop/start/restart command tests in `application/python/tests/test_service_launchd_backend.py` |
| MA-003 | `status` includes the launchd state, last exit status, and pid. | Implemented | Automated | Documented | `test_inspect_*` in `application/python/tests/test_service_launchd_backend.py`; status in `test_launchd_service_lifecycle` in `application/python/tests/test_service_macos_integration.py` |
| MA-004 | `uninstall` boots the agent out and removes the plist. | Implemented | Automated | Documented | `test_launchd_service_lifecycle` in `application/python/tests/test_service_macos_integration.py` (uninstall step) |
| MA-005 | launchd restarts the server after an abnormal exit. | Implemented | Automated | Documented | `test_launchd_service_lifecycle` in `application/python/tests/test_service_macos_integration.py` (kill -9 server pid → launchd restart with a new pid) |
| MA-006 | The agent starts at login after a reboot. | Implemented | Unverified | Documented | plist `RunAtLoad` asserted in `test_launchd_service_lifecycle` in `application/python/tests/test_service_macos_integration.py`; login start after a real reboot was not observed; **closed by the user on 2026-12-16 without that check** (to be reopened if a service is not running after a reboot) |
| MA-007 | Bonjour and bridge integrations work from the service session when enabled. | Implemented | Unverified | Documented | not observed; **closed by the user on 2026-12-16 without that check** (to be reopened on an issue) |
| MA-008 | User documentation has a macOS section: install, login start, logs, environment/secret handling, upgrade note, uninstall. | Implemented | Automated | Documented | `application/python/docs/service.md` macOS section |
| MA-009 | No regression: the default package run stays green; the macOS lifecycle test is gated by `integration` and `service` and cleans up its launchd label, plist, and files on failure. | Implemented | Automated | Documented | `pytest application/python/tests -q`; teardown boots the agent out |

## Linux systemd backend (LI)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| LI-001 | `install` writes and enables a user unit with `WorkingDirectory`, `Restart=on-failure`, recorded environment, and log output, then starts it. | Implemented | Automated | Documented | `test_systemd_service_lifecycle` (unit asserted after install); `application/python/tests/test_service_systemd_backend.py` |
| LI-002 | `install` enables lingering so the unit starts at boot without login, or reports why it cannot. | Implemented | Automated | Documented | `Linger=yes` asserted in `test_systemd_service_lifecycle`; polkit-denied case in `application/python/tests/test_service_systemd_backend.py` |
| LI-003 | `start`, `stop`, `restart`, and `status` work through `systemctl --user`; `status` includes active state, substate, and main pid. | Implemented | Automated | Documented | `test_systemd_service_lifecycle`; `inspect` tests in `application/python/tests/test_service_systemd_backend.py` |
| LI-004 | systemd restarts the server after an abnormal exit. | Implemented | Automated | Documented | `test_systemd_service_lifecycle` (kill -9 server pid → systemd restart with a new pid) |
| LI-005 | `uninstall` stops and disables the unit, removes it, and reloads the daemon. | Implemented | Automated | Documented | `test_systemd_service_lifecycle` (uninstall step) |
| LI-006 | The unit starts automatically on boot (container restart or VM reboot) without a manual start. | Implemented | Automated | Documented | `test_boot_start` via `test_linux_lifecycle_and_boot_start_in_docker` (container restart, no manual start) |
| LI-007 | From macOS, one command runs the Linux lifecycle in Docker; the same body runs natively on Linux. | Implemented | Automated | Documented | `test_linux_lifecycle_and_boot_start_in_docker` from macOS; native file skips off Linux |
| LI-009 | No regression: the default package run stays green; Docker lifecycle tests are gated by `integration`, `docker`, and `service`, and native Linux tests skip on other OSes. | Implemented | Automated | Not applicable | default run unchanged; Docker test gated by `integration`, `docker`, `service` |

## Windows Task Scheduler backend (WI)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| WI-001 | `install` creates a per-user logon task with restart-on-failure that runs `service run`, and starts it. | Implemented | Automated | Documented | unit tests in `application/python/tests/test_service_task_scheduler_backend.py`; `test_task_scheduler_service_lifecycle` passed in the Windows 11 for ARM VM (2026-12-14): task XML, running and healthy after install |
| WI-002 | The task starts automatically when the user logs on. | Implemented | Human verified | Documented | VM restarted by the user on 2026-12-16; at sign-in Task Scheduler started the `demo` task (its last run time is the sign-in) and `service status --name demo` reported `running` and healthy, read over SSH |
| WI-003 | The server is restarted after an abnormal exit and serves again on the recorded port. (Reworded with the user's approval on 2026-12-16.) | Implemented | Automated | Documented | crash step of `test_task_scheduler_service_lifecycle` in the VM. `RestartOnFailure` does **not** restart a task whose program exits non-zero (observed), so the task runs the supervisor with `--restart-on-failure` and the supervisor restarts the server; a new server pid was observed after `taskkill /F` |
| WI-004 | `start`, `stop`, `restart`, and `status` work through `schtasks`; `status` includes task state, last result, pid, and health. | Implemented | Automated | Documented | command tests in `application/python/tests/test_service_task_scheduler_backend.py`; `status`, `stop`, `start` steps of `test_task_scheduler_service_lifecycle` in the VM (`inspect` reads the task through PowerShell with a rooted task path) |
| WI-005 | `uninstall` ends and deletes the task. | Implemented | Automated | Documented | command tests in `application/python/tests/test_service_task_scheduler_backend.py`; uninstall step of `test_task_scheduler_service_lifecycle` in the VM (task and service directory removed, no process left) |
| WI-006 | `service run` works on Windows including clean termination. | Implemented | Automated | Documented | `test_task_scheduler_service_lifecycle` in the VM; `application/python/tests/test_service_runner.py` (restart on failure, exit with the server's status). `/end` terminates the supervisor only; the server exits through its supervisor watchdog and no orphan remained after the lifecycle |
| WI-007 | From macOS, one command runs the Windows lifecycle in a UTM Windows 11 ARM VM over SSH; the same body runs natively on Windows. | Implemented | Automated | Documented | `python application/python/scripts/service_vm_test.py run --host <vm> --user <user>` from macOS: 1 passed in the VM; the same file is the native Windows test |
| WI-009 | No regression: the default package run stays green; the Windows lifecycle test is gated by `integration` and `service` and skips on other OSes. | Implemented | Automated | Not applicable | `test_service_windows_integration.py` skips off Windows |

## Documentation (DOC)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| DOC-001 | `application/python/docs/service.md` documents the command group, workspace selection, environment and secret handling, port behavior, and one section per OS; it is linked from `application/python/docs/index.md`. | Implemented | Unverified | Documented | `application/python/docs/service.md` (macOS, Linux, and Windows sections are current; the Windows logon start is stated as not yet observed) Reviewed against the final behavior on 2026-12-16 (inspection). |
| DOC-002 | The development documentation describes the native, Docker, and VM verification routes. | Implemented | Unverified | Documented | `application/python/docs/development/service-verification.md`; each route was run from this machine (native macOS, Docker, UTM VM) Reviewed against the final behavior on 2026-12-16 (inspection). |

## Optional: Windows pre-logon service (WO)

| ID | Requirement | Implementation | Verification | Documentation | Primary evidence |
|---|---|---|---|---|---|
| WO-001…007 | See the optional subtask `050-windows-pre-logon-service.md`. Not planned until start-before-logon on Windows is requested. | Not started | Unverified | Pending | — |

Task: `tasks/20261212-crystal-lattice-service-management/000-main.md`
