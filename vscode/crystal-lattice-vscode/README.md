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
To package and install it into your VS Code in one step:

```bash
# from the repository root
npm run vscode:install
```

In VS Code, the task `VS Code: Install the extension` does the same. It
installs through VS Code's own command line: the one named in
`VSCODE_EXECUTABLE`, else the application at its usual place on macOS, else
`code` on the `PATH`. Reload the window afterwards. To install by hand:

- From the command line: `code --install-extension <path to the VSIX>`.
- In VS Code: the command "Extensions: Install from Location...".

Then run **Crystal Lattice: Open** from the Command Palette. The view opens in
the Activity Bar, under a Crystal Lattice icon. It can be dragged into the
Secondary Side Bar, or anywhere else a view can go.

The build is not signed. Its publisher is `dynamicprogrammingsolutions`, the
identity the sign-in's return address is made of; publication to the
marketplace is not part of this version.

## Use

When a Crystal Lattice server runs for the workspace, the view is connected
to it already when it opens. The extension reads the port configured for the
workspace, its `.crystal/profile.json` and then `~/.crystal/projects.json`,
checks that a server answers there, and connects. Nothing is started. Without
such a server, the steps below apply; to use another server, disconnect
first.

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
| `src/workspaceServer.ts` | The server that runs for the workspace: the configured port, and whether a server answers there |
| `src/hostBridge.ts` | What the page may ask of the extension host: requests, storage, web links, and the account of a bridge |
| `src/hostStore.ts` | The shared UI's storage, kept by VS Code |
| `src/bridgeAccount.ts` | The account of a bridge in the extension host: the credentials in the secret storage, and the receiver of the sign-in's return |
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
(`storage.get`, `storage.set`, `storage.delete`, `openExternal`,
`bridge.state`, `bridge.signIn`, `bridge.signOut`, `bridge.authorize`) and a
string id. A **transport message** carries neither, and its ids are numbers.
Each side routes by that rule.

## Sign in through the bridge

With the setting `crystalLattice.bridgeUrl` set to a bridge's address, as
`wss://bridge.example/ws/websocket` or `https://bridge.example`, the view
offers two kinds of connection: directly to a server's address, and through
the bridge to the servers of the signed-in account. Without the setting, only
the direct kind.

1. Press **Sign in** in the Connection tab. VS Code opens the sign-in page in
   your browser.
2. Sign in there and approve the access. The provider returns to
   `vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`, and VS
   Code hands that return to the extension, which completes the sign-in.
3. The account's servers are listed. Press one to connect; its requests
   travel through the bridge, performed by the extension host.

The access and refresh tokens stay in the extension host, in VS Code's secret
storage for the extension. The page holds none and reaches the bridge only by
messages. **Sign out** removes them and ends the connections made through the
bridge. The side-bar view and the editor tab share the account; each page has
its own requests.

The return address must be registered with the provider as an exact match. It
is made of the extension's identity, so it changes with the publisher or the
name of the package.

## Theme

The UI's colors follow your VS Code color theme. Each color takes the VS
Code color made for the same purpose, and colors that come in pairs keep
their pair, so the contrast a theme's author intended is kept. A few colors
that have no VS Code counterpart keep their usual value: green for success,
amber for warning, and the others listed in `src/webview/theme.css`.

## What this version adds

- **Two font sizes.** Message text takes `editor.fontSize`; the other text
  takes `window.fontSize`. Both are followed while the view is open. For the
  family: code, a message shown as plain text, and the Markdown source take
  the editor's font family; rendered Markdown takes the workbench's.
- **Pages.** The conversation, the sessions, and the connection are pages of
  their own in the action bar.
- **An editor tab.** The button in the title bar of the view, or the command
  "Crystal Lattice: Open in Editor Tab", shows the UI in a tab of the editor
  area. There is one tab.
- **Markdown, with links.** A web link has VS Code's `link-external` icon
  beside it: the whole address, a copy, "Open" in the system browser, and
  "Open in VS Code" in its built-in browser.
- **File references.** A path in prose, a path in backticks, or a link to a
  file opens it in VS Code, at its line and column, by default inside the
  workspace. A file name alone is looked for in the workspace; several
  matches offer a choice.

Where to change what:

| To change | Edit |
|---|---|
| What becomes a file reference | `src/webview/linkRules.ts` |
| What the host does for a link | `src/webview/hostActions.ts` |
| Which actions a link offers, and their order | `src/webview/markdown.tsx` |
| How a file is found and opened | `src/fileReference.ts` |

## Try changes in a testing window

A testing window runs the extension from these sources. Open it from VS Code
with the task **VS Code: Testing window**, or **VS Code: Testing window, page
live** (which starts the page's server first), or from a terminal:

```bash
npm run test-window
```

Prefer the tasks to **F5**. F5 attaches a debugger to the extension host, and
with "Uncaught Exceptions" on, which is the default, an uncaught exception in
any extension pauses that host: the page then gets no answer, and a
connection attempt ends with "The server did not answer". The two launch
configurations stay for debugging the extension itself.

The terminal command uses a profile of its own, under
`/tmp/crystal-lattice-window`, so your installed copy of the extension and
your profile stay untouched. The window from **F5** uses your profile;
uninstall the packaged extension while you experiment, so that the two do not
overlap.

What you do after a change depends on what changed:

| Changed | Do | Because |
| --- | --- | --- |
| The page (`src/webview`, or the shared UI): code or CSS | Nothing | With `npm run dev` running, the change appears at once, and the page keeps its state |
| The extension's own code | In the testing window: **Developer: Reload Window** | With `npm run dev` or `npm run watch` running, the build has happened by then |
| Anything, with no watcher running | `npm run build`, then **Developer: Reload Window** | |

- `npm run dev` serves the page at `http://127.0.0.1:5174` and watches the
  extension. The window must be told about the server:
  `CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER=http://127.0.0.1:5174 npm run test-window`,
  or the launch configuration "Crystal Lattice: testing window, page live",
  which starts the server itself.
- `npm run watch` builds both on every change, and serves nothing.

The page served by the development server is a development page: the
extension writes it only while that variable is set, and the packaged
extension never does. The page still reaches its agent server through the
extension host only; the server is admitted for the page's own files and for
the one connection that carries its updates.

## What is not in this version

A status-bar item, keybindings, further settings of its own, a signed build,
and publication to the marketplace. The web UI specification records this
in its VS Code platform section:
`packages/frontend-web-ui/docs/development/specifications/frontend-ui/requirements.md`.
