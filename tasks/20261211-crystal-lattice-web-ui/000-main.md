# Crystal Lattice web-based UI: Web, Electron, and VS Code

Build one web-based UI codebase that powers three Crystal Lattice surfaces: a
published Web app, an Electron desktop app that replaces the React Native
macOS desktop application, and a VS Code extension. Deliver a minimal
functional UI and a complete release lifecycle on every shell first, and
derive a portable UI specification from the reference implementations (mobile
first, desktop second) in small steps together with the implementation.

## Requirements checklist

### Functional requirements

- [ ] **F1** — One shared DOM UI package (component library and application
  shell) is consumed unchanged by the Web, Electron, and VS Code shells; a
  shell adds only host integration and platform adapters.
- [ ] **F2** — The first delivery is a minimal functional UI covering the
  reference apps' core loop: connecting to a backend, listing and opening
  sessions, reading the transcript with streamed assistant, tool, and
  reasoning content, and composing and sending messages.
- [ ] **F3** — The published Web app is a static bundle that bridge users can
  log into and use to reach their sessions.
- [ ] **F4** — The Web app also runs from the local server through a
  command-line flag, connects directly to servers wherever browser security
  rules allow it, and the server accepts browser cross-origin requests under
  an approved CORS policy.
- [ ] **F5** — The Electron desktop app is the Crystal Lattice desktop product
  going forward, replacing the React Native macOS desktop application.
- [ ] **F6** — The VS Code extension provides the same UI inside VS Code.
- [ ] **F7** — Every shell has a complete release lifecycle (verification,
  candidate build, review, publication) that follows the repository's release
  conventions and produces signed installers where the platform requires
  them.
- [ ] **F8** — A portable UI specification can be used on its own to develop a
  new UI, stays accurate to the reference implementations, and grows with the
  implementation instead of being written in one pass. It states portable
  requirements only and carries no completion state.
- [ ] **F9** — The shared UI package holds the specifications for the
  web-based UI frontends: a web UI specification that records how the
  portable requirements apply to it, its technical details, and its
  platform-specific requirements, with completion state. Platform specifics
  are a clearly separated layer inside it (separate sections, or separate
  pages when they grow large) that can be split out later.

### Non-functional requirements

- [ ] **N1** — The UI stack is React 19, TypeScript, Vite, Tailwind CSS, and
  shadcn/ui components on Base UI primitives, with component source owned in
  the repository, full customizability, and usable default styling.
- [ ] **N2** — Existing shared frontend SDK packages are reused rather than
  duplicated, and new platform-neutral logic is placed in shared packages.
- [ ] **N3** — User-facing branding is "Crystal Lattice" on every surface;
  internal and package names distinguish the surfaces where needed.
- [ ] **N4** — The published Web app is self-contained static content with no
  server-side runtime, servable from any origin or path.
- [ ] **N5** — New behavior is proven by the least expensive decisive test,
  including real-backend integration through public HTTP routes with the
  production frontend adapters and built-artifact checks for each shell.

## Open requirement questions

- **Q1 — Electron platform matrix:** Which platforms must the first Electron
  release cover: macOS only, or macOS and Windows? This fixes the signing,
  packaging, and acceptance matrix in 020 and 050.
- **Q2 — VS Code transport:** Should the extension route requests through the
  extension host (recommended: no CORS or mixed-content constraints, and
  credentials can live in VS Code secret storage) or let the webview call
  HTTP directly?
- **Q3 — Published Web app delivery:** Bridge-hosted path or sidecar, or a
  separate static site on the CDN? 040 evaluates and recommends. The choice
  fixes the app origin, the login redirect URIs registered with the identity
  provider, and the bridge CORS settings.
- **Q4 — Server CORS policy:** Recommended: an explicit origin allowlist (the
  published app origin, the Electron app origin, loopback development origins,
  and private-network IP-literal origins) plus the private-network preflight
  response; never a wildcard. Needs approval because it is a security
  boundary on a LAN API that currently has no authentication.
- **Q5 — Direct connections that browsers block:** An HTTPS page cannot fetch
  a plain-HTTP address that is not loopback (mixed content). Expected result,
  to be confirmed by the spike in 040: the published app reaches a server on
  the user's own machine but not a LAN peer over plain HTTP; LAN peers work
  from the HTTP page served by the command-line flag and from the Electron
  and VS Code shells. How should the Web app present a blocked combination?
  Recommended: explain the cause and point to a working alternative.
- **Q6 — VS Code distribution:** Publish to the Visual Studio Marketplace, or
  distribute a signed VSIX through the existing download CDN?
- **Q7 — Relationship to the React Native desktop line:** Does Electron
  supersede `tasks/20260820-windows-desktop-target` (Draft, not started), and
  when is the React Native macOS desktop app retired? Recommended: retire it
  only after feature parity, as a separate decision.
- **Q8 — Provider browser login on desktop:** Is the session browser-auth
  loopback receiver (provider logins owned by the desktop app for remote
  servers) required in the first Electron delivery, or deferred to parity?
  Recommended: defer; the backend-owned path already works for same-host
  servers.
