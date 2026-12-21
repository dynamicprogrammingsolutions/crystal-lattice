# Management application requirements

Status vocabulary follows the Crystal Lattice documentation conventions:
implementation (`Not started`, `In progress`, `Implemented`, `Deferred`,
`Removed`), verification (`Unverified`, `Automated`, `Human verified`,
`Not applicable`), documentation (`Pending`, `Documented`, `Not
applicable`). The requirement identifiers are the same ones used in the
owning task's checklist; this table is the status record, the task owns
execution.

The **State** column reads, in this order: implementation, verification,
documentation, and primary evidence.

Behavior is defined in the [product specification](product-spec.md). Rows
whose behavior depends on an open point there stay `Not started` until that
point is decided. Nothing is implemented.

## The application (APP)

| ID | Requirement | State |
|---|---|---|
| APP-101 | On Windows, macOS, and Linux the application shows an icon in the notification area, menu bar, or system tray. Its menu lists the user's workspaces with their current state and offers, for each, start, stop, restart, logs, copy address, and remove, and offers open for a running workspace when the server offers the web application at an address. | Implemented · Human verified · Pending · unit tests of the menu ids in `src-tauri/src/tray.rs`; you tried the application on macOS on 2026-12-18 |
| APP-102 | A window lists the workspaces with name, folder, state, and address and offers the same actions, plus adding a workspace. | Implemented · Automated · Documented · `src/components.test.tsx` and `src/App.test.tsx`, with the application's interface mocked; you tried the window on macOS |
| APP-103 | The user chooses a folder and confirms a name, a port, whether other devices on the network may reach the server, whether it is advertised (experimental), whether it is reachable through the bridge (once the computer has one), and, under Advanced, a name in automatic discovery and a name at the bridge. The application then installs that workspace's server as a service through the CLI and follows the result to "running" or to a failure with its reason. | Implemented · Automated · Documented · `src/components.test.tsx` for the dialog; `src-tauri/tests/real_cli.rs` installs a workspace to running through the application's own code |
| APP-104 | The application shows each workspace's real state: installing plugins (with progress), starting, running, degraded, stopped, failed, and needs attention (for example the CLI or its runtime is missing, or the configured port is busy). Its text agrees with `crystal-lattice service status`. | Implemented · Automated · Documented · `src-tauri/src/state.rs` tests; `real_cli.rs` sees running and stopped from a real tool. A busy port and **Reinstall the service** are built: `port_in_use` maps to needing attention (`state.rs` tests), and the action runs `service reinstall` (`src/App.test.tsx`) |
| APP-105 | The application looks for a CLI in a fixed order: an explicit setting, the runtime the application installed, `crystal-lattice` on `PATH`, then known default locations. It always shows which CLI and version it uses and lets the user choose another. | Implemented · Automated · Documented · `src-tauri/src/lookup.rs` tests, including the link; `src/components.test.tsx` for **Use this** and **Choose another…**; `real_cli.rs` |
| APP-106 | When no CLI is found, the application offers to install one into the stable location (INS-102), from a copy bundled with the installer when there is one and otherwise by download. | Implemented · Automated · Documented · `src-tauri/src/setup.rs` tests with small archives; `real_cli.rs` installs the released 92 MB archive through the application's code, behind `current`; `src/App.test.tsx` for both cases. Not exercised: a real download, because the current release, 0.2.4, has no `service` command |
| APP-107 | The application's behavior is defined in a package-owned specification that the user confirms before the build and that stays accurate to the delivered behavior. | Implemented · Human verified · Documented · This specification, confirmed by the user on 2026-12-18 |
| APP-108 | For every workspace, in its row and in the tray, **Connect…** opens a panel of the ways to reach its server: on this computer (for Crystal Lattice Control Desktop), on this network by address, on this network by automatic discovery (marked experimental), and from anywhere through a bridge. A way that is not available says why and offers the one action that turns it on. `127.0.0.1` is never offered to a phone; the address for this network is the one the command-line tool prints. | Implemented · Automated · Documented · `src/components.test.tsx` and `src/App.test.tsx` (the ways, their words, the actions); `src-tauri/src/state.rs` for what is read from the status; not yet tried with a phone |
| APP-109 | Turning a way on restarts the workspace's server: the application asks first, saying that sessions are kept, and runs `crystal-lattice service reinstall` with only that change. | Implemented · Automated · Documented · `src/App.test.tsx` (the question, and nothing run when the answer is no); `real_cli.rs` reinstalls through the application's code and checks that the environment survives |
| APP-110 | A line on the main window shows the bridge of this computer and its sign-in state, and offers to set it up, to sign in, and to change it. One bridge serves the computer; its address is `application.bridge_url` in the user's configuration, set through `bridge check` and `config set`, never stored by the application. | Implemented · Automated · Documented · `src/components.test.tsx` and `src/App.test.tsx` for the line and the dialog; `real_cli.rs` reads, sets, and checks through a real tool |
| APP-111 | The demonstration bridge's address is put in the field only by **Use default**; nothing is filled in silently. The address is asked of the command-line tool. | Implemented · Automated · Documented · `src/App.test.tsx` (the field is empty until the button is chosen, and nothing is set before Save) |
| APP-112 | **Sign in…** follows `crystal-lattice auth login bridge --no-open --json`: it shows the link and, when needed, the code, opens the browser, and can be cancelled, which stops the command as Ctrl-C does. One sign-in serves every workspace on the user's configuration; a workspace with a sign-in of its own is signed in from its panel. | Implemented in part · Automated · Documented · `src/App.test.tsx` follows the events; `real_cli.rs` stops a waiting command like Ctrl-C; the sign-in itself needs a browser and a person: not yet tried end to end |
| APP-113 | The add-workspace dialog offers the bridge once this computer has a bridge address, and otherwise says a bridge is needed; it offers two names under Advanced, and marks advertising experimental. | Implemented · Automated · Documented · `src/components.test.tsx` |

