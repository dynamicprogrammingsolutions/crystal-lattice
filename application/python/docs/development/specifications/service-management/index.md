# Service management specification

This application-owned specification defines the target behavior of running
a Crystal Lattice project server as a managed operating-system service and
the project port resolution it depends on.

It covers:

- the `crystal-lattice service` command group and its JSON output;
- the per-service definition stored under `~/.crystal/services/`;
- the foreground `service run` entry point that the operating-system service
  manager executes;
- the per-OS service managers: macOS launchd LaunchAgents, Linux systemd user
  units, Windows Task Scheduler tasks;
- start at login or boot, restart after abnormal exit, stop, status, logs,
  and uninstall;
- environment and secret handling for a service session;
- honoring a configured project port instead of silently replacing it;
- verifying the lifecycle natively on each OS and from macOS against Linux
  (Docker) and Windows (a UTM VM).

The application package owns this contract because it owns the `crystal-lattice`
command, the HTTP server it runs, project profile resolution, and the
installer layouts the service definition refers to.

This is a target specification. Current package-user and implementation
documentation describes the behavior only after the corresponding
requirements are implemented and verified. Items marked **Not resolved** are
intentionally left open; they are decided in the owning task before the
affected part is implemented, and this specification is updated in the same
change.

## Goals

- Let a user register a project directory once and have its server start at
  login or boot, survive crashes, and be controlled from the command line.
- Support several project directories as separate services at the same time.
- Use the native service manager of each OS; no custom supervisor process and
  no third-party supervisor dependency.
- Give every verb machine-readable output so a desktop or mobile app can
  drive the installed CLI instead of re-implementing service management.
- Never record secrets in service state.
- Make a configured project port the port the server binds to, and make a
  busy configured port a clear failure instead of a silent substitution.
- Run the same lifecycle verification natively on each OS and remotely from a
  macOS host.

## Non-goals

- A desktop or mobile user interface for service management.
- A custom daemon or supervisor, or supervisord/pm2.
- Running the interactive console as a service.
- A true pre-logon Windows service; it is tracked as an optional follow-up
  (`tasks/20261212-crystal-lattice-service-management/050-windows-pre-logon-service.md`).
- Log rotation.
- Changing how project profiles are stored, other than port resolution.

## Vocabulary

- **Project directory**: the working directory a `crystal-lattice` server is
  started from. Project settings (name, port, bridge server id) resolve from
  this directory.
- **Service**: one registered project directory with a fixed server command
  line, identified by a service name.
- **Definition**: the persisted record of a service under
  `~/.crystal/services/<name>/definition.json`.
- **Backend**: the OS service manager that starts and supervises
  `crystal-lattice service run`: launchd, systemd, or Task Scheduler.
- **Unit**: the backend's own artifact (plist, unit file, scheduled task).
- **Supervisor process**: the `crystal-lattice service run` process the
  backend starts; it owns the actual server child process.

## Specification documents

- [Technical specification](technical-spec.md)
- [Requirements and evidence](requirements.md)

## Related current documentation

- [Terminal guide](../../../terminal.md)
- [Application configuration](../../../configuration.md)
- [Configuration placeholders and `.env` loading](../../../configuration-placeholders.md)
- [CLI distribution verification specification](../cli-distribution/index.md)
- [CLI distribution implementation and verification](../../cli-distribution.md)

## Task

`tasks/20261212-crystal-lattice-service-management/000-main.md`
