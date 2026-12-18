# Management application and installers

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Build the Crystal Lattice management application with Tauri, make it find or
install the CLI, and ship it in three installer forms on Windows, macOS, and
Linux. The application lives in the notification area and offers a window: it
lists workspaces and installs, starts, stops, restarts, and removes each
workspace's server as a service. It also delivers the CLI changes it depends
on: a published startup phase, an accurate `service status`, a wait that lasts
while a start progresses, and version reporting.

This is the first subtask. It contains every prerequisite it really depends
on. Independent CLI improvements are in
`tasks/20261218-first-run-install-and-start/020-terminal-startup-visibility.md`.

## Requirements checklist

### The application

- [ ] **APP-101 — Tray.** On Windows, macOS, and Linux the application shows
      an icon in the notification area, menu bar, or system tray. Its menu
      lists the user's workspaces with their current state and offers, for
      each, start, stop, restart, open, logs, copy address, and remove.
- [ ] **APP-102 — Workspaces window.** A window lists the workspaces with
      name, folder, state, and address and offers the same actions, plus
      adding a workspace.
- [ ] **APP-103 — Adding a workspace.** The user chooses a folder and
      confirms a name, a port, and whether other devices on the network may
      reach the server. The application then installs that workspace's server
      as a service through the CLI and follows the result to "running" or to
      a failure with its reason.
- [ ] **APP-104 — States.** The application shows each workspace's real
      state: installing plugins (with progress), starting, running,
      degraded, stopped, failed, and needs attention (for example the CLI or
      its runtime is missing, or the configured port is busy). Its text agrees
      with `crystal-lattice service status`.
- [ ] **APP-105 — Finding the CLI.** The application looks for a CLI in a
      fixed order: an explicit setting, the runtime the application installed,
      `crystal-lattice` on `PATH`, then known default locations. It always
      shows which CLI and version it uses and lets the user choose another.
- [ ] **APP-106 — Setting up the CLI.** When no CLI is found, the application
      offers to install one into the stable location (INS-102), from a copy
      bundled with the installer when there is one and otherwise by download.
- [ ] **APP-107 — Specification.** The application's behavior is defined in a
      package-owned specification that the user confirms before the build and
      that stays accurate to the delivered behavior.

### Installers and the CLI location

- [ ] **INS-101 — Three forms.** On every supported system and architecture
      three forms exist: application only, CLI only, and application with
      CLI.
- [ ] **INS-102 — Stable CLI location.** A CLI runtime installed by the
      application lives outside the application at a stable location, with
      versioned directories behind a `current` link. After a CLI upgrade an
      installed service keeps working, and a restart runs the upgraded
      version.
- [ ] **INS-103 — Upgrade and removal.** Upgrading keeps the user's
      workspaces, application settings, services, and user state.
      Uninstalling removes program files and leaves user-owned data.
- [ ] **INS-104 — Signing.** Windows installers and the Windows application
      are signed with Azure Artifact Signing. The macOS application is signed
      with Developer ID and notarized.

### CLI changes the application depends on

- [ ] **STA-101 — Startup phase.** While a server prepares to serve,
      including while it installs plugins, it publishes its current phase and
      progress where `crystal-lattice service status` can report it.
- [ ] **STA-102 — Status and wait.** `crystal-lattice service status` reports
      that phase as state and detail while the server is progressing.
      `install`, `start`, and `restart` keep waiting while progress
      continues, up to an upper limit, and do not report a progressing start
      as failed.
- [ ] **STA-103 — Version.** `crystal-lattice --version` prints the CLI
      version, and a machine-readable form is available.
- [ ] **STA-104 — Missing runtime.** When a service's recorded interpreter no
      longer exists, `crystal-lattice service status` reports that clearly,
      and the application shows the workspace as needing attention.

### Acceptance

- [ ] **ACC-101 — Clean machines.** On a clean Windows system (x64 and
      ARM64), a clean macOS system, and a clean Linux system, a person or a
      scripted run installs each published form, completes first use from the
      application, finds the workspace server healthy, and finds it running
      again after sign-in or reboot. Uninstalling removes program files and
      leaves user-owned data. Parts that need human judgment (the tray icon is
      visible, the first run is understandable) are confirmed by the user.

## Open requirement questions

Inherited from the parent task; none is answered here.

- **Q-1** Release line of the application (own tag or shared with the CLI).
- **Q-3** What the first successful use is, given that the mobile app is
  TestFlight-only and the web UI is unreleased.
- **Q-4** macOS CLI location: per-user or system-wide.
- **Q-5** Linux package format for the application.
- **Q-6** Product name. The Electron application of the web UI task is called
  "the Crystal Lattice desktop product".
- **Q-8** Which startup phases are reported: plugin installation only, or also
  plugin verification and other preparation.
- **Q-9 — Start at sign-in.** Should the application start automatically at
  sign-in? Recommended for a tray application, but not decided.
