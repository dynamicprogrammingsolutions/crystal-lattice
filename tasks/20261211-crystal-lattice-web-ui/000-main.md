# Crystal Lattice web-based UI: Web, Electron, and VS Code

Build one web-based UI codebase that powers three Crystal Lattice surfaces: a
published Web app, an Electron desktop app that replaces the React Native
macOS desktop application, and a VS Code extension. Deliver a minimal
functional UI and a complete release lifecycle on every shell first, and
derive a portable UI specification from the reference implementations (mobile
first, desktop second) in small steps together with the implementation.

## Order of work

**Set by the user on 2026-12-21, and reordered the same day ("first the
paperwork, then the web flag, then the release"). This section is the one
place the order is kept.** Wherever a subtask, a note, or an earlier entry of
this file states a different order, that statement is history and this section prevails.

1. **The paperwork owed**: the close-outs of `020`, `030`, and `035`; the
   pointers in the root README and AGENTS, the specification's overview, and
   the portable overview.
2. **`040`**: the web flag, done 2026-12-23; the local sign-in environment
   and its proof page, done; the sign-in core and the Web app's own flow, done
   on 2026-12-23 and proven in a real browser on that environment; the
   bridge's allowance of the idempotency header, so a page can write through
   it, on 2026-12-24. The automated suite of the whole path (L5, L6b) is
   built and green, on 2026-12-25, on the built page served statically; its
   first run found the built page blank on the return route, and the user
   chose `/sign-in`, one level deep. A direct connection that fails names its
   cause and a way that works (`Q5`), built on 2026-12-25 from the user's
   observation on the development page. The Electron and VS Code sign-ins are
   built (2026-12-26; `WUI-016`, `WUI-047`): the desktop application proven
   on the local environment, the extension's host side proven in unit tests
   with the return as the editor gives it, its dispatch by the operating
   system left to a sign-in by hand. Next: the delivery on
   `app.crystallattice.dev`, which waits on the user's word and on three
   inputs of theirs (the bridge the published app talks to, the go before
   anything is applied to AWS, the operational record in `internal/`), with
   the hosted demo checked again when the sign-in branch has landed and the
   bridge cutover is done.
3. **`050`, the complete release pipeline**, for all three artifacts and all
   five targets, reusing the release workflow of the first-run work.
   1. Read that workflow where it is being built (read only), merging its
      branch into this one where useful.
   2. Rewrite the plan of `050` with the decisions of 2026-12-21 and bring it
      for approval.
   3. Build it: shared verification and continuous integration, the version
      source and the bump script, one workflow per artifact with a candidate
      and a separate publish, the security check, the documentation. Publish
      each artifact after the user's acceptance.
4. **`038`**: the connection modes of the desktop shell.
5. **`100`**: the inventory's verification, which fixes the order of what
   follows.
6. **`110` to `160`**, then **`200` to `230`**.
7. **Before the task closes: the website names the web application** (F10).

**A later follow-up, on the user's word (2026-12-26): `045`**, the two levels
of a bridge sign-in and every connection type in every shell. It is not in
the order above: when it comes is the user's to say.

**What waits for you** is listed, with pointers to the full detail, in
`tasks/20261211-crystal-lattice-web-ui/pending-checkpoints.md`.

**Merging other branches into this one is allowed where useful** (the user,
2026-12-21). A branch that is in motion is merged for what is finished in it
and never edited in its own worktree.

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
- [ ] **F10** — Before this task is finished, the website names the web
  application: a visitor of the landing site can reach the published app
  from it. (Added on the user's word on 2026-12-29: left out of the
  delivery, and done before the task closes.)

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
  packaging, and acceptance matrix in 020 and 050. Resolved on 2026-12-15:
  macOS only, as a universal build; other platforms follow when 050 sets the
  matrix.
- **Q2 — VS Code transport:** Should the extension route requests through the
  extension host (recommended: no CORS or mixed-content constraints, and
  credentials can live in VS Code secret storage) or let the webview call
  HTTP directly? Partly decided on 2026-12-15: the message-channel transport
  lives in the shared SDK. Resolved on 2026-12-15: the extension host
  performs every request.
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
  servers. Resolved on 2026-12-15: deferred to parity.
- **Q9 — Bridge login beyond the Web app:** Should bridge login also be wired
  into the Electron and VS Code shells in this delivery? Recommended: yes,
  because the shared core (040) makes the per-host adapters small and a
  desktop product without bridge connections is not a replacement.
- **Q10 — Saved state and cache (proposed 2026-12-19):** Which state must
  return on a restart: the open connection and session, the position in the
  transcript, and the message composed but not sent; with a cache of
  messages that shows a transcript before the server answers. Planned on
  2026-12-19 as `110-saved-state-and-cache.md` (Draft; not started). Not a
  requirement of this file yet.
- **Q11 — Inventory of features (proposed 2026-12-19):** An order of
  implementation by what most affects usability: footers of session and
  message, the bar of pinned actions at each level with the platform's own
  actions, notifications and their errors on desktop and mobile too, the
  display of action results and login actions, rich UI elements, and what is
  hidden, as the cache. Planned on 2026-12-19 as `100-feature-inventory.md`,
  which decides the order of `120` to `160`; those were created the same day
  with the features the user named (Draft; not started).
- **Q12 — Features specific to VS Code (proposed 2026-12-19):** Context in
  chat, inline chat, code completion, and a helper for the configuration
  file. Planned on 2026-12-19 as `200` to `230`, with what the stable API of
  VS Code 1.142 allows and what open-source extensions do (Draft; not
  started).
- **Q13 — Do the new subtasks gate this task's completion?** `100` to `230`
  were added on 2026-12-19 as subtasks of this task. Does it complete only
  with them, or may it complete with some of them open? Recommended: they
  gate it, unless the user names a cut.
- **Q14 — The correction of error notifications in the desktop and mobile
  apps** reaches into two apps outside the rest of this task. It is the
  subtask `145-notification-errors-in-rn-apps.md`, on the user's word of
  2026-12-19; it lists the defects for the user's confirmation before it
  changes anything.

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
- **2026-12-13 — Layout:** a host selects its layout, and views are shared
  across layouts. The first layout is the desktop layout, with the session
  list beside the conversation and no session tabs. The Web and Electron
  shells use it. VS Code gets a narrow layout with the important actions at
  the top, designed in 030. A narrow layout for small browser windows is a
  later addition.
- **2026-12-13 — Markdown:** plain text initially; basic Markdown is the
  first follow-up after the walking skeleton.
- **2026-12-13 — Names:** `packages/frontend-web-ui`
  (`@crystal-lattice/frontend-web-ui`) and `web/crystal-lattice-web`. The
  Electron and VS Code shell names stay proposals until their plans are
  approved.
- **2026-12-13 — Specification locations:** capability name `frontend-ui` for
  both specifications, at `docs/development/specifications/frontend-ui/` and
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.
- **2026-12-13 — Lint and format:** `tsc --noEmit`, Prettier, and ESLint, with
  configuration committed for the new web package and shell.
- **2026-12-13 — Technical specification:** the web UI specification includes
  a technical specification, first written as soon as the platform boundary
  exists (010 step 6) and extended as the work proceeds.
- **2026-12-13 — Requirement style:** a portable requirement states what a
  user can expect, not how it is met. Exact styling, such as a monospace font
  for all message text, is an implementation detail; it is a requirement only
  where the choice is the expectation, as for code blocks and plain-text
  views. Qualities such as legibility and customizability are stated as
  nonfunctional requirements. Automated evidence links its test. A behavior
  that needs neither a requirement nor a test is left out.
- **2026-12-13 — Scope of the specification work:** per-view passes that
  refine the first-draft requirements from each view of the reference
  implementations are not part of this task. The first version is
  deliberately minimal.
- **2026-12-13 — Proceed:** continue with the Electron and VS Code shells on
  this version of the web-based UI.
- **2026-12-13 — Contrast, decided:** the human directed a lighter gray
  surface, darker gray text, and tool output on that surface with a
  recognizable outline. Applied in the shared theme on 2026-12-13. Primary
  and danger as text, and input outlines, remain open.
- **2026-12-13 — SDK browser fix:** the shared SDK's transports default to a
  function that calls the global `fetch`, so they run in a browser. Approved
  after a real-browser run showed that the detached default fails there.
- **2026-12-15 — Electron requests:** the message-channel transport lives in
  the shared SDK, as a transport that takes a `send` function and carries no
  Electron code, so the VS Code shell reuses it unchanged. In the Electron
  shell a request travels from the renderer over a narrow bridge to the main
  process, which performs it; the renderer has no network access.
- **2026-12-15 — After the first look at the VS Code shell:** three
  observations became approved changes. (1) In the narrow layout, the
  conversation, the sessions, and the connection become pages of their own,
  and the message range and the agent choice become popovers. (2) Text comes
  from an open set of named roles, derived from two bases; in VS Code,
  message text takes the editor's font size and the other text
  `window.fontSize`; Markdown headings follow a named heading scale. (3)
  Markdown is added as a task of its own (035), with react-markdown and
  remark-gfm, KaTeX for math, and highlight.js with a chosen list of
  languages; which packages render it and with what parameters is each
  shell's choice. In VS Code, file references open, including file names in
  backticks. A command opens the UI in an editor tab, which reverses an
  exclusion of the VS Code plan. Thirteen portable requirements were added
  for this, FUI-031 to FUI-043. The first two groups are executed by 030's
  adjustment plan.
- **2026-12-15 — VS Code plan approved:** the extension host performs every
  request; the UI opens as a view in the side bar; the theme follows the VS
  Code theme by mapping the shared tokens, judged at the first look, with the
  shared default theme as the fallback; the current packaging and test tools
  are used, with Node 22.12 declared, as in the Electron shell. The narrow
  layout is an action bar, the conversation, and two dialogs. Excluded: an
  editor-area panel, a status-bar item, contributed keybindings and settings,
  workspace-trust customization, secret storage, more than one view, and
  publication.
- **2026-12-15 — Web links in the desktop application:** the requirement to
  open a web link in the system browser stays open in the specification until
  the UI shows a link. It is checked with real links at that stage.
- **2026-12-15 — Electron plan approved:** macOS only, as a universal build.
  Secondary windows, automatic updates, tray, Markdown, and the provider
  browser-login callback receiver stay out of the first Electron delivery.
- **2026-12-26 — The delivery's green lights:** `develop` may be merged
  into the worktree branch to keep it current; the published build is made
  from `develop` or `main` (the user changed decision 1 of the list of
  2026-12-26 to this, and "mostly" agrees with the rest of its
  recommendations); `develop` and `main` are no longer read-only for this
  task, with care for concurrent modifications and merges on them; commits
  may be made in `internal/`, the modifications already there included
  (asked about when unclear, and the user is told of each); the bridge and
  first-run worktrees are watched for modifications that bear on this task,
  which are integrated, possibly by a merge, with the user's confirmation.
  Applying anything to AWS still waits for the user's go on the exact change.

- **2026-12-29 — The public CI stays fast:** it does not run every test. It
  is to gain, and nothing more: the UI package's unit tests (8 seconds
  here) and its type check (6); the web app's unit tests (2), its type
  check (3), and its production build (under 1); the Electron and the VS
  Code type checks (3 each); and a check that no source sits under a name
  the repository ignores, which would have caught the defect of 2026-12-29.
  It does not gain the end-to-end suites, the bridge's suites with their
  toolchain, or more of Python than the unit tests it runs. The additions
  are made with `050`'s shared verification, not before.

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
  tasks live in `.vscode/tasks.json`. No Node version is pinned in the
  repository (corrected 2026-12-13: an earlier note claiming an `.nvmrc` was
  wrong); the mobile application requires Node 20 or newer, and the
  development machine runs Node `v20.19.5` through nvm.
