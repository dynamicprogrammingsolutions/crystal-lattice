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
      each, start, stop, restart, logs, copy address, and remove. It offers
      open for a running workspace when the server offers the web application
      at an address.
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
      with `crystal-lattice service status`. (Every state but a busy port is
      built; the busy port and **Reinstall the service** are built in 027.)
- [x] **APP-105 — Finding the CLI.** The application looks for a CLI in a
      fixed order: an explicit setting, the runtime the application installed,
      `crystal-lattice` on `PATH`, then known default locations. It always
      shows which CLI and version it uses and lets the user choose another.
- [x] **APP-106 — Setting up the CLI.** When no CLI is found, the application
      offers to install one into the stable location (INS-102), from a copy
      bundled with the installer when there is one and otherwise by download.
- [ ] **APP-107 — Specification.** The application's behavior is defined in a
      package-owned specification that the user confirms before the build and
      that stays accurate to the delivered behavior.

### Installers and the CLI location

- [ ] **INS-101 — Three forms.** On every supported system and architecture
      three forms exist: application only, CLI only, and application with
      CLI.
- [x] **INS-102 — Stable CLI location.** A CLI runtime installed by the
      application lives outside the application at a stable location, with
      versioned directories behind a `current` link. After a CLI upgrade an
      installed service keeps working, and a restart runs the upgraded
      version.
- [ ] **INS-103 — Upgrade and removal.** Upgrading keeps the user's
      workspaces, application settings, services, and user state.
      Uninstalling removes program files and leaves user-owned data. It also
      leaves installed workspace services running and says so; a separate
      choice removes them.
- [ ] **INS-104 — Signing.** Windows installers and the Windows application
      are signed with Azure Artifact Signing. The macOS application is signed
      with Developer ID and notarized.
- [x] **INS-105 — Start at sign-in.** The application offers to start at
      sign-in, switched on when it was installed from the combined installer.
- [ ] **INS-106 — Dock icon as a build setting.** On macOS, whether the
      application shows a Dock icon is set for each build preset. In a bundle
      with the desktop application, the icon opens that application. In the
      management-only build it follows a setting.

### CLI changes the application depends on

- [ ] **STA-101 — Startup phase.** While a server prepares to serve, it
      publishes its current phase and progress where
      `crystal-lattice service status` can report it. Preparation covers
      checking and installing plugins; each names the current plugin and its
      position.
- [ ] **STA-102 — Status and wait.** `crystal-lattice service status` reports
      that phase as state and detail while the server is progressing.
      `install`, `start`, and `restart` keep waiting while progress
      continues and do not report a progressing start as failed. Plugin
      installation can take a very long time, so any upper limit on that wait
      is at least one hour.
- [ ] **STA-103 — Version.** `crystal-lattice --version` prints the CLI
      version, and a machine-readable form is available.
- [ ] **STA-104 — Missing runtime.** When a service's recorded interpreter no
      longer exists, `crystal-lattice service status` reports that clearly,
      and the application shows the workspace as needing attention.
- [ ] **STA-105 — In control during a long start.** While a start is in
      progress, including a long plugin installation, the user can stop it,
      restart it, and read its errors, from the command line and from the
      application.

### Acceptance

- [ ] **ACC-101 — Clean machines.** On a clean Windows ARM64 system, a clean
      macOS system, and a clean Linux system, a person or a scripted run
      installs each published form, completes first use from the
      application, finds the workspace server healthy, and finds it running
      again after sign-in or reboot. Uninstalling removes program files and
      leaves user-owned data. Windows x64 is covered by building its
      installers and by assuming nothing specific to an architecture beyond
      file layout; it is not exercised before release. Parts that need human
      judgment (the tray icon is visible, the first run is understandable) are
      confirmed by the user.

## Open requirement questions

### Still open

They are revisited when the stage that depends on them starts.


### Answered on 2026-12-18

- **Q-1** The application has its own release line.
- **Q-3** The first run shows how to connect the mobile application and, when
  the server offers the web application, offers to open it. A workspace's
  bare address is not something to open.
- **Q-6** The application is called "Crystal Lattice Manage". The name may be
  revisited when it ships in other combinations.
- **Q-8** Preparation is reported as well as installation.
- **Q-9** Start at sign-in is offered, switched on in the combined installer.
- **Q-10** Uninstalling leaves installed workspace services running and says
  so; a separate choice removes them.
- **Q-11** Any upper limit on the wait is at least one hour. The user stays in
  control during a long start (STA-105).
- **Q-11b** No limit for one plugin's installation. The overall wait of an
  hour stands.
- **Q-10-1** (2026-12-21) The service command installs a service again from
  its own definition: `service reinstall`. Built in 027 (CON-109), which also
  uses it to change how a workspace can be reached.
- **Q-10-2** (2026-12-21) A busy port is reported like a missing runtime.
  Built in 027 (CON-111).
- **Q-12** Windows ARM64 is the acceptance system. Windows x64 is not
  exercised before release; real users test it, and the task can be reopened
  if an issue appears.