- **Q-10 — Uninstalling with services.** What happens to installed workspace
  services and to the application's own sign-in entry when the application or
  the CLI is uninstalled? No behavior is specified; none is assumed.
- **Q-11 — Upper wait limit.** STA-102 needs a limit. Its value is not
  specified.

## Decisions recorded

- **D-1** Built with Tauri; lives in `desktop/crystal-lattice-manage`.
- **D-2** Windows installation is per-user.
- **D-3** Stable CLI location with a `current` link; paths are decided in the
  execution plan.
- **D-5** Windows code signing uses Azure Artifact Signing.
- **D-6** All three systems are in scope.
- **D-9** CLI setup and installers belong to this subtask; acceptance belongs
  here; the task updates the documentation that owns its behavior.
- **D-10 (proposed, not confirmed)** The application never owns a server
  process; it calls `crystal-lattice service`.

## Scope

In scope: the application, the CLI changes listed above, the three installer
forms, signing, acceptance, and the documentation pages they own.

Proposed exclusions from the planning discussion, not objected to: chat or
the web UI inside the application, auto-update of the application, plugin
management, editing provider credentials, and Microsoft Store or MSIX
packaging (see F-7).

## Supporting details

### Facts: how the application reaches the CLI

- **F-1 — `service` has machine-readable output.** `crystal-lattice service
  list --json` returns a JSON array of status documents; each other verb
  returns one document. A failure is `"success": false` with an `"error"`
  message and exit code 1 (2 for invalid usage or a busy configured port). A
  status document carries `name`, `state`, `detail`, `port`, `project_dir`,
  `pid`, `supervisor_pid`, `healthy`, `log_file`, `backend`, `backend_running`,
  and `last_exit_status`.
- **F-2 — Starting a server from a graphical process.** Run the runtime's
  interpreter directly: `python\Scripts\python.exe -m agent_terminal_app
  service <verb> --json` on Windows, `bin/crystal-lattice` or `python -m
  agent_terminal_app` elsewhere. Do not spawn the `crystal-lattice.cmd`
  launcher: it needs a shell, and a shell opens a console window.
- **F-3 — No HTTP management.** The server exposes no service endpoints
  (`application/python/agent_terminal_app/server.py`). Management goes
  through the CLI.
- **F-4 — Workspace registry is not a workspace list.** `~/.crystal/
  projects.json` is written whenever the CLI runs in a directory. The
  developer's file held 233 stale test entries. The application keeps its own
  list.
- **F-5 — State today.** States are `running`, `starting`, `degraded`,
  `stopped`, `failed`, and `not_installed`. `starting` lasts 30 seconds
  (`application/python/agent_terminal_app/service/status.py:39`), then a
  server that is still preparing is reported `degraded`.

### Facts: the CLI

- **F-6 — No version flag.** `crystal-lattice --version` is not accepted and
  prints the usage text. `--runtime-layout-json` exists.
- **F-7 — Windows service mechanism.** A per-user Task Scheduler task with a
  logon trigger; no administrator rights; the supervisor runs as
  `pythonw.exe`. It starts at sign-in, not at boot. A packaged (MSIX)
  application cannot simply register such tasks, which is why MSIX and the
  Store are excluded.
- **F-8 — Archive contents.** Each release archive is 92 to 110 MB and
  contains the Python runtime, the application, and built-in plugin sources.

### Facts: Tauri

- **F-9 — Prototype measurements.** See F-7 and F-8 of the parent task: a
  5.4 MB tray-only macOS application using 69 MB; Linux needs WebKitGTK and
  the app indicator at run time.
- **F-10 — Toolchain.** Rust 1.94 or later is required by the current Tauri
  dialog plugin. The repository's default Rust toolchain on the developer
  machine was 1.93.1, with 1.99.1 installed beside it.
- **F-11 — Windows tray placement (assumption, not verified).** Windows 11
  puts a new application's tray icon in the hidden overflow area until the
  user moves it.

### Constraints to preserve

- The current installer contract, defined and accepted in
  `tasks/20260913-cross-platform-cli-installation.md`: install paths may share
  helpers and immutable archives, but not mutable home, config, plugin,
  download, installation, or command-directory state.
- C-2, C-3, C-5, and C-7 of the parent task.
- The service-management specification at
  `application/python/docs/development/specifications/service-management/`.

### Documentation owned by this subtask

A user page for the management application and its package `README.md` and
`AGENTS.md`; the installation guides in `application/python/docs/`
(`installation.md` and its three platform pages), `quickstart.md`, and
`service.md` (status states, phases, and the "Upgrades" section, which is
inaccurate for the public installers today); `docs/development/releases.md`
for the new release path. The specification file set is listed in the parent
task and needs approval before creation.

### Environment

For acceptance, see F-13 of the parent task. The Windows VM was stopped on
2026-12-18; nothing of this subtask has been run on Windows yet.