- **Fact:** No workspace package or application uses Vite, Tailwind, Electron,
  or shadcn/ui today; only `landing_page` uses Tailwind.
- **Fact (2026-12-13):** Workspace packages define no lint, format, or
  typecheck scripts. Applications run `eslint .` and `tsc --noEmit`, and no
  ESLint or Prettier configuration is committed in the repository.
- **Fact (2026-12-13):** The shared SDK sources have no Node-only imports,
  `process`, `Buffer`, or `require` outside the integration tests. They have
  only been bundled by Metro and run in Node, not yet by a browser bundler.
- **Fact:** This work runs on branch `task/20261211-crystal-lattice-web-ui` in
  the worktree `ai-agent-platform-worktrees/20261211-crystal-lattice-web-ui`,
  cut from `develop` (the integration branch; `main` is the release branch),
  until the branch merges. The main checkout and other worktrees hold
  unrelated in-progress work.
- **Coordination risk:** In-progress bridge-login and branding work also edits
  `server.py`, the Authentik blueprint, and bridge deployment documents. 040
  edits the same files, so it must re-read them when it starts and expect to
  reconcile with `develop`.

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
- **Fact (2026-12-13):** The bridge HTTP router already answers the CORS
  preflight for `/bridge/v1/*` (204) and sends
  `access-control-allow-origin: *` with the bridge token headers allowed
  (`bridge-elixir/lib/bridge/http_router.ex`). A browser on another origin can
  therefore call the versioned HTTP routes without bridge changes; it uses
  headers, not cookies. Whether the identity provider's token endpoint admits
  the Web app's origin is still unverified (040).