- **Q-13** You open the Azure Artifact Signing account; you are told when
  stage D reaches signing.
- **Q-14** The existing Developer ID credentials are reused.
- **Q-16** The Dock icon on macOS is a build setting, set for each build
  preset. In a bundle that contains the desktop application, the Dock icon
  opens it. In the management-only build it may be a user setting; its
  default can change once it is known what most users want.
- **Q-4** Per-user, as on Windows and Linux: versioned directories for the
  tool under `~/.local/opt/crystal-lattice-cli/` behind a `current` link,
  and the command in `~/.local/bin`.
- **Q-5** A `.deb` and an AppImage.
- **Q-9b** Start at sign-in is off in the application-only form and on in
  the combined installer, asked at first run in both; one constant per
  build preset.

## Decisions recorded

- **D-1** Built with Tauri; lives in `desktop/crystal-lattice-manage`.
- **D-2** Windows installation is per-user.
- **D-3** Stable CLI location with a `current` link; paths are decided in the
  execution plan.
- **D-5** Windows code signing uses Azure Artifact Signing.
- **D-6** All three systems are in scope.
- **D-9** CLI setup and installers belong to this subtask; acceptance belongs
  here; the task updates the documentation that owns its behavior.
- **D-10** The application never owns a server process; it calls
  `crystal-lattice service`. Confirmed at Checkpoint 1.
- **D-11** The application has its own release line (Q-1).
- **D-12** The application is called "Crystal Lattice Manage" (Q-6).
- **D-13** A start that is progressing gets at least an hour; the user can
      stop, restart, and read errors meanwhile (Q-11, STA-105).
- **D-14** A workspace is an installed service. A service installed from the
      command line appears in the application, and the application keeps no
      list of its own (confirmed at Checkpoint 1).
- **D-15** The application calls the CLI through its launcher. The launcher
      sets the environment a service records, so a bare interpreter call is
      not equivalent.
- **D-16** Whether the application shows a Dock icon on macOS is set per
      build preset and kept easy to change (Q-16).
- **D-17** The stable location of the command-line tool is per-user on all
      three systems (Q-4). The system-wide plan of
      `tasks/20260820-macos-desktop-distribution/` is not followed by this
      task.
- **D-18** On Linux the application ships as a `.deb` and an AppImage (Q-5).
- **D-19** Defaults that differ between presets, such as start at sign-in
      and the Dock icon, are one constant per build preset (Q-9b, Q-16).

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

### Prototype available

A tray-only Tauri prototype was built and measured on 2026-12-18. Its source
is kept outside git in this worktree's ignored scratch space:
`tmp/first-run-prototype/tauri-tray/`. It has a tray icon, a two-level menu
with separators and action ids, an icon drawn in code (no image decoder), and
`tauri-plugin-dialog` and `tauri-plugin-shell` as dependencies. It built as a
5.4 MB macOS application. Its `Cargo.lock` pins the crate versions recorded in
F-9. It has no window, no UI code, and no CLI access; it is a starting point
for the tray and the build configuration, not a base to grow without review.

## Execution plan

Status: Approved

### Design

#### What the user gets

One Tauri application, one binary per system and architecture, shipped in
three forms that differ only in what the installer carries:

| Form | Installer payload | On first run |
|---|---|---|
| Application only | The application | The application offers to set up the CLI |
| CLI only | A CLI installer (the released archive wrapped in NSIS on Windows) | Nothing changes for users of the script installers |
| Application with CLI | The application plus one CLI archive as a resource | The application installs the CLI from the bundled copy, without a download |

The application is the tray and one window. It does not run servers. It calls
`crystal-lattice service` for every service operation, so the service
command stays the single place that knows about service managers (D-10).

#### Components and responsibilities

**`desktop/crystal-lattice-manage`** (new package, an npm workspace member,
owner of the application):

| Part | Responsibility |
|---|---|
| `src-tauri/src/cli.rs` | Locate the CLI in the fixed order of APP-105; run `service <verb> --json` through the launcher; parse the document; apply timeouts; never open a console window |
| `src-tauri/src/services.rs` | The workspaces: the installed services, read through `service list --json`. The application keeps no list of its own |
| `src-tauri/src/state.rs` | Map a status document to the application's state and its text (APP-104) |
| `src-tauri/src/tray.rs` | Build and refresh the tray menu from the list and the states |
| `src-tauri/src/settings.rs` | CLI location override, detected CLI and version, start at sign-in |
| `src-tauri/src/setup.rs` (stage C) | Install a CLI into the stable location from a bundled archive or a download |
| `src/` (TypeScript, React, Vite) | The window: workspaces, add-workspace dialog, log view, settings, and the first-run screens |

The UI stack follows the repository's other frontends (React, TypeScript,
Vite). The application depends on no other workspace package: it talks to the
CLI, not to the server's HTTP API.

CLI calls are made from Rust through the launcher, with arguments passed as
a list and no shell on macOS and Linux. The launcher is what a terminal user
runs: it exports the environment that a service records, so a call to the
bare interpreter is not equivalent. The prototype's shell plugin is not
needed; the dialog plugin stays for the folder picker.