- **Q9 — Bridge login beyond the Web app:** Should bridge login also be wired
  into the Electron and VS Code shells in this delivery? Recommended: yes,
  because the shared core (040) makes the per-host adapters small and a
  desktop product without bridge connections is not a replacement.

## Approved decisions

- **2026-12-11 — Component library:** shadcn/ui components on Base UI
  primitives, with Radix and React Aria declined.
- **2026-12-11 — Browser direct connections:** wanted; the server gains CORS
  support, subject to the Q4 policy and the Q5 feasibility limit.
- **2026-12-11 — Package layout:** one shared renderer package plus three
  thin shells.
- **2026-12-11 — Branding:** "Crystal Lattice" everywhere; internal names may
  include Web, desktop, or Electron where distinction is needed.
- **2026-12-11 — Desktop shell:** Electron, replacing the one-OS React Native
  desktop application.
- **2026-12-11 — Specification structure:** the portable specification states
  requirements without completion details, because several frontends may
  implement it. Completion is tracked in each UI's own specification, which
  records the application of the common requirements, technical details, and
  platform-specific requirements.
- **2026-12-11 — Specification layers:** three layers. (1) The generic
  frontend UI specification is portable and carries no completion state.
  (2) The web UI specification is held by `packages/frontend-web-ui` and
  tracks completion. (3) The platform-specific specification stays inside the
  web UI specification as clearly separated sections, or separate pages when
  they grow large, with a later option to split it out.
- **2026-12-11 — Task and specification requirements:** the two have no hard
  dependency or ownership. A requirement may appear in both or in only one,
  because the task and the specification have different responsibilities and
  scope.

## Supporting details

### Shared code

- **Fact (working tree, 2026-12-11):** `packages/frontend-sdk` is
  framework-agnostic. It exports transports (`FetchTransport`,
  `BridgeTransport`, `createBridgeConnectionTransport`, `HttpBridgeTransport`,
  `HybridBridgeTransport`, `CloudTransport`), `RestAgentBackend`, controllers
  (sessions, chat, agents, settings, UI schema, plugins, notifications), the
  three-method `KeyValueStore` interface, connection records and store, and
  message-cache helpers.
- **Fact:** `packages/frontend-sdk-react` provides DOM-agnostic React hooks
  and controllers. `packages/frontend-rn-components` is React Native-only and
  owns the shared `Theme` interface (typography scale plus color roles).
- **Fact:** A real-backend integration harness exists at
  `packages/frontend-sdk/src/integration/harness.ts` with
  `run_backend_server_for_ts_integration_tests.py` and
  `vitest.integration.config.ts`.
- **Fact:** Root npm workspaces cover `packages/*` only. The mobile and
  desktop applications are separate installs that consume the packages through
  `file:` dependencies. Root scripts live in the root `package.json`; release
  tasks live in `.vscode/tasks.json`. `.nvmrc` pins Node `v20.19.5`.
- **Fact:** No workspace package or application uses Vite, Tailwind, Electron,
  or shadcn/ui today; only `landing_page` uses Tailwind.

### Platform seams a new UI must fill

| Seam | Mobile today | Needed by the new UI |
| --- | --- | --- |
| Key-value store | AsyncStorage | IndexedDB or localStorage adapter |
| Bridge login (OIDC code + PKCE, refresh) | `mobile/crystal-lattice-control-rn/src/bridgeAuth/`; Keychain store | Host-neutral core with injected credential storage; redirect flow for the Web app |
| Session browser-auth loopback receiver | macOS native adapter (desktop) | Electron main process; not available in a plain browser |
| Markdown and transcript rendering | React Native libraries | DOM pipeline; the role dispatch rules in the mobile `AGENTS.md` are portable |
| Theme | macOS semantic colors mapped into `Theme` | CSS custom-property tokens mapped to the same roles |

### Server and bridge

- **Fact:** `application/python/agent_terminal_app/server.py` has no CORS
  middleware and serves no static files. Command-line flags are declared in
  `__main__.py` `main()` (`--server`, `--console`, `--host`, `--port`,
  `--no-open`, `--enable-bridge`, `--enable-bonjour`).
- **Fact:** Bridge login is OIDC authorization code with PKCE and refresh
  tokens. Its client logic is application code in the mobile app, not shared
  SDK code. `HttpBridgeTransport` sends `X-Crystal-Bridge-Access-Token` from
  an access-token provider over versioned `/bridge/v1/*` routes. Bridge
  deployments with Authentik are documented in
  `bridge-elixir/docs/ec2-bridge-with-user-login.md`.

### Browser security constraints

- **Fact:** Browsers block `fetch` from an HTTPS page to plain-HTTP URLs that
  are not loopback (mixed content). `http://localhost` and `http://127.0.0.1`
  are treated as secure. Sources:
  <https://cors.dev/guides/mixed-content-http-api> and
  <https://developer.chrome.com/docs/modern-web-guidance/guides/security/local-network-access>.
- **Fact:** Chrome's Local Network Access adds a permission step and a
  preflight for requests from public sites to loopback or local devices.