- **Fact:** Mobile uses the HTTP bridge mode for all bridge records by
  default; WebSocket and hybrid modes exist only behind a development
  preference, and there is no automatic fallback between them
  (`bridge-elixir/AGENTS.md` section 3.3). Its default bridge URL is
  `https://bridgedemo.crystallattice.dev`.
- **Fact:** The server's `/__test/*` routes are registered only when it runs
  with `--enable-test-control`.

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
- **Fact (2026-12-13):** The documentation site is built from maintained
  sources: `docs_site/packages.toml` registers each documented package and
  `docs_site/mkdocs.yml` lists specification pages in its navigation
  explicitly. A new page needs both. Never edit `docs_site/prepared` or
  `docs_site/dist`; `npm run docs:build` builds the site.
- **Constraint:** Task requirements and specification requirements are
  independent. This task requires the specifications to exist, reviews them,
  and may link their requirement IDs; its checklists are not templates for
  their requirement sets. This follows the repository rule that a task links
  relevant requirement IDs without becoming a second specification
  (`docs/development/crystal-lattice-documentation.md`).
- **Fact (secondary sources, December 2026):** shadcn/ui defaults to Base UI
  for new projects and still supports Radix. Base UI is at a stable 1.x.
  Verify package names and CLI flags at scaffolding time.

