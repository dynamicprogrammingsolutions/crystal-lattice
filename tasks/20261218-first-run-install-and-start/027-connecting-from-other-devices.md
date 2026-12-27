# Connecting from other devices

For each workspace, show the ways a client can connect and what each one
needs; set up the bridge once per computer; and make the service command
report and change a workspace's reachability.

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On: tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md
(stage C: the application, the first run, and the stable location)

## Requirements checklist

- [x] **CON-101 — "Connect…" for every workspace.** In the window's row and
      in the tray, **Connect…** opens a panel for that workspace that lists
      the ways to connect and what each needs: on this computer, on this
      network by address, on this network by automatic discovery, and from
      anywhere through a bridge. A way that is not available says why and
      offers the one action that turns it on. The first run's "How to
      connect" step shows this panel for the first workspace.
- [ ] **CON-102 — The address is the right one.** The panel never offers
      `127.0.0.1` to a phone. For this computer it says the address is for
      Crystal Lattice Control Desktop. For this network it shows the address
      the command-line tool prints at startup, with the workspace's port.
      *(Awaiting Checkpoint 4 (the phone): a phone on the network connecting with the address shown.)*
- [x] **CON-103 — One bridge per computer.** The bridge address lives in the
      user's configuration (`application.bridge_url`). The main window shows
      it with its sign-in state and offers to set it up, to change it, and to
      sign in. The application gives workspaces a checkbox for the bridge and
      no address of their own. After the address changes, the application
      offers to restart the workspaces that use the bridge.
- [ ] **CON-104 — One sign-in.** A sign-in done from the application is
      stored where every workspace on the user's configuration finds it. When
      the computer is signed in and one workspace still reports that a
      sign-in is required, that workspace's panel offers a sign-in for that
      workspace.
      *(Awaiting Checkpoint 4 (the phone): one sign-in, then a workspace registering. Where the sign-in is stored is tested.)*
- [x] **CON-105 — The demonstration bridge.** Its address is offered through
      an explicit **Use default** button and is never filled in silently.
- [x] **CON-106 — Automatic discovery is experimental.** Wherever the
      application offers or describes automatic discovery, it is marked
      experimental.
- [x] **CON-107 — Turning a way on asks first.** It restarts the
      workspace's server, so the application asks and says that sessions are
      kept.
- [x] **CON-108 — The service command reports reachability.**
      `crystal-lattice service status` reports where the server listens,
      whether other devices can reach it, whether it is advertised and under
      which name, the bridge address in use, and the bridge's live state.
- [x] **CON-109 — The service command changes it.**
      `crystal-lattice service reinstall --name <name>` installs the service
      again from its own definition with only the requested changes: the
      network, advertising, the bridge, the two names, and the port.
      Everything else in the definition is kept. It is also what "Reinstall
      the service" uses for a workspace whose recorded runtime is gone
      (APP-104 in 010, Q-10-1).
- [x] **CON-110 — Names.** Automatic discovery and the bridge each take
      their name from their own flag, otherwise from the workspace profile's
      name. Neither flag changes the other name. The application has two
      optional Advanced fields for them and passes a flag only for a field
      that is filled in.
- [x] **CON-111 — A busy port is reported.** When no server of a service
      runs and something else listens on its port, the status says so, and
      the application shows the workspace as needing attention (Q-10-2 in
      010).
- [x] **CON-112 — Writing the configuration.** `crystal-lattice config get`,
      `config set`, and `config unset` change one value in a configuration
      file and leave the rest of the text as it is. `config set` takes
      `--type`; without it, an existing value that is not a string is
      rejected with the reason and a recommendation.
- [x] **CON-113 — Checking a bridge address.** `crystal-lattice bridge check`
      accepts a bare host, returns the full address, and says whether the
      bridge answers and how it signs people in. It writes nothing.
- [x] **CON-114 — A sign-in the application can drive.**
      `crystal-lattice auth login bridge --no-open --json` prints the link
      and the code in a form the application reads and ends when the sign-in
      finishes or is cancelled. `crystal-lattice auth status bridge --json`
      says whether this computer is signed in.
- [ ] **CON-115 — Documentation.** The documentation that owns each changed
      behavior is updated with the change: the management application's user
      page and specification, the service-management specification and
      `service.md`, and `configuration.md`. The mobile application's
      documentation is subtask 028.

