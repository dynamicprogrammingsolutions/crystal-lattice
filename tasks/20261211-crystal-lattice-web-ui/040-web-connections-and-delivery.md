# Web connections and delivery

Make the Web app a complete client: bridge login for published users, direct
connections wherever browsers allow them, the command-line flag that serves
the app from the local server, and delivery of the published static bundle.

## Requirements checklist

- [ ] The published Web app supports bridge login: it discovers bridge
  authentication, signs in with OIDC authorization code and PKCE through the
  browser redirect flow, stores and refreshes credentials in the browser,
  shows account status, signs out, and lists and connects to the account's
  servers through the HTTP bridge transport.
- [ ] The bridge-login logic is a host-neutral shared core with host-injected
  credential storage, PKCE state storage, redirect handling, `fetch`, and
  clock, and the mobile application's behavior is unchanged.
- [ ] The Web app connects directly to servers wherever browser security rules
  allow it, the server accepts browser cross-origin requests under the
  approved CORS policy (Q4), and a combination the browser blocks is handled
  as approved (Q5). The server's part is delivered by
  `037-server-cross-origin-access.md` (2026-12-20); this task keeps what the
  browser does.
- [x] A command-line flag makes the local server serve the Web app from its
  own origin and open the browser, the page connects to that server by
  itself, and the Web app build ships inside the CLI/application distribution
  so the flag works from an installed CLI that has no Node toolchain.
- [ ] The published Web app is delivered through the approved delivery option
  (Q3), and its origin is a registered login redirect target.
- [ ] Each shell offers the connection types that suit it, and says which.
  The Web app on its subdomain connects through the bridge first, and offers
  another type only where it is both feasible and convenient, otherwise none.
  A page served by the server itself (`--web`) connects to that server by
  itself. The desktop app offers every connection type, from its app shell
  and not from its web view. The VS Code extension connects by itself to a
  server that runs for the workspace.

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

Depends On: `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`

Depends On (only for the Q9 requirement):
`tasks/20261211-crystal-lattice-web-ui/020-electron-shell.md`,
`tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md`

## Supporting details

### Bridge login today

- **Fact:** The client logic is application code in the mobile app:
  `mobile/crystal-lattice-control-rn/src/bridgeAuth/mobileBridgeAuth.ts`
  (`MobileBridgeAuthManager`: `accountStatus`, `loginProfile`, `logoutProfile`,
  `subscribe`; a Keychain credential store holding access token, refresh
  token, expiry, token endpoint, client ID, and issuer),
  `bridgeBrowser.ts` (`bridgeBrowser`, `createBridgePkce`), and
  `accountProfileSettings.ts` (`BridgeLoginProfile`).
- **Fact:** The SDK already provides bridge authentication discovery
  (`discoverBridgeAuthentication`, descriptor fields `authentication.mode`,
  `flows.authorization_code_pkce`, issuer, client ID, scopes, audience) and
  `HttpBridgeTransport`, which takes an access-token provider and sends
  `X-Crystal-Bridge-Access-Token` over `/bridge/v1/*` routes.
- **Fact:** The committed identity blueprint registers strict redirect URIs
  only: `http://localhost:1455/auth/callback`,
  `http://localhost:1457/auth/callback`, and
  `crystal-lattice://bridge-auth/callback`
  (`bridge-elixir/deploy/authentik/blueprints/crystal-bridge.yaml`). Access
  tokens are valid for ten minutes and refresh tokens for thirty days.
- **Fact (2026-12-13):** The bridge HTTP router already answers the CORS
  preflight for `/bridge/v1/*` with 204 and sends
  `access-control-allow-origin: *` with the bridge token headers allowed
  (`bridge-elixir/lib/bridge/http_router.ex`). The published app can call the
  versioned HTTP routes from its own origin without bridge changes; it uses
  headers, not cookies.
- **Fact:** Mobile uses the HTTP bridge mode for all bridge records by
  default; WebSocket and hybrid modes exist only behind a development
  preference, and there is no automatic fallback between them
  (`bridge-elixir/AGENTS.md` section 3.3). Its default bridge URL is
  `https://bridgedemo.crystallattice.dev`; the Web app needs its own
  configurable default.
- **Coordination risk:** In-progress bridge-login and branding work edits
  `server.py`, the Authentik blueprint, and bridge deployment documents. This
  subtask edits the same files: re-read them when it starts and expect to
  reconcile with `develop`.