**CLI changes** (`application/python`, `core/python`), each the smallest that
satisfies its requirement:

- **Version.** `crystal-lattice --version` prints one line to stdout.
  `crystal-lattice version --json` prints a document with the package name,
  the CLI version, the `agent-core` version, and the runtime layout.
- **Startup phase record.** A server started by the service supervisor writes
  `startup.json` into its service directory beside `run.json`. The supervisor
  passes the service directory to the server in the environment, as it
  already passes its own pid (`service/runner.py:106-115`). The record holds
  a schema version, the server pid, a phase, a text for people, an optional
  progress count, and a time. It is rewritten when the phase or the progress
  changes and removed when the server serves or exits.
- **Progress reporter.** `PluginContext` (`core/python/agent_app/plugin_sources/
  types.py:9`) gets an optional reporter. `PluginManager.resolve_all` reports
  each plugin with its position; the install strategy reports "installing"
  and "waiting". `AgentApplication` passes a reporter through. A normal
  foreground start passes none and behaves as today; 020 attaches the
  terminal renderer later.
- **Status.** `collect_status` reads the phase record when health fails. While
  the recorded server pid is alive and the record exists, the state is
  `starting` and the detail is the record's text, with its progress. The
  30-second window no longer applies to such a server.
- **Wait.** `_wait_for_health` (`service/cli.py:307`) keeps polling while the
  server is alive and in a startup phase, up to an upper limit (Q-11). A
  server that exits, or reaches the limit, is a failure as today.
- **Missing runtime.** A status document gains `runtime_missing`, true when
  the recorded interpreter no longer exists, and its detail says so.

#### Stable CLI location (INS-102)

The application installs the released archive, unchanged, under the same
root the script installers use, and adds a `current` link:

