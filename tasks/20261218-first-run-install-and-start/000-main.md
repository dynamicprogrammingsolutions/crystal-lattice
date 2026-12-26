# First-run installation and start

Make it possible for a new user to install Crystal Lattice and start using it
the first time on Windows, macOS, and Linux: an installer, a management
application that sets up the command-line interface (CLI) and workspaces,
package managers including PyPI, visible progress while the software starts,
and a home page and documentation that match what is shipped.

"CLI" below means the `crystal-lattice` command and the runtime it is
installed with. "Workspace" means a project directory whose server is run by
`crystal-lattice service`, as defined by the service-management specification.

## Requirements checklist

### Functional requirements

- [ ] **FR-1 — Installation forms.** On Windows, macOS, and Linux a user
      without developer tools can install Crystal Lattice in three forms: the
      management application only, the CLI only, or the management
      application with the CLI. Each form can be upgraded and uninstalled
      cleanly.
- [ ] **FR-2 — First use.** After installation the management application
      leads the user to a working first use: a CLI is set up or detected, a
      workspace folder is chosen, that workspace's server runs as a service,
      and the user has an address for connecting a client.
- [ ] **FR-3 — Visible start.** While plugins are installed or a server
      starts, the terminal, `crystal-lattice service status`, and the
      management application show what is happening, and a start that is
      still making progress is not reported as failed.
- [ ] **FR-4 — Package managers and PyPI.** The CLI can be installed and kept
      current through Scoop, Homebrew, winget, the AUR, and PyPI (pip, pipx,
      uv) on every supported system and architecture, and Crystal Lattice can
      be used from PyPI as a dependency.
- [ ] **FR-5 — Home page and documentation.** The home page presents the
      installation routes that exist, and the documentation of the first-user
      path is current, agrees with the product, and is reachable online.
- [x] **FR-6 — Logging.** The console shows what a person needs and the
      application log what diagnosis needs; plugin installation is logged
      and not printed; both logs are bounded; the log level can be set for
      one application.
- [ ] **FR-7 — Connecting from other devices.** For each workspace, the
      management application shows the ways a client can connect and what
      each needs: on this computer for the desktop application, on the same
      network by address, by automatic discovery (experimental), and from
      anywhere through a bridge. The bridge is set up once per computer in
      the user's configuration with one sign-in, and the application offers
      to set it up and to sign in on its main window.

### Constraints

- [ ] **C-1 — Per-user install on Windows.** Installing on Windows is
      per-user and needs no administrator rights.
- [ ] **C-2 — Services survive a CLI upgrade.** A service installed from one
      CLI version keeps working after the CLI is upgraded, and a restart runs
      the upgraded version.
- [ ] **C-3 — Signed installers.** Windows installers are code-signed with
      Azure Artifact Signing. The macOS management application is signed and
      notarized.
- [ ] **C-4 — Default Windows download.** The default Windows download on the
      home page is the installer that contains the management application and
      the CLI.
- [ ] **C-5 — User state stays user-owned.** Configuration, credentials,
      sessions, logs, and plugin caches stay outside installed program and
      runtime directories.
- [ ] **C-6 — Website claims follow verification.** The website advertises an
      installation route only after its release process and verification
      exist.
- [ ] **C-7 — No secrets in service definitions.** Secrets are never written
      into a service definition.
- [ ] **C-8 — Documentation with each task.** Each subtask updates the
      documentation that owns the behavior it changes. The cross-cutting pass
      over documentation not owned by another subtask has one owner.

## Open requirement questions

These change required outcomes, so they stay open until you decide.

### Open

- **Q-2 — PyPI scope.** Which packages are published (`agent-core`,
  `crystal-lattice-cli`, first-party plugins)? What must work from a pip
  install, and what does "used as a dependency" mean for you? Affects 040,
  030.
- **Q-7 — "Easily accessible online".** Is it enough that every first-user
  page is published and linked from the home page, or is there a specific gap
  to close? Affects 050.
- Questions raised inside the subtasks stay there: Q-20-1 and Q-20-2 in 020,
  Q-25-1 and Q-25-2 in 025, Q-27-1 and Q-27-2 in 027, Q-28-1 and Q-28-2 in
  028, Q-29-1 to Q-29-3 in 029, Q-30-1 to Q-30-3 in 030, Q-40-1 in 040, and
  Q-50-1 in 050.

### Answered on 2026-12-21

- **Q-10-1** (010) A service is installed again from its own definition,
  `service reinstall`; the same verb changes how a workspace can be reached.
- **Q-10-2** (010) A busy port is reported like a missing runtime.
- **Q-11b** (010) No limit for one plugin's installation; the wait of an
  hour stands.

### Answered on 2026-12-18

