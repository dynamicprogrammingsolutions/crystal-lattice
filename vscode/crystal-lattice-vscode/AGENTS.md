# Agent Guidelines

Start with `README.md` for setup and commands. This page is for changing the
package.

## What lives here

- `src/extension.ts`: the extension host's side. It registers the view and
  the open command, composes the page, and answers the page's messages.
- `src/webviewHtml.ts`: the page the view loads.
- `src/workspaceServer.ts`: the server that runs for the workspace (its
  configured port, confirmed by a probe), which the page connects to by
  itself.
- `src/bridgeAccount.ts`: the account of a bridge in the extension host.
  It takes VS Code's secret storage, durable state, link opener and URI
  scheme as plain interfaces, so it is tested without the editor
  (`test/unit/bridgeAccount.test.ts`).
- `src/hostBridge.ts` and `src/hostStore.ts`: what the page may ask for,
  and where its saved connections live.
- `src/webview/`: the page's side. `adapters.ts` satisfies the shared UI's
  `PlatformAdapters`; `bridge.ts` is the bridge; `theme.css` maps the
  shared colors to the VS Code theme; `main.tsx` mounts the shared UI with
  the narrow layout.
- `test/e2e/`: tests that run the real VS Code.

## Where to change what

- **Views, layouts, theme roles, message rendering:** never here. They
  belong to `packages/frontend-web-ui`; this package mounts that UI
  unchanged, with its `NarrowLayout`.
- **A new capability the UI needs from the host:** add it to the
  `PlatformAdapters` contract in the shared UI package first, then provide
  it in `src/webview/adapters.ts`, and add one host call for it.
- **A new host call:** a `kind` in `src/hostBridge.ts` and
  `src/webview/bridge.ts`, a check of everything it carries, a reply with
  the same kind and id, and a unit test on each side.
- **How a request is performed, and how an address is judged:** in the
  shared SDK (`packages/frontend-sdk/src/transport/`), not here. Changing
  either is a change to shared code.
- **Which colors follow the theme:** `src/webview/theme.css`. A color role
  that is neither mapped nor listed as kept fails a unit test, so a new
  role gets a decision.
- **Specifications:** the VS Code platform section of the web UI
  specification, in
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`,
  and its technical specification. Portable platform facts are in
  `docs/development/specifications/frontend-ui/index.md`.

- What becomes a file reference: `src/webview/linkRules.ts`. What the host
  does for a link: `src/webview/hostActions.ts`. Which actions a link offers:
  `src/webview/markdown.tsx`. A shell composes; the shared UI renders.
- How the app is mounted, and which components the shell replaces:
  `src/webview/main.tsx` (`components`).

## Security rules

The page is not trusted. Keep these when changing the package:

- The page's content security policy allows no network connection. Do not
  add one; a request goes through the extension host.
- The page's script is admitted by a nonce, and its files are the
  extension's own. Do not add a script, a style, or a font from elsewhere.
- Every message that arrives in the extension host is checked for what it
  asks, before anything is done. A host call is answered even when it is
  malformed, so the page stops waiting.
- Only `http` and `https` addresses leave the extension host: to call a
  server, or to open a link.
- The tokens of a bridge's account never reach the page. They stay in the
  extension host, in the extension's secret storage (`src/bridgeAccount.ts`);
  the page reads the account's state and asks for what it wants done.
- `localResourceRoots` names the page's build directory and nothing else.

## Build rules

- The extension is bundled as CommonJS by esbuild, with `vscode` as the one
  dependency left outside. The shared SDK ships as TypeScript sources, so
  it is bundled in.
- The page is built by Vite into `dist/webview/`, with a manifest. The
  extension reads the manifest to compose the page: the built
  `index.html` cannot be used as it is, because its relative references
  would resolve against the webview's own origin.
- `.vscodeignore` decides what goes into the VSIX. Keep the downloaded
  VS Code build (`.vscode-test/`) out of it.
- `@types/vscode` is pinned to the version in `engines.vscode`, so the
  extension cannot use an API that an older VS Code lacks.

## Tests

- **Unit tests** (`npm test`): the page composition, the bridge on both
  sides, the storage, the adapters, and the theme mapping. Run them for any
  change under `src/`.
- **End-to-end tests** (`npm run test:e2e`): they run the real VS Code,
  downloaded by `@vscode/test-electron`, and a real server. Run them for
  any change under `src/`, to the shared UI's narrow layout, or to the
  adapters. They check the page's policy and references, that the page's
  own request is stopped by its policy, that the colors follow the theme,
  the core loop, the saved connection after a relaunch, and a connection to
  a server on the local network.
- The Command Palette is driven with care: the query is set in one action,
  and Enter waits until the focused row is the wanted command. Keep that;
  keys typed while the palette opens can be dropped, and Enter then runs a
  different command.
- The tests are patient with a busy machine: VS Code starts in about 16
  seconds when the machine is idle. A timeout usually means the view did
  not open or the page did not render, not that a step was slow.
- After a fix, check that the test can fail: put the defect back once.
- `.vscode-test/`, `dist/`, `release/`, and `*.vsix` are not committed.

- Run the end-to-end tests with `npm run test:e2e`, not with `vitest` alone:
  the command builds the page first, and a run without the build tests the
  previous build. `CRYSTAL_LATTICE_E2E_PACKAGED=1 npm run test:e2e` tests the
  VSIX installed into a fresh profile.

## The development loop

- `npm run test-window` opens a testing window with the extension from the
  sources, in a scratch profile. In VS Code, the tasks `VS Code: Testing
window` and `VS Code: Testing window, page live` run it; they are the way
  to try the extension, since F5 attaches a debugger that pauses the
  extension host on an uncaught exception. `npm run dev` serves the page at
  `http://127.0.0.1:5174` and watches the extension; a change to the page
  then appears without a reload. `npm run watch` builds both on a change.
- `npm run install:extension` packages the extension and installs the VSIX
  into VS Code through its command line (`scripts/install-extension.mjs`).
  In VS Code, the task `VS Code: Install the extension` runs it. For a
  testing window it is not needed: that loads the extension from the
  sources.
- The page is served by the development server only while
  `CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER` is set. `renderWebviewPage` writes the
  development page in that case and the built page otherwise: the built page
  must stay as it is, with nothing admitted but the extension's own files and
  no connection (`test/unit/webviewHtml.test.ts`).
- The server answers the webview's origin only because `server.cors` is on in
  `vite.webview.config.mts`; it listens on loopback only. Keep both.

## Documentation

A change to behavior, the bridge, the policy, the theme mapping, or the
build updates:

- this package's `README.md`,
- the VS Code platform section and the technical specification in
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.

Never edit `docs_site/prepared/` or `docs_site/dist/`.
