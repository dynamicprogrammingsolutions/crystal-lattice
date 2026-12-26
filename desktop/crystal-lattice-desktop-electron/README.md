# Crystal Lattice desktop (Electron)

The Crystal Lattice desktop application for macOS: the shared UI
(`@crystal-lattice/frontend-web-ui`) in an Electron application. The first
version completes the core loop: connect to a server by address, list
sessions, read a transcript with streamed replies, set the loaded message
range, and send messages.

The renderer makes no request of its own. It cannot reach the network, and
the application process performs every request on its behalf. The UI code is
the one the Web shell mounts; only the platform adapters differ.

## Requirements

- Node 22.12 or newer, which Electron declares. It also runs on Node 20.19;
  npm warns about the declared version.
- The repository's Python environment, only for the end-to-end test, which
  starts a real server.

## Run

From the repository root, after `npm install`:

```bash
npm run electron:dev       # development mode: the UI from the dev server, reloading on change
npm run electron:build     # build the application into out/
npm run electron:start     # start the built application
```

The first launch downloads the Electron binary.

## Package

```bash
npm run electron:package
```

This produces an unsigned build for Apple silicon and Intel:

- `release/mac-universal/Crystal Lattice.app`
- `release/Crystal Lattice-<version>-universal-mac.zip`

Signing, notarization, and the disk image belong to the release work. The
application keeps Electron's default icon until branding assets are added.

## Checks

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run electron:tsc` | Type-check |
| `npm run electron:lint` | ESLint, warnings fail |
| `npm run electron:format` | Prettier check (`format:write` in this package fixes) |
| `npm run electron:test` | Unit tests: the platform adapters, the protected store of the account, and the loopback receiver |
| `npm run electron:test:e2e` | Builds, then launches the real application against a real server |
| `npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:web-sign-in -- --shell electron` | On the local sign-in environment: the real application signs in to the account of a bridge and connects through it. The environment is started and stopped by the command; the sign-in page opens in a scripted browser, never in your own |

To run the end-to-end test against the packaged application:

```bash
npm run electron:package
# in this package:
npm run test:e2e:packaged
```

## Layout

| Path | Holds |
| --- | --- |
| `electron/main.ts` | The application process: window, menu, renderer loading, and the handlers behind the bridge |
| `electron/preload.ts` | The bridge exposed to the renderer |
| `electron/channels.ts` | The channel names of the bridge |
| `electron/bridgeService.ts` | The account of the bridge in the application process, and the calls the page makes on it |
| `electron/bridgeStore.ts` | The account's credentials, sealed by the system, in one file of the user-data directory |
| `electron/loopbackReceiver.ts` | The loopback port that receives the sign-in's return |
| `@crystal-lattice/frontend-sdk` | The shared pieces: `MessageTransport`, `MessageRequestHandler`, which reads, checks, and performs the renderer's requests, and `parseHttpUrl`, the one check every address passes through |
| `src/bridge.ts` | The typed bridge on the renderer's side |
| `src/adapters.ts` | The platform adapters for the shared UI |
| `src/main.tsx` | The renderer entry |
| `test/e2e/` | The end-to-end tests |

## How a request travels

```text
renderer                                               application process
RestAgentBackend ─► MessageTransport ─► bridge ─► MessageRequestHandler ─► FetchTransport ─► server
                    (shared SDK)      preload       reads and checks          (shared SDK)
                                                      each message
                                                   (shared SDK)
```

`MessageTransport` is the shared SDK's transport for a frontend that cannot
reach the network itself. A request message carries an id, the server to call,
and the request's fields; the reply carries the same id. `MessageRequestHandler`
is its other side, also in the shared SDK; the VS Code shell uses the same two.

## Sign in through the bridge

The application offers the bridge when its build or its environment names one:

```bash
CRYSTAL_LATTICE_BRIDGE_URL=ws://localhost:4000/ws/websocket npm run electron:start
```

A build names it with `MAIN_VITE_BRIDGE_URL`. Without one, the application
connects to servers directly, as it always did, and says nothing of a bridge.

The account lives in the application process, and the page holds none of it:

```text
renderer                                               application process
the account, as the page reads it ──► bridge calls ──► the sign-in core, the credentials,
                                                      the bridge's own transport
RestAgentBackend ─► MessageTransport ─► bridge ─► MessageRequestHandler ─► HttpBridgeTransport ─► bridge ─► server
```

- **Sign in** opens the provider's sign-in page in the system browser, and
  receives the return on a loopback port (`localhost:1455`, or `1457` when the
  first is taken; both are registered with the provider). The browser is then
  told that the sign-in is done, and the application reads the account.
- **The credentials** are kept in `bridge-account.json`, in the application's
  user-data directory, sealed with the system's protected storage. Where that
  is not available, the account lasts for the session and nothing is written.
- **The page** asks for a sign-in, a sign-out, or a server, and is told when
  the account changes. It carries no token: its requests to the bridge take
  the channel every request takes, and the application process adds what they
  need.
- **A server of the account** is authorized by the application when the page
  asks for it; the page's requests then reach that server through the bridge.

For development and for the tests, `CRYSTAL_LATTICE_SIGN_IN_OPENER` names a
command that opens the sign-in page in place of the system browser; it receives
the address as its last argument. The tests use it so that they never open
your own.

## What is not in this version

Secondary windows, automatic updates, and tray integration. The bridge's
address is not a setting yet: it comes from the build or the environment.

Markdown comes from the shared UI's default renderer, with the same parts as in
the other shells. A web link opens in the system browser; this shell has no
editor, so a file reference in a message is plain text.

See the web UI specification for
the platform's requirements and their state:
`packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.
