# Agent Guidelines

Start with `README.md` for setup and commands. This page is for changing the
package.

## What is decided

- The application is built with Tauri 2: a Rust part in `src-tauri/` and a
  window in TypeScript with React and Vite in `src/`.
- The application never runs a server. It calls `crystal-lattice service`
  for every server operation.
- It calls the CLI through its launcher, as a user does
  (`crystal-lattice service <verb> --json`). The launcher exports the
  environment that a service records, so a bare interpreter call is not
  equivalent. On Windows a `.cmd` launcher is started through `cmd.exe`
  without a console window; an `.exe` launcher is started directly.
- `--json` belongs to the `service` command and comes after it. Before it,
  the command prints its usage text.
- What a workspace's text is comes from the service command: the application
  capitalizes the first letter of a detail and adds no words of its own.
- A workspace is an installed service. The application keeps no list of its
  own; `~/.crystal/projects.json` is written whenever the CLI runs anywhere
  and is not a list of the user's workspaces.
- The tool the application installs lives under the installers' root, in a
  directory named after the archive, behind a link named `current`. The
  application and the command on `PATH` use it through that link. A version
  directory that is already there and answers is never replaced: a service
  may be running from it.
- Nothing installed before changes until the new tool has answered from where
  it was unpacked. The check is `version --json` as an installed runtime and
  the `service` command.
- The first run is shown while the application has no settings, or until its
  step is done. Starting at sign-in is one value per build preset, read when
  the application is compiled.
- The behavior is specified in
  `docs/development/specifications/management-application/`. Keep that
  specification and `docs/` accurate to what the package does. User
  documentation describes only behavior that exists.
- One bridge serves the computer. Its address is `application.bridge_url` in
  the user's configuration; the application never stores it and holds no
  address of its own, not even the demonstration bridge's (it asks the tool
  with `bridge check --default --address-only`). A workspace has no bridge
  address in the application: it uses the bridge or it does not.
- The application adds no state and no knowledge about reaching a server.
  What `crystal-lattice service status` reports (`address`, `discovery`,
  `bridge`, `port_in_use`) is what the window shows.
- Turning a way of connecting on restarts the server: the window asks first
  and then runs `service reinstall` with only that change. The same verb is
  **Reinstall the service** for a workspace whose recorded tool is gone.
- Automatic discovery is marked experimental wherever the window offers or
  names it.
- The demonstration bridge's address is put in the field only by **Use
  default**. Nothing is filled in on its own.
- The sign-in is the tool's: `auth login bridge --no-open --json`, followed
  line by line. Stopping it sends the command Ctrl-C's signal, so that it
  cancels its attempt; `Child::kill` would not let it.
- The bridge line is read when the tool is first found and after something
  about the bridge changed, never at every refresh: reading it costs two
  commands, one of which loads the plugins.