- **Assumption (verify):** A browser public client exchanges the code at the
  issuer's token endpoint cross-origin, so the issuer must allow the Web
  app's origin there. Confirm the identity provider's CORS behavior during
  the spike.

### Server

- **Fact:** `server.py` creates the FastAPI application at module level and
  declares no root (`/`) route, so a static bundle can be served from `/`.
  It has no CORS middleware and serves no static files. The server is started
  with `uvicorn.run` in `server.py`.
- **Fact:** Opening the user's browser with `webbrowser.open` is already done
  by the terminal application (`__main__.py`, `terminal.py`).
- **Fact:** The repository already tracks one generated artifact inside the
  application package with a sync and check script
  (`default_config/TASKS_v7.md`, `scripts/sync_tasks_v7.py --check`), which is
  the precedent for shipping the built Web app with the CLI.
- **Assumption (verify):** The private-network preflight sends the request
  header `Access-Control-Request-Private-Network` and expects the response
  header `Access-Control-Allow-Private-Network: true`. Whether the server
  framework's CORS middleware emits that response header is unknown; a small
  custom middleware may be needed.

### Browser constraints

See the parent task: an HTTPS page cannot fetch a plain-HTTP address that is
not loopback; loopback is treated as secure; Chrome adds a Local Network
Access permission step and preflight for public-to-local requests; the
private-IP exemption claim is an unverified assumption.

### Delivery infrastructure

- **Fact:** Static sites are built and deployed on push to `main` by
  `.github/workflows/deploy-static-sites.yml` on the stacks in
  `deploy/aws-static-sites`.
- **Fact:** The bridge has a single-node remote Docker deployment under
  `bridge-elixir/deploy/remote-docker/` and AWS templates that would need to
  change if the bridge hosted or proxied the app.

## Execution plan

Status: Approved

**Answers of the user (2026-12-20):**

- `Q3`: the Web app is delivered from a separate subdomain of
  `crystallattice.dev`. Name confirmed by the user: `app.crystallattice.dev`.
  The origin is the registered login redirect target.
- `Q4`: configurable, so that local addresses and the subdomain can be
  allowed explicitly; `--web` configures it automatically. Delivered by
  `037`.
- `Q9`: approved and widened. The bridge and automatic discovery come to the
  shared Web app as well, and the available connection types are made
  configurable per shell.
- `Q5` stays for the spike.

Approved by the user on 2026-12-20, the day the plan was rechecked. What the
recheck found: the plan still matches its requirements; its first step
resolves `Q3`, `Q4`, `Q5`, and `Q9` with the results of the spike, as before.
Two facts changed since it was written, for whoever executes it: the Web
build is now five chunks rather than one file, so "ships inside the
distribution" means all of them; and the server's command line is being
changed in another worktree (`20261218-first-run-install-and-start`), which
the flag that serves the Web app must follow. The server's cross-origin part
is `037` now.

### Design

**Step 0, feasibility spike.** Serve a small test page from a real public
HTTPS origin (a temporary tunnel is enough) and record, per current Chrome,
Firefox, and Safari: `fetch` to `http://127.0.0.1:<port>` and to
`http://<LAN IP>:<port>`. Repeat from an `http://<LAN IP>` page (the
command-line flag case) and from a loopback development page. Record console
errors, permission prompts, and preflight headers. The result fixes the
direct-connection matrix in the portable specification's capability matrix and
the approved handling of blocked combinations (Q5).

**Shared bridge-login core.** Lift the logic from the mobile manager into a
framework-agnostic module in `packages/frontend-sdk` (recommended location:
the SDK already owns bridge authentication discovery and transports). The core
takes injected dependencies: credential store, PKCE and state storage,
`openAuthorizationUrl` plus `completeRedirect`, `fetch`, `now`, and the bridge
URL. It exposes account status, login, logout, a subscription, and an
access-token provider that fits `HttpBridgeTransport` and refreshes on
expiry. The mobile app keeps its current implementation in this delivery; its
adoption is a follow-up.

**Web implementation.** Redirect-based authorization code with PKCE: the
app stores verifier, state, and profile, navigates to the authorization URL,
and returns to an app route that validates state and exchanges the code.
Account status, login, and logout are presented in the connection view.
Credential storage in a browser is web storage; mitigations are a strict
content security policy with no third-party scripts, ten-minute access
tokens, and refresh-token rotation. This is inherent to a static single-page
app (N4) and needs acknowledgment.

