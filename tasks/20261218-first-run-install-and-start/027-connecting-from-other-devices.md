# Connecting from other devices

For each workspace, show the ways a client can connect and what each one
needs; set up the bridge once per computer; and make the service command
report and change a workspace's reachability.

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On: tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md
(stage C: the application, the first run, and the stable location)

## Requirements checklist

- [ ] **CON-101 — "Connect…" for every workspace.** In the window's row and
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
- [ ] **CON-103 — One bridge per computer.** The bridge address lives in the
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
- [ ] **CON-105 — The demonstration bridge.** Its address is offered through
      an explicit **Use default** button and is never filled in silently.
- [ ] **CON-106 — Automatic discovery is experimental.** Wherever the
      application offers or describes automatic discovery, it is marked
      experimental.
- [ ] **CON-107 — Turning a way on asks first.** It restarts the
      workspace's server, so the application asks and says that sessions are
      kept.
- [ ] **CON-108 — The service command reports reachability.**
      `crystal-lattice service status` reports where the server listens,
      whether other devices can reach it, whether it is advertised and under
      which name, the bridge address in use, and the bridge's live state.
- [ ] **CON-109 — The service command changes it.**
      `crystal-lattice service reinstall --name <name>` installs the service
      again from its own definition with only the requested changes: the
      network, advertising, the bridge, the two names, and the port.
      Everything else in the definition is kept. It is also what "Reinstall
      the service" uses for a workspace whose recorded runtime is gone
      (APP-104 in 010, Q-10-1).
- [ ] **CON-110 — Names.** Automatic discovery and the bridge each take
      their name from their own flag, otherwise from the workspace profile's
      name. Neither flag changes the other name. The application has two
      optional Advanced fields for them and passes a flag only for a field
      that is filled in.
- [ ] **CON-111 — A busy port is reported.** When no server of a service
      runs and something else listens on its port, the status says so, and
      the application shows the workspace as needing attention (Q-10-2 in
      010).
- [ ] **CON-112 — Writing the configuration.** `crystal-lattice config get`,
      `config set`, and `config unset` change one value in a configuration
      file and leave the rest of the text as it is. `config set` takes
      `--type`; without it, an existing value that is not a string is
      rejected with the reason and a recommendation.
- [ ] **CON-113 — Checking a bridge address.** `crystal-lattice bridge check`
      accepts a bare host, returns the full address, and says whether the
      bridge answers and how it signs people in. It writes nothing.
- [ ] **CON-114 — A sign-in the application can drive.**
      `crystal-lattice auth login bridge --no-open --json` prints the link
      and the code in a form the application reads and ends when the sign-in
      finishes or is cancelled. `crystal-lattice auth status bridge --json`
      says whether this computer is signed in. `auth` and its commands answer
      `--help`.
- [ ] **CON-115 — Documentation.** The documentation that owns each changed
      behavior is updated with the change: the management application's user
      page and specification, the service-management specification and
      `service.md`, and `configuration.md`. The mobile application's
      documentation is subtask 028.

## Open requirement questions

- **Q-27-1 — The address on this network when there are several.** The
  command-line tool prints one address, the preferred outbound one. A machine
  with a VPN may have a second address that phones on the network can use.
  *Recommendation:* show the one the tool prints, as this subtask's
  requirements say; list the others in a later subtask if a phone cannot
  connect with the first.
- **Q-27-2 — The demonstration bridge and accounts.** The demonstration
  bridge is invitation-based. When a person is not invited, the sign-in fails
  in the browser. *Recommendation:* the application shows the words of the
  sign-in command and the bridge's page, and nothing of its own.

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
  --no-open` exists and is a device login that waits for the approval. There
  is no `auth status bridge` on the command line; status and logout are
  application actions over HTTP. `crystal-lattice auth login bridge --help`
  and `auth status bridge` answer "unknown command: auth".
- **F-27-10 — The bridge's public settings.** A bridge answers its
  authentication settings at `/bridge/v1/authentication`
  (`bridge_client.py:330`). Modes are `oidc`, `local_open`, and
  `static_server_token`.
- **F-27-11 — The mobile application.** It connects by address, by Bonjour
  discovery, and through a bridge; a bridge with account login offers **Log
  in**; a bridge is chosen by address under New connection
  (`mobile/crystal-lattice-control-rn/docs/bridge-account-login.md`).
- **F-27-12 — The startup record.** The server already writes
  `startup.json` for its service through `CRYSTAL_SERVICE_STARTUP_RECORD`,
  and `service status` reads it (010, stage C). The bridge state can travel
  the same way.

## Execution plan

Status: Draft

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
| Checkpoint 4 | A phone connects by address, by discovery, and through the demonstration bridge | The user confirms on a phone |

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
- Q-27-1 and Q-27-2 stay open until the plan is approved.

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

- [ ] `config get`, `config set` with `--type`, and `config unset`; the
      surgical edit; the rejection with its reason and recommendation.
- [ ] `bridge check`, with `--url` and `--default`.
- [ ] Untangle the names: the profile is resolved without a name from the
      flags; each name is its own flag, else the profile's name.
- [ ] The server writes its connection facts into its record; the status
      reports them and the options from the definition.
- [ ] A busy port is reported like a missing runtime.
- [ ] Unit tests for each.

#### Stage B: the service command changes, and the sign-in

- [ ] `service reinstall` from the definition, with the options of CON-109.
- [ ] `auth login bridge --no-open --json` and `auth status bridge --json`;
      `auth` answers `--help`.
- [ ] Unit tests; the real-tool test of the application reinstalls a service
      and checks that its environment survives.

#### Stage C: the bridge in the application

- [ ] The bridge line in its three states.
- [ ] The address dialog with **Use default**, `bridge check`, and
      `config set`; the offer to restart the workspaces that use the bridge.
- [ ] The sign-in panel: link, code, **Open browser**, **Cancel**.
- [ ] Window tests.

#### Stage D: connecting in the application

- [ ] The add-workspace checkbox and the Advanced fields.
- [ ] The "Connect…" panel in the row and the tray; the first run uses it.
- [ ] The three actions that turn a way on, each asking first.
- [ ] A sign-in for one workspace when only it reports one as required.
- [ ] Window tests; the real-tool test covers `reinstall` through the
      application's code.

#### Stage E: documentation

- [ ] The pages and specifications listed under Documentation.

#### Checkpoint 4

- [ ] The user connects a phone to a workspace by address, by discovery
      (experimental), and through the demonstration bridge with an invited
      account.

### Requirement verification

| Requirement | Evidence |
|---|---|
| CON-101 | Window tests of the panel for a workspace with each way on and off; the tray item in `tray.rs` tests; Checkpoint 4 |
| CON-102 | `state.rs` tests: the address for this network is the reported one and `127.0.0.1` is labelled for the desktop application |
| CON-103 | Unit tests of `config set` on a copy of a large configuration; window tests of the line and the dialog; the real-tool test sets an address and reads it back |
| CON-104 | A unit test of where the sign-in command stores its result; the sign-in itself needs a browser and is confirmed at Checkpoint 4 |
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
