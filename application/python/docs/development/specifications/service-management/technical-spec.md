# Service management technical specification

This is a target specification. Behavior described here is available only
once the corresponding requirement in
[requirements.md](requirements.md) is implemented and verified. Items marked
**Not resolved** are decided in the owning task before the affected part is
implemented, and this page is updated in the same change.

## Ownership

`application/python/agent_terminal_app` owns:

- the `service` command group and its JSON output;
- the service definition store under `~/.crystal/services/`;
- the `service run` supervisor process;
- one backend module per OS service manager (launchd, systemd, Task Scheduler);
- the `GET /api/health` endpoint on the HTTP server;
- project port resolution (`project_profile.py`).

The core SDK and application layer are unchanged. The server started by a
service is the regular server mode of the existing command; no second server
code path exists.

## Project port resolution

Sources and priority are unchanged: `--port` > project
`.crystal/profile.json` > `~/.crystal/projects.json` > automatic selection.

### Resolved rules

| Rule | Behavior |
|---|---|
| Configured port is honored | A port from any explicit or persisted source is the port the server binds to. |
| Busy configured port fails | When a configured port cannot be bound, startup fails with exit code `2` and an error that names the port, its source (`--port`, `.crystal/profile.json`, or the `projects.json` path), and the occupying pid when a best-effort lookup (`lsof` on macOS/Linux, `netstat -ano` on Windows) finds one. No other port is chosen. |
| Stored port is never overwritten | A user-level stored port is not replaced because it was busy. |
| First run still auto-selects | When no source provides a port, a free port is selected and persisted as today. |
| Probe matches the real server | The availability probe binds the wildcard **and** the loopback address. On POSIX it sets `SO_REUSEADDR` like asyncio/uvicorn do, so lingering `TIME_WAIT` tuples do not count as busy; on Windows the option is not set because it has different semantics there. A listener on either address is detected. |
| Same check at `service install` | `install` resolves the project profile for the directory it registers, so a busy configured port fails the install the same way before anything is written. |

### Not resolved

- Whether automatic selection should prefer ports outside the OS ephemeral
  range to reduce collisions with outbound connections.

### Root-cause note for the reported symptom (confirmed)

The port in `~/.crystal/projects.json` was observed to be "ignored". The
resolver honored a configured port whenever its probe succeeded, but the
probe bound `0.0.0.0` without `SO_REUSEADDR` while the server binds with it,
and every auto-selected port lies in the OS ephemeral range. A port with
lingering `TIME_WAIT` sockets from the previous run therefore looked busy,
a new port was selected, and for user-level entries the new port was
persisted over the configured one. The regression tests in
`application/python/tests/test_project_profile.py` and
`test_cli_port_resolution.py` reproduce this and fail without the fix.

## Command group

`crystal-lattice service` is a builtin command group. Its path is reserved
and cannot be contributed or shadowed by an application plugin.

```text
crystal-lattice service install --project-dir <path> | --here   [--name <name>] [server flags]
crystal-lattice service uninstall --name <name>
crystal-lattice service list
crystal-lattice service start|stop|restart|status --name <name>
crystal-lattice service reinstall --name <name> [reach options]
crystal-lattice service logs --name <name> [--follow] [--lines N]
crystal-lattice service set-log-level --name <name> --level <level>
crystal-lattice service run --name <name>
```

Common options: `--json` on every verb except `run`.

Reach options of `reinstall`: `--network` or `--local-only`, `--advertise` or
`--no-advertise`, `--use-bridge` or `--no-bridge`, `--bonjour-service-name`,
`--bridge-display-name`, `--bridge-url` (an empty value clears one), and
`--port`. Their names are chosen so that none is a prefix matching several
of the top-level command's own options: that command collects what follows
`service` and would find `--bonjour` ambiguous next to `--bonjour-port`.

### Workspace selection (resolved)

- `install` requires an explicit project directory: `--project-dir <path>`
  or `--here` for the current directory. Without either, `install` fails.
  The current directory is never assumed implicitly, so an accidental
  `install` in the wrong directory cannot register an unwanted project.
- A project is identified by its directory, not by project name: project
  settings resolve from the directory and names are not unique.