**Server CORS.** Add an allowlist-based CORS configuration to the server:
exact origins for the published app and the Electron origin, loopback
development origins on any port, an option for private-network IP-literal
origins, and a response to the private-network preflight header. No
credential (cookie) mode is needed because the SDK authenticates with
headers. CORS does not protect the LAN API itself (non-browser clients ignore
it, and the API is unauthenticated on the LAN today); it stops a public site
from driving the user's browser against local servers. Tests use a real
server process and real HTTP requests with `Origin` headers.

**Command-line flag.** `--web` serves the packaged static bundle from `/` on
the server's own origin, prints the URL, and opens the browser; a companion
flag suppresses opening. The page is same-origin with its own server and,
being plain HTTP, can also reach LAN peers. The built bundle is tracked
inside the application package and refreshed by a script with a check mode
(recommended over building it in every CLI release matrix job).

**Delivery evaluation (Q3).** Compare three options on redirect-URI
registration, issuer CORS needs, release independence, and operational
effort: (a) the bridge serves the bundle; (b) a static sidecar behind the
bridge's proxy; (c) a separate static site on the CDN through the existing
static-site workflow. Recommendation: (c) for the first delivery, because it
reuses existing automation, releases independently, and keeps the build
origin-agnostic. The bridge already admits browser callers on its versioned
HTTP routes, so the one-time configuration is the app's redirect URI and, if
the issuer requires it, the app origin on the token endpoint. Write the
decision into the web UI specification.

**Electron and VS Code login (if Q9).** The shared core gets two more
credential stores: Electron secure storage through IPC, with the redirect
received through the already registered `crystal-lattice://` scheme; VS Code
`SecretStorage`, with the redirect received through the extension's URI
handler, whose redirect URI depends on the publisher identity chosen in Q6.

### Steps

- [ ] Run the feasibility spike and record the direct-connection matrix,
  including whether a browser can discover local servers, and how.
- [ ] Resolve Q5 with the recorded results; `Q3`, `Q4`, and `Q9` are answered
  (2026-12-20).
- [ ] Implement the shared bridge-login core with unit tests.
- [ ] Implement the Web redirect flow, account UI, and bridge connection in
  the Web app.
- [ ] Server cross-origin access: delivered by `037`; check the browser side
  against it.
- [x] Implement the `--web` flag, bundle shipping, and the refresh and check
  script, with tests.
- [ ] Present blocked direct connections as approved (Q5).
- [ ] Implement the Electron and VS Code credential stores and redirect
  handling.
- [ ] Make the connection types configurable per shell, as decided on
  2026-12-21; the shells' own modes belong to `038` and `039` once the user
  agrees to that structure.
- [ ] Set up delivery, a separate subdomain, for the chosen option and register the app origin as a
  redirect target.
- [ ] Run the gated bridge-auth integration suites with their gates enabled.
- [ ] Add the portable behavior to the portable specification; record how it
  applies to each shell, platform-specific requirements, state, and decision
  records in the web UI specification and its platform sections; update the
  server, bridge deployment, and package documentation.

### Implementation decisions and open questions

- **Q3, Q4, Q5, Q9 (from the parent):** decided with the spike results.
- **Browser credential storage (security, needs acknowledgment):** tokens live
  in web storage in a static app; mitigations as above.
- **Core location (confirm):** `packages/frontend-sdk` versus a separate
  package.
- **Bundle shipping (distribution, confirm):** tracked built assets with a
  check script versus building in the CLI release pipeline.
- **App origin naming (part of Q3):** the static site's domain or path.
- **Mobile adoption (exclusion):** the mobile app keeps its own bridge-login
  code in this delivery.

### Documentation

- Updated, portable: `docs/development/specifications/frontend-ui/`
  (connection and sign-in behavior, the per-host direct-connection matrix,
  and platform capability rows; no completion state).
