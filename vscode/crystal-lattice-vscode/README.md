# Crystal Lattice for VS Code

Crystal Lattice sessions and conversations inside VS Code.

This extension shows the Crystal Lattice UI in a view of the side bar. You
connect to a Crystal Lattice server, open a session, read its transcript as
the assistant, tool, and reasoning content streams in, and send messages.

The UI is the one the Web shell (`web/crystal-lattice-web`) and the desktop
application (`desktop/crystal-lattice-desktop-electron`) use. This extension
adds only what VS Code needs: the view, the bridge to the extension host,
and the narrow layout.

The repository has no address of its own in this package yet, so this page
names other packages by their paths in the repository instead of linking
them.

## Requirements

- VS Code 1.100 or newer.
- A Crystal Lattice server to connect to: the terminal and HTTP application
  of this repository. VS Code reaches it from the extension host, so the
  server needs no cross-origin setup.
- Node 22.12 or newer to build.

## Install and open

```bash
# from the repository root
npm run vscode:package
```

This writes `vscode/crystal-lattice-vscode/release/crystal-lattice-0.0.0.vsix`.
Install it in either way:

- From the command line: `code --install-extension <path to the VSIX>`.
- In VS Code: the command "Extensions: Install from Location...".

Then run **Crystal Lattice: Open** from the Command Palette. The view opens in
the Activity Bar, under a Crystal Lattice icon. It can be dragged into the
Secondary Side Bar, or anywhere else a view can go.

The build is not signed, and its publisher is provisional until the release
lifecycle task sets it.

## Use

1. Press **Connect** in the bar at the top.
2. Enter the server's host and port, and press **Connect**. The server on
   your own machine is already filled in.
3. Press **+** to start a session, or **Sessions** to open one.
4. Write in the composer at the bottom. Enter sends, and Shift+Enter makes a
   new line.

The connection is saved, so the next time you only press its entry.

The view keeps its page while it is hidden, so an open conversation and a
draft are still there when you come back. VS Code documents a memory cost
for that.

## Checks

From the repository root:

```bash
npm run vscode:tsc
npm run vscode:lint
npm run vscode:format
npm run vscode:test           # unit tests
npm run vscode:build
npm run vscode:test:e2e       # builds, then runs the real VS Code
```

The end-to-end tests download a VS Code build into `.vscode-test/` the first
time, about 300 MB, and start a real server. They use temporary profiles, so
they do not touch the VS Code installation or the profile of the person
running them. To test the packaged extension instead of the sources, package
it first and set `CRYSTAL_LATTICE_E2E_PACKAGED=1`.

In this package, `npm test`, `npm run build`, and `npm run package` do the
same without the prefix.

## Layout

| Path | Holds |
| --- | --- |
| `src/extension.ts` | Activation, the open command, and the view that holds the page |
| `src/webviewHtml.ts` | The page the view loads: one script with a nonce, one stylesheet, and the policy |
| `src/hostBridge.ts` | What the page may ask of the extension host: requests, storage, and web links |
| `src/hostStore.ts` | The shared UI's storage, kept by VS Code |
| `src/webview/adapters.ts` | The platform adapters for the shared UI |
| `src/webview/bridge.ts` | The page's side of the bridge |
| `src/webview/theme.css` | The shared UI's colors, mapped to the VS Code theme |
| `src/webview/main.tsx` | The page entry: the shared UI, the narrow layout, and the adapters |
| `@crystal-lattice/frontend-sdk` | The shared pieces: `MessageTransport`, `MessageRequestHandler`, and `parseHttpUrl` |
| `test/unit/`, `src/webview/*.test.ts` | Unit tests |
| `test/e2e/` | The tests that run the real VS Code |

## How a request travels

```text
page (webview)                                               extension host
RestAgentBackend ─► MessageTransport ─► messages ─► MessageRequestHandler ─► FetchTransport ─► server
                    (shared SDK)                          reads and checks          (shared SDK)
                                                          each message
```

The page makes no request of its own. Its policy allows no network
connection, so it reaches a server only by sending a message to the
extension host, which reads and checks it before performing it. This is the
same arrangement as the desktop application, with the same two shared
classes.

Two kinds of message share the channel. A **host call** carries a `kind`
(`storage.get`, `storage.set`, `storage.delete`, `openExternal`) and a
string id. A **transport message** carries neither, and its ids are numbers.
Each side routes by that rule.

## Theme

The UI's colors follow your VS Code color theme. Each color takes the VS
Code color made for the same purpose, and colors that come in pairs keep
their pair, so the contrast a theme's author intended is kept. A few colors
that have no VS Code counterpart keep their usual value: green for success,
amber for warning, and the others listed in `src/webview/theme.css`.

## What is not in this version

A panel in the editor area, a status-bar item, keybindings and settings of
its own, the bridge connection kind and its login, Markdown, a signed build,
and publication to the marketplace. The web UI specification records this
in its VS Code platform section:
`packages/frontend-web-ui/docs/development/specifications/frontend-ui/requirements.md`.
