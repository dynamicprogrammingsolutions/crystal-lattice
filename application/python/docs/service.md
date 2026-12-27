# Running the server as a service

`crystal-lattice service` registers a project's HTTP server with the
operating system's service manager so it starts at login or boot, restarts
after a crash, and can be controlled from the command line. One project
directory is one service; several projects can run at the same time.

The command group, the service definition, the `run` supervisor, and
`list`, `status`, and `uninstall` work on every platform. `install`, `start`,
`stop`, and `restart` use the platform's service manager: macOS (launchd),
Linux (systemd), and Windows (Task Scheduler).

## Project ports are honored

A port you configure is the port the server binds to. The server picks the
port from the first of these that provides one:

1. `--port` on the command line;
2. `port` in the project's `.crystal/profile.json`;
3. `port` in `~/.crystal/projects.json` for the project directory;
4. otherwise a free port is selected and stored in `~/.crystal/projects.json`.

If a configured port is already in use, startup fails instead of switching
to another port:

```console
$ crystal-lattice --server --port 9000
[crystal-lattice] Port 9000 configured in --port is already in use (held by pid 4242). Stop the process using it or configure a different port.
```

The exit code is `2`. Sockets left over from a previous run of the same
server (`TIME_WAIT` state after closing connections) do not count as "in
use", so restarting shortly after stopping works on the same port.

## Register a project