- **Q-1** The management application has its own release line.
- **Q-6** It is called "Crystal Lattice Manage". The name may be revisited
  when it ships in other combinations.
- **Q-8** Startup reporting covers plugin preparation as well as
  installation.
- **Q-3** The first run shows how to connect the mobile application and, when
  the server offers the web application, offers to open it. A workspace's
  bare address is not something to open.
- **Q-4** Per-user on all three systems: versioned directories behind a
  `current` link, the command in the user's bin directory.
- **Q-5** A `.deb` and an AppImage.
- **Q-9b** Start at sign-in is off in the application-only form and on in
  the combined installer; asked at first run in both.

## Decisions recorded

Approved by the user on 2026-12-18 unless noted.

- **D-1** The management application is built with Tauri and lives in
  `desktop/crystal-lattice-manage`.
- **D-2** Windows installation is per-user (C-1).
- **D-3** The CLI installed by the application lives at a stable location
  with a `current` link; exact paths are decided in the 010 plan.
- **D-4** The default Windows download is the combined installer (C-4).
- **D-5** Windows code signing uses Azure Artifact Signing.
- **D-6** Windows, macOS, and Linux are all in scope.
- **D-7** PyPI is in scope: Crystal Lattice is sometimes used as a dependency.
- **D-8** This task is independent of earlier desktop-distribution and
  Windows-desktop tasks. No supersession is recorded.
- **D-9** Decomposition: the management application is first and contains the
  prerequisites it really depends on, including CLI setup and installers;
  independent CLI improvements are a separate task; documentation goes with
  each task plus one cross-cutting task; acceptance belongs to the owning
  tasks; one task covers the home page and online documentation.
- **D-10** The management application never owns a server process; it calls
  `crystal-lattice service`. Confirmed at Checkpoint 1. This matches the
  service-management specification, under which the operating system's
  service manager runs the server.
- **D-11** The management application has its own release line (Q-1).
- **D-12** The management application is called "Crystal Lattice Manage"
  (Q-6).
- **D-13** A start that is progressing gets at least an hour, and the user
      can stop, restart, and read errors meanwhile (Q-11; STA-105 in 010).
- **D-14** A workspace is an installed service; the management application
      keeps no list of its own (confirmed at Checkpoint 1).
- **D-17** The command-line tool's stable location is per-user on all three
      systems (Q-4).
- **D-18** On Linux the management application ships as a `.deb` and an
      AppImage (Q-5).
- **D-19** Preset-dependent defaults are one constant per build preset
      (Q-9b, Q-16).
- **D-20** Two outputs with two jobs: the console for the person (warnings
      and errors plus deliberate progress), the application log for
      diagnosis (information and above by default). Plugin installation is
      logged, not printed. Both logs are rotated. The log level is a
      property of a service.

Approved by the user on 2026-12-21:

- **D-21** One bridge per computer, in the user's configuration; the
      application offers no address per workspace. Turning a way of
      connecting on asks first, because it restarts the server.
- **D-22** Automatic discovery and the bridge each take their name from
      their own flag, otherwise from the workspace profile's name. There is
      no shortcut flag.
- **D-23** The configuration is changed one value at a time by a new
      command, `config set`, which leaves the rest of the file's text as it
      is and takes `--type`; without it, an existing value that is not a
      string is rejected with the reason and a recommendation.
- **D-24** Automatic discovery is marked experimental.
- **D-25** The mobile application's connection documentation and the
      follow-ups for the web application and the desktop installer are their
      own subtasks, 028 and 029.
- **D-26 (proposed 2026-12-22, with stages F to J of 010)** The environments
      of verification: this Mac, the container, and UTM for the ARM targets
      and the universal Mac bundle; EC2 for the two x64 targets; the workflow
      runs on GitHub once all five targets are verified; the release presets
      (which environment builds each release) are decided after that.

## Subtasks

- [ ] `tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md`
- [ ] `tasks/20261218-first-run-install-and-start/020-terminal-startup-visibility.md`
- [x] `tasks/20261218-first-run-install-and-start/025-application-logging.md`
- [ ] `tasks/20261218-first-run-install-and-start/030-package-managers.md`
- [ ] `tasks/20261218-first-run-install-and-start/040-pypi-publication.md`
- [ ] `tasks/20261218-first-run-install-and-start/050-home-page-and-online-docs.md`
- [ ] `tasks/20261218-first-run-install-and-start/027-connecting-from-other-devices.md`
- [ ] `tasks/20261218-first-run-install-and-start/028-mobile-connection-docs.md`
- [ ] `tasks/20261218-first-run-install-and-start/029-connect-follow-ups.md` (deferred until the web application and the new desktop installer exist)
- [ ] `tasks/20261218-first-run-install-and-start/060-publish-and-release.md` (Draft again 2026-12-26: stage O rewritten for the new mechanism, D-60-7; the tool's 0.2.5 is released, the application's is pending)
- Related, not a subtask: `tasks/20261224-release-builds-by-commit.md` (Draft 2026-12-24). 060's PBL-104, the tool's 0.2.5, is COMPLETED VIA it: builds by commit with release presets, the tag only releases. It also builds the preset mechanism of 010's INS-110 (Q-22). Since 2026-12-26 (D-70-10) 060's PBL-105, the application's 0.2.5, is COMPLETED VIA it as well: the application releases by commit (RBC-110; its plan Draft).