| System | Root | `current` |
|---|---|---|
| Windows | `%USERPROFILE%\.local\opt\crystal-lattice-cli\` | a directory junction to the version directory |
| macOS | `~/.local/opt/crystal-lattice-cli/` | a symbolic link (Q-4 may move the root) |
| Linux | `~/.local/opt/crystal-lattice-cli/` | a symbolic link |

The application and the command on `PATH` invoke the CLI through `current`.
A service definition then records an interpreter path through `current`, an
upgrade installs a new version directory and moves the link, a running
service is untouched, and a restart runs the new version. This relies on the
interpreter reporting the path it was started with, which must be confirmed
on Windows (see Additional implementation verification). The script
installers are not changed by this subtask.

#### Installers and signing (stage D)

- **Windows.** NSIS through Tauri's bundler, current-user install mode, one
  installer per architecture (x64, ARM64).
- **macOS.** An application bundle and a DMG, built for Apple silicon and
  Intel.
- **Linux.** deb and AppImage, unless Q-5 decides otherwise.
- **Signing.** Windows installers and the application are signed with Azure
  Artifact Signing during the release build. macOS uses the Developer ID
  Application identity and notarization that the React Native desktop
  application's release already uses, applied to this bundle. Unsigned
  candidates come first; signing follows once the account and credentials
  exist, which is work on your side.

#### Stages and checkpoints

| Stage | Delivers | Ends when |
|---|---|---|
| A | The specification of the application | You confirm the functionality and answer the questions it raises |
| B | The basic application: tray, window, add, start, stop, state | You have seen it working on macOS |
| C | CLI setup, stable location, phase record, status, wait, version | The application shows a fresh workspace reach "running" without a false failure |
| D | Installers in three forms, signing, release build | Signed installers for every target exist |
| E | Clean-machine acceptance, documentation finalized | ACC-101 is met or its gaps are recorded |

Stage A starts on approval of this plan. Each later stage starts when the
questions it depends on are answered; they are listed under "Implementation
decisions and open questions".

### Implementation decisions and open questions

**Material decisions in this plan.** They are approved with the plan; tell me
if any should be different.

- **M-1** The application calls the CLI from Rust through its launcher, as a
  user does, with arguments passed as a list. A `.cmd` launcher on Windows is
  started through `cmd.exe` with no console window. The prototype's shell
  plugin is dropped; the dialog plugin stays. (Corrected after Checkpoint 1:
  the launcher exports the environment a service records.)
- **M-2** The window uses React, TypeScript, and Vite, as the repository's
  other frontends do, and depends on no other workspace package.
- **M-3** Version output is `crystal-lattice --version` (one line) and
  `crystal-lattice version --json` (a document).
- **M-4** The startup phase is a `startup.json` in the service directory,
  written only by servers the supervisor started. Foreground starts do not
  write it.
- **M-5** Plugin resolution and installation report progress through an
  optional reporter. Without one, nothing changes; 020 attaches the terminal
  renderer.
- **M-6** "Making progress" means the recorded server pid is alive and its
  record exists.
- **M-7** The stable CLI location is the script installers' root plus a
  `current` link. The script installers themselves are not changed.
- **M-8** The combined installer carries the CLI archive as a resource and
  the application installs it on first run. Both forms use that one code
  path; the installer never places the CLI itself.
- **M-9** Window tests use the WebDriver tooling Tauri documents, where it
  supports the target. On Windows the window and tray are checked in the VM
  by a recorded run and by you.

**Decisions taken with the approval** (2026-12-18):

- **Q-8** Preparation is reported as well as installation, as one "preparing"
  phase naming the current plugin and its position.
- **Q-9** Start at sign-in is offered, switched on in the combined installer.
- **Q-10** Uninstalling the application leaves installed workspace services
  running and says so; a separate choice removes them.
- **Q-11** Any upper limit on the wait is at least one hour; the plan uses one
  hour. The user can stop, restart, and read errors during a long start
  (STA-105). No limit for one plugin's installation (Q-11b).
- **Q-1** The application has its own release line. Its tag names a published
  CLI release to bundle.
- **Q-6** The application is called "Crystal Lattice Manage".
- **Q-12** Windows ARM64 is the acceptance system. Windows x64 installers are
  built, and nothing specific to an architecture is assumed beyond file
  layout.
- **Q-13** You open the Azure Artifact Signing account when told.
- **Q-14** The existing Developer ID credentials are reused.

**Still open, with a recommendation where useful:**


**What each stage waits for:**

| Stage | Waits for |
|---|---|
| A | Nothing further |
| B | Nothing further |
| C | Nothing further for the CLI side |
| D | Your signing account |
| E | All answered |

### Documentation

| Stage | Pages | Reader |
|---|---|---|
| A | Package `README.md` and `AGENTS.md`; `docs/index.md`; the specification (`index.md`, `product-spec.md`, `requirements.md`); | Users and developers |
| C | `application/python/docs/service.md` (states, the phase, and "Upgrades" corrected: a restart runs the new version for a CLI behind `current`; otherwise services are installed again); `quickstart.md`; new rows in the service-management `requirements.md` and the matching `technical-spec.md` sections | Users and developers |
| D | `docs/development/releases.md`; the three installation pages; a pointer in the distribution sections of `application/python/README.md`; the shared specification "Distribution and first run" | Users and maintainers |
| E | Remove each `Not implemented` marker only after its text is verified; then add the package to `docs_site/packages.toml`, because target-only pages are not published | Users |

Target-only user text stays marked `Not implemented` until the behavior
exists.

### Task checklist

#### Stage A: specification

- [x] Create the package with `README.md`, `AGENTS.md`, `docs/index.md`, and
      the specification files approved with this plan.
- [x] Write `product-spec.md`: users, the tray, the window, the dialogs, the
      first run (CLI, workspace, connect), the daily use (start, stop, look),
      the states and their texts, the CLI lookup order, settings, and what is
      not in the first version.
- [x] Write `requirements.md` with the APP, INS, STA, and ACC requirements
      mapped to evidence.
- [x] Write user documentation with target-only sections marked
      `Not implemented`.
- [x] Checkpoint 1: you confirm the specification.

#### Stage B: basic application

- [x] Add the package to the npm workspace with its scripts (dev, build,
      type-check, lint, format, unit tests).
- [x] Implement `cli.rs`, `services.rs`, `state.rs`, and `settings.rs` with
      unit tests over recorded status documents.
- [x] Implement `tray.rs` from the prototype.
- [x] Implement the window: workspace list, add-workspace dialog, log view,
      and the start, stop, restart, copy-address, and remove actions. Open
      waits until the server offers the web application.
- [x] Add a Rust integration test, excluded from the default run, that uses
      the application's own code to install, check, and remove a service
      through a real CLI.
- [x] Checkpoint 2: you see the application working on macOS.

#### Stage C: CLI setup and startup phase

- [x] Add `--version` and `version --json`.
- [x] Add the progress reporter to plugin resolution and installation.
- [x] Write, update, and remove the phase record in the server.
- [x] Report the phase and `runtime_missing` in `service status`; extend the
      wait.
- [ ] Unit tests for each; extend the shared service lifecycle test body with
      a slow-start case. (The unit tests exist and a slow start was
      demonstrated on macOS; the slow-start case in the shared body is not
      written.)

  The body is `run_lifecycle` in `application/python/tests/service_harness.py`,
  run natively on each OS and from macOS on the Windows VM
      (`test_service_macos_integration.py`, `test_service_linux_docker.py`,
      `test_service_windows_integration.py`). The case to add: a workspace
      whose server reports `preparing_plugins` for longer than the old
      30-second window. In the real world that means a plugin that takes
      long to install. A test must not depend on a slow network, so the
      server is given a plugin whose preparation sleeps: the fixture
      directory `application/python/tests/fixtures/` holds service fixtures,
      and a tiny path plugin with a slow `prepare` (a `time.sleep` guarded
      by an environment variable the definition carries) is the way. The
      body asserts that `status` says `starting` with the phase's words
      after 30 seconds, that `start` keeps waiting and exits `0`, and that
      the workspace reaches `running`. It is marked `integration` and
      `service` like the rest.
- [x] Implement `setup.rs`: the stable location, the `current` link, install
      from a bundled archive, install from a download, verification by
      running the installed CLI.
- [x] Implement the first-run screens: CLI setup, add a first workspace,
      connect.
- [x] Implement start at sign-in, if Q-9 confirms it.
- [x] Checkpoint 3: a fresh workspace reaches "running" from the application
      on macOS, with the phase shown while it starts. Done by the user on
      2026-12-21 with `npm run manage:dev`; the quickstart walkthrough and
      the status were seen as intended.

  To repeat it: run `npm run manage:dev` from the repository root. The first
  run shows only while the application has no settings; to see it again,
  choose **Settings → Show the first run again**. Steps: **Get started**; the
  tool is found ("Found the Crystal Lattice command-line tool, version …"),
  **Use this**; **Choose folder** picks a small folder and opens the
  add-workspace dialog, **Install and start**; wait for "Running on
  http://127.0.0.1:<port>" while the phase is shown ("Preparing plugins:
  <plugin> (n of m)", then "Starting…"). Step 4, "How to connect", is the
  **Connect…** panel since 027. **Finish**. The public command on the machine
  is the one recorded in 027 under Checkpoint 4 (the phone).

#### Stage D: installers and release build

- [ ] Configure the bundler for Windows (x64, ARM64), macOS, and Linux.
- [ ] Make the Dock icon a build setting per preset (INS-106, Q-16).
- [ ] Replace the placeholder icon with the Crystal Lattice icon.
- [ ] Create the shared specification "Distribution and first run", approved
      with the parent task, once Q-4 and Q-5 are decided.
- [ ] Produce the three forms from one build: application, CLI installer,
      application with a pinned CLI archive.
- [ ] Add the package's build, verification, and release commands and the
      GitHub Actions workflow.
- [ ] Sign Windows builds with Azure Artifact Signing once the account and
      credentials exist; sign and notarize the macOS bundle.
- [ ] Checkpoint 4: installers exist for every target, signed.

#### Stage E: acceptance and documentation

- [ ] Run ACC-101 on Windows ARM64 in the VM, on macOS in a clean account,
      and on Linux in a desktop session.
- [ ] On macOS Intel, run the parts of ACC-101 that need no desktop (install,
      CLI, service, sign-in start). Windows x64 is not exercised (Q-12).
- [ ] Record what was not verified and why.
- [ ] Finalize the documentation pages listed under Documentation.
- [ ] Checkpoint 5: you confirm the human-judged parts.

### Requirement verification

| Requirement | Smallest reliable evidence |
|---|---|
| APP-101, APP-102, APP-103, APP-104 | One end-to-end run with the real application, a real CLI, and the real service manager: add a workspace from the window, watch it reach running, stop it, see the tray agree. Automated where the WebDriver tooling supports the target; on Windows a recorded run in the VM plus your confirmation |
| APP-105 | Unit tests of the lookup order over a temporary directory tree |
| APP-106 | An integration test that installs a bundled archive through the application's own code and then detects the CLI at `current`. The download path is exercised once against the public download domain as a named check, not in the default test run |
| APP-107 | The specification files exist and you confirm them (Checkpoint 1) |
| INS-101 | The release build's output: three forms for every target, and each form installed once |
| INS-102 | On each system: install CLI A at the stable location, install a service, switch `current` to B, `status` reports running, `restart`, and the server reports B |
| INS-103 | Install, upgrade over it, uninstall, in the VM and in a clean macOS account; user data still present afterwards |
| INS-104 | Signature verification of the Windows installers and application; Gatekeeper assessment and stapler validation of the macOS bundle |
| STA-101 | Unit tests of the record at each transition; one service start on a workspace whose first start installs a plugin, with the record observed |
| STA-102 | Unit tests of the state evaluation with a record; the shared lifecycle test body with a slow-start case, where the server needs more than 30 seconds and `install` still succeeds |
| STA-103 | Unit test; `--version` added to the release smoke check |
| STA-104 | Unit test with a definition whose interpreter path does not exist |
| ACC-101 | A recorded run per system with the steps and the observed results; the human-judged items listed for your confirmation |

A mock that supplies a status document proves the application's rendering
only. The status, wait, and lifecycle rows rely on real processes.

### Additional implementation verification

- **Windows `current` link.** Before the stage C design is final, confirm in
  the VM that the interpreter reports the junction path in `sys.executable`
  and that the runtime's virtual-environment launcher works through it.
- **Foreground start unchanged.** With no reporter attached, starting the
  server takes the same time and prints the same output as before.
- **Linux tray.** The tray icon appears on a desktop with a StatusNotifierItem
  host, and the package manager pulls what is missing on a minimal desktop.
- **Window isolation.** The window's content cannot reach the network or the
  system except through the application's commands: a content security
  policy and the smallest capability set, checked by a test.

## Implementation Notes

- 2026-12-18: Plan approved with corrections. Recorded in this file: the
  premise of Q-3, the wait limit (Q-11) and the new STA-105, the accepted
  recommendations Q-8, Q-9, and Q-10, and the decisions Q-1, Q-6, Q-12, Q-13,
  and Q-14.
- Plan adjustments made with the approval: the shared specification
  "Distribution and first run" is created in stage D, when Q-4 and Q-5 are
  decided. The documentation-site registry entry moves to stage E, because
  target-only pages marked `Not implemented` are not published as current
  guidance.
- 2026-12-18: Stage A written: the package `README.md` and `AGENTS.md`,
  `docs/index.md` (marked `Not implemented` section by section),
  `docs/development/index.md`, and the specification (`index.md`,
  `product-spec.md`, `requirements.md`). All 17 relative links in the new
  files resolve. Nothing else in the repository changed. Checkpoint 1, your
  confirmation of the specification, is open.
- Raised by the specification, awaiting Checkpoint 1: a workspace is an
  installed service, so a service installed from the command line appears in
  the application and the application keeps no list of its own. If confirmed,
  the plan's `workspaces.rs` reads service definitions instead of maintaining
  a workspace file.
- Discovered while specifying: a failed `service install` keeps its
  definition and is then reported `stopped`, although nothing can start it.
  The application treats "definition without a service-manager unit" as
  needing attention; whether the status command should report that itself is
  settled in stage C.
- 2026-12-18: Checkpoint 1 passed. You accepted the recommendations and
  corrected one point: a workspace's bare address is not something to open;
  an Open action exists only when the server offers the web application at an
  address. The specification, the user page, the agent guidance, and APP-101
  say so now.
- 2026-12-18, found before coding: the installed launcher exports
  `CRYSTAL_RUNTIME_LAYOUT`, `CRYSTAL_PLUGIN_PYTHON`, and `PYTHONPATH` before
  it runs Python, and `service install` records the environment it runs with.
  A bare interpreter call would therefore install services with a different
  environment. Plan decision M-1 and the component table are corrected: the
  application calls the launcher.
- 2026-12-18, stage B built (uncommitted in the worktree): the npm
  workspace entry and root scripts `manage:*`; the Tauri crate (`cli.rs`,
  `services.rs`, `state.rs`, `settings.rs`, `lookup.rs`, `tray.rs`,
  `commands.rs`, `lib.rs`) and the window (`src/`), each with tests; and an
  integration test that runs the application's own code against a real tool.
- Versions chosen for the machine's tools: Node 20.19 and the default Rust
  1.93. The dialog plugin is pinned to 2.8 on both sides because 2.9.0 needs
  Rust 1.94; current test packages that need Node 22 were avoided.
- Verified: from the repository root, `manage:tsc`, `manage:lint`,
  `manage:format`, `manage:test` (27 tests), and `manage:test:rust` (30 tests)
  all exit 0. The integration test, against this worktree's
  `.venv/bin/crystal-lattice`, installed a workspace to running, read its
  address, actions and log, stopped and removed it, and left nothing behind;
  the user's own services were only read. The debug application ran for seven
  seconds on macOS, stayed up, and printed nothing.
- Not verified: the content of the window through the real application
  commands. The window tests mock the application's interface; a WebDriver
  run on macOS needs `safaridriver` enabled with an administrator password.
  That path is left for Checkpoint 2 and for stage E.
- Found by running the real tool: `--json` belongs to the `service` command
  and must follow it. The code had it in front and received the usage text;
  fixed, and the unit tests now expect the right order.
- Found on this machine: the `crystal-lattice` on `PATH` is the public 0.2.4,
  which has no `service` command. The lookup now tells an older tool apart
  and the window says why it is not used, instead of showing a confusing
  error from the first call.
- Plan deviations: the tool lookup runs off the main thread, so the window
  opens first; the tool's description is read once and kept; the unit tests
  build status documents from the documented shapes rather than recording
  them from the tool; the real-tool test covers install, list, stop, and
  uninstall.
- The icon is a placeholder in the product's accent color; branding is not
  decided. The application has a normal Dock icon on macOS; whether it should
- 2026-12-18: Checkpoint 2 passed. You tried the application on macOS and
  it works well. Q-16 is decided: the Dock icon is a build setting per
  preset (D-16, INS-106). The icon will be the Crystal Lattice icon, not the
  placeholder; that is a stage D item.
- 2026-12-18, your note: reinstall the public `crystal-lattice` on the
  machine when the application needs a newer one. For local development you
  use `crystal-lattice-cli-dev`, so replacing the public one costs you
  nothing.
- 2026-12-18: The application's icon set is generated from the approved
  Crystal Lattice master (`mobile/crystal-lattice-control-rn/ios/.../
  Icon-App-1024x1024@1x.png`, byte-identical to the desktop app's). The menu
  bar glyph is still drawn in code, as a template image has to be one color.
  Uncommitted.
- 2026-12-18, logging investigation for your question (facts, from code and
  from the six services on this machine; no message content was read):
  - Two destinations exist: the console stream and a file, by default
    `.crystal/crystal.log` in the workspace (`__main__.py:174-194`).
  - The framework is structlog, but the file is not structured: the processor
    chain ends in `ConsoleRenderer` for every destination
    (`agent_core/utils.py:379-407`), so the file holds the same readable
    lines as the terminal, with colour codes in them.
  - One level filters both destinations before rendering
    (`utils.py:403`): `--log-level`, then `LOG_LEVEL`, else WARNING
    (`__main__.py:57-69`). Nothing below the level reaches the file. No
    config-file or per-service setting exists; the definitions carry no
    `LOG_*` variable.
  - Plugin installation writes nothing to the log. pip's output goes to
    stderr (`plugin_sources/install.py:109`), git and npm output is
    inherited, and pip installs emit no start, finish, or failure event.
    Other sources emit INFO events (`plugin_git_resolved`), which the
    default level drops.
  - What fills the files instead: six application logs from 7 MB to 343 MB,
    the largest 168 days old with no rotation. In it: 2.79 million
    continuation lines from 122 thousand tracebacks; 137 thousand ERROR
    records from `agent_terminal_app.bridge_client`; 323 thousand structlog
    WARNINGs, of which 240 thousand are `context_reserved_key_clash_external`
    (`agent_core/plugin/context_helper.py:71`, a plugin-authoring warning
    fired per request) and 82 thousand `session`. No INFO event at all.
- 2026-12-18, at your request: `requirements.md` of the management
  application shows implementation, verification, documentation, and primary
  evidence in one State column, in that order. Keep that layout for this
  specification.
- 2026-12-18: Stage C, the CLI side, is built (uncommitted): `--version` and
  `version --json`; plugin progress events from the manager and the pip, git,
  and npm installers, with the child processes' output captured; the startup
  record (`startup.json` in the service directory, written by the server
  through `CRYSTAL_SERVICE_STARTUP_RECORD`); `status` reporting the phase,
  `runtime_missing`, `log_level`, and `application_log_file`; the wait of up
  to an hour while the server is alive, ending early when no process runs or
  the server was started three times, printing each change in text mode, and
  leaving the service in place on Ctrl+C. The application shows the phase,
  reads both logs, and sets the level.
- Verified on the finished state: core 723 passed, application 867 passed,
  the two macOS service integration tests, the window's 34 tests and the Rust
  33, and the application's real-tool test.
  Demonstrated for real on macOS: a service whose plugin takes 40 seconds to
  install reported `installing plugin: slow_plugin (2 of 2)` as `starting`
  for 38 seconds, `install` waited 43 seconds and exited 0, and printed one
  line while waiting.
- Not done in stage C: the slow-start case in the shared lifecycle test body
  (unit tests and the demonstration stand in), `setup.rs` and the stable
  location with the `current` link, the first-run screens, and start at
  sign-in. The application part of the phase depends on a current tool; the
  public 0.2.4 on this machine does not write the record.
- Restart is offered while plugins are prepared (STA-105 asks for stop,
  restart, and logs); the specification said Stop and Logs, and now says
  Stop, Restart, Logs.
- Found on this machine: the `metatrader` service was stopped cleanly
  between two reads during this session (unit unloaded, no exit status). None
  of this task's commands named it; it was only listed. Not restarted.
- Found: neither development venv has the `wheel` package (the public
  runtime has it), so a plugin that must be built from source fails to
  install without network access for pip's build isolation.
- 2026-12-20: Committed as `3c9605e68`. Q-11b decided: no limit for one
  plugin's installation.
- 2026-12-20: Installed the new CLI on the machine as the public
  `crystal-lattice`, as its own bundle:
  `~/.local/opt/crystal-lattice-cli/crystal-lattice-python-runtime-v0.2.4-dev3c9605e-darwin-arm64`,
  built with `build_runtime_archive.py --python-runtime <the installed
  runtime's Python> --version 0.2.4-dev3c9605e` and installed with the public
  `install.sh` from the local archive. `~/.local/bin/crystal-lattice` points
  at it. It was not installed over the existing v0.2.4 bundle: the
  `iocharts` service runs from that bundle (its supervisor and server since
  16 December), and the installer removes the old directory. The v0.2.4
  bundle stays; to put the command back on it, restore the wrapper line
  `exec "<v0.2.4 bundle>/bin/crystal-lattice" "$@"`.