- The buttons of the bridge line are named for the bridge ("Set up a
  bridge…", "Change bridge…", "Sign in to the bridge…"): the line about the
  tool has a **Set up…** and a **Change…** of its own, and two buttons with
  one name on one page are nobody's friend.

## What lives here

| Path | Holds |
| --- | --- |
| `src-tauri/src/cli.rs` | Running the launcher, with arguments as a list, a timeout, the Windows batch command line, and a command followed line by line (`stream`, stopped like Ctrl-C) |
| `src-tauri/src/bridge.rs` | The bridge of the computer: reading it, checking and setting its address, following the sign-in, restarting the workspaces that use it |
| `src-tauri/src/services.rs` | What `service list`, `install`, `reinstall`, the control verbs, `config`, and `bridge check` are called with, and how their documents are read. The tool writes its names in snake case; `state.rs` writes the window's in camel case |
| `src-tauri/src/state.rs` | The application's states, their texts, and the actions each state offers |
| `src-tauri/src/lookup.rs` | Finding the tool: the order of candidates, and what counts as a usable tool |
| `src-tauri/src/setup.rs` | Installing the tool: the stable location, the `current` link, the bundled archive, the one download, the command on `PATH` |
| `src-tauri/src/settings.rs` | The application's own settings file |
| `src-tauri/src/tray.rs` | The icon and its menu |
| `src-tauri/src/commands.rs` | What the window and the tray can ask for, the refresh, and the refresh loop |
| `src-tauri/src/lib.rs` | Start-up and the window's close behavior |
| `src/api.ts` | The only file that imports from `@tauri-apps`; the types mirror the Rust structs |
| `src/App.tsx`, `src/components/` | The window: the first run, workspaces, add-workspace dialog, log view with both logs and the level, settings |
| `src/components/ConnectPanel.tsx`, `BridgeLine.tsx`, `BridgeDialog.tsx`, `SignIn.tsx` | The ways to reach a workspace; the line about the bridge; its dialog; the sign-in followed from the tool |
| `src/components/FirstRun.tsx`, `ToolSetup.tsx`, `SettingsView.tsx` | The first run's five steps; the command-line tool's three cases, shared with the settings; the settings |
| `src/words.ts` | The words of the actions and the service name made from a folder name |
| `src/*.test.tsx` | Window tests with the application's interface mocked |
| `src-tauri/tests/real_cli.rs` | The application's code against a real tool; ignored by default |
| `src-tauri/src/dock.rs` | The Dock icon of macOS: one mode per build, the setting, and opening the desktop application |
| `scripts/build.py` | The one build command: targets, forms, the pinned archive, the machine that builds a target of another system, and `verify` |
| `scripts/package-check.py`, `scripts/package-checks/` | The package checks on Windows, Linux, and macOS |
| `scripts/tests/` | Tests of the two commands' options; nothing is built |
| `.node-version`, `src-tauri/rust-toolchain.toml`, `scripts/linux-packages.txt` | The toolchain and the Linux packages, each named once; every environment reads these files |
| `scripts/linux.Dockerfile` | The Linux build image, for both architectures |
| `scripts/cli-installer.nsi`, `scripts/uninstall-cli.ps1` | The Windows installer of the tool alone |
| `scripts/setup-windows-build-vm.ps1`, `scripts/setup-linux-build-machine.sh` | The tools of a Windows or a Linux machine that builds |

## Where to change what

- **A state, its text, or its actions:** `state.rs`, the "States" section of
  the specification, and `words.ts` when an action is added. The window shows
  the text the application sends; it has no words of its own.
- **A service operation:** `services.rs` for the arguments, `commands.rs` for
  the command the window calls, `api.ts` for its other end, and the
  specification.
- **The lookup order:** `lookup.rs` and the "Finding and setting up the
  command-line tool" section of the specification.
- **The menu:** `tray.rs`. Item ids are read back by `parse_item_id`.
- **Installing the tool:** `setup.rs`, and the "Finding and setting up the
  command-line tool" section of the specification. `commands.rs` has the
  command the window calls.
- **A step of the first run:** `FirstRun.tsx`. Each step is reachable again
  from `SettingsView.tsx`; add it there too.
- **Starting at sign-in:** `commands.rs` (`set_sign_in`), the plugin in
  `lib.rs`, and `start_at_sign_in_default` there.
- **A log source or the log level:** `services.rs` for the call, `commands.rs`
  for `read_log` and `set_log_level`, `LogView.tsx` for the choice.
- **How the application learns what the server is doing:** nothing here; the
  service command reads the server's startup record and reports
  `startup_phase` with its words.
- **How the window looks:** `src/styles.css`.

## Security rules

The content of the window is not trusted. Keep these rules when changing the
package:

- The window makes no network request of its own. The content security policy
  in `tauri.conf.json` allows none, and the build puts no script inline.
- The window reaches the system only through the application's commands. Add
  one command per need, and check in the Rust part what each command is
  given before acting on it: a name is used only to find a listed workspace,
  never to build a path.
- The window's capability file grants the dialog's folder and file picker and
  nothing from other plugins. The clipboard and the opener are reached from
  Rust.
- Only an address the server reports for the web application is handed to
  the browser. A workspace's bare address is not opened.
- The application downloads one thing, the tool's archive, from the download
  domain named in `setup.rs`, and only when the user chose **Install**. The
  page it opens for the mobile application's instructions is a constant in
  `commands.rs`; the window passes no address.
- An archive is unpacked with the system `tar` on macOS and Linux, as the
  script installers do, and the entries are not rewritten. On Windows the
  system `tar` is used when it wrote every file and the zip library
  otherwise, counted against the archive on both ways: Windows limits a path
  to 260 characters unless long paths are switched on for the machine. The
  same limit is why the installed directory is named `v<version>-<target>`
  (`setup::folder_of`), not after the archive, in the application and in the
  script installers alike. The command the
  application writes is its own text, through `current`.
- A new version is given its place before it is checked, and a tool that
  does not answer is removed again: the place is free or holds a remnant of
  the same version (one that answers is kept, a service may run from it), and
  the check must run from where the tool will live — a staging place is 30
  characters deeper than the place, and under a default Windows the tool
  cannot reach its deeper files from there. On Windows with long paths
  switched off, the result says how many of the tool's files lie beyond the
  limit under the account name, as the tool's own installer does
  (`setup::beyond_limit_for`).
- Nothing asks for administrator rights.

## Build rules

- The dialog plugin is pinned to 2.8 on both sides: 2.9.0 of the Rust crate
  needs Rust 1.94, and the repository builds with 1.93.
- `cargo test` embeds the window's files, so build the window first;
  `npm run manage:test:rust` does both.
- The window's files come from `dist/`, which is not committed.
- The autostart plugin is used from Rust only. The window asks through
  `set_start_at_sign_in`; no permission for the plugin is granted to the
  window.
- `CRYSTAL_LATTICE_MANAGE_START_AT_SIGN_IN=on` in the environment of the
  build makes an application that offers starting at sign-in by default. It
  is read when `lib.rs` is compiled.
- Three variables keep a run away from the user's own installation; the
  README lists them. Use them whenever the application is started from a
  source checkout to try **Install**.
- Markdown is hand-formatted; `.prettierignore` leaves it alone.
- Packages are built with `scripts/build.py`, never by hand: it sets the
  build's variables per form, pins the released archive, and keeps results in
  `build/release/` (`dist/` is emptied by every frontend build). Every built
  package is checked on its system with `scripts/package-check.py`.
- A version of Rust, Node.js, or a Linux package is changed in the file that
  names it (`.node-version`, `src-tauri/rust-toolchain.toml`,
  `scripts/linux-packages.txt`), never in an environment; the image, the
  setup scripts, and the workflow read those files.
- `CRYSTAL_LATTICE_MANAGE_DOCK_ICON` is read when the application is compiled:
  `setting` (the default) or `desktop` with
  `CRYSTAL_LATTICE_MANAGE_DESKTOP_BUNDLE_ID`.
- The icons in `src-tauri/icons/` come from the approved master,
  `mobile/crystal-lattice-control-rn/ios/CrystalLatticeControlRN/Images.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png`,
  made with `tauri icon`. The tray icon is drawn in code.

## Not verified yet

- Nothing has been run on Windows or Linux. The Windows batch command line
  is covered by unit tests only.
- The window has been started on macOS and stayed up, and its list and
  actions were tried by hand; its content has not been checked by an
  automated test through the real application commands. The window tests
  mock the application's interface, and the integration test covers the
  application's code without the window.
- The log view's two sources and the log level choice are covered by the
  window tests and by the real-tool test, and have not been tried by hand.
- The first run is covered by the window tests, with the application's
  interface mocked, and has not been walked by hand.
- A real download is not exercised: the current release, 0.2.4, has no
  `service` command, so the application would report it and change nothing.
  Installing from a released archive is, by the test that needs
  `CRYSTAL_LATTICE_MANAGE_TEST_ARCHIVE`.
- The Windows paths of `setup.rs` are written but never compiled for Windows:
  the zip archive, the directory junction, and the `.cmd` command. A check
  for a Windows target on a Mac stops at `ring`, whose C code needs a Windows
  SDK; it takes a Windows machine.
- The system entry for starting at sign-in was not switched on or off by
  hand.
- Nothing of connecting has been tried with a phone. The first run and the
  panel are covered by the window tests with the application's interface
  mocked; the service command's reachability report, `reinstall`, the
  configuration and bridge commands, and stopping a waiting command like
  Ctrl-C are covered by the real-tool tests on macOS.
- The sign-in was not followed through the window. The command's JSON lines
  were read from a real sign-in that was cancelled, and the window's reading
  of them is covered by its tests.
- The `libc` call that stops a command like Ctrl-C is used on Unix only; on
  Windows the command is ended, without letting it cancel its attempt.

## Related specifications

- The service command the application depends on:
  `application/python/docs/development/specifications/service-management/`.
- The owning task:
  `tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md`.