## Installers and the CLI location (INS)

| ID | Requirement | State |
|---|---|---|
| INS-101 | On every supported system and architecture three forms exist: application only, CLI only, and application with CLI. | Not started · Unverified · Pending · — |
| INS-102 | A CLI runtime installed by the application lives outside the application at a stable location, with versioned directories behind a `current` link. After a CLI upgrade an installed service keeps working, and a restart runs the upgraded version. | Implemented · Automated · Documented · `real_cli.rs`: a service installed through `current` records its interpreter through the link and keeps running when the link moves. Verified on macOS; the Windows junction is written but not run |
| INS-103 | Upgrading keeps the user's workspaces, application settings, services, and user state. Uninstalling removes program files and leaves user-owned data. It also leaves installed workspace services running and says so; a separate choice removes them. | Not started · Unverified · Pending · — |
| INS-104 | Windows installers and the Windows application are signed with Azure Artifact Signing. The macOS application is signed with Developer ID and notarized. | Not started · Unverified · Pending · — |
| INS-105 | The application offers to start at sign-in, switched on when it was installed from the combined installer. | Implemented · Automated · Documented · `src/App.test.tsx` for the first-run check box and the settings; `tray.rs` test. The system entry itself was not tried by hand |
| INS-106 | On macOS, whether the application shows a Dock icon is set for each build preset. In a bundle with the desktop application, the icon opens that application. In the management-only build it follows a setting. | Not started · Unverified · Pending · — |

## CLI changes the application depends on (STA)

These are recorded here because the application depends on them. When they
are implemented, their detailed contract is also recorded in the
service-management specification.

| ID | Requirement | State |
|---|---|---|
| STA-101 | While a server prepares to serve, it publishes its current phase and progress where `crystal-lattice service status` can report it. Preparation covers checking and installing plugins; each names the current plugin and its position. | Implemented · Automated · Documented · `application/python/tests/test_service_startup_phase.py`; a real service on macOS reported `installing plugin: slow_plugin (2 of 2)` for 40 seconds |
| STA-102 | `crystal-lattice service status` reports that phase as state and detail while the server is progressing. `install`, `start`, and `restart` keep waiting while progress continues and do not report a progressing start as failed. Plugin installation can take a very long time, so any upper limit on that wait is at least one hour. | Implemented · Automated · Documented · the same tests (`test_the_wait_*`); the same service: `install` waited 43 seconds and exited 0 |
| STA-103 | `crystal-lattice --version` prints the CLI version, and a machine-readable form is available. | Implemented · Automated · Documented · `application/python/tests/test_logging_configuration.py` (the version tests); the application reads it in `src-tauri/src/lookup.rs` |
| STA-104 | When a service's recorded interpreter no longer exists, `crystal-lattice service status` reports that clearly, and the application shows the workspace as needing attention. | Implemented · Automated · Documented · `test_a_missing_python_is_named`; `state.rs` maps it to needing attention |
| STA-105 | While a start is in progress, including a long plugin installation, the user can stop it, restart it, and read its errors, from the command line and from the application. | Implemented · Automated · Documented · `test_the_wait_gives_up_*`, `test_ctrl_c_during_install_leaves_the_service_in_place`; the application offers Stop, Restart, and Logs while plugins are prepared |
| STA-106 | `crystal-lattice service status` reports how a client can reach the server (`address`, `discovery`, `bridge`) and whether another program holds the port while nothing runs (`port_in_use`). | Implemented · Automated · Documented · SC-021 and SC-022 in the service-management specification |
| STA-107 | `crystal-lattice service reinstall --name` installs a service again from its own definition, changing only the options named. | Implemented · Automated · Documented · SC-023 |
| STA-108 | `crystal-lattice config get`, `config set` (with `--type`), and `config unset` change one value of a configuration file and leave the rest of its text; `bridge check` says whether a bridge answers and how it signs people in; `auth status bridge` and `auth login bridge` answer with JSON lines. | Implemented · Automated · Documented · `application/python/tests/test_cli_config_and_bridge.py`, `test_cli_json_output.py` |

## Acceptance (ACC)

| ID | Requirement | State |
|---|---|---|
| ACC-101 | On a clean Windows ARM64 system, a clean macOS system, and a clean Linux system, a person or a scripted run installs each published form, completes first use from the application, finds the workspace server healthy, and finds it running again after sign-in or reboot. Uninstalling removes program files and leaves user-owned data. Windows x64 is covered by building its installers and by assuming nothing specific to an architecture beyond file layout; it is not exercised before release. Parts that need human judgment are confirmed by the user. | Not started · Unverified · Pending · — |