- Verified: as a GUI application sees the command (`PATH` without any
  development environment), it reports `crystal-lattice 0.2.4`, `version
  --json` gives the `python-runtime` layout, `service --help` offers
  `set-log-level`, and `service list --json` shows the six services with the
  new fields. The application's real-tool test passes against this command.
  The bundle has pip 26.3.1, setuptools 84.2.1, and wheel 0.48.0.
- Found on the machine: the `documents` service was created at 13:46 on
  2026-12-20 from the management application started with
  `npm run manage:dev` (the recorded `PATH` is npm's). Its project is
  `/Users/ferenci84/Documents`, with `--host 0.0.0.0 --enable-bonjour`, and
  its interpreter is this worktree's `.venv`. It was not created by this
  task. Left untouched and reported.
- 2026-12-21: `iocharts` stopped on request, with `service stop`; its
  definition is kept and no process runs from the old v0.2.4 bundle any more.
- 2026-12-21: The rest of stage C, the application side, is built:
  `setup.rs` installs a released archive, unchanged, into
  `<home>/.local/opt/crystal-lattice-cli/<archive name>`, checks it from
  where it was unpacked (`version --json` as an installed runtime, and the
  `service` command), then adds the relative `current` link and writes the
  `crystal-lattice` command through it, where the script installers write it.
  A version directory that is already there and answers is never replaced.
  The archive is the application's bundled one (`cli/` in its resources, or
  `CRYSTAL_LATTICE_MANAGE_BUNDLED_ARCHIVE`) or the current release from
  `download.crystallattice.dev`. Dependencies added: `ureq` and `rustls`
  with `ring`, `tauri-plugin-autostart`; for Windows, `zip` and `junction`.
