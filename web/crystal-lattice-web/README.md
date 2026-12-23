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

Start the server, for example on port 8080, then:

```bash
npm run web:dev
```

Open the address the command prints and press Connect. The form starts at the
page's own address, so in development it points at the server behind the
proxy.

The server sends no CORS headers, so the dev server proxies the SDK's API path
prefixes to the server. The proxy is for development. A built page, served from its own origin, calls
the server directly, so start the server with the page's origin in
`--cors-origins` (see "Cross-origin access" in the application's README).

Set `CRYSTAL_LATTICE_DEV_API` to use another server:

```bash
CRYSTAL_LATTICE_DEV_API=http://127.0.0.1:9000 npm run web:dev
```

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

## Checks

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run web:tsc` | Type-check |
| `npm run web:lint` | ESLint; warnings fail |
| `npm run web:format` | Prettier check; run `format:write` in the package to fix |
| `npm run web:test` | This shell's own unit tests |
| `npm run web:bundle:check` | The bundle the server ships matches the build |

The UI's own tests are the shared package's: `npm run ui:test` and `npm run
ui:test:integration`.

## Documentation

- [Frontend Web UI](../../packages/frontend-web-ui/README.md): the shared UI
  package
- [Web UI specification](../../packages/frontend-web-ui/docs/development/specifications/frontend-ui/index.md)