- The directory must exist; it is stored resolved and absolute.
- `uninstall`, `start`, `stop`, `restart`, `status`, `logs`, `set-log-level`,
  and `run` address a service by `--name`, not by directory.

### Service name and label (resolved)

- Default name: the project profile name of the project directory,
  converted to a slug (lowercase; runs of characters other than letters,
  digits, `.` and `-` become `-`; leading and trailing `-` removed).
- `--name` overrides the default and must satisfy the same slug form.
- The name is unique across all defined services regardless of directory; a
  collision with a different directory fails and asks for `--name`.
- Backend identifiers derive from the name:

| Backend | Identifier |
|---|---|
| launchd | label `dev.crystallattice.server.<name>`, plist `~/Library/LaunchAgents/<label>.plist` |
| systemd | unit `crystal-lattice-<name>.service` in `~/.config/systemd/user/` |
| Task Scheduler | task `Crystal Lattice\<name>` |

### `install`

1. Resolve the project directory and the project profile (name, port).
2. Validate the port (see port rules) and the server flags.
3. Reject a name that is already used: by the same directory (point to
   `uninstall`; there is no replace in this version) or by another directory
   (ask for `--name`).
4. Record the definition (see below).
5. Create the backend unit and register it with the backend, start it, and
   wait for `GET /api/health` for up to an hour while the server is alive:
   preparing plugins can take that long. The wait ends earlier when no
   process has been running for 15 seconds, or when the server was started
   three times without answering. If health is not reached, the backend's
   registration is removed again (otherwise the service manager would keep
   restarting a service that never came up); the definition and log are kept
   for inspection and the command exits `1`. `Ctrl+C` ends the waiting with
   exit code `0` and leaves the service as it is.
6. On a platform without a backend, fail before anything is written.

`install` does not accept `--config` or `--sessions-dir`; the supervised
server resolves its configuration from the project directory exactly as a
manual start there would.

### `status`

Reports, in text and as JSON:

- whether a definition exists and which backend it uses;
- the backend's view: launchd state and last exit status, systemd
  `ActiveState`/`SubState`/`MainPID`, or task state and last run result;
- whether the supervisor process and the server process are alive;
- whether `GET /api/health` answers on the recorded port;
- what the running server says it is doing before it answers, from its
  startup record: `startup_phase`, `startup_detail`, `startup_plugin`,
  `startup_index`, `startup_total`, and `startup_action`; a record is
  used only when its pid is the running server's;
- whether the Python of the launch command still exists (`runtime_missing`),
  and the service's log level (`log_level`);
- how a client can reach the server: `address` (`host`, `port`, `network`,
  `local_url`, `network_url`), `discovery` (`enabled`, `name`, and
  `registered` while the server runs), and `bridge` (`enabled`, `url`,
  `name`, `server_id`, and `state` while the server runs: `connecting`,
  `connected`, `sign_in_required`, `error`, or `disconnected`;
  `not_configured` for one that was given the bridge but no address);
- whether another program holds the port while nothing of the service runs
  (`port_in_use`); it is not asked while the service's own processes are up;
- the project directory, port, log path, and a combined state.

