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

Released for macOS, Windows, and Linux, without signing. The application
starts, lists the installed
services as workspaces with their state, and starts, stops, restarts, and
removes them through the service command. While a server prepares its
plugins, the workspace shows which plugin and where it stands. Each
workspace's service log and application log can be read, and its log level
set. The first run leads a new user from the command-line tool to a first
workspace, how to connect, and starting at sign-in; the tool is installed
from an archive shipped with the application or by download, into a stable
location behind a `current` link. Every workspace has a **Connect…** panel
with the ways a phone or the desktop application reaches it: on this network
by address, by automatic discovery (experimental), and from anywhere through
a bridge; a way that is off says why and is turned on with one button, which
restarts the server after a question. The bridge of the computer is set up,
changed, and signed in to from a line on the main window; its address lives
in the user's configuration. The installers are on the
[Download page](https://crystallattice.dev/download), each with the
command-line tool included; the package check of each system installs the
released tool from the shipped archive and runs a workspace service from it.

## Who should use it

Someone who has Crystal Lattice's command-line tool installed and wants a
visible switch and status instead of the terminal. A new user without the
command-line tool is led through installing it in the first run.

## Requirements

- Node.js 20.19 or later. The version every environment builds with is in
  `.node-version`.
- Rust 1.93.1, the channel in `src-tauri/rust-toolchain.toml`; rustup selects
  it in this package.
- The [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) for
  your system.
- A `crystal-lattice` that has the `service` command, to do anything with
  workspaces. The phase while plugins are prepared, the log level, and the
  version need a current tool. From a source checkout:

  ```bash
  npm run install:venv
  npm run install:all
  ```

- To try installing the tool from the first run, a released archive. Build
  one with `npm run build:cli:archive` and name it as shown under
  [Run from a source checkout](#run-from-a-source-checkout).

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

The first run is shown while the application has no settings. Three variables
keep a run from a source checkout away from your own installation, and let
you try the first run's **Install**:

| Variable | Effect |
| --- | --- |
| `CRYSTAL_LATTICE_MANAGE_BUNDLED_ARCHIVE` | The archive the application ships, so that **Install** unpacks it and downloads nothing |
| `CRYSTAL_LATTICE_MANAGE_INSTALL_ROOT` | Another root than `~/.local/opt/crystal-lattice-cli` |
| `CRYSTAL_LATTICE_MANAGE_COMMAND_DIR` | Another directory for the `crystal-lattice` command than the one chosen on `PATH` |

```bash
CRYSTAL_LATTICE_MANAGE_BUNDLED_ARCHIVE="$PWD/dist/crystal-lattice-python-runtime/crystal-lattice-python-runtime-v<version>-<target>.tar.gz" \
CRYSTAL_LATTICE_MANAGE_INSTALL_ROOT="$(mktemp -d)" \
CRYSTAL_LATTICE_MANAGE_COMMAND_DIR="$(mktemp -d)" \
  npm run manage:dev
```

The application keeps its settings in its data directory. Remove that
directory to see the first run again, or choose **Show the first run again**
in the settings.

## Checks

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run manage:tsc` | Type-check |
| `npm run manage:lint` | ESLint; warnings fail |
| `npm run manage:format` | Prettier check; markdown is hand-formatted |
| `npm run manage:test` | Window tests with Vitest |
| `npm run manage:test:rust` | Builds the window, then the Rust unit tests |
| `npm run manage:test:scripts` | The options of the build and package-check commands; nothing is built |

One test needs a real command-line tool and registers a real service for a
few seconds. It is left out of the default run:

```bash
CRYSTAL_LATTICE_MANAGE_TEST_CLI="$PWD/.venv/bin/crystal-lattice" \
  cargo test --manifest-path desktop/crystal-lattice-manage/src-tauri/Cargo.toml \
  --test real_cli -- --ignored
```

Everything the tool writes during that test goes to a temporary home.

A second one needs a released archive and does the same. It installs the
archive through the application's own code into a temporary home, behind the
`current` link, and installs a service through that link:

```bash
CRYSTAL_LATTICE_MANAGE_TEST_ARCHIVE="$PWD/dist/crystal-lattice-python-runtime/<archive>" \
  cargo test --manifest-path desktop/crystal-lattice-manage/src-tauri/Cargo.toml \
  --test real_cli current_link -- --ignored
```

## Build the application

```bash
npm run manage:build
```

The result is under `src-tauri/target/release/bundle/`, unsigned unless
the release's key and a "Developer ID Application" certificate are present
(`docs/development/releases.md`, Signing). To build
the installers of every system and form, verify them, and check them on
their systems, see
[Building and checking the packages](docs/development/releases.md):

```bash
python desktop/crystal-lattice-manage/scripts/build.py build --target macos --form app-with-cli
```

## Release

A release is of a commit: its forms are built once, wherever
`release-presets/manage/default.json` says, and stored; the version tag then
releases them without building. Three commands, from any checkout:

```bash
npm run manage:release:plan      # looks: what the store holds, whether the commit can be released, what would stop it
npm run manage:release:build     # builds and stores what the store lacks, where the preset says
npm run manage:release:publish   # pushes the version tag; the release workflow publishes from the store
```

The version is the commit's `package.json`; `npm run manage:release:version`
bumps it. The procedure is [Releasing by commit](docs/development/releases.md#releasing-by-commit);
what a release must hold to is the [release specification](docs/development/specifications/release/index.md).

## Where to go next

- [Product specification](docs/development/specifications/management-application/product-spec.md):
  what the application does for the user.
- [Requirements](docs/development/specifications/management-application/requirements.md):
  which outcomes exist, are verified, and are documented.
- [Release](docs/development/specifications/release/index.md): how the
  application applies the release requirements, with its state.
- [User documentation](docs/index.md): sections that describe what is
  coming are marked `Not implemented`.
- [Development](docs/development/index.md): where the specification and the
  developer material live.