- The first run has the five steps of the specification, is shown while the
  application has no settings or until it is done, and every step is
  reachable again from the settings view. The tray gained "Start at
  sign-in", "Settings…", and "Set up…". Starting at sign-in is
  `start_at_sign_in_default()` in `lib.rs`, off unless the build sets
  `CRYSTAL_LATTICE_MANAGE_START_AT_SIGN_IN=on` (D-19).
- Verified: 44 Rust unit tests (11 new: the link, nothing changes until the
  tool answers, a release without `service`, keeping an answering version
  directory), the window's 44 tests with type, lint and format checks, and
  the real-archive test: the application's own code installed the released
  92 MB archive into a temporary home behind `current`; the application found
  the tool there before anything on `PATH`; a service installed through the
  link recorded `<root>/current/python/bin/python`; after the link moved to a
  simulated next version the service kept running and restarted. The
  application binary starts and stays up in an isolated home.
- Found: the current release on the download domain is 0.2.4, which has no
  `service` command. **Install** by download therefore ends with "Version
  0.2.4 … has no `service` command … Nothing installed before was changed"
  until a release with it exists. The bundled archive is the way to try it
  now.
- Found: APP-104 is not whole. A busy port is not reported by the service
  command (Q-10-2), and "Reinstall the service" is not built (Q-10-1).
