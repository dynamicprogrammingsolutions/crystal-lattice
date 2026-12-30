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

- [ ] **INS-101 — Three forms.** *(Partly: Windows x64 and the Linux x64 AppImage are built by the release workflow, not here.)* On every supported system and architecture
      three forms exist: application only, CLI only, and application with
      CLI.
- [x] **INS-102 — Stable CLI location.** A CLI runtime installed by the
      application lives outside the application at a stable location, with
      versioned directories behind a `current` link. After a CLI upgrade an
      installed service keeps working, and a restart runs the upgraded
      version.
- [ ] **INS-103 — Upgrade and removal.** *(Removal verified on macOS, Linux, Windows; the upgrade steps are written and not run.)* Upgrading keeps the user's
      workspaces, application settings, services, and user state.
      Uninstalling removes program files and leaves user-owned data. It also
      leaves installed workspace services running and says so; a separate
      choice removes them.
- [ ] **INS-104 — Signing.** Windows installers and the Windows application
      are signed with Azure Artifact Signing. The macOS application is signed
      with Developer ID and notarized.
- [x] **INS-105 — Start at sign-in.** The application offers to start at
      sign-in, switched on when it was installed from the combined installer.
- [ ] **INS-106 — Dock icon as a build setting.** *(Built; whether the window comes forward at first run without an icon is for the eye.)* On macOS, whether the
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
- [x] **INS-107 — Local build on every system and architecture.** *(Except Windows x64 and the Linux x64 AppImage on this Mac, as the plan says.)* From the
      developer's machine, each package is built by one documented command,
      without a CI system: Windows x64 and ARM64, macOS (Apple silicon and
      Intel), Linux x64 and ARM64, in each of the three forms. The command
      names its target and puts its result in one known place. *(Added
      2026-12-21 from the user's request; confirmed the same day.)*
- [x] **INS-108 — Packages verified on real systems.** Every built package
      goes through a scripted check on a real installation of its system,
      run from the developer's machine the way the service tests are: Windows
      ARM64 and Linux in UTM machines, a macOS machine in UTM if Q-19 says
      so, and containers for what no machine covers. The check runs the real
      installer and the installed application: it installs where INS-101
      says, the application starts and stays running, an upgrade over it
      keeps the user's settings and leaves running workspace services
      untouched, removal leaves them running, and a bundled CLI is the
      released archive byte for byte. What needs clicks in the window stays
      with ACC-101. *(Added 2026-12-21 from the user's request; confirmed
      the same day.)*
- [x] **INS-109 — Cloud machines for the two x64 targets.** One command
      creates, bootstraps, uses, and destroys a Windows x64 and a Linux x64
      machine on EC2, in the manner of `deploy/aws-cli-install-lab` (no open
      ports). Each machine runs the whole verification of its target: every
      form built, `verify`, the package check, and the service lifecycle
      tests with the slow-start case. No macOS there. Region and instance
      type are set locally (Q-20, Q-21); images are baked after the first
      success (Q-23). *(Proposed and approved 2026-12-22; met the same
      day, see stage H.)*
- [ ] **INS-110 — Release presets.** Each target names the environment its
      release is built in, and the build command takes the preset. Decided
      as Q-22 after all five targets are verified and the workflow has run
      once; the leaning is local for ARM and universal, GitHub Actions for
      x64. *(Proposed 2026-12-22; its decision, Q-22, is still open.)*
      *2026-12-24:* the preset mechanism itself (the directory
      `release-presets/`, the format, the loader) is built by
      `tasks/20261224-release-builds-by-commit.md` for the tool first; the
      application's build takes presets in this subtask once Q-22 is
      decided.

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
- **D-20 (2026-12-22)** The EC2 build machines reuse the install lab's manner
  (`deploy/aws-cli-install-lab`): CloudFormation, SSM with no inbound rules,
  `ALLOW_AWS_DEPLOY=1`, Windows Server 2022 x64. The Linux machine is Ubuntu
  22.04 x64, the system of the Linux image and the oldest the packages are
  meant to run on, and not the lab's Amazon Linux 2023: the same package
  list serves, and the packages built there run on newer systems (changed
  from the proposal while stage F was built; reported). The existing runners
  reach a machine through an SSM port forward (`--machine user@localhost
  --port <forwarded> --known-hosts <file>`), so nothing of them changes.
- **D-21 (2026-12-22)** Region and instance type are settings of the
  machine that runs the command (environment variables, as the deploy scripts
  read them), with defaults: Oregon (`us-west-2`) and `t3a.xlarge` (4 vCPU,
  16 GB). `t3a.large` (2 vCPU, 8 GB) is the floor: the Windows machine in UTM
  built with 4 GB and 2 processors.
- **D-22 (2026-12-22)** Nothing on a cloud machine outlives its run:
  an instance is terminated at the end of its run and shuts itself down after
  three hours whatever happened. After the first successful bootstrap an image
  is baked, and later runs start from it.
- **D-23 (2026-12-22)** One toolchain source: Rust from
  `src-tauri/rust-toolchain.toml`, Node from `.node-version`, and the Linux
  packages from `scripts/linux-packages.txt`, read by every environment
  (the image, the two setup scripts, the workflow); a test fails when an
  environment keeps a version of its own.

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

### Machines and tools (2026-12-21)

- **F-14 — The Windows machine.** A Windows 11 ARM machine named "Windows"
  in UTM, reached over SSH (`application/python/scripts/service_vm_test.py`,
  the account and key of `application/python/docs/development/
  service-verification.md`). It is on an Insider build (10.0.26300). It has
  the WebView2 runtime (159.0.4402.72) and Python; it has no Rust, no C++
  toolchain (`vswhere` is absent), no Node, and no NSIS. It can test
  packages today; to build them it needs about 10 GB of tools. Its state was
  read over SSH on 2026-12-21 and nothing was changed. `vm-ip` prints the
  IPv6 link-local address first; `utmctl ip-address "Windows"` lists the
  IPv4 address (`192.168.64.2` that day).
- **F-15 — Linux on this Mac.** Docker (24.0.7) runs both `linux/arm64` and
  `linux/amd64` containers (checked with `uname -m`: `aarch64` and
  `x86_64`). The Linux packages of both architectures can be built in
  containers here, with WebKitGTK's build packages in the image.
- **F-16 — Disk.** This Mac has 16 GB free of 926 GB on 2026-12-21. Rust
  targets for five systems take 10 to 15 GB; a Linux build image about 3 GB;
  build tools in the Windows machine about 10 GB; a Linux machine in UTM
  about 4 GB; a macOS machine in UTM 35 GB or more.
- **F-17 — What the disk-image step does.** The bundler (Tauri CLI 2.13.1)
  builds the `.app`, then creates a read-write image with `hdiutil`, attaches
  it, copies the `.app`, an `Applications` link, and a background, and runs
  an AppleScript through `osascript` that tells Finder to open the image's
  window, switch it to icon view, set the window's bounds and the icons'
  positions, and wait until Finder has written `.DS_Store`. It then detaches
  the image and compresses it. Only that AppleScript needs Finder; the
  error seen here was Finder's `-1712`, an Apple Event that timed out.
- **F-19 — The Windows machine's limits (2026-12-21).** Its SSH session is
  elevated (High Mandatory Level), so tools install without a prompt. C: has
  35 GB free. It has 4 GB of memory and 2 processors: Rust builds there are
  slow, and a release build may need one job at a time.
- **F-18 — Host toolchain.** Rust 1.93.1 with the `aarch64-apple-darwin`
  target only; no `cargo-xwin`, `clang-cl`, `lld-link`, `makensis`, or cross
  C compilers.- **F-20 — The existing install lab (2026-12-22).**
  `deploy/aws-cli-install-lab` creates isolated Amazon Linux 2023 x64 and
  Windows Server 2022 x64 instances with CloudFormation, reaches them through
  SSM with no inbound SSH or RDP rules, gates creation behind
  `ALLOW_AWS_DEPLOY=1`, enables long paths on Windows, and skips EC2 macOS on
  purpose.
- **F-21 — The AWS CLI on this Mac.** 2.15.32; the profiles `default` and
  `digitalocean`; no default region. The deploy scripts expect a profile named
  `secure`, which does not exist here.
- **F-22 — What EC2 does not give.** No ARM64 Windows and no ARM Mac, as far
  as known; the ARM targets stay on this Mac, in the container, and in UTM.
- **F-23 — A risk.** The package check starts the application and expects it
  running ten seconds later. On a Server instance nobody is signed in on the
  console, and WebView2 may refuse a session without a desktop. Plan:
  automatic sign-in at boot, tried first; failing that, that one step runs in
  the console session through a scheduled task. *Not needed (2026-12-22):*
  on the Windows Server machine the package check's start step passed from
  the SSH session, with WebView2 installed by the installer itself. The
  service lifecycle tests did need a desktop: F-30.
- **F-30 — A workspace service on Windows needs its user signed in
  (2026-12-22).** The Windows backend's task is a task of the user, and Task
  Scheduler runs it only while that user is signed in. On the cloud machine,
  where nobody signed in, `service install` ended with "no process is
  running" and no service log was written. Correct for a per-user workspace
  (D-14); the machine is what changed: `deploy/aws-build-lab/console.sh`
  sets automatic sign-in at boot for Administrator (a password made on this
  machine, sent through SSM, kept nowhere), restarts, and waits for the
  console session; `bake.sh` switches the sign-in off and removes the
  password before it keeps an image. The UTM machine always had the user at
  the console, which is why it never showed there.
- **F-31 — A Windows image is made after a restart (2026-12-22).** The first
  Windows image, made from the running machine without a restart, still had
  the automatic sign-in and its password: `bake.sh` had switched them off
  through SSM, but the disk was read before the registry change reached it.
  A machine from the image signed in by itself. The image was deleted and
  made again the safe way.
- **F-28 — The cloud machines, 2026-12-22.** First machines: Linux
  `i-09539131592e859de` (14:47 UTC), Windows `i-095bfcc3a87c46016`; Oregon,
  the default VPC, `t3a.xlarge`. The Linux machine's tools took under three
  minutes, the Windows ones about ten (C++ tools 6) and two more on a second
  pass. Found on the way: the Windows SSM agent refuses a forward to
  `localhost` (the forward goes to the machine's own address); Canonical
  publishes no public parameter for its images (the newest Ubuntu 22.04 is
  found by name and owner); the python.org build of Python on a Mac has no
  certificates (the build command downloads with curl now); Python's
  installer folders carry no `v` and its installers are `amd64`; a regular
  account cannot enable lingering from an SSH session on a real machine
  (polkit), so the Linux service tests run there as root.
- **F-32 — Two reports from the user's Windows machine, 2026-12-22.**
  (a) "The file size exceeds the limit allowed and cannot be saved" when
  copying the packages into the machine: the `Z:` drive is UTM's shared
  folder over WebDAV (`\\localhost@9843\DavWWWRoot`), and Windows' WebDAV
  client refuses files above `FileSizeLimitInBytes`, 50,000,000 bytes by
  default (47.7 MB). The tool's installer is 93.9 MB and the application
  with the tool 95.9 MB; the application alone (2.2 MB) went through. Not a
  defect of the packages. (b) The installer on the download domain (the
  October version) unpacks with .NET and fails on the machine after the
  download with `PathTooLongException` under the real temp folder (16 s);
  the branch's installer installs the same archive in 88 s. The fix is in
  the branch and has to be published with the next CLI release.
- **F-33 — The application's first run on Windows (2026-12-22, measured).**
  Never run on Windows before (its tests with a real archive are skipped by
  default). On the ARM64 machine, `tar.exe` unpacks the tool's archive in
  33 s; the application's own extraction (the zip library) took about 150 s
  on the x64 machine. The embedded tool's first start on a cold machine is
  slow while the antivirus reads the fresh files: 84 s on the ARM64 machine,
  then 8 to 12 s; the application allows 20 s (`READ_TIMEOUT`). The released
  0.2.4 answers `version --json` with a usage error (exit 2): it has no
  `version` and no `service` command, so the application cannot use it, by
  design, but it reaches that verdict only after the slow unpack and the
  cold start, which looks like a hang. On the x64 machine the check ended
  with exit status -1073741562 (`0xC000013A`), not explained yet. A fourth
  defect is in the code: for a batch launcher `Cli::command` returns before
  it applies the caller's environment, so on Windows every call of the
  application drops it.
- **F-34 — On a default Windows machine the tool reaches only the files
  whose path fits in 260 characters (2026-12-22/23, measured; a release
  blocker, and true of the released 0.2.4).** Long paths are switched off
  on Windows by default (`LongPathsEnabled` 0; the UTM machine too). The
  tool's bundle holds 28,583 files whose paths lie up to 184 characters
  deep (ours: the default system instructions, in three copies; the
  Anthropic SDK's resources reach 158), and it is installed at
  `C:\Users\<name>\.local\opt\crystal-lattice-cli\<bundle>\`, 55
  characters plus the account's name before the bundle's folder of 52.
  Measured with the embedded Python at a depth where a module's path is
  263 characters: `os.stat` and `open` fail (`WinError 3`), the import
  fails, and the same calls work with the long-path prefix added by hand.
  So parts of the tool are unreachable: 149 files for `alice`, 196 for
  `Administrator`, 221 for a 16-character name, 294 for one of 20, with
  today's folder name. Two corrections of earlier notes: `tar.exe` writes
  every file even at that depth (the 9,385 of 2026-12-22 was counted
  without the long-path prefix, which the counting itself needs); and
  .NET's one-call extraction fails with `PathTooLong` while entry by entry,
  with the prefix, it writes all of them (110 s on the ARM64 machine).
  What follows: (a) the application unpacks with tar where that wrote every
  file and with the zip library otherwise, counting on both sides
  (2026-12-23); (b) `install.ps1` extracts entry by entry with the prefix
  and counts (2026-12-23: 28,592 files written in a profile whose paths
  reach 341 characters, its check of the command passed, 149 s); (c) what
  would make the tool complete on a default Windows: a shorter name for
  the installed folder (52 to about 21 characters: 0 files out of reach
  for `alice` and `Administrator`, 8 for a 16-character name) and shorter
  names for our deepest paths (184 to under 175: 0 for names up to 20
  characters): a change of the documented stable location (D-3, D-17), for
  the user to decide; (d) for longer account names, long paths switched on
  for the machine is the remedy, and the installer should say so when it
  applies; (e) the application's real test names its temporary folder so
  long that, under a long account name, the launcher itself passes 260
  characters: the test's doing, to shorten.
- **F-35 — The application verified the tool from a staging place 30
  characters deeper than its place (2026-12-30, found when the user
  installed Manage 0.2.7 with the tool and the tool was not installed).**
  With (c) and (e) of F-34 the tool's deepest path is 169 characters and
  its place fits the limit for account names up to 29; but the application
  checked a new version in `…\.v<version>-<target>.staging\v<version>-<target>\…`
  before moving it into place, and that place is beyond the limit for every
  account name on a default Windows — so the application could not install
  the bundled tool there by construction, while the tool's own installers,
  which verify from the place, could. On the machine itself (long paths on
  since 2026-12-25) the bundled 0.2.7 passed every check the application
  applies from a place of exactly that depth; what stopped that day's
  install there is not known (the message is in the application's window
  only). Fixed in the release-by-commit task (its plan "Manage verifies the
  tool where it lives"): a version is moved into its place before it is
  checked and removed again when it does not answer; the result says how
  many files lie beyond the limit when long paths are off (as the tool's
  installer does); the installer removes the previous release's archive
  folder (`$INSTDIR\cli`, four archives by 0.2.7). The real-archive test
  then passed on the Windows ARM64 machine with the released 0.2.7-2
  (2026-12-30: "installed version 0.2.7-2 … 3 steps reported", 54 s), which
  closes the item below.
- **F-29 — The session-manager plugin (2026-12-22).** SSM port forwarding
  needs it on the Mac; its Homebrew cask wants an administrator password. The
  package was downloaded, checked against the cask's checksum, expanded with
  `pkgutil --expand-full`, and its binary put in `~/.local/bin` for the user.
- **F-24 — Why a slow start showed `degraded` on Windows (2026-12-22).**
  A venv's `python.exe` on Windows is a launcher that starts the interpreter
  as its child (measured on the Windows machine: the started process was
  6312, the interpreter 4816). The run state held the started pid and the
  phase record the interpreter's, so the record was taken for an earlier
  server's. Fixed: a server names its supervisor, whose pid it already
  watched, in both records; the status accepts a record that names the
  running supervisor while its writer is alive.
- **F-25 — An SSH session has neither the image's PATH nor its
  `CARGO_HOME` (2026-12-22).** The Linux runner sets the PATH of its own
  session (`$HOME/.cargo/bin:/opt/node/bin`); a machine set up by the setup
  script keeps Rust's registry in the user's home, as on any machine.
- **F-26 — The package list has comments (2026-12-22).** `xargs` read a
  comment's words as package names. Every reader takes the lines that are
  not comments as the names, whole; macOS's `xargs` has no `-d`, so the
  plain form is used everywhere.
- **F-27 — The package had no `.dockerignore` (2026-12-22).** An image
  build sent the whole package as its context, 11 GB of it, 9.3 GB the Rust
  `target` directory. `build/` is also left out of the Prettier check, which
  failed as soon as anything was built.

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

Status: Approved. Stages A to C on 2026-12-18; the changes to stages D and
E proposed on 2026-12-21 (INS-107, INS-108, the build command, the package
checks, and where each target is built), with these answers: Q-17 space was
made (99 GB free at the start of stage D); Q-18 the Windows packages are
built in the Windows machine, with the tools installed there; Q-19 no macOS
machine in UTM now, so stage E keeps a clean account on this Mac; disk images
are built the usual way from the agent's shell, and a refusal by Finder is
reported, not worked around. Stages F to J (the runners generalized, the EC2
build machines, the x64 targets verified there, images, their documentation)
and INS-109 and INS-110 were proposed and approved on 2026-12-22 (AWS profile
`default`). Stage F is done (2026-12-22).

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
| F | The runners generalized: Linux targets over SSH, an architecture for the Windows bootstrap, one toolchain source, the Windows slow start fixed | Your confirmation of stages F to J |
| G | The EC2 build lab | F; the AWS profile (Q-20) |
| H | The two x64 targets verified on EC2: every form, `verify`, the package check, the service lifecycle tests | G |
| I | Images baked after the first success | H |
| J | Documentation of the cloud machines; then the workflow on GitHub once; then Q-22 | H |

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

- **Q-17 — Disk space on this Mac.** 16 GB free (F-16) does not hold stage D:
  the targets and artifacts alone take most of it. Which of these may take
  space, and what should be skipped: release targets and artifacts (needed),
  a Linux build image (needed for INS-107), build tools in the Windows
  machine (only if Q-18 falls back to building there), a Linux machine in UTM
  (about 4 GB), a macOS machine in UTM (35 GB or more)? Nothing is deleted
  by the agent without your word.
- **Q-18 — Where the Windows packages are built.** Recommendation: cross-
  built from this Mac with `cargo-xwin` and NSIS, which needs no tools in the
  machine and builds x64 and ARM64 from one place; a spike decides, because
  the route is marked experimental by Tauri and one crate here (`ring`) needs
  the Windows SDK that `xwin` supplies. The alternative is building inside
  the Windows machine, which needs the tools of F-14 and the space of Q-17.
- **Q-19 — A macOS machine in UTM.** It would be useful for three things: a
  clean macOS for ACC-101 without a new account on this Mac; the disk-image
  step, whose Finder is the machine's own; and the Intel build under Rosetta
  in the machine. It costs 35 GB or more and about an hour of setup.
  Recommendation: yes, once Q-17 frees the space; until then the plan keeps a
  clean account on this Mac for stage E.
- **Answered 2026-12-21.** Q-17: space was made. Q-18: build in the Windows
  machine, with the tools installed there. Q-19: no macOS machine now; a
  clean account on this Mac for stage E. Disk images: the usual build from
  the agent's shell.
- **Q-20 — Account, profile, and region.** *Answered 2026-12-22:* Oregon
  (`us-west-2`), the cheapest of the usual regions; region and instance type
  are local settings (D-21); the commands use the `default` profile of the
  AWS CLI; the default VPC is assumed and confirmed at the first `up`.
- **Q-21 — Instance type.** *Answered 2026-12-22:* the smallest instance with
  enough to build, configurable, with a recommendation (D-21).
- **Q-22 — Release presets.** Which environment is the release line for each
  target. The leaning: locally for ARM and universal, GitHub Actions for x64.
  Decided after all five targets are verified and the workflow has run once.
- **Q-23 — Baked images.** *Answered 2026-12-22:* agreed (D-22).


**What each stage waits for:**

| Stage | Waits for |
|---|---|
| A | Nothing further |
| B | Nothing further |
| C | Nothing further for the CLI side |
| D | Your signing account; Q-17 to Q-19 for the proposed parts |
| E | All answered |
| F | Your confirmation of stages F to J |
| G | F, and the profile of Q-20 |
| H | G |
| I | H |
| J | H; the workflow's run needs your go-ahead |

### Documentation

| Stage | Pages | Reader |
|---|---|---|
| A | Package `README.md` and `AGENTS.md`; `docs/index.md`; the specification (`index.md`, `product-spec.md`, `requirements.md`); | Users and developers |
| C | `application/python/docs/service.md` (states, the phase, and "Upgrades" corrected: a restart runs the new version for a CLI behind `current`; otherwise services are installed again); `quickstart.md`; new rows in the service-management `requirements.md` and the matching `technical-spec.md` sections | Users and developers |
| D | `docs/development/releases.md`; the three installation pages; a pointer in the distribution sections of `application/python/README.md`; the shared specification "Distribution and first run" | Users and maintainers |
| G, J | `deploy/aws-build-lab/README.md` in the install lab's manner; a section on the cloud machines in `docs/development/releases.md` | Users who build and verify, and the maintainer who runs the lab |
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
- [x] Unit tests for each; extend the shared service lifecycle test body with
      a slow-start case. (Written 2026-12-21: passes on macOS and in the
      Linux container. **On Windows it fails and stays a test:** thirty
      seconds into the slow start the status says `degraded` instead of
      `starting`; see Implementation Notes. Not fixed.)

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

#### Open fixes of the first run on Windows (found 2026-12-22, F-33)

- [x] Extract on Windows completely (2026-12-23): `tar.exe` only where it
      wrote every file, otherwise the zip library; both counted against the
      archive, with a message that names the cause when files are missing
      (F-34). The library's way is slow: see F-34 for the decision that
      would make the fast way complete.
- [x] Give the tool time to answer on its first start after an installation
      (`FIRST_START_TIMEOUT`, ten minutes; the window says the first start
      can take a minute or two).
- [x] Apply the caller's environment to a batch launcher too (with a test).
- [x] `a_released_archive_is_installed_behind_the_current_link` passes on
      the Windows ARM64 machine with a released tool: 2026-12-30, with the
      released 0.2.7-2 and the fix of F-35 (checked from the place), on the
      ARM64 machine from `C:\crystal-lattice-build\manage-test` with a short
      `TMP`: "installed version 0.2.7-2 at …\.local\opt\crystal-lattice-cli\
      current\Scripts\crystal-lattice.cmd; 3 steps reported", 54 s. With the
      released 0.2.4 it rejected the tool and said why (2026-12-23:
      "__main__.py: error: unknown command: version. Nothing installed
      before was changed", 52 s). The x64 cloud machine has not run it (the
      machine is gone; the exit status `0xC000013A` stays unexplained).
- [ ] The installer script of the tool (`install.ps1`) unpacks completely
      on a default Windows machine again and counts its files (F-34).
- [x] Decide and shorten the installed folder's name and the deepest paths
      of the archive (F-34 c; agreed 2026-12-23, 060 Q-60-5): the folder is
      `v<version>-<target>`, the archive's name without the product's
      prefix, on every system (application `setup::folder_of`, both script
      installers, the tool's Windows installer and its uninstaller);
      `default_config/system_messages/reference/default-system-instructions`
      is `…/instructions` (184 to 169 characters at most). With the folder
      of 23 characters no file is out of reach for account names up to
      about 24.
- [x] The installer says when files would be out of reach (F-34 d): on
      2026-12-23 in a deep profile it wrote all 28,593 files, installed
      into `v0.2.4-windows-arm64`, and printed "NOTE: 404 of the tool's
      files lie beyond Windows' limit of 260 characters…" (133 for 0.2.4
      under a real profile of 16 characters; 0 for 0.2.5 there).
- [x] The application checks the tool under the short name, from a staging
      folder that is 52 characters shallower (2026-12-23): checked under
      the archive's long name at 199 characters, 0.2.4 crashed on start
      where the installed place would have let it run. A tool that fails
      is reported with its own error output, not with its first log line
      (`json()`; with a test). The application's real test under the real
      temporary folder of a 16-character account name cannot pass by
      construction: its own folder names add 81 characters; it runs with
      `TEMP` on a short path, and names its folders shortly (`clm-…`).

#### Stage D: installers and release build

- [x] Configure the bundler for Windows (x64, ARM64), macOS, and Linux. (Built and verified: macOS, Linux arm64 and x64 (Debian package), Windows arm64. Windows x64 needs an x86_64 Windows machine; the release workflow builds it.)
- [x] Make the Dock icon a build setting per preset (INS-106, Q-16).
- [x] Replace the placeholder icon with the Crystal Lattice icon. (The icons were made from the approved master already; the built bundles carry them.)
- [x] Create the shared specification "Distribution and first run", approved
      with the parent task, once Q-4 and Q-5 are decided.
      (`docs/development/specifications/distribution-and-first-run/`.)
- [x] Produce the three forms from one build: application, CLI installer,
      application with a pinned CLI archive. (Everywhere but Windows x64.)
- [ ] Add the package's build, verification, and release commands and the
      GitHub Actions workflow. (The commands exist and run: `build.py`,
      `package-check.py`, the npm names. The workflow `manage-release.yml`
      is written and parses; it has not run on GitHub.)
- [ ] Sign Windows builds with Azure Artifact Signing once the account and
      credentials exist; sign and notarize the macOS bundle.
- [ ] *(proposed, INS-107)* One build command for every target
      (`desktop/crystal-lattice-manage/scripts/build.py --target
      <macos|windows-x64|windows-arm64|linux-x64|linux-arm64> --form
      <app|cli|app-with-cli>`), which runs what each target needs: macOS
      natively (Apple silicon and Intel), Windows through the route Q-18
      picks, Linux in a container for both architectures; results under
      `desktop/crystal-lattice-manage/dist/release/<version>/`; `verify`
      checks each artifact's version, architecture, signature, and bundled
      archive.
- [ ] *(proposed, INS-108)* Package checks on real systems, in the pattern of
      `service_vm_test.py`: a check script per system in the package's tests
      (install, start, upgrade, remove), pushed and run over SSH in the
      Windows machine and a Linux machine, in a container per Linux
      architecture, and on this Mac for macOS.
- [ ] *(proposed)* Disk images without driving the Finder of this Mac: built
      by the release workflow, in a macOS machine in UTM (Q-19), or by you
      from your own Terminal, where macOS asks its one-time consent.
- [ ] Checkpoint 4: installers exist for every target, signed.

#### Stage E: acceptance and documentation

- [ ] Run ACC-101 on Windows ARM64 in the VM, on macOS in a clean account,
      and on Linux in a desktop session.
- [ ] On macOS Intel, run the parts of ACC-101 that need no desktop (install,
      CLI, service, sign-in start). Windows x64 is not exercised (Q-12).
- [ ] Record what was not verified and why.
- [ ] Finalize the documentation pages listed under Documentation.
- [ ] Checkpoint 5: you confirm the human-judged parts.

#### Stage F: the runners, before the cloud (proposed)

- [x] The status during a slow start on Windows. Cause F-24; fixed; the two
      Windows lifecycle tests pass on the machine (2 passed, 122 s), and the
      application's default local suite passes against the worktree (999
      passed, 2 skipped).
- [x] Linux targets over SSH. Verified with the build image run as an SSH
      machine (the same caches mounted): `linux-arm64` `app` built there
      natively, fetched back, verified (exit 0).
- [x] The Linux package check on a Linux machine over SSH: 9 ok, 0 failures.
      The Windows package check through the restructured command: 11 ok.
- [x] The setup script of the Windows machine takes its architecture, and
      `-DryRun` says what it would install: on the ARM64 machine it names the
      ARM64 tools, Rust 1.93.1, Node 20.19.5, all read from the files;
      `-Architecture x64` names the x64 tools. The x64 installation itself is
      first run on the cloud machine (stage G).
- [x] One toolchain source: `src-tauri/rust-toolchain.toml`,
      `.node-version`, `scripts/linux-packages.txt`; the image, both setup
      scripts, and the workflow read them; `scripts/tests/` (22 tests) fails
      on a version kept elsewhere. Also done on the way: the workflow now
      installs the package's dependencies, which it did not; `--machine
      user@host[:port]` for either system, with `--known-hosts`.

#### Stage G: the EC2 build lab (proposed)

- [x] `deploy/aws-build-lab/` in the install lab's manner: `up`, `bootstrap`,
      `run`, `forward`, `status`, `bake`, `down`, a README, an offline test
      (`tests/offline.sh`, 45 checks with a stand-in for the AWS CLI); one
      stack per system (`linux`, `windows`), no inbound rules, an SSM port
      forward for SSH with the host key read through SSM.
- [x] Each machine installed from the same files as the other environments:
      the bootstrap carries the package's setup scripts with the files they
      read. Automatic sign-in at boot was not needed (F-23): on Windows
      Server with nobody signed in, the application starts from the SSH
      session (the package check passed).
- [x] Every instance terminates itself three hours after it starts
      (`InstanceInitiatedShutdownBehavior: terminate`); `up` reads the price
      of an hour from the Price List API before it creates anything
      (measured 2026-12-22: Linux 0.1504, Windows 0.2240 USD an hour for
      `t3a.xlarge` in Oregon).

#### Stage H: the two x64 targets verified on EC2 (proposed)

- [x] Linux x64 on EC2 (Ubuntu 22.04, `i-09539131592e859de`): `app` built
      natively in 21 minutes (10m 41s of compilation; the AppImage included,
      4m 38s), `app-with-cli` (deb 103.1 MB carrying the identical released
      archive; AppImage 178.0 MB), both fetched back and `verify`ied; the
      package check ran on the machine itself, not in a container (9 and 10
      ok, 0 failures); the service lifecycle tests natively with systemd as
      root: 2 passed, 1 skipped (the boot case, the Docker route's), 75 s.
- [x] Windows x64 on EC2 (Windows Server 2022, `i-095bfcc3a87c46016`):
      `app` built on the machine in 30 minutes (16m 26s of compilation),
      `app-with-cli` (pinned the released 0.2.4 archive), both fetched back
      and `verify`ied; the `cli` form is compiled by makensis where the
      command runs (here), as designed. The package checks on the machine:
      `app` 11 ok, 0 failures (the application starts with nobody signed in,
      F-23); `app-with-cli` with the tool's installer 21 ok, 0 failures, 2
      skipped (the service steps of the released tool). The service lifecycle
      tests: first 1 failed ("no process is running": Task Scheduler runs a
      user's task only while that user is signed in, and nobody was; F-30);
      after `console.sh` gave the machine a signed-in desktop: 2 passed in
      3m 11s, slow start included.
- [x] Both machines destroyed after their run: the Linux one after its image
      was made; the Windows one after its image (see stage I).

#### Stage I: images (proposed)

- [x] After the first success of each machine, an image was made and noted
      in `/crystal-lattice/build-lab/<system>/ami` (SSM): Linux
      `ami-0fa868ac4899186ed` (4.5 GB used, about 12 minutes); a machine from
      it was ready in three minutes with all its tools. Windows: the first
      image `ami-0e53c66adbb6df684` (35 GB used, 37 minutes) still carried
      the automatic sign-in and its password, because a snapshot taken
      without a restart reads the disk and the change was not on it yet
      (F-31); `bake.sh` now makes a Windows image only after a restart, and
      the image was replaced (see the notes). `bake.sh` keeps the newest
      image of a system, switches the Windows sign-in off first, waits for up
      to forty minutes (the CLI's own waiter gives up after ten), and `--ami`
      notes an image that was made already. The image of a system is made
      again with `up.sh --fresh` followed by `bake.sh`.

#### Stage J: documentation, then the workflow, then the presets (proposed)

- [x] The cloud machines in `releases.md` and the lab's README;
      `service-verification.md` for the service tests on a machine.
- [ ] With your go-ahead, the workflow on GitHub, once; what it shows is
      fixed.
- [ ] Q-22 decided; INS-110 planned from it.

### Requirement verification

| Requirement | Smallest reliable evidence |
|---|---|
| APP-101, APP-102, APP-103, APP-104 | One end-to-end run with the real application, a real CLI, and the real service manager: add a workspace from the window, watch it reach running, stop it, see the tray agree. Automated where the WebDriver tooling supports the target; on Windows a recorded run in the VM plus your confirmation |
| APP-105 | Unit tests of the lookup order over a temporary directory tree |
| APP-106 | An integration test that installs a bundled archive through the application's own code and then detects the CLI at `current`. The download path is exercised once against the public download domain as a named check, not in the default test run |
| APP-107 | The specification files exist and you confirm them (Checkpoint 1) |
| INS-101 | The release build's output: three forms for every target, and each form installed once |
| INS-102 | On each system: install CLI A at the stable location, install a service, switch `current` to B, `status` reports running, `restart`, and the server reports B |
| INS-103 | Install, upgrade over it, uninstall, in the VM and in a clean macOS account; user data still present afterwards. Proposed: the same run scripted by the package checks (INS-108) on each system |
| INS-107 | From this Mac: each target built by the one command; the artifact list with name, version, and architecture |
| INS-108 | The package checks: on the Windows machine, a Linux machine, a container per Linux architecture, and this Mac: install, start, upgrade, remove, each asserting the files, the process, the settings, the service, and the bundled archive's digest |
| INS-104 | Signature verification of the Windows installers and application; Gatekeeper assessment and stapler validation of the macOS bundle |
| STA-101 | Unit tests of the record at each transition; one service start on a workspace whose first start installs a plugin, with the record observed |
| STA-102 | Unit tests of the state evaluation with a record; the shared lifecycle test body with a slow-start case, where the server needs more than 30 seconds and `install` still succeeds |
| STA-103 | Unit test; `--version` added to the release smoke check |
| STA-104 | Unit test with a definition whose interpreter path does not exist |
| INS-109 | On each EC2 machine, the full run's output: every form built, `verify`, the package check, and the service lifecycle tests, slow start included |
| INS-110 | The preset table in `build.py`, and one release build per target from its preset |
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
  Events (F-17). The most likely cause is consent, not the machine: macOS
  asks the user once before an app may control Finder, the prompt belongs to
  the app that runs the shell, and from an agent's shell that prompt is not
  answered, so Finder's reply times out. From your own Terminal the prompt
  appears and the step should pass; that was not tried, because the agent
  does not drive Finder on this Mac. The code builds in release mode without
  that step (`npm --prefix desktop/crystal-lattice-manage run build`, then
  `cargo build --release` in `src-tauri`). A leftover `rw.*.dmg` was removed
  from `bundle/macos/`; nothing stayed attached.
- 2026-12-21, after the user's questions on stage D. Read, and nothing
  changed: the Windows machine (F-14), Docker (F-15), the disk (F-16), and
  the bundler's disk-image script (F-17). Proposed INS-107, INS-108, Q-17 to
  Q-19, and the stage D items marked *proposed*; the plan is Draft for those
  until confirmed.
- **Suggested order for stage D:** presets and the Dock-icon constant; the
  bundler's targets and forms; the three forms from one build; the build,
  verification, and release commands with the workflow; the shared
  specification; signing last, when the account exists. Each step ends with
  what was verified and what was not.
- **For stage E:** the Windows VM is not started without the user's go-ahead
  (F-13). The remaining `Not implemented` markers go only after their text
  is verified, and the package joins `docs_site/packages.toml` then.
- 2026-12-21, stage D and the rest of stage C, after the confirmation.
- **The rest of stage C is written:** the fixture
  `application/python/tests/fixtures/slow-plugin` (its wheel takes
  `CRYSTAL_SLOW_PLUGIN_BUILD_SECONDS`, 45 by default, to build), `run_slow_start`
  in `service_harness.py`, and one test per system at the end of the macOS,
  Linux, and Windows files. On macOS the service integration file passes (3
  tests): the service stays `starting` with "installing plugin: slow-plugin"
  past the old window, `install` exits 0, and stop, start, and uninstall
  follow. The tool names the plugin by its distribution name (`slow-plugin`),
  not its module name. The Linux and Windows runs are still to do.
- **The Dock icon (INS-106) is built:** `src-tauri/src/dock.rs` reads
  `CRYSTAL_LATTICE_MANAGE_DOCK_ICON` when the application is compiled:
  `setting` (the default; the application alone) or `desktop` (a bundle with
  the desktop application, which then needs
  `CRYSTAL_LATTICE_MANAGE_DESKTOP_BUNDLE_ID`; a Dock click opens it with
  `open -b`, through LaunchServices and no Apple Event). The setting
  `dockIcon` lives with the others; the window offers it only on macOS and
  only where the setting decides. Rust 62 unit tests, window 63 tests.
  Whether the window comes forward at first run without an icon in the Dock
  is for the eye: not verified yet.
- **The build command (INS-107) is `scripts/build.py`**, with its design in
  its module docstring. Verified for real on this Mac:
  `build --target macos --form app-with-cli` pinned the two released archives
  (v0.2.4) byte for byte, built a universal application (x86_64 and arm64),
  and made the disk image (192 MB); `verify` read version, identifier,
  architectures, the ad-hoc signature, and the digests of the carried
  archives. The `x86_64-apple-darwin` Rust target was added to this Mac for
  the universal bundle.
- **The disk image:** the first attempt failed with Finder's `-1712` again;
  the two that followed built it. Nothing was worked around. When Finder does
  not answer, the command keeps the application bundle and says the image is
  missing.
- **The tools on the Windows machine:** `scripts/setup-windows-build-vm.ps1`
  installed Visual Studio Build Tools and Rust 1.93.1 (both targets); Node
  was in progress. Three lessons are in the script: the ARM64-named
  bootstrapper address is no short link (it leads to a search page) and the
  regular bootstrapper installs the Arm64 tools; `Invoke-WebRequest` of
  Windows PowerShell once saved an HTML page as the file, so downloads use
  `curl.exe`; what comes back is checked by its first bytes (MZ, or PK for a
  zip).
- **What an `app-with-cli` build pins:** the released archive of its target,
  from where the application downloads it on first run
  (`…/crystal-lattice-cli/crystal-lattice-python-runtime-v<version>-<target>…`),
  or one given with `--cli-archive`. A release pins what it built. The
  Windows ARM64 CLI archive needs an OpenSSL build through vcpkg (the release
  workflow does that), so it is not rebuilt for a local application build.
- **Next:** Linux in a container (`build/linux.Dockerfile`), Windows over
  SSH, the installer of the tool alone on Windows, the package checks
  (INS-108), the workflow, the specification, the documentation, and signing
  when the account exists.
- 2026-12-21, later. **Built and verified for real:**
  - macOS: `build --target macos --form app-with-cli` (application and disk
    image) and the package check `package-check.py macos`: 0 failures (the
    image mounts, the application carries both released archives byte for
    byte, starts and is running ten seconds later in a home of its own, and
    deleting it keeps the settings).
  - Linux ARM64: `build --target linux-arm64 --form app-with-cli` in the
    container (`.deb` 102.7 MB, AppImage 175.8 MB, the released archive
    carried, read from the `.deb` by `verify`).
  - Windows ARM64, the tool alone: `build --target windows-arm64 --form cli`
    builds `Crystal Lattice CLI_0.2.4_arm64-setup.exe` on this Mac with
    makensis (installed through Homebrew): the released archive and
    `install.ps1` in one installer, one code path for installing the tool.
- **Found by the checks and fixed:** results under `dist/` were deleted by the
  next frontend build (Vite empties `dist/`), so results live in
  `build/release/`; in the container the Rust toolchain was hidden by an
  empty volume; over SSH the remote shell ate the quotes of a PowerShell
  command (now sent encoded); npm wants a workspace by its path, not its
  folder name; makensis wants dash-style options on macOS and its defines
  before the script.
- **The tools are on the Windows machine** (`setup-windows-build-vm.ps1`,
  second run 2 minutes): Build Tools at `C:\Program Files (x86)\Microsoft
  Visual Studio\2022\BuildTools` (exit 3010, a restart is due), Rust
  1.93.1 for both Windows targets, Node 20.19.5.
- **Still running when this was written:** the Windows ARM64 application
  build on the machine (its Rust build is slow there: 4 GB, 2 processors)
  and the Linux package check. **Not done:** the other forms and targets
  (`app` everywhere, `linux-amd64`, `windows-amd64`), the Windows package
  check, the workflow, the specification "Distribution and first run", the
  documentation, signing (Q-13).
- 2026-12-21, night. **Verified for real since the last note:**
  - `package-check.py macos`: 0 failures for both forms (`app`, `app-with-cli`).
  - `package-check.py linux` for Linux ARM64: 0 failures (the Debian package
    and the AppImage both start under a virtual display and are running
    twelve seconds later; removal keeps the settings).
  - The Windows SDK (10.0.26100) and LLVM were added to the Windows machine;
    the setup script installs both now (`setup-windows-build-vm.ps1`, 3
    minutes when most is there).
- **Found and fixed:** the Linux x64 AppImage tool is an x86_64 program that
  this Mac's emulation refuses to run ("Exec format error"), so that AppImage
  is not built in a container here; the Debian package is, in two steps now,
  and the report says the AppImage is missing. On Windows a dependency's C
  library (`ring`) looks for clang when it does not find the MSVC compiler
  on an ARM64 host, hence LLVM; the MSVC linker is found through the Visual
  Studio developer environment, imported by the runner; `npx --no-install
  tauri` does not find the CLI on Windows, so the CLI's own script is run
  with Node on every system.
- **Written, not run:** `.github/workflows/manage-release.yml` (builds every
  target and form with `build.py`, verifies, runs each package check on its
  runner, uploads; signing only for macOS through Tauri's variables; Windows
  signing stops with a message until Q-13). It parses; it has not run on
  GitHub.
- **Written:** the shared specification "Distribution and first run"
  (`docs/development/specifications/distribution-and-first-run/`, three
  files); `docs/development/releases.md` in the package; pointers in its
  README, `AGENTS.md`, and development index; the npm names `manage:package`,
  `manage:package:verify`, `manage:package:check`.
- **Running when this was written:** the Windows ARM64 application build on
  the machine and the Linux x64 build in its container.
- 2026-12-22, after midnight. **The Windows ARM64 installer of the application
  is built on the machine** (`Crystal Lattice Manage_0.0.0_arm64-setup.exe`,
  95.9 MB) and fetched back; the code of stage C that is Windows-only had
  never been compiled there and needed two ordinary fixes (a trait import,
  a result that was negated).
- **Two defects of the existing tool installer found by the Windows package
  check, on a machine whose user name is 17 characters long:**
  1. `install.ps1` extracted the archive with .NET's zip extraction into the
     temporary folder, which refuses paths past 260 characters; a Python
     runtime reaches them there. The script extracts with `tar` beside the
     versions now, as the application's installer does.
  2. Reinstalling over an existing version removed the old folder with
     `Remove-Item`, which fails on those paths, silently; `Move-Item` then
     put the new version *inside* the old one, and the command was broken
     with no word. Removal is now .NET's deletion with the long-path prefix,
     then `robocopy`, and a folder that still stands is an error.
  The static test of the script pins both (`test_install_powershell_script.py`,
  5 passed); the Windows check exercises both (install, then install again).
- **Two findings about the tool-alone installer (`cli-installer.nsi`):** NSIS
  keeps `$PLUGINSDIR` empty until `InitPluginsDir` or the first plugin call,
  so files extracted there earlier went to a folder at the root of the drive
  and the script was never found; and an inline PowerShell command lost its
  quotes on the way, while its launcher's "error" passed as a zero exit code.
  The installer initializes the folder, runs the script through a small
  runner with plain arguments, keeps the script's output in `install-log.txt`
  and its own outcome in `installer-log.txt` beside the versions, and treats
  the launcher's error as one.
- **Windows x64 packages** are not built: they need an x86_64 Windows machine
  (the application) and an x86_64 build of the CLI archive (the runtime is
  built on the machine it runs on); the release workflow builds both. On this
  Mac, the Linux x64 AppImage is not built (its tool is an x86_64 program the
  emulation refuses); the Debian package is.
- 2026-12-22, the end of this session. **The Windows package check passes:
  22 assertions, 0 failures** (`package-check.py windows`, with the tool's
  installer): the application installs silently per user and is listed, the
  Start menu has it, it carries the released archive byte for byte, it starts
  and is running ten seconds later, removal keeps the settings; the tool's
  installer installs the tool and its uninstaller removes the version and its
  command with nothing using it. Two steps are skipped and say why: the
  service steps need a release of the tool that has the `service` command.
  A second run over the first (the reinstall case) passes too.
- **The service lifecycle tests with the slow-start case:** macOS 3 passed;
  the Linux container run passed; **Windows: the lifecycle test passes and
  the slow-start case fails** — thirty seconds into the plugin's
  installation, `service status` says `degraded` ("processes are up but the
  HTTP health check fails") where macOS and Linux say `starting`.
  `live_startup_record` trusts the phase record only when its pid is the pid
  the supervisor started. Hypothesis, not verified: in a Windows virtual
  environment `python.exe` is a launcher that starts the real interpreter as
  a child, so the server's own pid (in the record) never equals the
  supervisor's. The test stays as it is; the fix is in `service/status.py`
  (how the Windows backend matches the record to the server), to do next.
- **Built in this session, all read by `verify`:** macOS `app` and
  `app-with-cli` (universal, disk image), Linux arm64 `app` and `app-with-cli`
  (`.deb`, AppImage), Linux x64 `app-with-cli` (`.deb`), Windows arm64
  `app-with-cli` (installer) and `cli` (installer of the tool alone).
  Package checks: macOS 0 failures (both forms), Linux ARM64 0 failures,
  Windows ARM64 0 failures.
- **Not done:** Windows x64 (needs an x86_64 Windows machine or the
  workflow), the Linux x64 AppImage here, the upgrade steps of the Windows
  check (`--upgrade-directory`, written, not run: there is no older build to
  install over), the release workflow on GitHub, signing (Q-13), the Linux x64
  package check, and the acceptance of stage E.
- **Left on the Windows machine:** the build workspace `C:\crystal-lattice-build`
  (the tree, the npm tree, Rust's target), the tools, and the venv of the
  service tests. Nothing of the application or the tool is installed there
  after the check.
- 2026-12-22. The work of stage C's remainder and stage D is committed as
  `5c19bea75` ("Add package builds and checks", 42 files). Stages F to J,
  INS-109, INS-110, D-20 to D-23, Q-20 to Q-23, and F-20 to F-23 are
  proposed; the plan is Draft for them until the user confirms. Answers of
  the day: Oregon and local settings for region and instance type (Q-20, the
  profile still to name), the smallest viable instance with a recommendation
  (Q-21), images baked (Q-23).
- 2026-12-22, stage F. The Windows slow start: measured, fixed in the
  records and the status (`startup_phase.py`, `connection_record.py`,
  `service/status.py`, the constant moved to `service/definition.py`), tests
  added in `test_service_startup_phase.py` and `test_service_reachability.py`;
  2 passed on the Windows machine. The runners: `build.py` builds a Linux
  target on a Linux machine over SSH as it does on a Windows machine
  (`build_on_machine`, `inside_command`, `linux_script`, `windows_script`),
  `--machine user@host[:port]`, `--key`, `--workspace`, `--known-hosts`,
  `--in-container`; `package-check.py` checks on a Linux machine the same
  way. An option wins over the system's variables, which win over the
  generic ones; three tests caught three holes in that order. One block
  rewrite of `build.py` cut out `find_makensis` and
  `build_cli_installer`; restored from the commit and verified name by name;
  later edits to that file use one anchor each. Verified: Windows ARM64 `app`
  through `--machine` (built in 4m 34s, verified), the Linux container path
  with the image rebuilt from its files (deb and AppImage), Linux over SSH
  (build and check). The amd64 image is rebuilt at the next build of that
  architecture; it was not rebuilt today. The setup script for a Linux
  machine (`scripts/setup-linux-build-machine.sh`) is written and
  syntax-checked, and first runs on the cloud machine (stage G). Removed:
  the stand-in container and an unused volume of 2026-12-21.
- 2026-12-22, stages G to I. `deploy/aws-build-lab`: `up`, `bootstrap`, `run`,
  `forward`, `status`, `console`, `bake`, `down`, two templates, the
  bootstraps, an offline test (45 checks). On EC2 in Oregon: Linux x64 and
  Windows x64 built every form (the Linux x64 AppImage for the first time),
  were checked with the real installers on the machines, and ran the service
  lifecycle tests; images kept: Linux `ami-0fa868ac4899186ed`, Windows
  `ami-01536ceefdaaad60f` (the first Windows image, which kept the sign-in
  and its password, F-31, was deleted). A machine from each image was ready
  in three and six minutes with all its tools. Every machine was deleted at
  the end; nothing runs. Cost of the day's machines: about 1.8 hours of
  Linux (0.27 USD) and 2.9 hours of Windows (0.65 USD); the two images keep
  about 40 GB of snapshots. Also on the way: the build command downloads with
  curl (the python.org Python on a Mac has no certificates), the tool's
  installer script travels with the tree, a Linux service-test runner
  (`scripts/service_machine_test.py`) and the Windows one take the lab's
  variables (`tests/test_service_machine_runners.py`). Lessons for the next
  one: never rewrite a script while it runs (bash reads it as it goes: the
  Windows `up.sh` of the first machine met a function it did not have); a
  foreground command is cut at ten minutes, so long steps run in the
  background with a log.
- 2026-12-22, local checks after stages F to I: the application's default
  suite 1004 passed, 2 skipped; the package's scripts 22 passed; the lab's
  offline test 45 ok; ruff, black (the files that were formatted before),
  Prettier, and the shell syntax of every script under bash 3.2.