- Updated, the web UI specification and its platform sections:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`
  (how the portable requirements apply to each shell and platform-specific
  requirements with completion state) and its decision records for the
  delivery option, the CORS policy, and blocked-connection handling.
- Updated: application documentation for the new command-line flags and CORS
  configuration (`application/python` README and docs).
- Updated: bridge deployment documentation for the app redirect URI and
  issuer token-endpoint CORS.
- Updated: `packages/frontend-sdk` developer documentation for the shared
  bridge-login core; `web/crystal-lattice-web/README.md`.

### Task checklist

- [ ] Spike recorded
- [ ] Q5 resolved (`Q3`, `Q4`, `Q9` answered on 2026-12-20)
- [ ] Shared bridge-login core implemented and unit-tested
- [ ] Web sign-in and bridge connection implemented
- [ ] Server cross-origin access delivered by `037`, and the browser side
  checked against it
- [x] `--web` flag, bundle shipping, and refresh script implemented and tested
- [ ] Blocked direct-connection handling implemented
- [ ] Bridge login in Electron and VS Code; discovery in the shared Web app;
  connection types configurable per shell
- [ ] Delivery set up and redirect target registered
- [ ] Gated bridge-auth suites run with gates enabled
- [ ] Portable and web UI specifications and documentation updated

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Bridge login on the published Web app | The gated bridge-auth integration suites run with their gates enabled, exercising the shared core against a real bridge and identity provider; a real-browser run of the redirect flow against the test bridge completes sign-in, lists servers, and opens a session (human-verified where the provider's login page needs a person) |
| Host-neutral core, mobile unchanged | Unit tests with injected fakes; mobile unit test suite and lint still pass without source changes |
| Direct connections and server CORS | Spike record per browser; server tests against a real server process with real preflight and request responses for allowed and denied origins; real-browser checks for each allowed combination |
| Command-line flag and bundle shipping | Application test starts the real server with the flag and fetches the app's index and referenced assets over HTTP; an installed CLI archive built from the tree serves the app without Node (manual check) |
| Delivery and redirect target | The published app loads from its origin, sign-in completes, and the redirect target is present in the identity configuration |
| Electron and VS Code login (if Q9) | Their end-to-end or manual core-loop checks extended with bridge login |

### Additional implementation verification

- Manual: the full direct-connection matrix on current Chrome, Firefox, and
  Safari, including the permission prompt from the published app to a
  loopback server.
- Manual: an installed CLI archive serves the Web app with the flag on a
  machine without Node.

## Implementation Notes

**The feasibility spike, first results (2026-12-21, this machine: macOS,
Chrome 159.0.8154.113, Electron 45).**

*Direct connections.*

| Page at | Server at | Result | Evidence |
|---|---|---|---|
| `http://127.0.0.1:5173` (loopback) | `127.0.0.1:9000` (loopback) | works | the user, from Chrome: connect, list, create a session (2026-12-21); needs the server's cross-origin access (`037`), including the private-network answer |
| `http://localhost:5173` | `127.0.0.1:9000` | works | the same, by the earlier runs through the dev server and by hand |
| a LAN address over `http` (insecure context) | a local server | expected to work once its origin is admitted; **not exercised** | the page uses no ability that only a secure context has (no `crypto.subtle`, `randomUUID`, clipboard, service worker in the SDK or the shared UI) |
| `https://app.crystallattice.dev` (public) | a local server | needs, besides the above, Chrome's Local Network Access permission, a prompt the user answers once; **not exercisable here** | Chrome 142+ gates requests from a public page to a local address; the server's private-network answer is in place (`037`) |

*Automatic discovery of local servers from the page: **not feasible with
standard browser abilities on this machine.***

- Chrome's discovery interface is absent: `typeof DNSServiceDiscovery` is
  `undefined` in Chrome 159 on a loopback page (it is behind a flag or an
  origin trial).
- Multicast DNS through a public resolver does not see local services: with
  a service `cl-spike._http._tcp.local` advertised by `dns-sd` on this
  machine, `https://dns.google/resolve?name=cl-spike._http._tcp.local&type=PTR`
  answered `Status: 3` (no such name). It would also send the names of local
  services to a third party.
- A page can call a server by its host name (`http://<host>.local:<port>`)
  only once it knows the name; nothing standard tells it the name.

What remains for discovery in the Web app: through the bridge (the bridge
connection type, already in scope), or a link the server prints (the page
taking the server's address from its own URL, or `--web` opening the page
from the server's own origin, which needs no discovery and no cross-origin
access). Scanning the network for servers from the page was not tried and
is not recommended: slow, unreliable, and it looks like an attack.

**Checkpoint for the user (2026-12-21):** the widened `Q9` assumed automatic
discovery in the shared Web app. The spike says a plain page cannot do it
here. The rest of the task does not depend on it and can go on.

**Decisions of the user on the checkpoint (2026-12-21).**

- The Web app on the subdomain: the bridge is the first connection type. The
  others only where feasible and convenient; otherwise off.
- `--web`: the page connects to the server that serves it, by itself.
- The desktop app: every connection type works well, from the app shell, not
  from the web view.