- Not verified: a real download (see above); the Windows paths of
  `setup.rs`. The first run by hand (Checkpoint 3) was done by the user on
  2026-12-21. A type check for a Windows
  target on this Mac stops at `ring`, whose C code needs a Windows SDK; a
  target was added to rustup for the attempt and removed after it.
- The stable location on macOS, confirmed: a service installed through
  `<root>/current/bin/crystal-lattice` records
  `<root>/current/python/bin/python`, and its environment paths also go
  through the link.
- 2026-12-21: Committed as `464516a60`. The "How to connect" step
  of the first run shows a `127.0.0.1` address today; 027 replaces it with
  the "Connect…" panel and the ways a phone can use. The bridge options of
  the add-workspace dialog, listed as not in the first version in the
  specification, are built in 027.
- 2026-12-21, for the session that continues with the rest of stage C and
  with stage D. Everything up to here is committed; 027 is built and waits
  for Checkpoint 4 (the phone), whose steps are written in 027.
- **What stage D starts from.** One bundler configuration,
  `desktop/crystal-lattice-manage/src-tauri/tauri.conf.json`: identifier
  `dev.crystallattice.manage`, version `0.0.0`, `bundle.targets` `all`, and
  no platform settings and no presets. `npm run manage:build` runs
  `tauri build`. The icons in `src-tauri/icons/` were made with `tauri icon`
  from the approved master (the package's `AGENTS.md` says which), so
  "Replace the placeholder icon" is a verification, not a drawing task: look
  at the built `.app` and at the tray.
- **What stage D is blocked on, and what is not.** Signing waits for the
  Azure Artifact Signing account (Q-13) and reuses the Developer ID (Q-14);
  everything else can be built and verified unsigned. The shared
  specification "Distribution and first run" was approved with this plan on
  2026-12-18 (the parent task lists its purpose, owner, scope, file set, and
  overlap); Q-4 and Q-5, which it waited for, are answered. Windows ARM64 is
  the acceptance system and x64 installers are built (Q-12). The Dock icon
  is one constant per build preset (Q-16, INS-106).
- **The one problem seen on this machine:** `tauri build` builds the `.app`
  and then fails in the disk-image step with "Finder got an error:
  AppleEvent timed out. (-1712)". The bundler drives Finder through Apple
  Events, which this machine does not answer in time. The code builds in
  release mode without that step (`npm --prefix
  desktop/crystal-lattice-manage run build`, then `cargo build --release` in
  `src-tauri`). Decision to ask for: build disk images on a CI runner and
  verify only the `.app` locally, or find a way to build them here without
  Apple Events. A leftover `rw.*.dmg` was removed from `bundle/macos/`.
- **Suggested order for stage D:** presets and the Dock-icon constant; the
  bundler's targets and forms; the three forms from one build; the build,
  verification, and release commands with the workflow; the shared
  specification; signing last, when the account exists. Each step ends with
  what was verified and what was not.
- **For stage E:** the Windows VM is not started without the user's go-ahead
  (F-13). The remaining `Not implemented` markers go only after their text
  is verified, and the package joins `docs_site/packages.toml` then.

