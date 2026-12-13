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
| Busy configured port fails | When a configured port cannot be bound, startup fails with an error that names the port, its source (`--port`, `.crystal/profile.json`, or `projects.json`), and the occupying process when it can be identified. No other port is chosen. |
| Stored port is never overwritten | A user-level stored port is not replaced because it was busy. |
| First run still auto-selects | When no source provides a port, a free port is selected and persisted as today. |
| Probe matches the real server | The availability probe uses the same socket options as the server's actual bind on that platform, so a port the server could bind is not reported as busy. |

### Not resolved

- Whether automatic selection should prefer ports outside the OS ephemeral
  range to reduce collisions with outbound connections.
- How the occupying process is identified on each OS (`lsof`, `fuser`,
  Windows APIs) and what is shown when it cannot be identified.
- Whether `service install` performs the probe itself or only `service run`.

### Root-cause note for the reported symptom

The port in `~/.crystal/projects.json` was observed to be "ignored". The
resolver honors a configured port whenever its probe succeeds. The probe
binds without `SO_REUSEADDR` while the server binds with it, and every
auto-selected port lies in the OS ephemeral range. A port with lingering
`TIME_WAIT` sockets or a transient ephemeral user therefore appears busy, a
new port is selected, and for user-level entries the new port is persisted
over the configured one. This hypothesis is confirmed by a failing
regression test before the fix (PT-004).

## Command group

`crystal-lattice service` is a builtin command group. Its path is reserved
and cannot be contributed or shadowed by an application plugin.

```text
crystal-lattice service install --project-dir <path> | --here   [--name <name>] [server flags]
crystal-lattice service uninstall --name <name>
crystal-lattice service list
crystal-lattice service start|stop|restart|status --name <name>
crystal-lattice service logs --name <name> [--follow] [--lines N]
crystal-lattice service run --name <name>
```

Common options: `--json` on every verb except `run`.

### Workspace selection (resolved)

- `install` requires an explicit project directory: `--project-dir <path>`
  or `--here` for the current directory. Without either, `install` fails.
  The current directory is never assumed implicitly, so an accidental
  `install` in the wrong directory cannot register an unwanted project.
- A project is identified by its directory, not by project name: project
  settings resolve from the directory and names are not unique.
- The directory must exist; it is stored resolved and absolute.
- `uninstall`, `start`, `stop`, `restart`, `status`, `logs`, and `run` address
  a service by `--name`, not by directory.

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
3. Record the definition (see below).
4. Create the backend unit and register it with the backend.
5. Start the service and wait until `GET /api/health` answers or report
   the failure with the service log location.

Not resolved: behavior when a definition with the same name already exists
for the same directory (replace versus error), and whether `install` may
change the server flags of an existing service.

### `status`

Reports, in text and as JSON:

- whether a definition exists and which backend it uses;
- the backend's view: launchd state and last exit status, systemd
  `ActiveState`/`SubState`/`MainPID`, or task state and last run result;
- whether the supervisor process and the server process are alive;
- whether `GET /api/health` answers on the recorded port;
- the project directory, port, log path, and a combined state.

Combined state values: `not_installed`, `stopped`, `starting`, `running`,
`degraded` (backend says running but health fails), `failed`. Exit code is
`0` for `running`, non-zero otherwise.

Not resolved: whether `status` without `--name` lists all services or is an
error; the exact JSON field names.

### `logs`

Prints the service log. `--follow` streams it until interrupted; `--lines N`
limits the initial output. The service log is the stdout and stderr of the
supervisor and server processes.

### `uninstall` (resolved)

Stops the service, removes the backend unit, and deletes the service
directory under `~/.crystal/services/<name>/` including its definition, pid
file, and service log. Per-workspace configuration is untouched: the
project's `.crystal/` directory, `.crystal/profile.json`, the entry in
`~/.crystal/projects.json`, and `.crystal/crystal.log` remain.

## Service definition

Stored at `~/.crystal/services/<name>/definition.json`. Known fields:

| Field | Content |
|---|---|
| `schema_version` | Integer, starting at `1`. |
| `name` | Service name. |
| `project_dir` | Absolute, resolved project directory. |
| `executable` | Absolute path of the `crystal-lattice` command wrapper that was used to install. |
| `server_args` | Server-mode flags and values: `--port`, `--host`, `--enable-bridge`, `--enable-bonjour`, and the Bonjour/bridge overrides given at install. |
| `port` | The resolved port. |
| `backend` | `launchd`, `systemd`, or `task-scheduler`. |
| `created_at` | Install time. |

Not resolved: the full field list, whether `argv` is stored as a list or a
string, and whether the definition stores the backend identifier or only
derives it.

### Environment (resolved)

- The definition records only an allowlisted set of non-secret environment
  values needed by the server and the tools it runs: at least `PATH`,
  `LANG`, `LC_ALL`, `LC_CTYPE`, and `TMPDIR`.