| Requirement | Owning subtask |
|---|---|
| FR-1, FR-2 | 010; 027 for the ways to connect |
| FR-7 | 027 for the service command, the server, and the application; 028 for the mobile documentation; 029 for what waits for the web application and the desktop installer |
| FR-3 | 010 for the server phase, `service status`, and the application; 020 for the terminal; 025 for the startup phase's record and the events it is built from |
| FR-6 | 025, with 010 for the management application's level choice and log view |
| FR-4 | 030 for Scoop, Homebrew, winget, AUR, pipx, and uv; 040 for PyPI publication and dependency use |
| FR-5 | 050 |
| C-1, C-2, C-3, C-7 | 010 |
| C-4 | 050, using the installers from 010 |
| C-5 | 010 for the installers; 030 and 040 for their packages |
| C-6 | 030, 040, 050 |
| C-8 | every subtask; 050 owns the cross-cutting pass |

## Specifications (approval required before creation)

The documentation guide requires explicit approval of purpose, owner, scope,
file set, and overlap before a substantial new specification is created. You
granted that approval for the three specifications below with the execution
plan of 010 on 2026-12-18.

| Specification | Purpose | Owner and location | Smallest file set | Overlap |
|---|---|---|---|---|
| Distribution and first run | Shipping forms, install locations and upgrade behavior, package channels, the PyPI contract, the first-run outcome, start visibility | Shared, because independently maintained components must coordinate: `docs/development/specifications/distribution-and-first-run/` | `index.md`, `product-spec.md`, `requirements.md` | Refines "Installation Choices" in `landing_page/docs/development/specifications/product-website-content/content-spec.md` |
| Management application | Surfaces, workflows, states, CLI lookup | The application package: `desktop/crystal-lattice-manage/docs/development/specifications/management-application/` | `index.md`, `product-spec.md`, `requirements.md`; a technical spec when substantial | None |
| Startup phase and status | Phase reporting and wait behavior | Existing: `application/python/docs/development/specifications/service-management/` | New requirement rows in `requirements.md`; matching sections in `technical-spec.md` | None |

The terminal work (020) needs no specification: task, code, tests, and the
affected pages. The connecting work (027) extends the management application
and the service-management specifications with what it adds, and creates
none.

## Supporting details

### Facts

- **F-1 — The service command is unreleased.** The latest public release is
  `crystal-lattice-cli-v0.2.4` (2026-10-22). It contains no `service` module.
  On 2026-12-16 `develop` was 135 commits ahead of it.
- **F-2 — What ships today.** Six bundled-Python archives of 92 to 110 MB
  (darwin 92, linux 99, windows 110), published to GitHub Releases and to
  `https://download.crystallattice.dev/crystal-lattice-cli`. The installers
  are `application/python/scripts/install.sh` and `install.ps1`.