## Open requirement questions

None open.

### Answered on 2026-12-21

- **Q-27-1 — The address on this network when there are several.** Show the
  one the command-line tool prints, the preferred outbound address. Others
  are listed in a later subtask if a phone cannot connect with the first.
- **Q-27-2 — The demonstration bridge and accounts.** The application shows
  the words of the sign-in command and the bridge's page, and nothing of its
  own.

## Decisions recorded

Approved by the user on 2026-12-21.

- **D-27-1** One bridge per computer, in the user's configuration. The
  application offers no address per workspace. A workspace installed by hand
  with `--bridge-url` keeps it; the status shows the address in use.
- **D-27-2** Turning a way on restarts the server. The application asks each
  time (CON-107).
- **D-27-3** No shortcut flag for the names. Each name is its own flag,
  otherwise the workspace profile's name, through the mechanism the bridge
  already uses (CON-110).
- **D-27-4** The demonstration bridge's address comes from an explicit
  **Use default** button, never silently (CON-105).
- **D-27-5** Automatic discovery is marked experimental (CON-106).
- **D-27-6** `config set` takes `--type` with the rejection rule of CON-112.
- **D-27-7** The mobile application's documentation is its own subtask, 028.
- **D-27-8** The adjustments for the web application and the new desktop
  installer are their own subtask, 029.

## Supporting details

### Facts

- **F-27-1 — The server already has the options.** `--host` binds to
  `0.0.0.0` with `--enable-bonjour` and to `127.0.0.1` otherwise;
  `--enable-bonjour`, `--bonjour-service-name`, `--enable-bridge`,
  `--bridge-url`, `--bridge-display-name`, `--bridge-server-id`
  (`application/python/agent_terminal_app/__main__.py`).
- **F-27-2 — Where the bridge address comes from.** `--bridge-url`, then the
  workspace's `.crystal/profile.json`, then `~/.crystal/projects.json`, then
  `application.bridge_url` in the configuration.
- **F-27-3 — Where a bridge sign-in is stored.** Next to the configuration
  the server loaded (`CONFIG_DIR`), at `auth/bridge-oauth.json`
  (`plugins/bridge-auth-app/src/bridge_auth_app/__init__.py:251-257`). A
  workspace on the user's configuration therefore shares
  `~/.crystal/auth/bridge-oauth.json` with every other such workspace; a
  workspace with its own configuration keeps its own. On the developer's
  machine the login is outside every workspace and the `iocharts` service
  uses it.
- **F-27-4 — The names are tangled.** Both default to the flag, else the
  workspace profile's name, else "Agent Terminal App"
  (`__main__.py:436`, `:465`). But `--bonjour-service-name or
  --bridge-display-name` is also passed as the profile's name for that run
  (`__main__.py:2120`), so one flag can name both. The profile mechanism
  (`project_profile.py:176-200`, `:340-358`) holds a name made from the
  folder and made unique, the port, the bridge server id, and the bridge
  address. Every installed workspace on the developer's machine has a profile
  named after its folder.
- **F-27-5 — The network address.** `bonjour.get_local_ip()`
  (`bonjour.py:56`) finds the preferred outbound address, and the startup
  summary prints `HTTP: http://<address>:<port>` when the server listens on
  the network (`__main__.py:268-302`).
- **F-27-6 — The status reports only the port.** The application builds
  `http://127.0.0.1:<port>` itself (`src-tauri/src/state.rs:58`) and passes
  `--host 0.0.0.0` and `--enable-bonjour` at installation
  (`src-tauri/src/services.rs:121-126`). It passes nothing for the bridge.
- **F-27-7 — The bridge state is not readable.** The server publishes its
  bridge sign-in state through notifications only (`server.py:365`); the only
  related HTTP route is `/api/health`.
- **F-27-8 — Nothing can write the configuration.** There is no `config`
  command. The developer's `~/.crystal/config.json` is 72 KB of strict JSON
  that already holds `application.bridge_url` =
  `wss://bridgedemo.crystallattice.dev/ws/websocket`.
- **F-27-9 — The sign-in command.** `crystal-lattice auth login bridge
  --no-open` exists and is a device login that waits for the approval. It is
  a command contributed by the `bridge-auth-app` plugin, matched by its path
  (`__main__.py:2516-2547`). There is no `auth status bridge` on the command
  line; status and logout are application actions over HTTP.
  `crystal-lattice auth --help` prints the top-level usage.