The reachability is read from the options a service was installed with,
whether or not it runs, and from the running server's own record
(`connection.json` beside the startup record, trusted only while its pid is
the running server's). The options a workspace profile holds are read without
creating any: a status that reported must not have side effects.
`network_url` is the address the server prints at startup
(`bonjour.get_local_ip`), and is absent when none was found on the network.

Combined state values: `not_installed`, `stopped`, `starting` (processes up
for less than 30 seconds without health, or for as long as the running
server reports that it is preparing its plugins), `degraded` (processes up,
no health), `failed` (last exit status non-zero), `running`. A service whose
Python no longer exists is `stopped` and its detail says so. Exit code is
`0` for `running`, `1` otherwise.

Without `--name`, `status` lists every installed service like `list`.

JSON keys (every verb): `success`, `error` (on failure), `name`, `state`,
`detail`, `backend`, `backend_installed`, `backend_running`,
`last_exit_status`, `supervisor_pid`, `pid` (the server), `healthy`, `port`,
`project_dir`, `log_file`, `services_root`, `application_log_file` (where the
server writes its application log, or `null`), `runtime_missing`, `log_level`,
`address`, `discovery`, `bridge`, `port_in_use`, the `startup_*` fields, and
`action` for the verb that produced the document.

A busy port: when no server of the service runs and something accepts
connections on its port, `port_in_use` is `true` and the `detail` of a
`stopped` or `failed` service names the port.

### `set-log-level`

Sets the log level of an installed service: `--level DEBUG`, `INFO`,
`WARNING`, `ERROR`, or `default` for the server's own default. The level is
stored in the definition, reaches the server as `LOG_LEVEL` when it next
starts, and is reported by `status` as `log_level`. `install` takes the same
values with `--log-level`. The running server is not touched.

### `reinstall`

Installs a service again from its own definition:

1. read the definition; apply the reach options that were named to the
   recorded server arguments, and nothing else;
2. refuse `--local-only` while the service advertises itself, unless
   `--no-advertise` is given too: advertising needs the network;
3. stop the service when it runs; when a new port is asked for and it is
   taken, start it again as it was and report the port like `install` does;
4. remove the unit (a unit that is not there is no error) and write the
   definition with the launch command of the tool in use;
5. install the unit again, start the service when it ran, and wait for
   health as `start` does.

The folder, the environment, the log level, and every recorded option that
was not named are kept. It is also what installs a service again whose
recorded Python is gone, and what moves services to a tool installed in
another location. No secret is written: the definition's environment is
copied as it is (SC-009 holds).

### `logs`

Prints the service log. `--follow` streams it until interrupted; `--lines N`
limits the initial output. The service log is the stdout and stderr of the
supervisor and server processes. At each start of the service, a log above
10 MB is moved aside as `service.log.1`, replacing the previous one.

### `uninstall` (resolved)

Stops the service, removes the backend unit, and deletes the service
directory under `~/.crystal/services/<name>/` including its definition, pid
file, and service log. Per-workspace configuration is untouched: the
project's `.crystal/` directory, `.crystal/profile.json`, the entry in
`~/.crystal/projects.json`, and `.crystal/crystal.log` remain.

## Service definition

Stored at `~/.crystal/services/<name>/definition.json`. The services root
defaults to `~/.crystal/services` and is overridden by the
`CRYSTAL_SERVICES_DIR` environment variable (used by tests and the remote
verification harnesses).

| Field | Content |
|---|---|
| `schema_version` | Integer, currently `1`; other values are rejected. |
| `name` | Service name. |
| `project_dir` | Absolute, resolved project directory. |
| `launch_command` | Argument list that starts the Crystal Lattice command of the installing installation: the absolute `sys.executable`, `-m`, `agent_terminal_app`. Together with the recorded launcher variables this reproduces a source, development, or bundled-runtime installation without pointing at a versioned runtime directory. |
| `server_args` | Server-mode flags and values in canonical order: `--host`, `--port`, `--enable-bonjour`, `--bonjour-port`, `--bonjour-service-name`, `--enable-bridge`, `--bridge-url`, `--bridge-display-name`, `--bridge-location`, `--bridge-local-http-base`, `--bridge-http-base`, `--bridge-server-id`, `--bridge-exit-on-superseded`, `--bridge-local-guard`, `--bridge-takeover-local`. Only flags given at install are present. |
| `port` | The resolved port. |
| `backend` | `launchd`, `systemd`, or `task_scheduler`. |
| `created_at` | Install time (Unix seconds). |
| `environment` | Allowlisted non-secret environment values (below). |

The backend identifier (label, unit name, task path) is derived from the
name, not stored.

### Environment (resolved)

- The definition records an allowlist: `HOME`/`USERPROFILE` (the service
  runs as the installing user), `PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`,
  `TMPDIR`, `SSL_CERT_FILE`, `SSL_CERT_DIR`, `NO_PROXY`/`no_proxy`, the
  proxy variables (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` and lowercase
  forms) **only when the value has no embedded credentials**, and the
  launcher variables `PYTHONPATH`, `CRYSTAL_RUNTIME_LAYOUT`,
  `CRYSTAL_PLUGIN_PYTHON`, `CRYSTAL_PREINSTALLED_PLUGIN_MANIFEST`,
  `CRYSTAL_PIP_CONSTRAINT`, and `CRYSTAL_SERVICES_DIR`.
- Values whose variable name contains `KEY`, `TOKEN`, `SECRET`, `PASSWORD`,
  `CREDENTIAL`, `AUTH`, or `PRIVATE` are never recorded, allowlist or not.
- Secrets come from the existing dotenv chain (`.crystal/.env` in the
  project, the config directory `.env`, `~/.crystal/.env`), which the
  application already loads. User documentation states this.
- `service run` applies the recorded environment over the process
  environment before starting the server.

## `service run`

`service run --name <name> --services-dir <services root>` is the program
the backend unit executes; the process is called the *supervisor*. The
services root is passed explicitly (it overrides `CRYSTAL_SERVICES_DIR`),
because a service manager may start the supervisor without the environment
of the command that installed it.

1. Load the definition; exit `1` when it is missing and `2` when the project
   directory no longer exists. A missing definition is also written to
   `launcher.log` in the service directory when the supervisor has no
   standard streams (Windows).
2. Change into `project_dir`, apply the recorded environment.
3. If a server from a previous supervisor is still alive (that supervisor
   was killed without cleaning up), terminate it first so the port is free.
   A previous supervisor that is still alive is left alone.
4. Start `<launch_command> --server <server_args>` as a child process with
   stdout and stderr appended to the service log.
5. Write `~/.crystal/services/<name>/run.json` with the supervisor pid, the
   server pid, and the start time.
6. Wait for the child. On `SIGTERM`/`SIGINT` (also during a restart delay)
   terminate the child (`SIGTERM`, then `SIGKILL` after 10 seconds), remove
   `run.json`, and exit `0`.
7. Otherwise exit with the child's status (a child killed by a signal maps
   to `128 + signal`, for example `137` for `SIGKILL`; on Windows a killed
   process reports `1`) so the backend's restart policy sees abnormal exits.
   A child that exits abnormally is therefore restarted by the backend,
   together with a fresh supervisor.
8. With `--restart-on-failure` (set by backends whose manager does not
   restart a failed action) the supervisor restarts an abnormally exited
   server itself: after 3 seconds, the delay doubling up to 60 seconds, and
   reset once a run lasted at least 30 seconds. Each restart is a line in
   the service log.

The server is started without a console window on Windows
(`CREATE_NO_WINDOW`): a console program started from the windowless
supervisor would otherwise open a console in the interactive session.

The server resolves its configuration exactly as a manual start in that
directory would. It receives the supervisor's pid in
`CRYSTAL_SERVICE_SUPERVISOR_PID` and exits on its own when that process no
longer exists (checked every 2 seconds): a supervisor that is terminated
without cleaning up would otherwise leave the server running as an orphan.

Windows termination (resolved in the Windows 11 VM): `schtasks /end`
terminates only the action process, the supervisor; it cannot clean up, so
the server exits through the watchdog above and `run.json` is removed by
the next supervisor.

## Health endpoint

`GET /api/health` on the main server returns HTTP `200` with
`{"status": "ok"}` once the application is serving. It has no side effects
and requires nothing beyond what the server already applies to its routes.

## Implementation note

The port rules, the command group, the definition store, the `run`
supervisor, `/api/health`, and all three backends are implemented and
verified: macOS natively, Linux through Docker, Windows in a Windows 11 for
ARM virtual machine. The start after a reboot or sign-in was not observed on
macOS (closed by the user without that check) or Windows (a service is
installed in the VM; the check needs a sign-in). Linux boot start is proven
by a container restart. See [requirements.md](requirements.md) for the
current state.

## Backends

### macOS launchd (resolved)

- LaunchAgent in the user's `gui` domain; it starts at login, not before
  login.
- Plist (`plistlib`) at `~/Library/LaunchAgents/<label>.plist`:
  `Label`, `ProgramArguments` = `<launch_command>` + `service run --name
  <name> --services-dir <services root>`, `WorkingDirectory` = `project_dir`,
  `EnvironmentVariables` = the recorded environment (launchd starts agents
  without the shell profile; without `PYTHONPATH`/`CRYSTAL_RUNTIME_LAYOUT`
  the supervisor could not even import the application in a bundled
  runtime), `RunAtLoad`, `KeepAlive`, `ThrottleInterval` 5 s,
  `StandardOutPath`/`StandardErrorPath` = service log. All paths absolute.
- Control: `launchctl bootstrap gui/<uid> <plist>`,
  `launchctl bootout gui/<uid>/<label>`,
  `launchctl kickstart [-k] gui/<uid>/<label>`, `launchctl print
  gui/<uid>/<label>`.
- `start` bootstraps a loaded-out agent or kicks a loaded one; `stop` boots
  the agent out without deleting the plist and **waits until launchd has
  dropped it** (`bootout` returns while the agent is still listed as
  `SIGTERMed`); `restart` is `kickstart -k` when loaded, otherwise
  `bootstrap`; `uninstall` is `bootout` plus plist removal.
- `inspect`: `launchctl print` failing means not loaded; top-level
  `state`/`pid`/`last exit code` are parsed (nested sections repeat
  `state` and are ignored). Only `state = running` counts as running; a
  terminating agent listed with `state = SIGTERMed` is not running.
- A failed manager command (non-zero `launchctl` exit that leaves the agent
  in the unexpected state) is an error whose message carries the last line
  of `launchctl` output and the service log path.

### Linux systemd (resolved)

- One user unit per service. The unit file lives with the service
  (`~/.crystal/services/<name>/crystal-lattice-<name>.service`) and is
  linked into `~/.config/systemd/user/` with `systemctl --user link`: a user
  manager only loads units from its own unit path, and the account's home
  directory (not the client's `HOME`) decides where that is.
- Unit content: `Type=simple`, `WorkingDirectory`, `ExecStart` =
  `<launch_command> service run --name <name> --services-dir <services
  root>` (systemd quoting),
  `Environment=` lines for the recorded environment, `Restart=on-failure`,
  `RestartSec=3`, `KillMode=control-group`, `TimeoutStopSec=30`,
  `WantedBy=default.target`.
- `install`: write and link the unit, `daemon-reload`, `enable`, then
  `loginctl enable-linger <user>`. Enabling one's own lingering is
  authorized through polkit; when it fails the install still succeeds,
  `status` reports that the service will not start at boot, and the last
  line of the `loginctl` error is kept as detail.
- `start` links a missing unit and reloads, then `start`; `stop` stops and
  waits until the unit is neither active nor has a live pid; `restart` maps
  to `systemctl --user restart`; `uninstall` stops, disables, removes the
  link and the unit file, and reloads.
- `inspect`: `systemctl --user show -p ActiveState,SubState,MainPID,
  ExecMainStatus,UnitFileState`; `MainPID=0` means no pid; `active/running`
  is the only running state (a unit listed as `deactivating` is not
  running); `UnitFileState=enabled` decides "installed".

### Windows Task Scheduler (resolved; verified in a Windows 11 for ARM VM)

- One per-user task `Crystal Lattice\<name>`, created from task XML
  (schema 1.2) with `schtasks /create /tn <task> /xml <file> /f`; no
  administrator rights. The XML file is UTF-16 with a BOM and its
  declaration says `UTF-16` (any other declaration is rejected by
  `schtasks` with "unable to switch the encoding"). It is kept at
  `~/.crystal/services/_tasks/<name>.xml`.
- Task XML: a `LogonTrigger` for the account reported by `whoami`
  (`USERDOMAIN` is not reliable for this: it can be `WORKGROUP` for a local
  account, which Task Scheduler rejects), principal
  `InteractiveToken`/`LeastPrivilege` (runs only while signed in; there is
  no start-at-boot), `MultipleInstancesPolicy=IgnoreNew`, no battery or
  idle restrictions, `ExecutionTimeLimit=PT0S`, `RestartOnFailure` every
  minute (999 times; it applies to launch failures only), action
  `pythonw.exe -m agent_terminal_app service run --name <name>
  --services-dir <services root> --restart-on-failure` with
  `WorkingDirectory` = `project_dir`.
- **No console window.** The action is `pythonw.exe` (the windowless
  interpreter next to the recorded one), not `cmd.exe` or `python.exe`. An
  interactive task that runs a console program makes Task Scheduler create
  a console in the desktop session: a visible window, and in the test VM it
  delayed the action by 30–45 seconds. `pythonw.exe` started in under a
  second. The server child is started with `CREATE_NO_WINDOW` for the same
  reason. When there is no `pythonw.exe`, the action falls back to
  `cmd.exe /s /c "<command>"` with output redirected to `launcher.log`.
- **Crash restart is done by the supervisor.** `RestartOnFailure` does not
  restart a task whose program exits non-zero: after a server crash the
  task was left `Ready` and nothing restarted it. The task therefore passes
  `--restart-on-failure` (see `service run`).
- `start` = `/run`; `stop` = `/end` followed by a poll until the task is no
  longer running (`/end` terminates the supervisor only; the server exits
  through its watchdog); `restart` = `stop` when running, then `/run`;
  `uninstall` = `/end`, `/delete /f`, removal of the XML, and removal of the
  service directory (retried for up to 10 seconds, because the exiting
  server still holds the service log open for a moment).
- `inspect` reads `Get-ScheduledTask`/`Get-ScheduledTaskInfo` through
  PowerShell, because `schtasks /query` prints localized column names and
  status words. The task path passed to `Get-ScheduledTask` is rooted
  (`\Crystal Lattice\`; without the leading backslash the task is reported
  as not found). `State=Running` is running, `LastTaskResult` 267009
  (running) and 267011 (not yet run) count as no exit status.
- Process liveness on Windows uses `OpenProcess`/`GetExitCodeProcess` with
  declared `HANDLE` types (`os.kill(pid, 0)` terminates the process on
  Windows, and a default-sized handle truncates on 64-bit Windows).

Verified on 2026-12-16: after a restart of the VM and the user's sign-in,
Task Scheduler started the task and `status` reported `running` and
healthy, with nobody starting it.

## Files and locations (resolved)

| Path | Content |
|---|---|
| `~/.crystal/services/<name>/definition.json` | Service definition. |
| `~/.crystal/services/<name>/run.json` | Supervisor and server pids while running. |
| `~/.crystal/services/<name>/service.log` | Supervisor and server stdout/stderr, including restarts. |
| `~/.crystal/services/<name>/launcher.log` | Windows only: a `run` failure before the service log exists. |
| `~/Library/LaunchAgents/dev.crystallattice.server.<name>.plist` | launchd unit (macOS). |
| `~/.crystal/services/<name>/crystal-lattice-<name>.service` | systemd unit file (Linux), linked into `~/.config/systemd/user/`. |
| Task Scheduler task `Crystal Lattice\<name>` | Windows unit; its XML is kept at `~/.crystal/services/_tasks/<name>.xml`. |

The application's own log (`.crystal/crystal.log` in the project) is
unchanged.

## Upgrade behavior

The definition stores the stable command wrapper, not the versioned runtime
bundle, so a CLI upgrade keeps the service working after its next restart.
Reinstalling the same runtime version replaces bundle files under a running
service; user documentation tells users to restart services after an upgrade.

## Verification routes

One shared lifecycle body (install → start → health → forced kill → restart
→ stop → start → uninstall) runs in these modes:

| Mode | Environment | Gate |
|---|---|---|
| macOS native | The macOS host, real `launchctl` of the current user | `integration`, `service` |
| Linux native | A Linux machine or CI runner with a user systemd manager | `integration`, `service` |
| Linux from macOS | Docker container with systemd as PID 1; `docker restart` stands for boot | `integration`, `docker`, `service` |
| Windows native | A Windows machine or CI runner | `integration`, `service` |
| Windows from macOS | Windows 11 ARM VM under UTM, driven over SSH by a harness script | VM harness command (`test_service_windows_integration.py`); the lifecycle passed there |

Start at login or boot on real hardware is human verification and is
recorded in the owning task's completion notes.

Decided (2026-12-15): integration tests, the VM harness among them, do not
run in CI. Docker is the documented route from other operating systems to
Linux; no Linux VM route is documented.

## Related specifications

- [CLI distribution verification](../cli-distribution/index.md) owns the
  installer and runtime layouts this specification refers to.
