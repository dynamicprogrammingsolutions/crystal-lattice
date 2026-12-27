# Terminal and HTTP application documentation

The `crystal-lattice-cli` package provides the `crystal-lattice` command,
terminal interface, HTTP API, local discovery, and bridge connectivity.

## Start here

- [Installation](installation.md): choose macOS/Linux, native Windows
  PowerShell, or manual archive installation.
- [Install on macOS or Linux](installation-macos-linux.md): Bash installer,
  PATH selection, updates, removal, and troubleshooting.
- [Install on Windows](installation-windows.md): native PowerShell, user PATH,
  Command Prompt, Git Bash, updates, and troubleshooting.
- [Manual installation](installation-manual.md): choose, extract, run, and
  optionally place a release archive on PATH.
- [Quickstart](quickstart.md): install the command, start the local server, and
  verify its HTTP endpoint.
- [Running the server as a service](service.md): honor configured ports,
  register a project with `crystal-lattice service`, control it from the
  command line, and read its status and logs.
- [Local headless agent runs](headless-agent-runs.md): call configured agents
  from Python or one-shot CLI commands, observe bounded activity, continue
  sessions, load compact history, and inspect live or snapshot views.
- [Session and message queries](session-data-query.md): enumerate
  plugin-filtered sessions, project canonical message fields with JSONPath,
  and compose JSON or grep-friendly shell workflows.
- [Logging](logging.md): what the console shows and what the application
  log holds, their levels, where the log is, and a service's own level.
- [Connect from other devices](connecting-from-other-devices.md): how a
  phone or the desktop application reaches a workspace: on this network by
  address, by automatic discovery (experimental), or from anywhere through a
  bridge.
- [Terminal guide](terminal.md): use slash commands, indexed message headers,
  progress indicators, compact tool results, message history, and terminal
  configuration.
- [Application configuration](configuration.md): configuration layers and
  focused guides for plugins, placeholders, mixins, variants, and system
  messages.
- [Plugin configuration](configuration-plugins.md): package specs, enablement,
  installation policy, Node tools, and Bash tools.
- [Configuration mixins](configuration-mixins.md): reusable fragments and
  recursive shallow/deep merge behavior.
- [Configuration includes](configuration-includes.md): merge external JSON
  files into any config object with `$include`.
- [Configuration variants](configuration-variants.md): model-selected
  request, UI, beta, and feature configuration.
- [Session snapshots](session-snapshots.md): manual and automatic recovery
  points, readonly selection, restoration, storage, and deletion.
- [Package README](../README.md): installation, terminal, HTTP/mobile
  connectivity, cloud, distribution, and release guidance.

## Development

- [Application runtime development](development/index.md): request execution,
  operation ownership, terminal/HTTP feature patterns, and runtime integration.

Cross-package SDK, event, and protocol documentation remains linked from the
[repository documentation](../../../docs/index.md).