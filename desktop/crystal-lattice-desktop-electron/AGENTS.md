# Agent Guidelines

Start with `README.md` for setup and commands. This page is for changing the
package.

## What lives here

- `electron/main.ts`: the application process. It creates the one window,
  serves the renderer, and installs the handlers behind the bridge.
- `electron/preload.ts` and `electron/channels.ts`: the bridge between the
  renderer and the application process.
- `electron/transport.ts` and `electron/urlPolicy.ts`: reading, checking, and
  performing the renderer's requests.
- `src/`: the renderer side. `adapters.ts` satisfies the shared UI's
  `PlatformAdapters`; `main.tsx` mounts the shared UI; `bridge.ts` is the
  typed bridge.
- `test/e2e/`: tests that launch the real application.

## Where to change what

- **Views, layouts, theme, message rendering:** never here. They belong to
  `packages/frontend-web-ui`; this package mounts that UI unchanged.
- **A new capability the UI needs from the host:** add it to the
  `PlatformAdapters` contract in the shared UI package first, then provide it
  in `src/adapters.ts`.
- **Something the renderer needs from the application process:** one
  operation in `electron/preload.ts`, one handler in `electron/main.ts`, and
  the check that goes with it. See the security rules.
- **How a request is performed:** `electron/transport.ts`. How an address is
  judged: `electron/urlPolicy.ts`.
- **Specifications:** the Electron platform section of the web UI
  specification, in `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`,
  and its technical specification. Portable platform facts are in
  `docs/development/specifications/frontend-ui/index.md`.

## Security rules

The renderer is not trusted. Keep these when changing the package:

- Keep the window's settings as they are: context isolation on, no Node
  integration, sandbox on, no `webview` tag.
- The renderer's content security policy allows no network connection. Do not
  add one; a request goes through the bridge.
- The bridge exposes one operation per need, and nothing else. Every message
  that arrives in the application process is checked for where it came from
  and what it asks for, before anything is done.
- Only `http` and `https` addresses leave the application process: to call a
  server, or to open a link.
- The development policy is applied to the dev server's responses only.

## Build rules

- `electron` is pinned to an exact version. `electron-builder` downloads the
  binaries of that release and refuses a range.
- The shared SDK ships as TypeScript sources, so the build bundles it into
  the application process. It is excluded from the dependencies that stay
  outside the bundle, in `electron.vite.config.ts`.
- The package is CommonJS: the preload script must stay a single CommonJS
  file to run in a sandboxed renderer.

## Tests

- **Unit tests** (`npm test`): `electron/transport.test.ts` and
  `src/adapters.test.ts`. Run them for any change to the request handler, the
  address checks, or the adapters.
- **End-to-end tests** (`npm run test:e2e`): they launch the real application
  and a real server. Run them for any change under `electron/` or `src/`.
  They assert the window's security settings, that the renderer's own request
  is stopped by the policy, the core loop, the saved connection across a
  relaunch, and a connection to a server on the local network.
- After a fix, check that the test can fail: put the defect back once.

## Documentation

A change to behavior, the bridge, the security settings, or the build updates:

- this package's `README.md`,
- the Electron platform section and the technical specification in
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.

Never edit `docs_site/prepared/` or `docs_site/dist/`.
