# VS Code connects to the workspace's server

When a Crystal Lattice server runs for the workspace, the extension's page
is connected to it by itself; the connection step is skipped. When none
runs, the page shows the connection view as today, and nothing is started.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md

## Requirements checklist

- [x] R1. Found by itself. The extension finds the port configured for the
  workspace the way the command line does (the workspace's
  `.crystal/profile.json`, then `~/.crystal/projects.json`), and confirms
  that a server answers there before it says so.
- [x] R2. Connected by itself. The page connects to that server without a
  step; the sessions are there when the panel opens.
- [x] R3. Honest when absent. No port configured, or nothing answering: the
  connection view as today, with no error shown; and nothing is started.
- [x] R4. The user stays in charge. Disconnecting still works, and another
  address can still be chosen; the automatic connection happens when the
  panel opens, not again after a disconnect.
- [x] R5. Proven and described: tests of the lookup and of the page's
  automatic connection, one end-to-end test through the installed extension
  with a server stub for the workspace, and the README of the extension.

## Supporting details

**Facts (2026-12-21)**

- The port: `application/python/agent_terminal_app/project_profile.py`, the
  order flag > `.crystal/profile.json` > `~/.crystal/projects.json` >
  built-in; the command line binds `profile.port`.
- The server answers `GET /api/hello` here; the management work adds
  `GET /api/health` (`20261218-first-run-install-and-start`). The lookup
  accepts a 200 from either.
- The management work also provides `crystal-lattice service list|status
  --json` with the project directory and resolved port of each service, and
  a fixed order for finding the runtime (its `APP-105`). Not needed for the
  minimal mechanism; recorded for a later confirmation that the server is
  the workspace's own service.
- The page of the extension is composed in `src/webviewHtml.ts`, handed its
  data there, and enters the shared UI through `CrystalLatticeApp`
  (`packages/frontend-web-ui/src/app/CrystalLatticeApp.tsx`), whose
  connection comes from `useConnection`.
- The end-to-end tests of the extension run with a temporary profile for
  VS Code, so `~/.crystal/projects.json` can be written there for the test
  without touching the repository.

## Execution plan

Status: Approved

Approved by the user on 2026-12-21: "you can create the tasks and start",
after reading the proposal of the same day in `040`.

### Design

**The lookup, in the extension host** (`src/workspaceServer.ts`): for the
first workspace folder that has one, read the port from the folder's
`.crystal/profile.json`, else from `~/.crystal/projects.json` for that
folder; then ask `http://127.0.0.1:<port>/api/hello` with a short timeout.
Both present: `{ host: "127.0.0.1", port }`; anything else: nothing. Reading
errors and a refusal are "nothing", never an error shown.

**The hand-over**: `webviewHtml.ts` writes the found address into the page
(one inline script with the nonce, or an attribute of the root), as an
optional member of the page's options; the built page is unchanged when
nothing was found.

**The connection**: one optional prop of `CrystalLatticeApp`, `autoConnect`,
false by default, passed to `useConnection`: when true, the page connects to
its default address once, when it mounts. A failure leaves the connection
view with the reason. The extension's page reads the found address, makes it
the default address, and sets `autoConnect` only when an address was found.

**Why this shape.** The shared UI learns one small, optional ability; the
knowledge of workspaces and ports stays in the extension; the web and the
desktop shells are untouched.

### Steps

- [x] Read `project_profile.py` for the exact shape of both files, and the
  end-to-end harness for the temporary home.
- [x] `src/workspaceServer.ts` with unit tests: both files, neither, a port
  without a server, a malformed file.
- [x] The hand-over in `webviewHtml.ts`, with its unit tests.
- [x] `autoConnect` in `CrystalLatticeApp` and `useConnection`, with a test
  of the shared UI.
- [x] The page of the extension reads the address and connects.
- [x] One end-to-end test: a stub server for the workspace, `projects.json`
  in the temporary home, the panel opens connected.
- [x] The README of the extension; the notes of this task.

### Implementation decisions and open questions