- **F-27-10 — The bridge's public settings.** A bridge answers its
  authentication settings at `/bridge/v1/authentication`
  (`bridge_client.py:330`). Modes are `oidc`, `local_open`, and
  `static_server_token`.
- **F-27-11 — The mobile application.** It connects by address, by Bonjour
  discovery, and through a bridge; a bridge with account login offers **Log
  in**; a bridge is chosen by address under New connection
  (`mobile/crystal-lattice-control-rn/docs/bridge-account-login.md`).
- **F-27-13 — Top-level commands.** `service`, `bundle`, and `version` are
  handled in `main()` before the application boots (`__main__.py:2271-2286`);
  a new built-in command follows `service`. The names plugins may not use
  are listed there too.
- **F-27-12 — The startup record.** The server already writes
  `startup.json` for its service through `CRYSTAL_SERVICE_STARTUP_RECORD`,
  and `service status` reads it (010, stage C). The bridge state can travel
  the same way.

## Execution plan

Status: Approved

Approved by the user on 2026-12-21 ("You can proceed"), with the separate
`bridge check` and `config set` commands confirmed.

### Design

**The service command is the single place that knows a workspace's
reachability.** The application shows what it reports and asks it to change
things; it holds no address and no name of its own.

**Reading it.** The server writes its connection facts into the record it
already writes for its startup phase: the address it listens on, whether
that is reachable from the network, whether it advertises itself and under
which name, and, when a bridge is in use, the bridge address, the name it
registered, the server id, and the bridge state (connected, sign-in
required, disconnected). `service status` merges them as it merges the
phase. The options a workspace was installed with (network, advertising,
bridge) are read from its definition, so they are reported for a stopped
workspace too. The network address is `bonjour.get_local_ip()`.

**Changing it.** `service reinstall` reads the definition, stops the service,
applies the requested options, and installs it again with everything else as
it was: the folder, the name, the environment, the log level, and any option
the application does not show. A definition is never edited in place behind
the service command's back, and no secret is written into one (C-7).

**Names.** The profile is resolved without a name from either flag. Each of
automatic discovery and the bridge then uses its own flag, else the
profile's name.

**The bridge.** The address is `application.bridge_url` in the user's
configuration, written with `config set` and checked with `bridge check`.
The application passes `--enable-bridge` and nothing else. The sign-in is
run without a project, so it is stored next to the user's configuration.

**The application.** A bridge line on the main window; one dialog for the
address; a sign-in panel that follows the sign-in command; a checkbox and an
Advanced section in the add-workspace dialog; and the "Connect…" panel,
which is also the first run's "How to connect" step.

### Stages

| Stage | Delivers | Ends when |
|---|---|---|
| A | `config get/set/unset`, `bridge check`, names untangled, the status fields, the busy port | Unit tests pass on each |
| B | `service reinstall`, the sign-in commands | Unit tests pass; the real-tool test reinstalls a service and its environment survives |
| C | The bridge line, the address dialog, the sign-in panel | Window tests pass |
| D | The add-workspace options, the "Connect…" panel | Window tests pass |
| E | Documentation | Links resolve; pages match the behavior |
| Checkpoint 4 (the phone) | A phone connects by address, by discovery, and through the demonstration bridge | The user confirms on a phone |

### Implementation decisions and open questions

These are local and reversible; they are listed for review with the plan.

- `config set` finds the value's place in the text with a small tokenizer
  that tracks strings and nesting, so the rest of the file is untouched. A
  file that is not strict JSON is refused. The write is atomic.
- `config` writes to the file the usual search finds; the application always
  passes `--config` for the user's file.
- A name is cleared with an empty value: `--bonjour-service-name ""`.
- `bridge check --default` names the demonstration bridge; the address is a
  constant of the command-line tool, and the application holds none.
- `reinstall` on a workspace whose interpreter is gone installs with the tool
  in use.
- `bridge check` checks and normalizes; `config set` writes. Confirmed by
  the user on 2026-12-21.

### Documentation

- `application/python/docs/configuration.md`: `config get`, `config set`
  with `--type` and its rejection, `config unset`.
- `application/python/docs/service.md`: the new status fields, `reinstall`,
  and the names' default.
