# Crystal Lattice Manage

Crystal Lattice Manage is a small desktop application for people who want to
run Crystal Lattice's server without working in a terminal. It sits in the
notification area on Windows, the menu bar on macOS, and the system tray on
Linux. For each workspace it keeps that workspace's server running as a
service of the operating system, shows what state the server is in, and it
leads a new user from installation to a running workspace.

It is not a chat client and it does not run servers itself. Every server
operation goes through `crystal-lattice service`.

## Status

In development; not released. The application starts, lists the installed
services as workspaces with their state, and starts, stops, restarts, and
removes them through the service command. While a server prepares its
plugins, the workspace shows which plugin and where it stands. Each
workspace's service log and application log can be read, and its log level
set. There is no installer yet, the first run and the command-line tool
setup are not built, and nothing has been run on Windows or Linux yet.

## Who should use it

Someone who has Crystal Lattice's command-line tool installed and wants a
visible switch and status instead of the terminal. A new user without the
command-line tool is led through installing it in a later version.

## Requirements

- Node.js 20.19 or later.
- Rust 1.93 or later, from a current `stable` toolchain.
- The [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) for
  your system.
- A `crystal-lattice` that has the `service` command, to do anything with
  workspaces. The phase while plugins are prepared, the log level, and the
  version need a current tool. From a source checkout:

  ```bash
  npm run install:venv
  npm run install:all
  ```

## Run from a source checkout

From the repository root:

```bash
npm install
PATH="$PWD/.venv/bin:$PATH" npm run manage:dev
```

The application opens its window and puts its icon in the menu bar, the
notification area, or the system tray. It looks for `crystal-lattice` in a
fixed order and uses the first one that has the `service` command, which the
`PATH` prefix above provides from the checkout. A window line names the tool
in use.

Closing the window hides it; the application keeps running. Quit from the
icon's menu. Quitting never stops a workspace's server.

## Checks

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run manage:tsc` | Type-check |
| `npm run manage:lint` | ESLint; warnings fail |
| `npm run manage:format` | Prettier check; markdown is hand-formatted |
| `npm run manage:test` | Window tests with Vitest |
| `npm run manage:test:rust` | Builds the window, then the Rust unit tests |

One test needs a real command-line tool and registers a real service for a
few seconds. It is left out of the default run:

```bash
CRYSTAL_LATTICE_MANAGE_TEST_CLI="$PWD/.venv/bin/crystal-lattice" \
  cargo test --manifest-path desktop/crystal-lattice-manage/src-tauri/Cargo.toml \
  --test real_cli -- --ignored
```

Everything the tool writes during that test goes to a temporary home.

## Build

```bash
npm run manage:build
```

The result is under `src-tauri/target/release/bundle/`, unsigned.

## Where to go next

- [Product specification](docs/development/specifications/management-application/product-spec.md):
  what the application does for the user.
- [Requirements](docs/development/specifications/management-application/requirements.md):
  which outcomes exist, are verified, and are documented.
- [User documentation](docs/index.md): written ahead of the implementation
  and marked `Not implemented` wherever it describes what is coming.
- [Development](docs/development/index.md): where the specification and the
  developer material live.