- VS Code: connects by itself when a server runs for the workspace. The
  management work (`20261218-first-run-install-and-start`, read only) holds
  the two facts for it:
  - **Finding the runtime** (its `APP-105`): an explicit setting, then the
    runtime the application installed, then `crystal-lattice` on `PATH`, then
    known default locations. A runtime the application installs lives at a
    stable per-user location with a `current` link; the exact paths are in
    that worktree's code. `crystal-lattice version --json` prints the package
    name, the CLI version, the `agent-core` version, and the runtime layout.
  - **A workspace's server** (its service work, `SVC-001` to `SVC-013`):
    `crystal-lattice service list|status --json`; a definition under
    `~/.crystal/services/<name>/definition.json` holds the project directory,
    the resolved port, and the command wrapper; a running service writes
    `run.json`; the server answers `GET /api/health`. The port also comes
    from the workspace's `.crystal/profile.json` or `~/.crystal/projects.json`
    (its `SVC-001`). There is no command that prints a workspace's URL as
    such; it is derived from these.

**Proposals of the agent, awaiting the user (2026-12-21).**

1. On the subdomain, a direct connection is feasible only to a server on the
   *same machine* as the browser: an `https` page may call `http://localhost`
   and `http://127.0.0.1`, but the browser blocks `http://` to a private
   network address as mixed content. Recommended: off for now, the bridge
   only; `--web` covers the same-machine case better (same origin, nothing to
   configure).
2. VS Code: read the workspace's configured port, confirm it with
   `/api/health`, connect; `service list --json` confirms it is the
   workspace's service. When no server runs, today's connection view, and
   nothing is started.
3. The desktop shell needs an implementation of multicast DNS in its main
   process: a new dependency of the desktop app, exposed to the page through
   the platform adapters.
4. The structure: two new subtasks, `038` for the connection modes of the
   desktop shell and `039` for the automatic connection of VS Code; `040`
   keeps the sign-in core, the Web flow, `--web`, and delivery.

**The user agreed to all four (2026-12-21):** the direct connection on the
subdomain is off; `038` and `039` are created; `039` is started first.
### 2026-12-23: the `--web` flag, the shipped bundle, and the refresh script

**What was built.**

- `application/python/agent_terminal_app/webapp.py`: reads the tracked
  bundle, puts a marker first in the head of the start page
  (`window.__CRYSTAL_LATTICE_SERVED_BY_SERVER__ = true`), and adds one route
  after the API's. The start page is never cached; a built file, whose name
  carries a hash of its content, may be cached for a year. A path below an API
  prefix gets the API's own not-found answer, never the page; a missing file
  is not found; any other path is the page. It also holds the launch plan
  (`--web` gives the address a browser on the machine can open) and the
  waiting thread that opens the browser once the server answers.
- `server.py`: `enable_web()`, beside `enable_cors`.
- `__main__.py`: `--web` (implies the server; with `--console` both run) and
  `--no-open`; `_start_web_app`, called at the two places the server starts;
  the printed line `[crystal-lattice] Web app: <address>`.
- `web/crystal-lattice-web/src/selfConnection.ts`: the page reads the mark and
  takes its own address as the one to connect to; unit-tested (the shell's
  first test setup: `npm run web:test`).
- `application/python/agent_terminal_app/web/`: the built bundle, tracked, 27
  files, 1.5 MB. `scripts/web-bundle.mjs` builds the Web app and mirrors it;
  `npm run web:bundle` refreshes, `npm run web:bundle:check` builds and fails
  when the copy differs (the build is reproducible). It is package data, so a
  wheel carries it, and the runtime package builder copies it with the tree.
- The builder of the runtime package now demands the start page of the bundle
  (`verify_package_tree`), so a package cannot ship without it.
- Documents: the application README ("Serve the Web app"), the quickstart,
  the package guidance, the Web shell's README, the root README and agent
  guidelines, the web UI specification (row `WUI-103`, and the shell
  composition of the technical specification).

**Same origin, so no cross-origin setting.** A page the server serves calls
it under its own origin, which a browser does not treat as cross-origin; the
answer to `Q4` ("`--web` configures it automatically") needs nothing to be
configured. `cors.trusted_origins`, written for that on 2026-12-20, stays
what it is and its docstring now says so.

**Evidence.**

