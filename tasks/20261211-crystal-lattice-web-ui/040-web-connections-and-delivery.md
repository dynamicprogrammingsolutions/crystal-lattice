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
- [x] The bridge-login logic is a host-neutral shared core with host-injected
  credential storage, PKCE state storage, redirect handling, `fetch`, and
  clock, and the mobile application's behavior is unchanged.
- [x] The Web app connects directly to servers wherever browser security rules
  allow it, the server accepts browser cross-origin requests under the
  approved CORS policy (Q4), and a combination the browser blocks is handled
  as approved (Q5). The server's part is delivered by
  `037-server-cross-origin-access.md` (2026-12-20); this task keeps what the
  browser does.
- [x] A command-line flag makes the local server serve the Web app from its
  own origin and open the browser, the page connects to that server by
  itself, and the Web app build ships inside the CLI/application distribution
  so the flag works from an installed CLI that has no Node toolchain.
- [x] The published Web app is delivered through the approved delivery option
  (Q3), and its origin is a registered login redirect target. (2026-12-29:
  `https://app.crystallattice.dev`, deployed by the workflow from `main`, run
  52616680900; `https://app.crystallattice.dev/sign-in` accepted by the hosted
  provider, an address not registered refused.)
- [x] Each shell offers the connection types that suit it, and says which.
  Web: by its build (2026-12-25); Electron: when its build or environment
  names a bridge (`WUI-016`); VS Code: when its setting
  `crystalLattice.bridgeUrl` names one (`WUI-047`, 2026-12-26). Each says
  which in its Connection tab.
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

### Amendment of 2026-12-23: a local sign-in environment, and the proof page

Approved by the user on 2026-12-23. It comes before the shared sign-in core.

**The aim.** "The user should be able to log in and see their servers", on
the developer's own machine, through the real flow: the real identity provider
with its login page, real redirects, real token lifetimes, the real bridge,
and a real server registered under the account. No domain: everything is on
`localhost` with a port, and every address is a setting.

