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
- [ ] A command-line flag makes the local server serve the Web app from its
  own origin and open the browser, and the Web app build ships inside the
  CLI/application distribution so the flag works from an installed CLI that
  has no Node toolchain.
- [ ] The published Web app is delivered through the approved delivery option
  (Q3), and its origin is a registered login redirect target.
- [ ] Bridge login also works in the Electron and VS Code shells through
  their secure credential storage; the shared Web app offers the bridge and
  automatic discovery as connection types too; and each shell states which
  connection types it offers.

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
- [ ] Implement the `--web` flag, bundle shipping, and the refresh and check
  script, with tests.
- [ ] Present blocked direct connections as approved (Q5).
- [ ] Implement the Electron and VS Code credential stores and redirect
  handling.
- [ ] Add automatic discovery and the bridge as connection types of the
  shared Web app, and make the available connection types configurable per
  shell.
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
- [ ] `--web` flag, bundle shipping, and refresh script implemented and tested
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