- **Which identifies the server.** The port and a 200 from `/api/hello` or
  `/api/health`. No endpoint here names the workspace the server runs for;
  the management work's `service list --json` can add that later.
- **When it happens.** When the panel is created; not on every reveal, so a
  disconnect is respected (R4).

### Documentation

- `vscode/crystal-lattice-vscode/README.md`: the automatic connection, its
  two sources, and how to choose another server.
- `vscode/crystal-lattice-vscode/AGENTS.md`: where the lookup lives.
- `packages/frontend-web-ui/README.md`: the `autoConnect` prop.

### Task checklist

- [x] Lookup with unit tests
- [x] Hand-over with unit tests
- [x] `autoConnect` in the shared UI with a test
- [x] The page connects
- [x] End-to-end test passes
- [x] Documentation and notes

### Requirement verification

| Requirement | Evidence |
|---|---|
| R1 | The unit tests of the lookup: both files in order, neither, a port with nothing answering |
| R2 | The test of the shared UI (`autoConnect` connects on mount) and the end-to-end test (the panel opens connected) |
| R3 | The lookup tests (nothing found) and the end-to-end run without a server: the connection view, no error |
| R4 | The shared UI test: no second connection after a disconnect |
| R5 | The tests above; the documentation steps ticked |

## Implementation Notes

**What was built (2026-12-21).**

- `src/workspaceServer.ts`: `configuredPort` reads the workspace's
  `.crystal/profile.json`, then `~/.crystal/projects.json` (its `projects`,
  by the folder's resolved path and, when a link is in the way, its real
  path); `findWorkspaceServer` probes `http://127.0.0.1:<port>/api/hello`,
  then `/api/health` when that answers but is not 200. Every failure to read
  is "nothing".
- The page is composed after the lookup (`webviewHost.ts`): `webviewHtml.ts`
  writes the address into the page as one script with the nonce, before the
  page's own script; the built page is unchanged when nothing was found.
- The shared UI: `CrystalLatticeApp` has `autoConnectAddress`; `useConnection`
  connects once, the first time the address is given, through
  `connectAddress`; a ref keeps it to once (also under StrictMode's double
  effect). The VS Code page reads the address, makes it the default address,
  and passes it on.

**Evidence.**

| Check | Result |
|---|---|
| `test/unit/workspaceServer.test.ts` (new, real files and a real local server) | 8 pass |
| `test/unit/webviewHtml.test.ts` (+3) | 12 pass |
| shared UI `useConnection.test.tsx` (+3: connects once; nothing after a disconnect; nothing without an address) | 7 pass; the package: 134 |
| End to end, `connects by itself to the server that runs for the workspace` (a stub server on a free port, `.crystal/profile.json` in the harness's temporary workspace, no Connect pressed) | pass, 3.3 s |
| Whole end-to-end suite | 5 of 5 on the second run; on the first, the live-development-server test failed after 44 s, its known timing flake (seen before this change); it passes alone |

**Not done.** Confirming, through `crystal-lattice service list --json`, that
the server is the workspace's own service: the management work provides the
command; it is not needed for the mechanism, and is a candidate for later.
The packaged-VSIX run of the new test was not done.

## Completion Notes

**Outcome.** When a server runs for the workspace, the view opens connected
to it; otherwise the connection view, as before; nothing is started.

| Requirement | Evidence |
|---|---|
| R1 | The lookup's unit tests: the workspace file first, then the user-level file by the resolved path; a file that is not JSON; a port that is not one |
| R2 | The shared UI's test (connects, the first time the address is there); the end-to-end test |
| R3 | The lookup's tests (no port; a port with nothing answering); the shared UI's test without an address; the other end-to-end tests, which still open on the connection view |
| R4 | The shared UI's test: after a disconnect, nothing connects again |
| R5 | The table above; the README of the extension, its AGENTS.md, and the shared UI's README |

**For the user to see.** With a server started in a folder, opening the view
of that workspace in VS Code shows the sessions at once.

**Confirmed by the user (2026-12-21):** "it works well", after installing the
build and opening a folder with a server started by the worktree's command
line.