- **Assumption (verify first in 040):** Secondary sources disagree on whether
  a private IP literal or `fetch(url, { targetAddressSpace: 'local' })` is
  exempt from mixed-content blocking. Confirm empirically in current Chrome,
  Firefox, and Safari before fixing the direct-connection design and UX.

### Release and specification conventions

- **Fact:** `docs/development/releases.md` defines the release paths:
  verification, candidate build, human review, then a separate publication
  step. `desktop-release.yml` is the two-stage precedent (candidate run ID is
  required to publish). Downloads are published to
  `download.crystallattice.dev`. Static sites deploy on push to `main`
  through `deploy-static-sites.yml` and `deploy/aws-static-sites`.
- **Fact:** Cross-package specifications live at
  `docs/development/specifications/<capability>/`. Related specifications:
  `frontend-connection-lifecycle`, `bridge-connectivity`,
  `chat-transcript-navigation`, `action-display`, `notifications`,
  `sessions-actions`. Creating a new specification needs explicit approval of
  its scope, location, and file set
  (`docs/development/documentation.md`); approval of the 010 plan is that
  approval for both specifications.
- **Fact:** A package specification may refine a cross-package specification
  by linking it without silently weakening it. The connection-lifecycle
  specification does this with mobile and desktop refinement directories; its
  cross-package requirements table does track implementation state, a practice
  this task deliberately does not follow.
- **Constraint:** Task requirements and specification requirements are
  independent. This task requires the specifications to exist, reviews them,
  and may link their requirement IDs; its checklists are not templates for
  their requirement sets. This follows the repository rule that a task links
  relevant requirement IDs without becoming a second specification
  (`docs/development/crystal-lattice-documentation.md`).
- **Fact (secondary sources, December 2026):** shadcn/ui defaults to Base UI
  for new projects and still supports Radix. Base UI is at a stable 1.x.
  Verify package names and CLI flags at scaffolding time.

### Proposed names (recommendation, confirm with the 010 plan)

- `packages/frontend-web-ui` — `@crystal-lattice/frontend-web-ui`
- `web/crystal-lattice-web`
- `desktop/crystal-lattice-desktop-electron`
- `vscode/crystal-lattice-vscode`
- `docs/development/specifications/frontend-ui/` with portable requirement
  IDs `FUI-###` and no completion state
- `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`
  (the web UI specification, including its platform-specific sections) with
  requirement IDs `WUI-###` and completion state

## Subtasks

- [ ] `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/020-electron-shell.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/050-release-lifecycle.md`

## Scope and ownership

### Requirement ownership

| Requirement | Owning subtask |
| --- | --- |
| F1 | 010 creates the shared package; 020, 030, and 040 each prove one shell consumes it unchanged |
| F2 | 010 on the Web shell; 020 and 030 repeat the loop on their shells |
| F3 | 040 (login and delivery); 050 (publication) |
| F4 | 040 |
| F5 | 020; platform matrix from Q1 |
| F6 | 030; transport from Q2 |
| F7 | 050 |
| F8 | 010 creates version 1 of the portable specification; 020, 030, and 040 each add portable behavior |
| F9 | 010 creates the web UI specification; 020, 030, 040, and 050 each record their application, platform requirements, and state in it |
| N1, N2, N4 | 010 |
| N3 | All subtasks |
| N5 | All subtasks |

### In scope

The shared DOM UI package, the three shells, server CORS and the command-line
flag that serves the Web app, the shared bridge-login core, the portable UI
specification, the web UI specification with its platform-specific layer, and
the release workflows, scripts, tasks, and release documentation for the
three shells.

### Deferred (not part of this task's completion)

- Feature parity beyond the core loop: watchlist, history, session tabs,
  snapshots, session and server settings, application actions and rich UI
  schema, notifications, attachments, markdown richness, human-time
  telemetry.
- Bonjour discovery and the cloud and embedded connection kinds.
- Adoption of the portable specification or the shared packages by the React
  Native apps.
- Retirement of the React Native macOS desktop application and the React
  Native Windows target (Q7).

## Related existing work

- **REFERENCE:** `mobile/crystal-lattice-control-rn` (primary) and
  `desktop/crystal-lattice-control-desktop-rn` (secondary) define the behavior
  the specification is derived from.
- **OVERLAP / TRACKED DEPENDENCY:**
  `tasks/20260823-frontend-connection-lifecycle` owns the connection lifecycle
  specification. The portable UI specification links to it and does not
  redefine it.
- **OVERLAP / TRACKED DEPENDENCY:**
  `tasks/20260821-modular-bridge-access-platform` owns bridge authentication,
  account linking, and hosted access contracts that the shared bridge-login
  core must consume.
- **PATTERN TO MIRROR:**
  `tasks/20260928-universal-macos-desktop-fastlane-release` delivered the
  current two-stage desktop release that the Electron release follows.
- **LIKELY SUPERSEDED (Q7):**
  `tasks/20260820-windows-desktop-target` plans a React Native Windows host
  that Electron would replace.
