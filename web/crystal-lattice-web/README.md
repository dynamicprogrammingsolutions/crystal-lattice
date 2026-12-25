# Crystal Lattice Web

`@crystal-lattice/crystal-lattice-web` is the Web shell of Crystal Lattice: a
Vite application that mounts the shared web-based UI,
`@crystal-lattice/frontend-web-ui`, unchanged.

The build is a static bundle with a relative base, so it can be served from
any origin or path.

Messages are Markdown, rendered by the shared UI's default renderer with the
same parts as in the other shells. A web link opens in a new tab; this shell
has no editor, so a file reference in a message is plain text.

## Run it against a server

Start the server and note the address it prints, `HTTP: http://127.0.0.1:<port>`:
its port is its own unless you give `--port`. Then, with that address:

```bash
CRYSTAL_LATTICE_DEV_API=http://127.0.0.1:<port> npm run web:dev
```

Open the address the command prints and press Connect. The form starts at the
page's own address: in development the dev server forwards the API to the
server named by `CRYSTAL_LATTICE_DEV_API` (`http://127.0.0.1:8080` when it is
not set), and says at its start where it forwards, and whether anything
answers there.

Without the variable the page does not reach a server on another port. It
then says why, and names the two ways: the variable, or a server started with
`--cors-origins http://localhost:5173` and its address entered in the form.

The server admits no page from another origin unless it is started with
`--cors-origins` (see "Cross-origin access" in the application's README), so
the dev server forwards the API for development. The proxy is for development.
A built page, served from its own origin, calls the server directly.

In VS Code, the tasks `Server: Start on port` and `Web: Start against the
server` do this for a port you are asked for: the first starts a server with
the interpreter selected in the editor, in the workspace folder; the second
starts this shell against it.

## Build and preview

```bash
npm run web:build
npm run web:preview
```

## Served by the server

`crystal-lattice --web` serves the built bundle from the server's own origin
and opens it. The server marks the start page
(`window.__CRYSTAL_LATTICE_SERVED_BY_SERVER__ = true`); the entry reads the
mark in `src/selfConnection.ts` and connects to the server that serves the
page. A bundle served from anywhere else carries no mark and asks for an
address as before.

The bundle the server ships is a copy of the build, kept in
`application/python/agent_terminal_app/web/`. After a change to this shell,
run `npm run web:bundle` at the repository root and commit what it changes;
`npm run web:bundle:check` builds the Web app and fails when the copy is stale.

## Sign in and connect through the bridge

What the page offers depends on where it is served from:

| The page | Offers |
| --- | --- |
| Served by the command (`crystal-lattice --web`) | The direct connection, to the server that serves it |
| The development page | Both: the direct connection, and the bridge of the local sign-in environment, `http://localhost:4000` |
| Built, and served statically | The bridge alone: the one named at build time with `VITE_BRIDGE_URL`, else the demonstration bridge `https://bridgedemo.crystallattice.dev` |

Signing in opens the provider's page; it returns to `/sign-in` of this
page's origin, which the host must serve with the page. The route is one
level deep on purpose: the built page addresses its assets relatively, so
that it can be served from any path, and two levels deep they would not
resolve. The code leaves the address bar at once. The account's tokens are kept in the browser's local
storage and a sign-in under way in the session storage of its tab.

The built page carries a content policy: scripts from its own origin only, no
objects, connections to any `https` address and to this machine. The
development page has none, because its live reload needs more.

Two limits, found on the local sign-in environment:

- The account is the one signed in at the provider in this browser. The
  provider's account API answers no page from another origin, and
  `prompt=login` makes this provider ask again without end, so the page goes
  straight to the authorization address. Another account is the provider's
  own sign-out away.
- A write through the bridge from the page, such as creating a session,
  carries the `Idempotency-Key` header the SDK sends with its writes. The
  bridge admits it since 2026-12-24; an older bridge refuses the write at
  the preflight, while reads pass. The hosted bridge needs that version.

## Checks

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run web:tsc` | Type-check |
| `npm run web:lint` | ESLint; warnings fail |
| `npm run web:format` | Prettier check; run `format:write` in the package to fix |
| `npm run web:test` | This shell's own unit tests |
| `npm run web:bundle:check` | The bundle the server ships matches the build |

The real path, in a browser, is run by the local sign-in environment of the
bridge: see [Local sign-in
environment](../../bridge-elixir/docs/development/testing.md#local-sign-in-environment).

The UI's own tests are the shared package's: `npm run ui:test` and `npm run
ui:test:integration`.

## Documentation

- [Frontend Web UI](../../packages/frontend-web-ui/README.md): the shared UI
  package
- [Web UI specification](../../packages/frontend-web-ui/docs/development/specifications/frontend-ui/index.md)