### Names

Approved 2026-12-13:

- `packages/frontend-web-ui` — `@crystal-lattice/frontend-web-ui`
- `web/crystal-lattice-web`

Confirmed with the 020 plan, 2026-12-15:

- `desktop/crystal-lattice-desktop-electron`

Confirmed with the 030 plan, 2026-12-15:

- `vscode/crystal-lattice-vscode`

Requirement IDs:

- `FUI-###` for the portable specification, with no completion state
- `WUI-###` for the web UI specification, including its platform-specific
  sections, with completion state

**Found while testing (2026-12-20), fixed in the shared UI.** The user
reports: the page hangs at "Connecting", and nothing stops it. Two defects in
`useConnection`: an attempt waited for the server's answer with no limit (a
server that accepts the connection and never answers kept it pending for
good), and while connecting the page offered no control. Now an attempt ends
after ten seconds with the reason, and the page offers "Stop". The mobile
app has neither; it is recorded in `145` as a candidate. Rows `FUI-045`,
`WUI-045`, `WUI-046`. Not done: stopping the request itself (the direct
transport has no abort); the attempt is abandoned, and its answer is ignored.

**Decisions of the user (2026-12-20):**

- `Q13` (whether the new subtasks gate this task's completion) stays open.
- The web build's size warning: split the Markdown libraries into chunks.
- Stopping a connection request itself: no shared-SDK change for now.
- Before the other features, the user wants to finish the tasks about
  deployment.
- **Answers for `040` (2026-12-20):** `Q3`, a separate subdomain of
  `crystallattice.dev` (name confirmed by the user: `app.crystallattice.dev`);
  `Q4`, configurable allowed origins, with local addresses and the subdomain
  among them, and `--web` configuring it automatically (delivered by `037`);
  `Q9`, approved and widened: the bridge and automatic discovery in the
  shared Web app as well, and the available connection types configurable
  per shell. `Q5` stays for the spike.

**After the commits (2026-12-20), at the user's request:**

- **The web build's size warning is gone.** The web shell's build splits the
  libraries into chunks by what they are: the Markdown pipeline (128 kB), the
  syntax highlighter (162 kB), React (181 kB), the math renderer (258 kB), and
  the page (398 kB), where one chunk held 1,130 kB before. Type-check, lint,
  and format pass. Not completed: a load of the split build in a real browser
  engine (my check was cut off by its own cleanup).
- **Two tasks for a server on a port,** in the root task file:
  `Server: Start on port` runs the server with the interpreter selected in
  the editor, in the workspace folder, with the flags of the `server` script
  and the port asked for; `Web: Start against the server` starts the web
  shell's dev server with its proxy aimed at that port (the proxy's default
  is `127.0.0.1:8080`, which is why the web shell could reach no other
  server). The server task is not run by me: it needs the editor's selected
  interpreter, which my shell does not have.
- **Cross-origin access on the server: not done, proposed.** The server has
  none; the web shell in development needs none, since its dev server
  proxies. A built web page served from another origin would. A proposal
  waits for the user (an allowed-origins setting, off by default).

## Subtasks