- Values whose variable name matches secret patterns (`KEY`, `TOKEN`,
  `SECRET`, `PASSWORD`, `CREDENTIAL`, `AUTH`, `PRIVATE`) are never recorded.
- Secrets come from the existing dotenv chain (`.crystal/.env` in the
  project, the config directory `.env`, `~/.crystal/.env`), which the
  application already loads. User documentation states this.
- `service run` applies the recorded environment before starting the server.

Not resolved: whether proxy (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`) and TLS
variables (`SSL_CERT_FILE`, `SSL_CERT_DIR`) are recorded; proxy values may
embed credentials.

## `service run`

`service run --name <name>` is the program the backend unit executes.

1. Load the definition.
2. Change into `project_dir`, apply the recorded environment.
3. Start `executable --server <server_args>` as a child process with stdout
   and stderr redirected to the service log.
4. Write `~/.crystal/services/<name>/run.json` with the supervisor pid, the
   server pid, and the start time.
5. Wait for the child. On `SIGTERM`/`SIGINT` (or the Windows equivalent),
   terminate the child, wait for it, remove `run.json`, and exit.
6. Exit with the child's exit status so the backend's restart policy sees
   abnormal exits. A child that exits abnormally is therefore restarted by
   the backend, together with a fresh supervisor.

The server resolves its configuration exactly as a manual start in that
directory would: `service run` does not pass `--config` or `--sessions-dir`
unless the user gave them at install.

Not resolved: Windows termination details (how `schtasks /end` and
`taskkill` reach the supervisor and child, and whether `/end` ends the whole
process tree); whether the server flags may include `--config` and
`--sessions-dir`.

## Health endpoint

`GET /api/health` on the main server returns HTTP `200` with a small JSON
body once the application is serving. It does not require authentication
beyond what the server already applies to its routes.

Not resolved: the body fields beyond a status field.

## Backends

### macOS launchd (resolved)

- LaunchAgent in the user's `gui` domain; it starts at login, not before
  login.
- Plist: `ProgramArguments` = `[executable, service, run, --name, <name>]`,
  `WorkingDirectory` = `project_dir`, `RunAtLoad`, `KeepAlive`,
  `ThrottleInterval`, `StandardOutPath`/`StandardErrorPath` = service log.
  All paths absolute.
- Control: `launchctl bootstrap gui/<uid> <plist>`,
  `launchctl bootout gui/<uid>/<label>`,
  `launchctl kickstart [-k] gui/<uid>/<label>`, `launchctl print`,
  `launchctl list`.
- `stop` boots the agent out without deleting the plist; `start` bootstraps
  it again; `restart` is `kickstart -k`.

### Linux systemd (resolved)

- User unit with `WorkingDirectory`, `ExecStart`,
  `Restart=on-failure`, `RestartSec`, `Environment=` lines for the recorded
  environment, and the service log as output.
- Control through `systemctl --user daemon-reload|enable|start|stop|restart|
  status|show`.
- Boot start without login requires lingering for the user; `install`
  enables it when possible and reports when it cannot.

Not resolved: `RestartSec` value and whether the unit also uses
`RestartPreventExitStatus` for clean stops.

### Windows Task Scheduler (resolved)

- Per-user task, current user, no administrator rights, trigger at logon,
  action running the launcher with `service run --name <name>`, restart on
  failure, runs only while the user is logged on.
- Created from task XML because the `schtasks` command-line flags do not
  expose restart-on-failure.
- Control through `schtasks /create|/run|/end|/delete|/query`.
- A task cannot start before sign-in.

Not resolved: restart interval and count; the exact action command line
(`cmd.exe /c <launcher>` versus the bundle Python).

## Files and locations (resolved)

| Path | Content |
|---|---|
| `~/.crystal/services/<name>/definition.json` | Service definition. |
| `~/.crystal/services/<name>/run.json` | Supervisor and server pids while running. |
| `~/.crystal/services/<name>/service.log` | Supervisor and server stdout/stderr. |
| `~/Library/LaunchAgents/dev.crystallattice.server.<name>.plist` | launchd unit (macOS). |
| `~/.config/systemd/user/crystal-lattice-<name>.service` | systemd unit (Linux). |
| Task Scheduler task `Crystal Lattice\<name>` | Windows unit (XML export not stored on disk). |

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
| Windows from macOS | Windows 11 ARM VM under UTM, driven over SSH by a harness script | VM harness command |

Start at login or boot on real hardware is human verification and is
recorded in the owning task's completion notes.

Not resolved: whether the Windows VM harness also runs on a CI runner in
this task; whether a Linux VM route (Lima/Colima) is documented in addition
to Docker.

## Related specifications

- [CLI distribution verification](../cli-distribution/index.md) owns the
  installer and runtime layouts this specification refers to.