| Check | Result |
| --- | --- |
| `tests/test_server_web_app.py`, fast | 27 passed: the serving rules on a small bundle, the real application, the flags, the browser opening, the shipped bundle, and the command line's wiring with the browser call replaced |
| `tests/test_server_web_app.py`, integration | 3 passed: the shipped bundle is what the build produces; a wheel of a clean copy carries all 27 files; a real server started with `--web --no-open` serves the start page with the marker, every file it references, the health endpoint, and the API's own not-found answer |
| The real page | headless Chrome 159, temporary profile: the page read the mark, reported Connected to its own server, and sent its three API requests to its own origin only; no console error |
| The runtime package | `test_python_runtime_package_builder.py`: 16 default, 1 integration, passed; the staged package contains the bundle |
| The command line | `test_cli_e2e.py`, 13 integration tests, passed with the corrected launcher |
| The cross-origin tests | 26 fast and 1 integration, passed |
| Web shell | 5 unit tests, type check, lint, format |
| Shared UI; documentation site | 134 tests; build with the same 14 warnings as before, 19 tests |

**Found and fixed on the way.**

1. **The started-server tests ran the application under the wrong
   environment.** The launcher started the server with the bare word
   `python`, which on this machine is the main checkout's environment
   (Starlette 0.50), while the code came from this worktree (Starlette 1.10).
   That is why the cross-origin started-server test answered 500 on every
   request since 2026-12-20: `CORSMiddleware` there knows no
   `allow_private_network`. The launcher now uses `sys.executable`. A change
   to a shared test harness outside the planned places; all 13 command-line
   integration tests pass with it.
2. **The command line no longer loaded without the server's dependencies**,
   a regression of the cross-origin work: its helper imported FastAPI at the
   command line's start, so a packaged tool could not answer
   `--runtime-layout-json` before its dependencies were installed. Found by
   the package builder's integration test. Both helpers now load FastAPI when
   they are used, and a test loads the command line with FastAPI blocked.
3. A wheel built in the source folder omitted the new data files, because of
   the metadata an editable install leaves there. That is a local artifact;
   the test builds from a clean copy, as a release does.
4. The path a route receives has no leading slash, so the rule for the API
   prefixes did not match at first. Caught by the tests before anything was
   served.

**Not run.** An installed archive of the tool on a machine without Node
(the wheel and the staged runtime package are proven instead); and `--web`
opening a real browser, which the tests deliberately do not do on the machine
that runs them: the wiring is tested with the browser call replaced, and the
real opening is left for your own try.

**For the merge with the other worktree's command line.** Four small things
to carry: the two options, `_start_web_app`, its two calls, and `enable_web`.
The rest lives in `webapp.py`.

## What the other work holds for this task (2026-12-21, read only)

**The sign-in platform** (`tasks/20260821-modular-bridge-access-platform`, in
the worktree `20261213-bridge-sign-in`; ten commits beyond `develop` and 46
uncommitted paths, so it is in motion there). A large task, 4 of 40
requirements closed. What bears on the sign-in core here:

- The hosted identity provider is Authentik; the OIDC issuer is
  `https://authdemo.crystallattice.dev/application/o/crystal-bridge/`. Access
  tokens live 10 minutes, refresh tokens 30 days.
- The bridge's home, accounts, and portal are `bridgedemo.crystallattice.dev`
  (the portal under `/portal`); the transport under `/bridge/v1/` and `/ws/`.
  Its newest step is a unified bridge and account portal (subtask `185`).
- The SDK keeps the transport contracts (`packages/frontend-sdk`), and
  `plugins/bridge-auth-app` handles the bridge token on the server side; both
  have changes on that branch.
- The bridge environment is being moved: `internal/tasks` lists a bridge
  server migration and a portal cutover dated 2026-12-20 and 2026-12-21.

**Consequence.** The sign-in core of this task must follow the contracts that
platform settles. Recommended sequence inside `040`: the `--web` flag, the
page connecting to itself, and the bundle shipping first, since they depend on
none of it; the sign-in core once that branch has landed and the cutover is
done. The redirect target of the Web app (`https://app.crystallattice.dev/…`)
is registered in Authentik by the operator.

**Delivering on the subdomain** (`internal/OPERATIONS.md`, the private
operations repository under `internal/` of the main checkout): the three
domains point to a gateway where Nginx terminates TLS; DNS is Route 53. A new
subdomain means a record there, a certificate at the gateway, and a place
that serves the static build; deployments of the bridge are documented in
`internal/deployments/bridge`. All of it is the operator's, outside this
repository.