- [ ] `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`
- [x] `tasks/20261211-crystal-lattice-web-ui/020-electron-shell.md` (closed 2026-12-15; opening a web link is deferred until the UI shows a link) Update 2026-12-21: the deferred link is closed by the end-to-end test, so nothing is open.
- [ ] `tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md` Update 2026-12-21: documents and the verification on the final sources are done; your second look, the review, and the acceptance remain.
- [ ] `tasks/20261211-crystal-lattice-web-ui/035-markdown-rendering.md` Update 2026-12-21: documents and the verification on the final sources are done; your first look, the review, and the acceptance remain.
- [ ] `tasks/20261211-crystal-lattice-web-ui/038-desktop-shell-connection-modes.md` - Planned on 2026-12-21: every connection type of the desktop app, from the app shell. Draft; its plan is written when its turn comes.
- [x] `tasks/20261211-crystal-lattice-web-ui/039-vscode-connect-to-workspace-server.md` - Planned and approved on 2026-12-21: the extension connects by itself to a server that runs for the workspace. Execution started and finished the same day; the user confirmed it the same day.
- [ ] `tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md` Approved by the user on 2026-12-20, after a recheck; the server's cross-origin part is `037` now. 2026-12-23: the `--web` flag, the shipped bundle, and the refresh script are done and tested; the local sign-in environment, a server of the account, and the proof of the flow pass three times; the application's own sign-in and its suite follow.
- [ ] `tasks/20261211-crystal-lattice-web-ui/045-bridge-sign-in-levels-and-connection-types.md` Recorded on the user's word on 2026-12-26: a later follow-up, first for VS Code and Electron. Requirements and open questions only; no plan yet.
- [ ] `tasks/20261211-crystal-lattice-web-ui/050-release-lifecycle.md` Approved in part by the user on 2026-12-20: the Electron and the VS Code parts; the Web part waits for `040`.
- [ ] `tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md` (the inventory; it decides the order of `110` to `160`)
- [ ] `tasks/20261211-crystal-lattice-web-ui/110-saved-state-and-cache.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/120-pinned-actions.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/130-footers.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/140-notifications.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/145-notification-errors-in-rn-apps.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/150-action-results-and-login.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/160-rich-ui-elements.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/200-vscode-chat-context.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/210-vscode-inline-chat.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/220-vscode-code-completion.md`
- [ ] `tasks/20261211-crystal-lattice-web-ui/230-vscode-config-helper.md`
- [x] `tasks/20261211-crystal-lattice-web-ui/036-vscode-development-loop.md` - Planned on 2026-12-19 and approved on the same day ("go"); executed on 2026-12-20, with one requirement open for the user's run.
- [x] `tasks/20261211-crystal-lattice-web-ui/037-server-cross-origin-access.md` - Planned on 2026-12-20: the server's cross-origin access, taken over from `040`. Its plan is approved by the user (2026-12-20); the work is done the same day, except the test against a started server, which is blocked by a missing plugin descriptor in this worktree (see its completion notes).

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
| F10 | Done before the task closes; the owning subtask is named when it is taken up |
| N1, N2, N4 | 010 |

Portable requirements added on 2026-12-15: FUI-031, FUI-032, and FUI-040 to
FUI-042 are owned by the adjustment plan of 030; FUI-033 to FUI-039 and
FUI-043 by 035.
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

**Other work that bears on this task (2026-12-21, read only).**

- `tasks/20260821-modular-bridge-access-platform` in the worktree
  `20261213-bridge-sign-in`: the sign-in platform, in motion (ten commits
  beyond `develop`, 46 uncommitted paths). For `040`; see there.
- `tasks/20261218-first-run-install-and-start` (its `060` is being written):
  the release path on the download domain, signing, build machines, and
  Crystal Lattice Manage. For `050` and `038`; see there.
- `internal/` of the main checkout: the private operations repository
  (`OPERATIONS.md`: services and domains, servers, configuration and
  credentials, deployment, Route 53 and TLS at the gateway), a repository of
  its own with its own remote. For the delivery of `040`. Read so far. The
  operational record of the delivery belongs there, and is written there on
  the user's word, as a change of that repository. 2026-12-26, the user:
  commits may be made there, the modifications already present included;
  nothing is pushed without their word.
- 2026-12-26, the user: `develop` and `main` are no longer read-only for
  this task. Care on them: fetch first, fast-forward only, never a force
  push, and merge again when another has moved the branch. The bridge and
  the first-run worktrees stay read-only, and are watched for modifications
  that bear on this task; those are integrated, possibly by a merge, with
  the user's confirmation.

**Order changed by the user (2026-12-21):** the complete release pipeline
(`050`) comes now, reusing the release workflow of the first-run work; the
desktop app stays separate from the management application. The paperwork
for `020`, `030`, and `035` and the rest of `040` follow it.