- **F-35 — The agent's shell carries the application's logging variables.**
  `LOG_LEVEL=WARNING` among them: tests that depend on the default console
  level pass in it and fail on a clean machine (2026-12-23: four core
  tests, on the release workflow's runner). Run the suites with the
  variables unset.
- **F-3 — Install layout today.** The runtime goes to
  `~/.local/opt/crystal-lattice-cli/<archive-stem>` on macOS and Linux and to
  `%USERPROFILE%\.local\opt\crystal-lattice-cli\<archive-stem>` on Windows.
  The directory is versioned, and an installer never removes a previous
  version. *(Changed 2026-12-23: the directory is named `v<version>-<target>`
  from the tool's 0.2.5 on, on every system, because of Windows' limit of
  260 characters; 010 F-34, 060 Q-60-5.)*
- **F-4 — Why C-2 is a constraint.** A service definition records the
  absolute path of the interpreter that ran `install`
  (`application/python/agent_terminal_app/service/cli.py:365-369`). With
  versioned directories, `service restart` after an upgrade runs the old
  version.
- **F-5 — Starts are slow on the developer machine.** Measured on 2026-12-16:
  shipped runtime with an empty home directory 16 s; source checkout in a
  fresh workspace 50 to 67 s over three runs; a real service restarting under
  launchd 80 to 90 s. `service install` on a fresh workspace failed twice with
  "the service did not become healthy within 30s". The slow runs had no
  network activity and showed child `git` processes, so the time went to
  plugin preparation. No other machine was measured.
- **F-6 — Status flips at 30 seconds.** A process younger than 30 s that does
  not answer health is `starting`; an older one is `degraded`
  (`application/python/agent_terminal_app/service/status.py:39`).
- **F-7 — Tauri prototype (2026-12-18, throwaway, not kept).** A tray-only
  application with the dialog and shell plugins built as a 5.4 MB macOS ARM
  application using 69 MB of memory. Resolved crates: `tauri` 2.13.1,
  `tray-icon` 0.27.0, `tauri-plugin-dialog` 2.9.0,
  `tauri-plugin-shell` 2.6.0. The latest dialog plugin requires Rust 1.94 or
  later. The same menu in Python on the shipped interpreter used 76 MB.
- **F-8 — Tauri on Linux.** Building needs WebKitGTK development files and the
  Ayatana app-indicator development package. The tray builds against
  `libappindicator`, and the webview is linked even with no window. On a bare
  Ubuntu 24.04 ARM64 container, WebKitGTK plus the app indicator is 220
  packages and 535 MB installed.
- **F-9 — Why not a Python tray.** pywebview does not run on Windows on ARM
  (pythonnet issue 1885 is open). pystray's modern Linux backends need
  PyGObject, which has no prebuilt wheel; only its X11 backend works out of
  the box, and KDE Plasma 6 dropped that tray protocol.
- **F-10 — PyPI today.** The Python packages are not published. `agent-core`
  0.3.0 ships `agent_core*`, `agent_app*`, and `plugins*`; `crystal-lattice-cli`
  is 0.2.4. The default configuration references built-in plugins as
  `path:${env:BUILTIN_PLUGINS}/<name>`. Eight plugin `setup.py` files declare
  `tool-compat-shared @ file:///<repo-relative path>`, which PyPI cannot
  resolve.
- **F-11 — Package-channel gates.** Homebrew requires 75 stars or 30 forks or
  30 watchers for a new package (225 or 90 or 90 for a self-submission), and
  a macOS cask must pass Gatekeeper. The public repository had 0 stars, 0
  forks, and 0 watchers on 2026-12-16. Winget validation appears to fail for
  unsigned installers (winget-pkgs issue 503588, open since 2026-12-11).
- **F-12 — Home page and docs site.** Installation content is modeled by
  `InstallationChooserContent` (`defaultMethod` plus `methods`) in
  `landing_page/src/content/pageTypes.ts`; release metadata lives in
  `landing_page/src/content/releases/` (today only `desktop.yaml`, for the
  React Native desktop application). The docs site is driven by the registry
  `docs_site/packages.toml`. `docs_site/prepared/` and `docs_site/dist/` are
  never edited.
- **F-13 — Environments for acceptance.** A Windows 11 ARM64 VM under UTM
  (connection notes in the maintainer's `~/WindowsVM/README.md`, outside the
  repository; stopped on 2026-12-18). A Docker fixture with systemd as PID 1
  in `application/python/tests/fixtures/service-docker/`. Intel and Apple
  silicon macOS runners and Windows x64 and ARM64 runners in
  `.github/workflows/release-crystal-lattice-cli.yml`. A signing and
  notarization pipeline for the React Native desktop application
  (`docs/development/releases.md`, `.github/workflows/desktop-release.yml`).
- **F-14 — Related tasks, reference only.** No relations are recorded.
  `tasks/20260913-cross-platform-cli-installation.md` defines the current
  installer contract. `tasks/20261212-crystal-lattice-service-management/`
  delivered the service command. `tasks/20260820-macos-desktop-distribution/`
  and `tasks/20260820-windows-desktop-target/` hold earlier, still pending
  desktop distribution plans. `tasks/20261211-crystal-lattice-web-ui/` is the
  Electron web UI.
- **F-15 — The five targets were verified on real systems (2026-12-22).**
  INS-109 of subtask 010 is met: a Linux x64 and a Windows x64 machine on
  EC2 built every form, were checked with the real installers, and ran the
  service lifecycle tests (010, stages F to I, with its facts F-20 to F-31).
  Before that, macOS, Windows ARM64, and Linux ARM64 were verified on this
  Mac, in UTM, and in the container. What remains of 010 before a release
  can be decided (Q-22): the workflow on GitHub, once, with the user's
  go-ahead; signing (Q-13); the acceptance walkthrough (stage E).

### Execution

Execution plans are written as `Draft` in a subtask when its work starts. None
is written now: the open questions above change the outcomes a plan must fix.