- `application/python/docs/development/specifications/service-management/`:
  the fields and the verb; requirement rows for them.
- A user page for connecting from the command line's side (reachability,
  the bridge, the names), in `application/python/docs/`, linked from its
  index.
- The management application's user page and specification: the bridge line,
  the dialog, the checkbox, the Advanced fields, the "Connect…" panel, and
  the experimental mark.
- The mobile application's page is 028.

### Task checklist

#### Stage A: the service command reads and reports

      *(Awaiting the user's reading of the pages against the behavior.)*
- [x] `config get`, `config set` with `--type`, and `config unset`; the
      surgical edit; the rejection with its reason and recommendation.
- [x] `bridge check`, with `--url` and `--default`.
- [x] Untangle the names: the profile is resolved without a name from the
      flags; each name is its own flag, else the profile's name.
- [x] The server writes its connection facts into its record; the status
      reports them and the options from the definition.
- [x] A busy port is reported like a missing runtime.
- [x] Unit tests for each.

#### Stage B: the service command changes, and the sign-in

- [x] `service reinstall` from the definition, with the options of CON-109.
- [x] `auth login bridge --no-open --json` and `auth status bridge --json`.
- [x] Unit tests of both, and a real check of `reinstall` through the
      service manager on macOS.
- [x] The real-tool test of the application reinstalls a service and checks
      that its environment survives.

#### Stage C: the bridge in the application

- [x] The bridge line in its three states.
- [x] The address dialog with **Use default**, `bridge check`, and
      `config set`; the offer to restart the workspaces that use the bridge.
- [x] The sign-in panel: link, code, **Open browser**, **Cancel**.
- [x] Window tests.

#### Stage D: connecting in the application

- [x] The add-workspace checkbox and the Advanced fields.
- [x] The "Connect…" panel in the row and the tray; the first run uses it.
- [x] The three actions that turn a way on, each asking first.
- [x] A sign-in for one workspace when only it reports one as required.
- [x] Window tests; the real-tool test covers `reinstall` through the
      application's code.

#### Stage E: documentation

- [x] The pages and specifications listed under Documentation.

#### Checkpoint 4 (the phone)

Done by the user, with a phone. Nothing of it is automated, and no agent can
do it. It closes CON-102 and CON-104; reading the pages closes CON-115.

**What is in place on the machine (2026-12-21).**

- The public command `crystal-lattice` (`~/.local/bin/crystal-lattice`) runs
  the bundle built from this working tree,
  `~/.local/opt/crystal-lattice-cli/crystal-lattice-python-runtime-v0.2.4-dev20261221-darwin-arm64`.
  It has every command this subtask adds. The application finds it on
  `PATH`.
- The bridge of the computer is set up: `application.bridge_url` in
  `~/.crystal/config.json` is `wss://bridgedemo.crystallattice.dev/ws/websocket`,
  and the computer is signed in (`crystal-lattice auth status bridge --json`
  answered `authenticated`).
- The application runs from the checkout: `npm run manage:dev` from the
  repository root.

**Steps.**

1. Run `npm run manage:dev`. Under the tool line, the window says "Bridge:
   bridgedemo.crystallattice.dev, signed in". If it says "not signed in",
   choose **Sign in to the bridge…**, approve the computer in the browser, and
   wait for "signed in".
2. Use a workspace that runs, or add a small folder with **Add workspace…**
   and wait until it runs. Choose **Connect…** in its row (or in the tray,
   under the workspace).
3. **By address.** The block "On this network, by address" says the
   workspace listens on this computer only. Choose **Allow other devices…**,
   confirm the restart, and wait until the workspace runs. The block then
   shows an address such as `http://192.168.1.20:8000`. On the phone, on the
   same Wi-Fi, in Crystal Lattice Control: **New connection**, enter that
   address, connect. The workspace's sessions appear.
4. **Automatic discovery (experimental).** Choose **Advertise…
   (experimental)**, confirm the restart, and wait. On the phone: **New
   connection → Automatic discovery**, then the workspace by name. This way
   may fail on some networks; that is why it is marked experimental. Say so
   if it does.
5. **Through the bridge.** Choose **Use the bridge**, confirm the restart.
   The block "From anywhere, through a bridge" goes from "Connecting…" to
   "Connected as "<workspace name>"". If it says **Sign in…** instead, choose
   it, approve in the browser, and wait. On the phone, on another network or
   with Wi-Fi off: **New connection → Bridge Service**, enter
   `bridgedemo.crystallattice.dev`, **Log in** with the invited account, and
   pick the workspace.
6. Tell the agent, for each of the three ways, whether the phone showed the
   workspace's sessions, and anything odd in the window's words or the
   waiting time. If a way fails, say which, and what its block said. The
   service log (**Logs** in the row) and `crystal-lattice service status
   --name <workspace>` say what the server thinks.

**Good to know.**

- Every **Allow…**, **Advertise…**, and **Use the bridge** restarts the
  workspace's server; the application asks first. Sessions are kept.
- The address shown is the one the command-line tool prints when the server
  starts: the computer's preferred address on its network. A VPN can make it
  the wrong one.
- The demonstration bridge is invitation-based. A sign-in that the browser
  refuses means the account is not invited.
- The window turns a way on; it has no button to turn one off. From the
  command line, `crystal-lattice service reinstall --name <workspace>` with
  `--local-only`, `--no-advertise`, or `--no-bridge` turns it off (the server
  restarts). Whether the window should offer that too is a question for
  after this checkpoint.
- To put the previous tool back: the second line of
  `~/.local/bin/crystal-lattice` is the one to restore, as recorded under
  Implementation Notes.

### Requirement verification

| Requirement | Evidence |
|---|---|
| CON-101 | Window tests of the panel for a workspace with each way on and off; the tray item in `tray.rs` tests; Checkpoint 4 (the phone) |
| CON-102 | `state.rs` tests: the address for this network is the reported one and `127.0.0.1` is labelled for the desktop application |
| CON-103 | Unit tests of `config set` on a copy of a large configuration; window tests of the line and the dialog; the real-tool test sets an address and reads it back |
| CON-104 | `plugins/bridge-auth-app/tests/test_bridge_auth_app.py` (`test_the_sign_in_is_stored_next_to_the_loaded_configuration`); the sign-in itself needs a browser and is confirmed at Checkpoint 4 (the phone) |
| CON-105 | Window test: the field is empty until **Use default** is chosen |
| CON-106 | Window tests: the mark is present wherever discovery is offered |
| CON-107 | Window tests: each action asks; `reinstall` is not called when the answer is no |
| CON-108 | Unit tests of the status document; the real-tool test reads the fields of an installed service |
| CON-109 | Unit tests of `reinstall`: only the requested options change, the environment and the log level are kept; the real-tool test |
| CON-110 | Unit tests of the names' defaults and of each flag alone; `services.rs` tests that a flag is passed only for a filled field |
| CON-111 | Unit test with a port held open by the test; `state.rs` test of the state |
| CON-112 | Unit tests: formatting kept, atomic write, non-JSON refused, the rejection and its text, each `--type` |
| CON-113 | Unit tests of the normalization; one request to the demonstration bridge in an integration test marked for the network |
| CON-114 | Unit tests of the JSON lines and of `--help`; the application's reading of them in a Rust test |
| CON-115 | Links resolve; the pages are read against the behavior by the user |

### Additional implementation verification

- The record and `reinstall` have Windows paths (the unit, the junction
  through `current`); nothing of this subtask runs on Windows before
  acceptance in 010.
- The demonstration bridge is the only bridge exercised.

## Implementation Notes

- 2026-12-21, stages A and B. The connection facts are written to
  `connection.json` beside the startup record, not into it: the startup
  record is removed once the server has started, and the connection facts
  must stay. The status reads them only while their `pid` is the running
  server.
- The options of `reinstall` are `--network` or `--local-only`,
  `--advertise` or `--no-advertise`, `--use-bridge` or `--no-bridge`,
  `--bonjour-service-name`, `--bridge-display-name`, `--bridge-url` (an empty
  value clears one), and `--port`. They were first called `--bonjour` and
  `--bridge`. A real run found what the unit tests did not: the top-level
  command collects what follows `service` but still reads each option-looking
  token, and `--bonjour` was an ambiguous prefix of `--bonjour-port`. A test
  now sends every option through the real command.
- `--json` for commands that a program reads is a property a command
  declares, `json_output`. The command-line tool prints each result as one
  JSON line, flushed, and keeps notes, logs, and the terminal title off
  stdout. The property is validated with the command element
  (`core/python/agent_app/command_ui.py`) and documented in
  `plugins/docs/ui-elements.md`.
- The bridge sign-in plugin gained `crystal-lattice auth status bridge`.
  Both of its commands declare `json_output`. `crystal-lattice auth --help`
  is unchanged: `auth` is a command the plugin contributes, and the top-level
  usage is what the tool prints for it.
- Found and fixed on the way: cancelling the sign-in from a one-off command
  logged an error about publishing the login state, because such a process
  has no notification store. It is quiet now
  (`bridge_login_notification.py`).
- A mistake, corrected: a test of `config set` that did not isolate the home
  directory wrote a test value into the developer's real
  `~/.crystal/config.json`. The value was restored with the same command and
  the file verified to have its former size and content. Every test of that
  module now runs with its own home, whether or not it asks.
- The plugin's tests need the plugin importable; it is installed in editable
  mode into the worktree's virtual environment, as the repository guidance
  describes for a plugin one is changing.
- Evidence: the default suites pass (application 992 passed, 2 skipped;
  core 723 passed); the plugin's tests pass (23). On macOS, through the real
  service manager and an isolated home and services directory: install
  reached `running` in a second; `reinstall --network --advertise` with a
  name took eight seconds and reported `running` again with the machine's
  address on its network, advertising on under the name and registered;
  `reinstall --local-only --no-advertise` went back; uninstall left no unit
  and no directory.
- 2026-12-21, stages C, D, and E.
- **Found by a real-tool test, missed by the window's tests:** the tool
  writes the names of its status document in snake case (`local_url`), and
  the application's reading type expected camel case, so the local address
  arrived as nothing. The window's tests feed camel-case fixtures because
  the window's own serialization is camel case; the real-tool test
  (`real_cli.rs`) caught it. The reading side now takes the tool's names.
- **Found while writing the window's tests, and a person would have hit it
  too:** the line about the tool shows its own **Set up…** for a moment
  before the tool's answer arrives, next to the bridge line's **Set up…**.
  The bridge line's buttons are named for the bridge: "Set up a bridge…",
  "Change bridge…", "Sign in to the bridge…".
- **The sign-in's cancellable phase is its waiting phase.** A command that
  is interrupted while it still registers something ends without a document;
  the real-tool test that stands in for the sign-in waits for the waiting
  phase before it interrupts, and the tool then reports `waiting:
  interrupted` as Ctrl-C does.
- The application's link to the phone application's instructions still opens
  the package's first page: the page of 028 does not exist yet.
- **The tool on this machine.** For Checkpoint 4 (the phone), a bundle was built from
  this working tree (`build_runtime_archive.py`, with the interpreter of the
  installed 0.2.4 runtime; version `0.2.4-dev20261221`) and installed with
  the public installer from the local archive. `~/.local/bin/crystal-lattice`
  now points at it. The bundle of the day before (`…-dev3c9605e-…`) stays;
  rollback is the wrapper line
  `exec "<home>/.local/opt/crystal-lattice-cli/crystal-lattice-python-runtime-v0.2.4-dev3c9605e-darwin-arm64/bin/crystal-lattice" "$@"`.
  The user's services kept their states. No `current` link exists on the
  machine: the application's installer has not run there, and the
  application finds the tool on `PATH`.
- **Evidence.** Python: the default suites pass (application 995 passed, 2
  skipped; core 723 passed); the plugin's tests pass (23). Window: types,
  lint, and format clean; 61 tests pass. Rust: 58 unit tests; five
  real-tool tests pass against the working tree's tool and against the
  installed public command. On macOS through the real service manager: a
  service installed, reinstalled with the network and a name (the
  environment and the log level survive), and reinstalled back; a bridge
  address read, changed with the file's text otherwise untouched, refused
  without `--type`, and removed; a waiting command interrupted like Ctrl-C.
  The code builds in release mode (window and application); the disk-image
  step was not run, because it uses Apple Events on this machine.
- **One failure seen once, not explained:** in the first run of the
  real-tool tests against the installed command, the lifecycle test that
  predates this subtask failed once; its message was not captured. It passed
  alone and in the six runs that followed. It is recorded here rather than
  dismissed; if it recurs, its message says which assertion.
