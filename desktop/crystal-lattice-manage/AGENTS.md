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
- The behavior is specified in
  `docs/development/specifications/management-application/`. Keep that
  specification and `docs/` accurate to what the package does. User
  documentation describes only behavior that exists.

## What lives here

| Path | Holds |
| --- | --- |
| `src-tauri/src/cli.rs` | Running the launcher, with arguments as a list, a timeout, and the Windows batch command line |
| `src-tauri/src/services.rs` | What `service list`, `install`, and the control verbs are called with, and how their documents are read |
| `src-tauri/src/state.rs` | The application's states, their texts, and the actions each state offers |
| `src-tauri/src/lookup.rs` | Finding the tool: the order of candidates, and what counts as a usable tool |
| `src-tauri/src/settings.rs` | The application's own settings file |
| `src-tauri/src/tray.rs` | The icon and its menu |
| `src-tauri/src/commands.rs` | What the window and the tray can ask for, the refresh, and the refresh loop |
| `src-tauri/src/lib.rs` | Start-up and the window's close behavior |
| `src/api.ts` | The only file that imports from `@tauri-apps`; the types mirror the Rust structs |
| `src/App.tsx`, `src/components/` | The window: workspaces, add-workspace dialog, log view with both logs and the level |
| `src/words.ts` | The words of the actions and the service name made from a folder name |
| `src/*.test.tsx` | Window tests with the application's interface mocked |
| `src-tauri/tests/real_cli.rs` | The application's code against a real tool; ignored by default |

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
- Nothing asks for administrator rights.

## Build rules

- The dialog plugin is pinned to 2.8 on both sides: 2.9.0 of the Rust crate
  needs Rust 1.94, and the repository builds with 1.93.
- `cargo test` embeds the window's files, so build the window first;
  `npm run manage:test:rust` does both.
- The window's files come from `dist/`, which is not committed.
- Markdown is hand-formatted; `.prettierignore` leaves it alone.
- The icon is a placeholder in the product's accent color. Branding for this
  application is not decided.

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

## Related specifications

- The service command the application depends on:
  `application/python/docs/development/specifications/service-management/`.
- The owning task:
  `tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md`.