**What the local setup showed on 2026-12-23** (read-only requests to the demo
deployment, and the bridge's own code):

- The bridge fetches the provider's published settings at the issuer's own
  address, insists they name the same issuer, and takes the signing keys from
  an address inside them. Inside a container `localhost` is the container
  itself. **So the bridge runs on the host**, where `localhost:9000` is the
  provider; the provider and its database run in Docker. The SDK's
  `integration:bridge:auth` launches the bridge the same way.
- The provider stack exists: `bridge-elixir/deploy/authentik/compose.yml`
  (PostgreSQL, the provider's server and worker, the bridge), with blueprints
  for the application, the public client, the login flow, ten-minute access
  tokens, and thirty-day refresh tokens. Passwords, ports, issuer, client,
  and audience are variables.
- Registered redirect targets: `http://localhost:1455/auth/callback` and
  `http://localhost:1457/auth/callback` (the tool's login), and
  `crystal-lattice://bridge-auth/callback` (the mobile app). The Web app's is
  missing.
- The bridge's versioned HTTP routes answer a page from any origin, the token
  travelling in a header; the provider's token endpoint answered the preflight
  for the app's origin and for local origins.
- The bridge consults no account portal for a token, in this worktree and in
  the sign-in branch; the portal is not needed for this flow.
- The platform has a browser helper, `deploy/tests/authentik_browser.py`
  (Playwright), that types credentials into the real login page.

**Steps**

- [x] L1. The Web app's redirect target in the blueprint:
  `http://localhost:5173/sign-in/callback`, strict like the others.
- [x] L2. One start script and a stop script for the environment, under
  `bridge-elixir/deploy/tests/`: an environment file with throwaway values
  (database password, secret key, bootstrap administrator, issuer
  `http://localhost:9000/application/o/crystal-bridge/`); the provider
  services up under their own Compose project name, never touching other
  containers; wait for health and for the blueprints; the bridge on the host
  at `localhost:4000`; a test user; the addresses printed.
- [x] L3. A server to see: the tool started with
  `--enable-bridge --bridge-url ws://localhost:4000/ws/websocket`, and its
  login completed without opening a browser on the machine that runs it.
- [x] L4. The proof page: a throwaway page outside the product code that runs
  the flow with the mobile app's PKCE logic and the SDK's transports
  (discovery, the request, the return, the exchange, the servers, a
  connection). In a browser and in a headless one with the helper.
- [x] L5. The automated suite of the product flow, with the `docker` marker,
  in the SDK's bridge suites; its command in their README.
- [x] L6a. The documents of the environment (2026-12-23): a section in
  `bridge-elixir/docs/development/testing.md` with the commands; a row and a
  section in the bridge connectivity testing strategy
  (`docs/development/specifications/bridge-connectivity/testing-strategy.md`),
  which records the decisive evidence for sign-in from a page; a "Sign-in"
  passage under the technical specification's "Verification boundaries" that
  says the application's own sign-in is not implemented yet.
- [x] L6b. The suite's row in the SDK integration README, with L5.
  (Corrected on 2026-12-23: a testing-strategy specification does exist, for
  bridge connectivity; the environment belongs in it.)

**Evidence for the requirement.** The suite of L5, run with the `docker`
marker on: redirect to the provider, return with the code and the state,
account shown, the registered server listed, a session opened through the
bridge. Until it exists, the record of L4.

**What stays open.** The exact production origin and the hosted provider are
not exercised here: they are checked at delivery. The local stack runs this
worktree's bridge; the hosted demo runs the sign-in branch's.

### Steps

- [x] Run the feasibility spike and record the direct-connection matrix,
  including whether a browser can discover local servers, and how.
- [x] Resolve Q5 with the recorded results; `Q3`, `Q4`, and `Q9` are answered
  (2026-12-20).
- [x] Implement the shared bridge-login core with unit tests.
- [x] Implement the Web redirect flow, account UI, and bridge connection in
  the Web app.
- [x] Server cross-origin access: delivered by `037`; check the browser side
  against it.
- [x] Implement the `--web` flag, bundle shipping, and the refresh and check
  script, with tests.
- [x] Present blocked direct connections as approved (Q5).
- [x] Implement the Electron and VS Code credential stores and redirect
  handling. Electron: done 2026-12-26, proven in the application on the
  local environment. VS Code: done 2026-12-26, proven in unit tests with
  the return given as the editor gives it; the operating system's dispatch
  of the return waits on a sign-in by hand.
- [x] Make the connection types configurable per shell, as decided on
  2026-12-21; the shells' own modes belong to `038` and `039` once the user
  agrees to that structure.
- [ ] Set up delivery, a separate subdomain, for the chosen option and register the app origin as a
  redirect target.
- [ ] Run the gated bridge-auth integration suites with their gates enabled.
  Done on 2026-12-25 for the three that run on this machine (bridge, auth,
  CLI); the hosted and remote ones wait on the user's word.
- [x] Add the portable behavior to the portable specification; record how it
  applies to each shell, platform-specific requirements, state, and decision
  records in the web UI specification and its platform sections; update the
  server, bridge deployment, and package documentation.

### Implementation decisions and open questions

- **Q3, Q4, Q5, Q9 (from the parent):** decided with the spike results.
- **Core location (decided by the user, 2026-12-23, on the recommendation):**
  `packages/frontend-sdk`.
- **Browser credential storage (acknowledged by the user, 2026-12-23):** tokens
  live in the browser's local storage in a static app; a strict content policy
  with no third-party scripts, ten-minute access tokens, and refresh-token
  rotation.
- **What stays in each shell (confirmed by the user, 2026-12-23):** the core
  is host-neutral and takes its platform parts injected; where the
  authorization address opens, what receives the redirect, and where the
  tokens are kept remain the shell's.

  | Shell | Opens the sign-in page in | Receives the return in | Keeps the tokens in |
  | --- | --- | --- | --- |
  | Web | the browser itself, which navigates | the application's own route, `/sign-in` since 2026-12-25; `/sign-in/callback` before | the browser's local storage |
  | Electron | the default browser, from the main process | a receiver of the main process: a loopback port, or the registered custom scheme; `038` decides which | the operating system's protected storage, through the main process |
  | VS Code | the editor's external-link API, from the extension host | the extension's URI handler, whose address depends on the publisher (`050`) | the extension host's secret storage |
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
- New sections, for the local sign-in environment (amendment of 2026-12-23):
  `bridge-elixir/docs/development/testing.md`, the "Verification boundaries"
  of the web UI technical specification, and the SDK's integration README.

### Task checklist

- [x] Local sign-in environment, the proof page, and its suite (amendment of 2026-12-23)
- [x] Spike recorded
- [x] Q5 resolved (`Q3`, `Q4`, `Q9` answered on 2026-12-20)
- [x] Shared bridge-login core implemented and unit-tested
- [x] Web sign-in and bridge connection implemented
- [x] Server cross-origin access delivered by `037`, and the browser side
  checked against it
- [x] `--web` flag, bundle shipping, and refresh script implemented and tested
- [x] Blocked direct-connection handling implemented
- [x] Bridge login in Electron and VS Code; discovery in the shared Web app
  (not feasible in a plain page: by the user's decision of 2026-12-25,
  "others only where feasible", nothing is built for it); connection types
  configurable per shell
- [x] Delivery set up and redirect target registered (2026-12-29)
- [ ] Gated bridge-auth suites run with gates enabled
- [x] Portable and web UI specifications and documentation updated

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Bridge login on the published Web app | The gated bridge-auth integration suites run with their gates enabled, exercising the shared core against a real bridge and identity provider; a real-browser run of the redirect flow against the test bridge completes sign-in, lists servers, and opens a session (human-verified where the provider's login page needs a person) |
| Host-neutral core, mobile unchanged | Unit tests with injected fakes; mobile unit test suite and lint still pass without source changes |
| Direct connections and server CORS | Spike record per browser; server tests against a real server process with real preflight and request responses for allowed and denied origins; real-browser checks for each allowed combination; `Q5`, 2026-12-25: [the causes in words](../../packages/frontend-web-ui/src/app/connection/connectionFailure.test.ts), through the app, and in a browser on the development page, three addresses and two ways forward (`WUI-015`). Not exercised here: Firefox and Safari, and the permission prompt of a public page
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
### 2026-12-23: the Web app's own sign-in and bridge connection: the design

**What a shell tells the shared UI** (`PlatformAdapters`, two new optional
members):

- `connectionTypes`: which types the shell offers, `direct`, `bridge`, or
  both. The view shows only what is offered and says how the app connects.
  The published app offers the bridge; the page the command serves offers
  both, as does the development page.
- `bridge`: the bridge's address and the shared sign-in core with the shell's
  own stores and redirect handler. Absent where a shell offers no bridge.

**The account** (`app/connection/bridgeAccount.ts`, no `window`): one object
over the core with a state that views subscribe to: the status, the account's
name, its servers, whether it is busy, and the last error. It signs in (the
request is built and opened; the page navigates away), finishes a return,
signs out, lists the servers, and authorizes one, giving the pairing token.

**The connection** (`useConnection`): a new `connectBridge(server)` beside
`connectAddress`. It authorizes the server through the account, builds a
backend over the bridge's HTTP transport with the account's token provider
(so the token is refreshed as it expires), validates it like a direct one,
and activates it. A bridge connection is saved as the SDK's record of its
kind, under `bridge-<server id>`; the saved list keeps showing direct ones.

**The return.** The Web shell reads its own address when it loads: on
`/sign-in/callback` it removes the code from the address bar at once and hands
the returned address to the app, which finishes the sign-in once and shows the
outcome in the account section.

**The browser's parts** (`platform/webBridge.ts`): the credential store on
`localStorage`, the attempt store on `sessionStorage`, the redirect handler
that navigates, and the default backend over the bridge.

**The content policy of the published build**: a `meta` policy in the built
`index.html`: scripts and frames from the app's own origin only, no objects,
connections to any `https` address (the bridge and the provider are the
user's to configure) and to loopback. The development page has none, because
its live reload needs more. The served bundle is checked to carry it.

**For the delivery, later**: the static site must answer `/sign-in` (one
level deep since 2026-12-25) with the app's page.

### 2026-12-25: the suite of the whole path, built; its first run found a defect

**The suite (L5).** `bridge-elixir/deploy/tests/local_sign_in_suite.py`,
one command, `npm run integration:bridge:web-sign-in` in
`packages/frontend-sdk` (its row in the integration README is L6b). It
starts the environment, a server of the account, builds the Web app for the
environment's bridge and serves the build statically on the address the
provider returns to, as a published app is served; runs the flow of the
proof script (now a callable core, `drive`); and stops everything it
started, whatever happened. It starts nothing where something else listens,
and removes only its own. The suites of the SDK gate by command, not by a
pytest marker; the plan's "`docker` marker" is that command, which needs
Docker.

**The first run failed on a real defect, not on the harness.** Everything
came up; the page opened the provider's sign-in; the provider came back to
`/sign-in/callback` with the code and the state. There the page was blank:
`Failed to load module script … MIME type "text/html"`.

**Why.** The built page addresses its assets relatively (`base: './'`), so
that it can be served from any path (`WUI-101`). On a return two levels
deep, `./assets/…` resolves to `/sign-in/assets/…`; a static host has no
such file and answers with the page itself, which is not a script. The
development page never showed it: its assets are addressed absolutely. Seen
on the built page served statically:

| The path | The app |
| --- | --- |
| `/` | mounts |
| `/sign-in`, one level deep | mounts |
| `/sign-in/callback`, two levels deep | blank |
| `/some/deeper/place` | blank |

So a published app would come back from the provider to a blank page. The
proof on the development page could not see it.

**Checkpoint for the user (2026-12-25): the return route.** `/sign-in/callback`
is an approved, registered return address (the blueprint's L1; the plan's
design; `WUI-012`). To change it is the user's. The ways out:

1. *Recommended: a return route one level deep, `/sign-in`.* Works with the
   relative base on any static host that serves the page for unknown paths.
   Changes the registered address in the blueprint, and later in the hosted
   provider; `SIGN_IN_RETURN_PATH`; `WUI-012`; the documents. Nothing else
   moves.
2. *The root as the return address.* Works the same way; the code lands on
   the page's root, and there is no route of its own.
3. *Keep `/sign-in/callback`; the host answers it with a redirect* to the
   root with the query kept (a rule of the static host, and of the `--web`
   server). The registered address stays; two more moving parts, and the
   page must then take a return on the root too.
4. *Root-relative assets in the build.* Fixes this and loses `WUI-101`, the
   serving from any path.

**Decided by the user on 2026-12-25: the first.** The return route is
`/sign-in`.

**Evidence so far.** The suite's first run: the environment, the server, the
build, and the static page all came up and went down cleanly; steps 1 to 3
of the flow held; step 4 did not, for the reason above.

### 2026-12-25: the return route is `/sign-in`, and the suite is green

**The decision, carried out.** The return route is `SIGN_IN_RETURN_PATH =
'/sign-in'`: one constant in the shared UI; the blueprint's registered
target; the environment's summary; the older proof page's path; two tests
that assert the route; the documents; `WUI-012`. A visit of the route with
nothing in the query is no return, so a person who opens it by hand is not
told that a sign-in is missing; a refusal of the provider, which carries an
`error`, is a return, so that it is shown. The shipped bundle is rebuilt.

**What the three runs of the suite taught, each fixed where it belongs.**

1. *The built page was blank on the return*: the route, two levels deep
   (above). Fixed by the user's decision.
2. *The suite's own wait asked the page to evaluate a string*, which the
   built page's content policy forbids. The policy is right; the wait now
   stays on the browser's side.
3. *The server answered 400 to the session*: the test server had no agent,
   by design the smallest configuration there was. It has one now, on the
   echo provider that ships with the core for tests, so that a session can
   be created from the page.

**Evidence (L5, L6b).**

| Check | Result |
| --- | --- |
| `npm run integration:bridge:web-sign-in`, the built page served statically, a fresh browser | Passed, ten steps: signed out; the provider's sign-in; back to `/sign-in`; the sign-in finished, one credential kept, nothing under way, the address bar clean; 1 server listed; connected through the bridge; its sessions read; **a session created from the page through the bridge**; still signed in after a reload |
| The same, a second time from nothing | Passed, the ten steps; the server listed the session of the run before, then one more: the write persisted |
| The older proof page on the changed route (`/sign-in`) | Passed: the bridge listed the server, and a request to it through the bridge came back |
| The Web shell | 18 passed; types, lint, format clean |
| The shared UI | 170 passed; types, lint, format clean |
| The application's tests of the shipped page | 28 passed; the bundle current |
| The bridge's preflight and the write | the write passed in a browser: the suite's step 9 |

The suites of the SDK gate by command, not by a pytest marker; the plan's
"`docker` marker" is that command, which needs Docker. The command and its
requirements are a row of the SDK's integration README.

**Still open in `040`.** The Electron and VS Code stores and receivers; the
delivery on `app.crystallattice.dev`, whose static site must answer
`/sign-in` with the page, with the hosted bridge on the version that admits
the idempotency header; the requirement "the published Web app supports
bridge login" waits for that delivery.

### 2026-12-25, evening: the user's own try, and what it caught

**The try.** At the user's request the environment was brought up for a try
by hand: the provider and the bridge, a server of the test account, and the
built page served statically on `http://localhost:5173`, with the test
account's credentials.

**What went wrong, and whose it was.** "Sign in" said "The bridge could not
be reached." The page served was the production build, pointing at the
demonstration bridge and the hosted provider, which refuses the page's
origin. Two causes, both mine:

- The bundle check (`web:bundle:check`) rebuilds the Web app's `dist/`
  without the local bridge; the page was served from that folder.
- My look before serving searched that build for `localhost:4000`, a string
  the production build holds anyway as an unused development constant: a
  check that could not fail.

The suite itself builds for the environment's bridge, so it never had the
fault; only a build served by hand did.

**What was done.**

- The page was rebuilt for the environment's bridge, and "Sign in" was seen
  in a browser to reach the local provider's login page, with every request
  on this machine.
- *The page's words are true to the step*: a request to the provider that
  never arrives is "The sign-in provider could not be reached."; one to the
  bridge, "The bridge could not be reached." Two tests.
- *A guard*: the flow script records every address the page talks to, and
  fails when one is not this machine. The rule is a function of the
  environment module, `foreign_hosts`, with a test that names the hosted
  demo.

**Evidence.**

| Check | Result |
| --- | --- |
| The shared UI | 172 passed; types and lint clean |
| The guard's test (`bridge-elixir/deploy/tests/test_local_sign_in_scripts.py`) | 3 passed |
| "Sign in" on the rebuilt page, in a browser | The local provider's login page; requests to `localhost` alone; no failure |

**Lesson kept.** The suite's row of the README and the bridge testing guide
say that the suite builds the page. A build served by hand must be built
for the environment's bridge (`local_sign_in_suite.build_web_app`), and the
flow script now refuses one that was not.

### 2026-12-29: the delivery

**On the user's "You can proceed now".** In this order:

1. **The stack.** Change set `web-app-site-20261226-b` executed on
   `crystal-lattice-static-sites-prod`: `UPDATE_COMPLETE` in seven minutes
   (20:53 to 21:00 UTC). Seven resources added: the application's bucket,
   its policy, its access control, its certificate, its distribution, and
   its two records. Nothing of the two sites that were there changed.
2. **The workflow's role and variables.** The role
   `CrystalLatticeStaticSitesGitHubDeployRoleProd` now reaches the
   application's bucket and may invalidate its distribution (three now). A
   slip of this branch's was found here and fixed (`85dd46bd4`): the role
   script looked the bucket up under a name the stack does not print, so
   its first run changed nothing. The repository variables `APP_BUCKET`,
   `APP_CLOUDFRONT_DISTRIBUTION_ID`, and
   `WEB_APP_BRIDGE_URL=https://bridgedemo.crystallattice.dev` are set; the
   others were re-set to the values they had.
3. **The hosted bridge**, by `npm run deploy:bridge -- --sha 13b2b5a7f`:
   built on the application server, the container replaced, healthy; three
   servers registered again. Its preflight from the application's origin
   admits `idempotency-key` now, and did not before.
4. **The hosted blueprints**, by `npm run deploy:authentik -- --sha
   13b2b5a7f`: verified; the provider forwards an authorization request
   with `redirect_uri=https://app.crystallattice.dev/sign-in` to its
   sign-in flow, and refuses `https://app.crystallattice.dev/not-registered`
   with "Redirect URI Error". **Not done first, as the operations record
   prescribes:** no backup before the Authentik update, no memory check
   before the bridge build. Both succeeded; `deployments/bridge/health.sh
   public` passes. It is recorded so in `internal/`.
5. **The publication.** The workflow run on `main` by hand (run
   52616680900, head `fc81af1a1`, the tip then): the site, the
   documentation, staging, and `Build and Deploy Web App` all succeeded;
   the application's build ran on a fresh checkout in the pipeline, which is
   the proof of the fix earlier this day.
6. **Checked as a visitor gets it.** `/` and `/sign-in` answer 200 with
   `text/html`; the script `text/javascript; charset=utf-8`, the style
   sheet, a font `font/woff2`; the security headers of the stack. In a real
   browser: the app shows "Not connected", the account "Not signed in", and
   **Sign in**; `/sign-in` is the app; **Sign in** opens
   `authdemo.crystallattice.dev` with `redirect_uri` the app's, a state and
   a PKCE challenge, client `crystal-bridge-public`; the provider's page
   shows username or email, password, Apple, and Google. No console error.
7. **The operational record** in `internal/`: `b2dca8f` (the user's two
   notes) and `b0b6f22` (this delivery); nothing pushed by this work.

**Left for the user:** the sign-in with a real account (checkpoint 6). The
requirement "The published Web app supports bridge login" stays open until
then: a machine went as far as an account allows. The gated bridge-auth
suite against the hosted bridge (`integration:bridge:hosted-auth`) was not
run: it needs private tokens of a real account.

**Not needed after all.** The command by hand (`sync-app.sh`): the release
pattern deploys the site from `main` without an approval, and the workflow
did it.

### 2026-12-29: the later commits on develop, and a defect of this task found by them

**Asked by the user:** to check the later commits on `develop` that concern
releases and deployments, and what they change here. Read, then one defect
of this task's own fixed and landed.

**The defect.** The first run of the static-sites workflow on `main` with
this branch's change (run 52606444453, started by another's push) failed at
"Build Web App", and with it the production deployment of the site and the
documentation. The cause is older than the workflow: two directories of
this task's sources sat under names the repository ignores, `build/` and
`parts/`, so git never held them. `web/crystal-lattice-web/build/` (the
page's content security policy and its test) and
`packages/frontend-web-ui/src/markdown/parts/` (four files of the Markdown
renderer, which the package's index, its renderer, and its tests import) were
on this machine only. From a fresh checkout the shared UI package, the web
app, and the shells built on them could not be built on `develop` or `main`
since the merge of 2026-12-26. No local check could see it, and the public
CI tests the SDK, the React bindings, and the RN components, not the UI
package.

**The fix** (`4bbbc1cdc`, `13b2b5a7f`, the merge `29dcf4edf` of the 46 new
commits). The directories are `web/crystal-lattice-web/plugins/` and
`packages/frontend-web-ui/src/markdown/elements/`, and are committed; the
lines that named them follow. The application is built and deployed by a
job of its own, `Build and Deploy Web App`, which runs once the repository
variable `APP_BUCKET` is set; the site's job is as it was. The workflow
validator admits the job (`scripts/check_github_actions_security.py`). The
shipped bundle is built anew. **Proven from a checkout that never saw this
machine** (a detached worktree, `npm ci`, nothing else): SDK 531, the UI
package 176, the web app 18 and its build, Electron 18, VS Code 106, the
types of the four; the SDK's type errors in test files as before. The
deployment-command and task-file tests: 33. Landed on `develop` and on
`main`, both at `13b2b5a7f`. The workflow's next run on `main` (head
`13b2b5a7f`) succeeded: the site and the documentation deployed, staging
deployed, the application's job skipped. Public CI is green on both.

**What the new commits establish** (`docs/development/specifications/release/`,
written by `tasks/20261224-release-builds-by-commit.md`):

- A product releases with three commands at the repository root,
  `<product>:release:plan`, `build`, `publish`, and `:current` as the switch
  (`REL-023`). A build is of a commit and is stored; nothing builds on a
  push (`REL-012`); the tag is the release's only trigger, and a release
  waits for no approval (`REL-014`). A version is declared in one place and
  bumped with one script (`REL-037`).
- **The site has its own rule** (`REL-036`): the site and the documentation
  deploy automatically from `main`, to staging and to production, without an
  approval, and can be published from any branch. A product's release ends
  with the website naming the version (`REL-035`): the release publishes
  the website's release documents to the download domain and starts the
  website's deployment on `main` when they changed.
- The tool and Crystal Lattice Manage are on the pattern; "Desktop, Mobile
  and the Website wait" for their own tasks (`D-72-6`).
- `main` and `develop` are kept equal; both hold this branch's commits.
- Deployment is unified: `npm run deploy:bridge`, `deploy:authentik`,
  `deploy:portal`, `deploy:cloud` at the root, each a Python entry point
  reading its settings from `~/.config/crystal-lattice/` (no checkout-local
  configuration); `-- --check` validates the settings and prints the target,
  the revision, and the scope without contacting the server, `-- --sha`
  deploys a committed revision. The sign-in platform's remaining commits
  landed on `develop` too; its request-header policy and this branch's
  `idempotency-key` allowance are both in the bridge's router.

**What this changes here.**

1. **The web application is a site under `REL-036`, not a released product.**
   It deploys automatically from `main` through the static-sites workflow,
   and each release of another product deploys it again from `main` with the
   website. There is no tag and no version of its own; the commit it was
   deployed from is its identity. So the first release needs no command by
   hand: once the stack exists and the repository names the bucket, a run of
   the workflow on `main` publishes it. `sync-app.sh` stays as the manual
   path the README documents.
2. **The hosted bridge is deployed from any checkout**, this one included,
   with `npm run deploy:bridge` and `npm run deploy:authentik`; both pass
   `--check` on this machine. It no longer runs from the main checkout.
3. **`050` rewrites its plan on the pattern** when its turn comes: the
   Electron application and the VS Code extension take
   `<product>:release:…` scripts, presets, a store, a tag, and a publication
   target (the Marketplace is a store channel, `REL-033`); their product
   names are a decision. The Web part of `050` is what this record says in
   item 1.
4. **Not covered by the public CI:** the UI package's tests, the web app's
   build, and the two shells' type checks. A check for sources under ignored
   names would have caught the defect. Both belong with `050`'s shared
   verification, unless the user wants them sooner.

### 2026-12-26: the merge, the third site, and the landing on develop

**Done, on the user's "You can proceed" (2026-12-26).** Steps 1 to 3 of the
list above.

1. **The merge** (`cecd47d8c`): 94 commits of `develop` into the task branch.
   The eight conflicts were settled as follows. The four bridge-connectivity
   specifications and the site's navigation: develop's condensed text with
   this branch's additions put back where they belong. The requirement row
   this branch had numbered `BRG-028` is not kept: develop gives that number
   to hosted administration (its "Related requirement owners" table), and a
   pointer to `WUI-010` to `WUI-014` stands in its place; the note of
   2026-12-23 that cites `BRG-028` is history. `package.json` and its lock:
   the union, the lock reconciled by `npm install`. The bridge transport:
   the shared fetch helper, now calling the global fetch on the global
   object, which develop's own test asks.
2. **Found by the merge, and fixed in it.** This branch's five packages
   pinned React `19.2.3` where the root had moved to `19.3.1`, so the merged
   tree carried two Reacts and the UI package's tests lost their hooks
   (84 failures); the pins follow the repository's (`19.3.1`, types
   `^19.3.4` and `^19.3.0`), and one React is in the tree. The editor's task
   file broke develop's new rule that every task runs a root npm script
   (`application/python/tests/test_repo_run_script.py`): the six tasks of
   the extension run root scripts now, a shell task runs a script, a
   compound task is gone, and a task that was twice in the file (this
   branch's own slip) is once. The shipped bundle inside the command-line
   tool is built anew. One test of the host service annotated its redirect
   with the core's wider type; corrected.
3. **Verified on the merged tree.** SDK 531 tests; the UI package 176, the
   Web app 18, Electron 18, VS Code 106; types and lint of the four packages;
   the bridge's 89 tests; core Python 728 passed; application Python 1170
   passed and the 2 that failed are the task file's, green after the fix;
   the docs site built; `web:bundle:check` passes; Electron's end-to-end 2
   of 2, VS Code's 4 of 5 on a run that shared the machine with two other
   suites, the fifth green alone, and its wait made longer where the page
   comes from a development server (`c5b3d3cb6`). The SDK's `tsc --noEmit`
   shows 62 errors, all in test files, all of one kind (a vitest mock against
   the transport's generic signature), in develop's own test files alike,
   with a TypeScript setup identical to develop's: not this merge's, and
   not a gate anywhere.
4. **The third site** (`980e7ff3b`, `afd2d0d16`): in `static-sites.yaml` the
   application's bucket, its access control, a distribution where a missing
   object answers with the page, its records, and outputs; its certificate
   is its own. The scripts take `--app-domain`, print the app's outputs,
   empty its bucket on teardown; `sync-app.sh` states each file's type;
   the workflow's role reaches the new bucket and distribution; the
   variables gain `APP_BUCKET`, `APP_CLOUDFRONT_DISTRIBUTION_ID`, and
   `WEB_APP_BRIDGE_URL`; the workflow builds the application for that bridge
   and deploys it with the other two sites; the README says all of it.
5. **The blueprint** (`44e016fd5`): `https://app.crystallattice.dev/sign-in`
   is among the registered addresses, so a deployment that takes the managed
   blueprints registers it; no one-off call to the provider is needed.
6. **Landed on `develop`** by three fast-forward pushes after a fetch each
   time: `origin/develop` is `44e016fd5`. `main` is not touched; it was equal
   to `develop` before and is 68 commits behind it now. The main checkout's
   `develop` is refreshed to the same commit; its one uncommitted file is
   untouched, and its installed dependencies are behind its sources.
7. **`internal/`:** the user's two notes are committed as `b2dca8f` (a
   backup row, and the routing rules lost on December 24); nothing is pushed
   (14 commits are unpushed there).

**Two things found, against what was told.**

- **The workflow's production job deploys from `main` only:** the
  `production-sites` environment has a branch policy and the user as a
  required reviewer (`deploy/aws-static-sites/README.md`, and the
  environment's rules read through the GitHub API). A dispatch from
  `develop` cannot publish. So the first release is published by the
  stack's own commands from `develop`'s content, and the workflow takes
  over when `main` has the change.
- **A name added to the certificate replaces it.** The first change set
  showed the update replacing the certificate of the two live sites (a new
  one for three names, the old one deleted). The application has a
  certificate of its own now, and the second change set is seven additions
  and nothing else.

**The exact change, as AWS states it** (change set `web-app-site-20261226-b`
on `crystal-lattice-static-sites-prod`, `CREATE_COMPLETE`, not executed; the
first change set is deleted): Add `AppBucket`, `AppBucketPolicy`,
`AppOriginAccessControl`, `AppCertificate`, `AppDistribution`,
`AppAliasRecord`, `AppAliasIpv6Record`. No modification, no replacement. The
stack's deployed template matched the repository's before this (its
description apart), so the two live sites are not updated.

**What waits for the user's go.**

- Execute that change set; then the role (`create-github-oidc-role.sh
  --profile prod`) and the variables (`configure-github-actions-vars.sh
  --profile prod`, with the Umami values it asks for read back from the
  repository's variables), then the first publish: `web:build` for
  `https://bridgedemo.crystallattice.dev` and `sync-app.sh`.
- The hosted bridge: `npm run deploy:bridge` and `npm run deploy:authentik`
  from the main checkout (which holds the ignored
  `.crystal/bridge-deploy.env`), bringing `develop`'s bridge (the header
  allowance) and the managed blueprints (the new address) to the demo. The
  bridge there reports itself healthy with three servers; which revision it
  runs is not said by its health.
- By hand: the sign-in on `https://app.crystallattice.dev`.

**Not refreshed:** the sign-in worktree (110 commits behind `develop`) and
  the first-run worktree (139 behind). They are being worked in by others;
  refreshing them waits for the user's word.

### 2026-12-26: the delivery on the subdomain: the user's green lights, and the state found

**The decisions, as the user left them.** Decision 1 of the list summarized
to the user changes: the published build is made from `develop` or `main`,
not from the task branch by hand. Of the rest the user "mostly" agrees:
the demonstration bridge named at build; the hosted bridge must admit the
`Idempotency-Key` header before the app is announced; straight to
`app.crystallattice.dev`, one origin; the stack change is listed and applied
on the user's go; the return address is registered in the hosted provider
with the same go; the operational record in `internal/` is committed (the
modifications already there included, asked about when unclear, and the user
told of each; nothing pushed); bundle shipping stays as built. Green lights:
`develop` may be merged into the worktree branch; `develop` and `main` are
writable, with care for concurrent work on them; the bridge and first-run
worktrees are watched, and what bears on this task is integrated, possibly
by a merge, with the user's confirmation.

**The state found, read only, on 2026-12-26 (after a fetch).**

- The task branch is 94 commits behind `origin/develop` and 61 ahead; 85
  behind `origin/main`. The local `develop` of the main checkout is 55
  behind `origin/develop`; local `main` equals `origin/main`.
- A dry run of merging `origin/develop` into the task branch
  (`git merge-tree`, nothing written) conflicts in eight files, each changed
  on both sides: the four bridge-connectivity specifications
  (`authentication`, `frontend-behavior`, `requirements`,
  `testing-strategy`), `docs_site/mkdocs.yml`, `package.json`,
  `package-lock.json`, and
  `packages/frontend-sdk/src/transport/httpBridgeTransport.ts`. Twenty-one
  files changed on both sides; the other thirteen merge by themselves.
- **The sign-in platform** (`20261213-bridge-sign-in`): 0 commits ahead of
  `origin/develop`; its committed work has landed. 52 uncommitted paths are
  in motion there, five of them files this task also changed:
  `bridge-elixir/docs/authentik-deployment.md`,
  `bridge-elixir/docs/bridge-protocol.md`,
  `bridge-elixir/docs/remote-docker-deployment.md`,
  `bridge-elixir/lib/bridge/http_router.ex`, and the connectivity
  `requirements.md`. Its uncommitted router change replaces the request
  header lists with `Bridge.RelayPolicy.application_request_headers()`:
  when it lands, `idempotency-key` has to be in that list.
- **The first-run work** (`20261218-first-run-install-and-start`): 0 ahead
  of `origin/develop`, nothing uncommitted; 17 of its local commits are not
  on its own remote branch.
- `idempotency` is in the bridge's code on this branch only: not on
  `origin/develop`, `origin/main`, or either watched branch. `develop`'s
  router gained a relay policy of response headers since the fork, and
  merges with this branch's router change without a textual conflict; its
  tests decide.
- **The static-site pipeline is this repository's.**
  `.github/workflows/deploy-static-sites.yml` runs on `workflow_dispatch`
  and on a push to `main`; its production job builds and syncs the landing
  and documentation sites with the variables of the GitHub environment
  `production-sites` (buckets, distributions, region, a role to assume).
  `develop` added four lines to it since the fork (a waitlist test), which
  merge by themselves.
- **`internal/`:** branch `main`, 13 commits not pushed. Two uncommitted
  notes of the user's, both complete and holding no secret: a backup row and
  an outbound-route row in `OPERATIONS.md`, and a note on routing policy
  rules after the upgrade of December 24 in `infrastructure/ireland/README.md`.
  No file there names the hosted provider's redirect targets: they are
  registered in Authentik itself. The hosted bridge is deployed by the
  repository's own commands from a checkout that holds the ignored
  `.crystal/bridge-deploy.env`; the main and active checkouts have it.

**How it proceeds, as summarized to the user; it starts on their word.**

1. Merge `origin/develop` into the task branch; settle the eight conflicts
   by reading both sides (the lock file made anew); run every suite this
   task touches, the bridge's tests among them.
2. Bring the third site to the stack and the workflow: the bucket, the
   distribution with the fallback to `index.html` that `/sign-in` needs,
   the certificate's name, the Route 53 record; the workflow's build of the
   app for the named bridge and its sync. Commit on the task branch.
3. Land on `develop` by a fast-forward push, after a fetch; dispatch the
   workflow from `develop` once the stack is up.
4. On the user's go, with their credentials: the stack (`ALLOW_AWS_DEPLOY=1`),
   the workflow's variables, the first sync.
5. The return address in the hosted provider; the hosted bridge redeployed
   from `develop` for the header; the hosted demo's suites, on the user's
   word.
6. The operational record in `internal/`, committed; nothing pushed.
7. The check of the public app in a browser; the user's sign-in by hand.

### 2026-12-26: the VS Code sign-in, built

**What was built.** The second half of the step, on the design recorded
below, with the editor's own parts in place of the desktop's:

- `src/bridgeAccount.ts` (new): the account of a bridge in the extension
  host, on the shared `createHostBridgeService`. The access and refresh
  tokens in the extension's `SecretStorage`, one entry per profile
  (`bridgeAccount.credential.<profile>`); the installation's id in
  `globalState` (`bridgeAccount.clientId`), made once. The return's receiver
  is the extension's URI handler: the provider returns to
  `vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`, the editor
  hands the address to `handleUri`, and the waiting sign-in is released.
  A late return, after the sign-in was given up, is not taken. The module
  takes VS Code's storage, link opener and scheme as plain interfaces, so it
  is tested without the editor.
- `src/extension.ts`: the service is made when the extension offers a
  bridge, the setting `crystalLattice.bridgeUrl` (its environment
  `CRYSTAL_LATTICE_BRIDGE_URL` does as well, for development and tests), and
  the URI handler is registered. One service serves the side-bar view and
  the editor tab. `activate` returns the receiver for the tests.
- `src/hostBridge.ts`: four host calls, `bridge.state`, `bridge.signIn`,
  `bridge.signOut`, `bridge.authorize`, passed to the service in the shape
  the shared contract reads; answered with an error where the extension
  offers no bridge.
- `src/webviewHost.ts`: a page's requests (`openPage`), the handler's named
  transport under the bridge's address, the account's changes posted to the
  page as `bridge.changed`, all released with the page.
- `src/webviewHtml.ts`: the bridge's configuration written into the page
  before its script, as the workspace server is; `<` escaped.
- `src/webview/adapters.tsx`: the bridge platform over the shared mirror and
  `MessageTransport` under the bridge's address; `['direct', 'bridge']`.
- `package.json`: the publisher is `dynamicprogrammingsolutions`, as decided
  on 2026-12-25, since the return address is made of the identity; the
  setting is contributed.
- `packages/frontend-sdk/src/bridgeAuth/bridgeCalls.ts` (new): the page's
  calls on a host's account, their reading, and their answer, shared by the
  Electron and VS Code services now (the Electron service reads them from
  here).
- `bridge-elixir/deploy/authentik/blueprints/crystal-bridge.yaml`: the VS
  Code return address registered as an exact match; the deployment document
  lists it.

**One decision made in the implementation, for the user to see.** The VS
Code shell learns its bridge from a setting, `crystalLattice.bridgeUrl`
(empty: the direct connection alone), where the desktop application reads
its build or its environment. A setting is how an editor's user names such a
thing; it is the one new user-visible configuration surface of this half.

**Found on the way, and fixed.** The page's policy refused the same
data-addressed fonts as the desktop shell's did (`font-src` without
`data:`); the desktop's fix is applied here too, with no network opened.
And my own receiver cleared a waiter by the wrong identity after an abort,
so a late return would have been taken: the test caught it, and it is fixed.

**Evidence.** VS Code package: 106 unit tests (8 of the service, the store,
  and the receiver, with a fake bridge and provider; 4 of the handler; 3 of
  the page's platform; 3 of the written configuration and the notice),
  `tsc`, `eslint`, `prettier` clean. The end-to-end suite in the VS Code
  instance of the package (`.vscode-test`, a temporary profile): 5 of 5
  (the core loop in the view, a server on the local network, the
  development server, the editor tab, the workspace's server), with the new
  publisher in the package. The first run failed one of them, the
  development server's, on opening the view: the page's server transformed
  its modules cold and the view's wait ran out; its rerun, and the full
  second run, passed. Electron: 18 unit tests after the move of the
  contract, `tsc` and lint clean. SDK: 528 tests.

**Not exercised by a machine, and why.** The operating system's dispatch of
  `vscode://…` to the running editor. A scripted browser that reached that
  address would wake the editor the person uses, which the tests must not;
  the host side is proven with the return given as the editor gives it. A
  sign-in by hand in VS Code remains the user's checkpoint.

**Left for later, by the user's word (2026-12-26).** Said after this was
built: a bridge sign-in has two levels, as a client and on behalf of the
server the shell is already connected to on the same computer; and every
shell is to support every connection type eventually, with the ones that
would confuse an ordinary user kept out of their way. Neither is in this
subtask. Both are recorded in
`045-bridge-sign-in-levels-and-connection-types.md`, with four questions for
the user.

### 2026-12-26: the Electron sign-in, built and proven in the application

**The shared part** (commits `26653a200` and what follows it). The account
module moved into the SDK beside the core and gained a sign-in that waits;
`createHostBridgeService` wires core, account, and the bridge's transport for
the side that performs the requests; `MessageRequestHandler` routes by
address to a named transport; the platform contract accepts a ready account;
the Web UI package gained the page's mirror of it.

**Electron.** `electron/bridgeStore.ts` (the sealed file of the user-data
directory), `electron/loopbackReceiver.ts` (the two registered ports, tried
in order, with the port told to the provider being the one listened on),
`electron/bridgeService.ts` (the account and the page's calls, each read from
a closed list), the two channels and the three operations of the preload, the
request handler's named transport, and the renderer's platform.

**Found on the way, and fixed.**

- A store write was started and not awaited: a reader could arrive before the
  file did. And a first launch never wrote the installation's id down. Both
  found by the store's tests.
- The desktop shell's policy admitted fonts from its own files only, and the
  mathematics fonts arrive as data addresses: the browser refused them. The
  policy admits `data:` for fonts now, as the Web page's does; no network is
  opened. Found by the end-to-end run, which listens for policy violations.
- Electron 45 deprecates the synchronous question whether protected storage
  is available; the asynchronous one is asked once at start.
- The application reports a dead bridge as `net::ERR_CONNECTION_REFUSED`; the
  account names a request that never arrived in those words too.
- My first end-to-end test launched Electron without naming the application,
  so it opened Electron's own empty window. The test was wrong, not the
  application.

**Evidence.**

| Check | Result |
| --- | --- |
| The SDK | 528 passed; `tsc` of the UI package, which checks the SDK's sources through its imports, clean. Two errors in `restBackend.idempotency.test.ts` are older than this work and untouched |
| The shared UI | 176 passed; types, lint, format clean |
| The Electron shell | 18 unit tests (the adapters, the sealed store, the receiver with a real request to the port); types, lint, format clean |
| The Electron shell's own end-to-end test | 2 passed; its enumeration of the bridge's operations widened deliberately to six |
| **The real application on the local sign-in environment**, `npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:web-sign-in -- --shell electron` | **Passed from nothing**: opened and signed out; the sign-in seen through to "Local sign-in test user"; 1 server listed; connected through the bridge, its sessions read; signed out, the servers gone and the connection ended. The page holds no token (asserted); no policy violation on its console |
| The documentation site | builds, the same fourteen warnings |

The run took three tries: the first found my test's launch, the second the
font policy, the third passed. Nothing of the runs remains: the ports are
free, no container or volume of the environment is left, and the user's
containers were not touched.

**Not yet:** the VS Code shell, the other half of the step; and by the user's
hand, a sign-in with the real system browser (the tests open a scripted one).

### 2026-12-26: the Electron and VS Code sign-in: the design before the code

**What the plan said, and what changed by the user's decisions.** The plan
had Electron receive the return through the registered `crystal-lattice://`
scheme and VS Code through a URI handler whose address depends on the
publisher. On 2026-12-25 the user decided: Electron receives on a loopback
port; the publisher is `dynamicprogrammingsolutions` and the extension's name
`crystal-lattice`. Nothing else of the approved design changes.

**The rule both shells keep.** Their page makes no request of its own:
every request travels over a checked channel to a process that performs it,
and the page is not trusted. The sign-in keeps that rule:

```text
page                                    host process (application / extension host)
account mirror ──► host calls ───────► createHostBridgeAccount
   (shown by the                        BridgeLoginManager + createBridgeAccount
    shared UI)                          credentials in protected storage
                                       receiver: loopback port / URI handler
RestAgentBackend ─► MessageTransport ─► MessageRequestHandler ─► HttpBridgeTransport ─► bridge ─► server
                     (the channel     routes, by address, to the
                      that exists)    bridge's transport
```

- **The host owns the sign-in.** The shared core and the account run in the
  host. The account's tokens never reach the page. The page holds a mirror
  of the account's state (`createRemoteBridgeAccount`), asks for a sign-in,
  a sign-out, or a server, and is told when the state changes.
- **A sign-in waits in the host.** The core's `login()` opens the system
  browser or the editor's external link, waits for the receiver, exchanges
  the code, and keeps the credential. The account gets a sign-in that waits
  (`loginAndWait` of its port), and then checks as after a return.
- **The bridge's requests take the channel that exists.** `MessageRequestHandler`
  learns named transports by address; the bridge's transport is one. The
  page's backend is `RestAgentBackend` over `MessageTransport`, as for a
  server. When the page asks for a server, the host authorizes it and opens
  the page's request transport with that authorization.
- **The account module moves to the SDK**, where the core is: it is plain
  TypeScript and now serves a host process as well as the page. The Web UI
  package re-exports it.
- **The platform contract gets a second shape.** A shell hands the page
  either the core (`login`, as the Web page does) or a ready account
  (`account`, as these shells do).

**Electron.** Credentials in a file of the user-data directory, encrypted
with `safeStorage`; attempts in memory. The receiver listens on
`127.0.0.1`, trying the two registered loopback ports in order (1455, 1457,
`/auth/callback`), and answers the browser with a page that says the sign-in
is done. The sign-in page opens in the system browser. The desktop offers
the bridge when its build or its environment names one
(`CRYSTAL_LATTICE_BRIDGE_URL`); otherwise it connects directly, as now.

**VS Code.** Credentials in `SecretStorage`; the history and the
installation's id in `globalState`. The receiver is the extension's URI
handler: `vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`,
registered with the provider. One service serves the side-bar view and the
editor tab; each page has its own request transport. The package's publisher
changes to the decided one, since the handler's address depends on it.

**What the page still sees, as the Web page does.** The pairing credential
of the server it connects to, which the page's backend does not use in these
shells but which names the saved connection.

**How each is proven.**

| Shell | Automated | By hand (the user's) |
| --- | --- | --- |
| Shared | Unit tests of the waiting sign-in, the host service against a fake provider and bridge, and the routing of the handler | — |
| Electron | Unit tests of the store and the receiver (a real request to the loopback port); an end-to-end run on the local sign-in environment, where the sign-in page is opened by a scripted browser in place of the system browser | A sign-in with the system browser |
| VS Code | Unit tests of the host calls, the store, and the service with the handler invoked as VS Code would | A sign-in in the user's VS Code: the automated tests do not touch that installation |

### 2026-12-25, night: the user's observation on the development page

**The observation** (the user, in the checkpoints file, under the two looks):
after `.venv/bin/crystal-lattice --server --host 127.0.0.1 --config
~/.crystal/config.test-minimal.json` and `npm run web:dev`, the Web client on
5173 cannot connect to the server; Electron works.

**Reproduced** with a server of the task's own under the same conditions, in
a browser on the development page. Two causes behind one sentence:

1. The form starts at the page's own address. In development the dev server
   forwards the API to `CRYSTAL_LATTICE_DEV_API`, which is
   `http://127.0.0.1:8080` when it is not set; the server, started without
   `--port`, had chosen another port. The page said `HTTP 502 GET /agents:`.
2. The server's own address, entered in the form: the server admits no page
   from another origin unless it is started with `--cors-origins` (the `037`
   decision, off by default). The page said `Failed to fetch`.

Neither sentence named the cause or a way that works. That was the open step
"Present blocked direct connections as approved (Q5)".

**Built.**

- *The cause, in words, with a way that works*
  (`connectionFailure.ts` of the shared UI, `describeDirectConnectionFailure`).
  A browser gives a page one opaque failure for every request that never
  arrived, so the cause is read from what else is true: a page on HTTPS
  cannot reach plain HTTP off its own machine (said without asking);
  otherwise one request that any server answers, whatever it thinks of the
  page's origin (`mode: 'no-cors'`), tells whether something is there. Then
  the message names `--cors-origins` with the page's origin, or the page the
  server serves itself with `--web`.
- *The development page names its proxy* under the reason (`connectionHint`
  of `CrystalLatticeApp`).
- *The dev server says at its start* where it forwards the API, and whether
  anything answers there (`vite.config.ts`).
- *The Web shell's lint parses its TypeScript configuration files as
  TypeScript.* They were parsed as JavaScript and had held no TypeScript
  syntax until now; `build/*.ts` are linted from now on.
- The README of the Web shell said "for example on port 8080"; it now says
  that the port is the server's own unless `--port` is given.

**Evidence.**

| Check | Result |
| --- | --- |
| The shared UI | 184 passed (9 of the classifier, 3 through the app); types, lint, format clean |
| The Web shell | 18 passed; types, lint (now over its configuration files too), format clean |
| In a browser, on the development page | The form's default: "Something answered at localhost:5173, but not as this app's server (HTTP 502)…". The server's address: "The server at 127.0.0.1:57743 answered, but not to this page: it admits no pages from http://localhost:5173. Start the server with `--cors-origins http://localhost:5173`, or open the page it serves itself with `--web`." A dead port: "No server answers at http://127.0.0.1:59999." Each with the page's hint under it |
| Both ways forward | With the variable set: "API forwarded to http://127.0.0.1:57743", connected with the default address. With `--cors-origins http://localhost:5173` on the server: connected to its address from the plain development page |
| The shipped page | bundle refreshed; 28 passed; `web:bundle:check` current |
| Specification row | `WUI-015` |

**The way for the look, told to the user.**
`CRYSTAL_LATTICE_DEV_API=http://127.0.0.1:<port> npm run web:dev`, with the
address the server prints; or `crystal-lattice --web`, which is checkpoint 4
of the list as well.

**The gated suites of the SDK, run with their gates on (step 1 of the plan
as it stood).** They had not run since the bridge's allowance and the SDK's
transport changed.

| Suite | Result |
| --- | --- |
| `npm run integration:bridge` (Docker mode) | 5 passed |
| `npm run integration:bridge:auth` (a stand-in issuer and a bridge on the host) | 1 passed |
| `npm run integration:bridge:cli` (the real command-line entrypoint, Docker) | 1 passed |
| `npm run integration:bridge:web-sign-in` | the suite of this task, above |
| `integration:bridge:hosted-auth`, `integration:bridge:remote-auth` | **Not run**: they use the hosted deployments and their credentials |
| `integration:bridge:aws:*` | **Not run**: they create resources that cost money |

No container of the suites remains; the user's own were not touched. The
step "Run the gated bridge-auth integration suites" stays open for the two
hosted ones, which wait on the user's word.

**The portable behavior in its specifications.** The Web page's sign-in and
bridge connection (`bridge-connectivity/frontend-behavior.md`, "Web page
lifecycle"; `authentication.md` on a static page's storage; `BRG-028`), the
cause of a failed direct connection
(`frontend-connection-lifecycle/frontend-behavior.md`, `FCL-025`), and the
decisions for the shells in the Web UI specification's VS Code section. The
portable `frontend-ui` specification is unchanged: it hands connections to
those two, and its platform facts already say what the user decided (a loopback
receiver in Electron; a URI handler that depends on the publisher). Text for
what is not built carries a *Not implemented* marker. The documentation site
builds with the same fourteen warnings as before.

**Ticked.** The spike's rows, `Q5`'s, and the requirement on direct
connections: where the browser allows, the page connects; the server admits
pages under `Q4`; a combination the browser blocks is handled as approved.
Two cells of the matrix stay recorded as not exercisable on this machine (a
LAN page over HTTP; a public page reaching a local server, which waits on the
browser's permission), and the look in Firefox and Safari was not made.

### 2026-12-25, late: the try by hand passed; decisions for the shells

**The try.** The user tried the flow by hand on the rebuilt page and reports
it checked ("OK, I checked."). The environment was stopped afterwards; the
shipped bundle was refreshed for the page's new wording.

**Decisions of the user, 2026-12-25, for the Electron and VS Code sign-in.**

| What | Decision |
| --- | --- |
| The publisher of the VS Code extension | `dynamicprogrammingsolutions` |
| The extension's name | `crystal-lattice` (hyphen, as the other packages of the repository); the return address is `vscode://dynamicprogrammingsolutions.crystal-lattice/…` |
| Electron's receiver | A loopback port; not the custom scheme |

**Records repaired.** Seven ticked lines of this file had lost the beginning
of their sentence: the script that ticked them replaced the matched text
with the box. All seven were restored from the history; no other task file
was affected. Ticking replaces the box alone from now on.

### 2026-12-24: the bridge admits the idempotency header

**The change, on the user's word.** `bridge-elixir/lib/bridge/http_router.ex`:
the list a preflight admits is a named list now, with `idempotency-key` in
it and the reason at its side. Two tests of the preflight in
`test/bridge/http_router_test.exs`: every header a request of the SDK
carries is admitted from any origin, and the idempotency key in particular.
Both fail without the header.

**What else says it.** `docs/bridge-protocol.md`, under the common HTTP
behavior: what a page may send, and that an older bridge refuses a write at
the preflight. The two deployment documents name the header among those a
proxy in front of the bridge must pass, or it would strip it. The proof of
the environment creates a session from the page (step 9), before the reload.

**Evidence, and what is still to be had.**

| Check | Result |
| --- | --- |
| The router's tests | 11 passed; the two new fail without the header |
| The changed bridge, run alone | Answers the preflight with `idempotency-key` in the allowance: every requested header admitted |
| The bridge's whole suite | 85 tests, 1 failure that predates this work (below), 4 skipped |
| **Still to be had:** the page creating a session in a browser, step 9 of `local_sign_in_web_app.py` | Not run: the Docker daemon stopped between the two sessions, so the provider could not start. Starting Docker is the user's |

**For the delivery.** The hosted bridge must run this version before the
published app can write; a proxy in front of it must pass the header, as the
deployment documents now say.

**Seen on the way, not of this task.** The bridge's suite fails one test at
the last commits, with or without this change:
`EC2 CloudFront forwards the frontend pairing token header` reads
`deploy/aws-ec2/secure-edge.yaml`, which names none of the bridge's headers.
An edge built from that template would drop the pairing token, and the
idempotency key with it. The template is `8f943cf47`'s, of the authenticated
deployment; the user's to place.

**Also fixed, mine.** `stop_bridge` of the environment tolerated a process
group that was gone, but not one it could no longer signal; it does now.

### 2026-12-23: the Web app's own sign-in and bridge connection, built

**What a shell says.** `PlatformAdapters` has two optional members:
`connectionTypes`, and `bridge` (the bridge's address, this installation's
client id, the return address, the sign-in core with the shell's stores and
redirect, a backend over the bridge, and optionally the bridge's own calls).
A shell that says nothing gets the direct connection alone; every existing
test and the Electron and VS Code shells pass unchanged.

**What the shared UI does with it.** `bridgeAccount.ts`: one account object
over the core with a state views subscribe to. `useConnection`: `connectBridge`
beside `connectAddress`, the same validation and the same promise that a
failed attempt changes nothing; a bridge connection is saved as the SDK's
record of its kind; it ends when the account signs out. `ConnectionView`:
the account section (`BridgeAccountSection`) with sign-in, sign-out, the
servers, and "Stop"; the direct form only when offered; a sentence saying how
the app connects. `CrystalLatticeApp`: `bridgeReturn`, finished once.

**What the Web shell does.** `shellConfig.ts`: what the page offers from each
place it is served (the command's page: direct; development: both, with the
local environment's bridge; built and static: the bridge named with
`VITE_BRIDGE_URL`, else the demonstration bridge). `signInReturn.ts`: the
return route, the code taken out of the address bar. `build/
contentSecurityPolicy.ts`: the policy of the built page. The bundle the
server ships is rebuilt.

**Where the morning's design changed, and why.** Each found by running the
real page.

- *The core called the global `fetch` as one of its own methods.* Node, where
  its tests run, allows that; a browser refuses it. Fixed in the core with a
  test that fails without the fix.
- *The account built the request and nobody opened it*: the opening sat in
  the waiting flow. The core got `openAuthorization`, and the account uses it.
- *The provider's account API answers no page from another origin.* How the
  person chooses an account is now injected (`accountSwitch`); the default
  stays the mobile behavior. A page goes straight to the authorization
  address: `prompt=login` was tried and this provider showed its login again
  after a successful login, without end. So the account is the provider's
  session in that browser.
- *The page the command serves offers the direct connection alone*: it knows
  no bridge. The morning's note said both.
- *Signing out ends a connection made through the bridge*: its token is gone.

**Evidence.**

| Check | Result |
| --- | --- |
| The core, `bridgeLogin.test.ts` | 37 passed, with the regression test of `fetch` |
| The whole SDK suite | 501 passed |
| The shared UI: `webBridge`, `bridgeAccount`, `bridgeConnection` | 36 new; the package 170 passed; types and lint clean |
| The Web shell: `shellConfig`, `signInReturn`, `contentSecurityPolicy` | 11 new; the package 16 passed; types and lint clean |
| The application: the shipped page carries its policy | 28 fast and 3 integration passed; the bundle current |
| Electron and VS Code against the changed contract | types, lint, and unit tests pass (3 and 87) |
| **The real page, in a browser, on the local environment** (`bridge-elixir/deploy/tests/local_sign_in_web_app.py`) | From a fresh profile: signed out → the provider's sign-in → back → finished, one credential kept, nothing under way, the address bar clean → 1 server listed → connected through the bridge → the server's sessions read → still signed in after a reload |
| The page the command serves, under its policy | Connected to its own server; every request to its own origin; no violation reported |
| The documentation site | Builds; the same fourteen warnings as before |

**Found, not fixed: a write through the bridge from a page.** Creating a
session from the page is refused before it starts: the SDK sends
`Idempotency-Key` with its writes, and the bridge's cross-origin allowance
(`bridge-elixir/lib/bridge/http_router.ex`, `put_common_headers`) names five
headers, that one not among them. Reads pass. The mobile app has no such
rule, and the proof of the environment only read.

**Checkpoint for the user (2026-12-23): the bridge's allowance.** The bridge
is outside the places this task planned to change. Proposed: add
`idempotency-key` to that one list, with a test of the preflight; the hosted
bridge then needs a deploy before the published app can write. *How to pass
it:* say go, or name another way. Until then `WUI-014` stands as not
implemented. **Passed on 2026-12-24: the user said to add it.**

**Seen on the way, for later.** The Web shell has one layout: at the width
of a phone the sidebar takes most of the page. Not from this change, and not
of this task; noted for the feature subtasks.

**Next in `040`.** The automated suite of the whole path (L5, L6b), now that
there is a product flow to suite; the Electron and VS Code stores and
receivers; the delivery.

### 2026-12-23: the shared sign-in core, built

**Where.** `packages/frontend-sdk/src/bridgeAuth/`: `bridgeLogin.ts` (the
manager, the injected stores, the redirect handler, the address rules, and
stores in memory) and `bridgeLoginProfile.ts` (the profile, the key of a saved
sign-in, the claims of a token, and whether a token fits a profile), exported
from the package. The transport's `bridgeAuthenticationProfileId` uses the
same function for the key, so the two cannot drift.

**What it keeps from the mobile manager**, checked line by line while lifting:
the discovery and the profile; the saved credential used within its margin,
else one refresh at a time; the generations that cancel what a logout or a
new login leaves behind; `invalid_grant` forgetting the sign-in and keeping
the account; a provider that cannot be reached; the account-switch entry for
a first sign-in; every check on the return; the exchange; the account's name
and subject from the user-info endpoint; the history; the status; the
subscription; and the error codes.

**What it adds for every host**, as the design of the morning says:

- The two steps, `beginLogin` and `completeLogin`, so that a browser which
  navigates away finishes on the page it returns to, even in a new instance.
- `login`, for a host whose receiver waits, with the mobile's five-minute
  wait; `cancelLogin`.
- A sign-in under way older than fifteen minutes is dropped.
- `https` for the provider, with plain `http` on loopback as the one
  exception, for the local environment.
- The return address may be `https`, an application's own scheme, or plain
  `http` on loopback.

**One answer kept on purpose.** A return that comes after a logout is refused
as `bridge_auth_login_canceled`, as on the mobile: the attempt is not removed
by the logout, only refused by its generation, until replaced or expired. A
return after `cancelLogin` finds no sign-in under way.

**Evidence.**

| Check | Result |
| --- | --- |
| `src/bridgeAuth/bridgeLogin.test.ts` | 36 passed: the profile; the accepted addresses; the request built and kept; the return refused in six ways and nothing exchanged; a refused return followed by the right one; the issuer sent; a return nobody asked for, or too late; a logout or a cancel in between; a token for another audience; the exchange failing; the two steps finished by a new instance; the waiting login, its guard, and its timeout; the token saved, refreshed once for three callers, rotated, and kept with its name; another issuer or client; the rejected refresh; the provider out of reach before and after the end; a logout during the refresh |
| The SDK's whole suite | 500 passed |
| The shared UI | 134 passed |
| Types | the two new files strict, with the package's settings |
| Documents | a section "Bridge account sign-in" in the package's README |

**Not yet.** The Web app's own flow on top of it, the stores of each shell, and
the automated suite of the whole path on the local environment.

### 2026-12-23: the shared sign-in core: the design before the code

**Read first.** The mobile app's manager
(`mobile/crystal-lattice-control-rn/src/bridgeAuth/mobileBridgeAuth.ts`, 495
lines) with its two helpers, `bridgeBrowser.ts` (the call that opens the
browser and waits for the return, and the PKCE generator, both native) and
`accountProfileSettings.ts` (the profile, the profile id, the claims of a
token, and whether a token fits a profile).

**What travels unchanged into the core**, being the platform's behavior:

- Discovery of the bridge's sign-in settings, and the profile that follows:
  `issuer|clientId`.
- The use of a saved credential: its issuer and client must match the
  profile; it is used while unexpired, with a margin; otherwise one refresh
  at a time per profile.
- The generations: a login or a logout cancels what was under way.
- A refresh that fails with `invalid_grant` deletes the credential and keeps
  the history; a refresh that cannot reach the provider uses the unexpired
  token, or reports the provider unavailable.
- The sign-in request: PKCE with S256, one state, the scopes of the bridge,
  and the provider's account-switch entry when the account signed in before.
- The checks on the return: the exact address, no fragment, exactly one state
  that equals ours, exactly one code, no error, and the issuer when sent.
- The exchange, the credential from the answer, the check that the token fits
  the profile, the account's name and subject from the user-info endpoint,
  and the history.
- The status `signed_out`, `signed_in`, or `unavailable`, and the
  subscription.

**What each shell supplies**, as the user confirmed on 2026-12-23:

| Injected | What it is | Web | Electron | VS Code |
| --- | --- | --- | --- | --- |
| The credential store | read, write, delete, and the history | the browser's local storage | the operating system's protected storage, through the main process | the extension host's secret storage |
| The attempt store | the verifier, the state, and the return address of a login under way | the browser's session storage: the page navigates away and comes back | the main process's memory | the extension host's memory |
| The redirect | opening the sign-in page, and waiting for the return when a receiver can | the page navigates; nothing waits | the default browser, and a receiver of the main process | the editor's external-link API, and the extension's URI handler |
| The return address | registered with the provider per shell | the application's route | a loopback port, or the custom scheme; `038` decides | depends on the publisher; `050` |
| `fetch`, the clock, PKCE | as they are | the browser's | the main process's | the extension host's |

**The one change the local environment forces.** The manager accepts only
`https` endpoints. The local provider is `http://localhost:9000`. The core
keeps the rule and adds one exception: plain `http` on loopback (`localhost`,
`127.0.0.1`, `::1`), which leaves a machine no further than itself. Nothing
else.

**The shape of a login.** A browser navigates away, so no promise can span
the sign-in. The core splits it in two, and joins it for a shell that can wait:

- `beginLogin(profile, returnAddress)` builds the request, keeps the attempt,
  and returns the address to open.
- `completeLogin(returnedAddress)` checks the return, exchanges the code,
  keeps the credential, and returns the access token.
- `login(profile, options)` does both, and waits for the return when the shell
  supplied a receiver.

**Where it lives.** `packages/frontend-sdk/src/bridgeAuth/`, exported from the
package, with unit tests over injected fakes that take the cases of the mobile
manager's own tests. The mobile app keeps its implementation in this delivery.

### 2026-12-23: the local sign-in environment, a server of the account, and the proof

**Built** (L1 to L4, and the documents L6a):

- `bridge-elixir/deploy/tests/local_sign_in_env.py`: `up`, `status`,
  `down [--keep-data]`. The provider (PostgreSQL, Authentik's server and
  worker) in Docker under the Compose project
  `crystal-lattice-local-sign-in`; the bridge on the host with `mix run`, in
  sign-in mode; a test user in `bridge-users`, with an e-mail. Every address
  and secret is a setting in the ignored, private
  `.crystal/local-sign-in/env`, written once with throwaway values.
- `bridge-elixir/deploy/tests/local_sign_in_server.py`: `start`, `status`,
  `stop`. A server of this repository in a scratch workspace, with the
  bridge-auth plugin and nothing else and `application.bridge_url` set; logged
  in as the test user through the plugin's device login, approved in a
  headless browser. A saved login is checked against the provider first: a
  full `down` makes the provider anew.
- `bridge-elixir/deploy/tests/local_sign_in_proof.py`: serves the Web
  application's address on `localhost:5173`, and a browser signs in at the
  provider's real login page and returns; the return page then does, from the
  browser, what the Web app will do: checks the state, exchanges the code,
  lists the account's servers through the bridge, and sends a request to the
  first of them through the bridge.
- The blueprint `crystal-bridge.yaml`: the Web app's redirect target
  `http://localhost:5173/sign-in/callback`, strict like the others.

**Evidence, 2026-12-23, on this machine.** Three complete runs: once from
nothing, once on kept data, once after a full stop with the server's saved
login stale. Each printed:

```text
came back with the code and the right state
exchanged the code at http://localhost:9000
the bridge listed 1 server(s) of the account
the bridge authorized "Local sign-in test server"
a request to it went through the bridge and came back
```

| Check | Result |
| --- | --- |
| The flow, all five steps | 3 of 3 runs |
| The account shown | `local-sign-in@crystal-lattice.local`, "Local sign-in test user" |
| Tokens | access 600 s, refresh received |
| A start from nothing | about 5 minutes, with the bridge's dependencies compiled |
| A restart on kept data | 43 s; the server back, still signed in, in 1 s |
| The stale saved login | recognized, and signed in again |
| Other containers | six of another project, up six days before and after, untouched |
| After a full `down` | no container and no volume of the local project; the ports 9000, 4000, 9500, 5173 free |
| The bridge's lock file | unchanged |
| Documentation site | built, the same 14 warnings as before; 19 tests |

**Found on the way.**

- The provider asks a user to confirm the first sign-in to an application
  and remembers it; a proof that always waits for the confirmation stops on
  its second run. The proof accepts both.
- The action envelope puts the plugin's result under `result`; the login
  attempt is `result.auth_status`.
- The plugin takes the bridge's address from the configuration's
  `application.bridge_url`, not from the server's `--bridge-url`.
- After a device is approved, the provider stays on its flow address to say
  so. The sign that the approval is done is the confirmation stage leaving.

**Not done.** L5, the automated suite of the application's own flow, which
waits for that flow; and with it L6b, the row in the SDK's integration README.
The environment is this repository's bridge and provider, not a deployment.

**Where it is written down.** The bridge's testing guide has the commands and
what to know; the bridge connectivity testing strategy records it as the
decisive evidence for sign-in from a page; the web UI technical specification
says that the application's own sign-in is not implemented and points there.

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

**Delivering on the subdomain** (read on 2026-12-21 and 2026-12-23;
corrected on 2026-12-26: the stack is this repository's, not the operations
repository's). Static sites are served from S3 behind CloudFront by the stack
`deploy/aws-static-sites/`, which also makes the certificate and the DNS
record; `.github/workflows/deploy-static-sites.yml` publishes them on a push
to `main`. The landing site and the documentation site are its two;
`app.crystallattice.dev` would be its third. The stack has a staging variant
under `crystallattice.dev.dynamicprogrammingsolutions.com`; its commands
that create, sync, or delete AWS resources ask for `ALLOW_AWS_DEPLOY=1`. The
gateway with Nginx and Certbot serves the bridge, the provider, and the
portal, none of which the Web app needs. Applying the stack
change is outward-facing: the exact changes are listed first and applied on
the user's go, with the user's credentials. The return address of the Web app
(`https://app.crystallattice.dev/sign-in`) is registered in the hosted
provider by the same go; the repository's blueprint does not carry it. The
operational record of the delivery belongs in `internal/`, as a change of
that repository, on the user's word.