Run `install` from anywhere and name the project directory explicitly. The
directory is the project: its profile (name, port, bridge id) is resolved
exactly as when you start the server there.

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --enable-bridge --port 8123
name: iocharts
state: running
detail: HTTP health check passed
...
```

`--here` registers the current directory instead:

```console
$ cd ~/Dev/iocharts
$ crystal-lattice service install --here --enable-bonjour
```

One of `--project-dir` or `--here` is required; the current directory is
never assumed, so an accidental `install` cannot register a project you did
not mean.

`install` accepts the same server flags as a manual start: `--host`,
`--port`, `--enable-bonjour`, `--bonjour-port`, `--bonjour-service-name`,
`--enable-bridge`, `--bridge-url`, `--bridge-display-name`,
`--bridge-location`, `--bridge-local-http-base`, `--bridge-http-base`,
`--bridge-server-id`, `--bridge-exit-on-superseded`, `--bridge-local-guard`,
and `--bridge-takeover-local`. Only the flags you pass are recorded.

### Service names

The default service name is the project profile name as a slug (`Crystal
Lattice` becomes `crystal-lattice`). Pass `--name` to choose another. Names
are 1–64 lowercase letters, digits, dots, or hyphens, and must start and end
with a letter or digit. A name already used for another directory is
rejected. To register the same directory again, `uninstall` it first.

## Control a service

```console
$ crystal-lattice service status --name iocharts
$ crystal-lattice service stop --name iocharts
$ crystal-lattice service start --name iocharts
$ crystal-lattice service restart --name iocharts
$ crystal-lattice service logs --name iocharts --follow
$ crystal-lattice service reinstall --name iocharts --network
$ crystal-lattice service list
```

`status` without `--name` lists every service. Its exit code is `0` only
when the service is `running`.

`install`, `start`, and `restart` wait until the server answers
`GET /api/health`. The first start of a workspace installs its plugins,
which can take a long time, so they wait for up to an hour while the server
is alive. They give up earlier, and exit non-zero, when no process is
running or when the server was started three times without answering. A
failed `install` also removes what it registered with the service manager,
so nothing keeps retrying in the background.

While waiting, the commands print each change of what the server is doing:

```text
waiting: installing plugin: /Users/me/Dev/iocharts/plugins/tools (3 of 12)
waiting: starting; health check pending
```

Press `Ctrl+C` to stop waiting. The service is left as it is, starting in
the background; the output says how to check on it and how to stop it.

States reported by `status`:

| State | Meaning |
|---|---|
| `running` | The server answers `GET /api/health` on its port. |
| `starting` | Processes are up but health does not answer yet: for the first 30 seconds, or for as long as the server reports that it is preparing its plugins. `detail` says which, and which plugin. |
| `degraded` | Processes are up but health does not answer. See the service log. |
| `stopped` | Installed, no process running. Also when the Python the service was installed with no longer exists; `runtime missing` says so. Also when another program holds the port while nothing of this service runs; `port in use` says so. |
| `failed` | The last run exited with an error. See the service log. |
| `not_installed` | No service definition exists. |

### Machine-readable output

Add `--json` to any verb except `run` for a stable document:

```console
$ crystal-lattice service status --name iocharts --json
```

```json
{
  "action": "status",
  "address": {
    "host": "0.0.0.0",
    "local_url": "http://127.0.0.1:8123",
    "network": true,
    "network_url": "http://192.168.1.20:8123",
    "port": 8123
  },
  "application_log_file": "/Users/me/Dev/iocharts/.crystal/crystal.log",
  "backend": "launchd",
  "backend_installed": true,
  "backend_running": true,
  "bridge": {
    "enabled": false,
    "name": null,
    "server_id": null,
    "state": null,
    "url": null
  },
  "detail": "HTTP health check passed",
  "discovery": {"enabled": false, "name": "iocharts"},
  "healthy": true,
  "last_exit_status": null,
  "log_file": "/Users/me/.crystal/services/iocharts/service.log",
  "log_level": null,
  "name": "iocharts",
  "pid": 51234,
  "port": 8123,
  "port_in_use": false,
  "project_dir": "/Users/me/Dev/iocharts",
  "runtime_missing": false,
  "services_root": "/Users/me/.crystal/services",
  "startup_action": "check",
  "startup_detail": "starting; health check pending",
  "startup_index": 12,
  "startup_phase": "starting",
  "startup_plugin": "/Users/me/Dev/iocharts/plugins/tools",
  "startup_total": 12,
  "state": "running",
  "success": true,
  "supervisor_pid": 51233
}
```

While the server is preparing its plugins, `state` is `starting` and
`startup_phase` is `preparing_plugins`; `detail` and `startup_detail` read
`preparing plugins: <plugin> (3 of 12)` or `installing plugin: <plugin> (3 of
12)`. The `startup_*` keys describe the running server only; a server that
runs a release without the startup record reports none of them.

`address`, `discovery`, and `bridge` say how a client can reach the server,
and `port_in_use` whether another program holds its port while nothing of
the service runs. They are described under
[Connect from other devices](connecting-from-other-devices.md).

Failures use `"success": false` with an `"error"` message and exit code `1`
(`2` for invalid usage or a busy configured port).

## What is stored

Each service lives in `~/.crystal/services/<name>/`:

| File | Content |
|---|---|
| `definition.json` | Project directory, launch command, recorded server flags, port, backend, allowlisted environment, log level. |
| `run.json` | Supervisor and server pids while running. |
| `startup.json` | What the server is doing before it answers, while it is starting. |
| `service.log` | Supervisor and server output. `service logs` reads this file. At each start, a log above 10 MB is moved aside as `service.log.1`. |

The directory defaults to `~/.crystal/services` and can be moved with the
`CRYSTAL_SERVICES_DIR` environment variable.

### Environment and secrets

Service managers start the server without your shell profile. The
definition therefore records the values the server and its tools need:
`HOME`, `PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TMPDIR`, `SSL_CERT_FILE`,
`SSL_CERT_DIR`, `NO_PROXY`, proxy variables without embedded credentials,
and the launcher variables (`PYTHONPATH`, `CRYSTAL_RUNTIME_LAYOUT`,
`CRYSTAL_PLUGIN_PYTHON`, …) that reproduce your installation.

Secrets are never recorded: variables whose names contain `KEY`, `TOKEN`,
`SECRET`, `PASSWORD`, `CREDENTIAL`, `AUTH`, or `PRIVATE` are skipped, and so
are proxy URLs with a username or password. Put API keys in a `.env` file
the application already loads: `.crystal/.env` in the project, the config
directory's `.env`, or `~/.crystal/.env`.

## Remove a service

```console
$ crystal-lattice service uninstall --name iocharts
```

`uninstall` stops the service, removes it from the service manager, and
deletes `~/.crystal/services/<name>/` including its log. The project's own
configuration is untouched: `.crystal/` in the project,
`.crystal/profile.json`, and the project's entry in
`~/.crystal/projects.json` stay as they are.

## Health endpoint

The server answers `GET /api/health` with `200` and `{"status": "ok"}` once
it is serving. Frontends and `service status` use it as a liveness check.

## Platform notes

### macOS (launchd)

`install` creates a LaunchAgent at
`~/Library/LaunchAgents/dev.crystallattice.server.<name>.plist` and loads it
in your `gui` launchd domain. The agent starts at login (`RunAtLoad`) and is
restarted by launchd whenever it exits (`KeepAlive`, at most every 5
seconds). The recorded environment is written to the plist, because launchd
does not load your shell profile.

`stop` unloads the agent and waits until its processes are gone; the plist
stays, so `start` simply loads it again. `restart` tells launchd to kill and
restart the agent. `uninstall` unloads it and removes the plist.

The service starts when you log in, not before: the server runs with your
user account and your `~/.crystal`. After upgrading the CLI, run
`crystal-lattice service restart --name <name>` so the service runs the new
version.

If the server does not answer `GET /api/health` while `install` waits (see
above), the agent is unloaded again (otherwise launchd would keep retrying)
and the definition and log are kept. The error names why the wait ended:

```console
$ crystal-lattice service install --project-dir ~/Dev/broken --json
{
  "error": "the server was started 3 times without answering; the launchd unit was removed and the definition kept; see /Users/me/.crystal/services/broken/service.log",
  ...
}
```

### Linux (systemd user units)

`install` writes a user unit next to the service
(`~/.crystal/services/<name>/crystal-lattice-<name>.service`), links it into
`~/.config/systemd/user/`, reloads the user manager, enables it, and enables
lingering for your user with `loginctl enable-linger` so the unit starts at
boot without a login. The unit has `Restart=on-failure` (3 s) and the
recorded environment as `Environment=` lines, because a user manager started
at boot does not load your shell profile.

`stop` stops the unit and waits for its processes; `start` and `restart` map
to `systemctl --user`; `uninstall` stops, disables, and removes the link and
the unit. When lingering cannot be enabled (for example `loginctl` is
denied), the service still starts and stops on demand and `status` reports
that it will not start at boot.

Lingering needs `systemd-logind`; on desktop distributions that is always
present. After upgrading the CLI, run
`crystal-lattice service restart --name <name>`.

### Windows (Task Scheduler)

`install` creates a per-user scheduled task `Crystal Lattice\<name>` with a
logon trigger for your account; no administrator rights are needed. A task
cannot start before you sign in: there is no start-at-boot on Windows yet.
The task runs the supervisor as `pythonw.exe` without a console window, and
the server is started without one as well, so nothing flashes on screen at
logon and no window stays open.

Task Scheduler does not restart a task whose program exits with an error, so
on Windows the supervisor restarts the server itself: after 3 seconds, with
the delay doubling up to a minute for a server that keeps failing. The
restart is recorded in the service log:

```text
[service demo] server exited with status 3 after 0s; restarting in 3s
```

`stop` ends the task and the server exits with it; `start` runs the task on
demand; `restart` ends and runs it again. `uninstall` deletes the task and
the service directory. `status` reads the task state through PowerShell,
because the text output of `schtasks /query` depends on the display
language.

`install` and the logon start are verified on Windows 11 for ARM in a
virtual machine (see [Verifying](development/service-verification.md)).


## The log level of a service

Each service has its own log level, so that one workspace can log debug
detail while the others stay quiet:

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --log-level DEBUG
$ crystal-lattice service set-log-level --name iocharts --level DEBUG
$ crystal-lattice service set-log-level --name iocharts --level default
```

The level is stored with the service and reaches the server as `LOG_LEVEL`
the next time it starts; `set-log-level` does not restart it:

```console
$ crystal-lattice service restart --name iocharts
```

`status` shows it as `log level` (`log_level` in JSON); `default` is the
server's own level. See [Logging](logging.md) for what each level holds.
`reinstall` keeps the level, as it keeps everything the definition holds.

## Install a service again

`reinstall` installs a service again from its own definition, with the
command-line tool in use:

```console
$ crystal-lattice service reinstall --name iocharts
```

Nothing else is needed to move a service to a tool that was installed into
another location, or to install one again whose recorded tool is gone
(`runtime missing`). The folder, the environment, the log level, and every
recorded option stay as they were. A running service is stopped and started
again; one that was stopped stays stopped.

The same verb changes how other devices can reach a workspace; see
[Connect from other devices](connecting-from-other-devices.md).

## Upgrades

The definition stores the launch command of the installation that ran
`install` (`python -m agent_terminal_app`). Upgrading the CLI does not
change existing definitions; restart a service to run the upgraded code. If
you reinstall the CLI into a different location, run
`crystal-lattice service reinstall --name <name>`: it writes the launch
command of the tool in use and keeps everything else.
