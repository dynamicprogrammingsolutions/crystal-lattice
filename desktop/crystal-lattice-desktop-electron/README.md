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
| `npm run electron:test` | Unit tests: the request handler and the platform adapters |
| `npm run electron:test:e2e` | Builds, then launches the real application against a real server |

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

## What is not in this version

Secondary windows, automatic updates, tray integration, and the provider
browser-login callback receiver.

Markdown comes from the shared UI's default renderer, with the same parts as in
the other shells. A web link opens in the system browser; this shell has no
editor, so a file reference in a message is plain text.

See the web UI specification for
the platform's requirements and their state:
`packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.
