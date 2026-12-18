# Web UI foundations and walking skeleton

Create the shared DOM UI package and the Web shell, run the reference apps'
core loop against a real server through the existing shared SDK, and write
the first version of the portable UI specification and of the web UI
specification from what the reference implementations do.

## Requirements checklist

- [x] A shared DOM UI workspace package provides the component library,
  application shell, theme tokens, and platform-adapter boundaries, built with
  React 19, TypeScript, Vite, Tailwind CSS, and shadcn/ui components on Base
  UI primitives.
- [x] The Web shell mounts the shared UI unchanged and completes the core loop
  against a real server through the production SDK path: direct connection,
  session list, session transcript with streamed assistant, tool, and
  reasoning content, and composing and sending a message.
- [x] Platform-specific capabilities, starting with key-value storage, are
  injected through adapters so the same shell can run under other hosts.
- [x] The application shell separates views from layout: a host selects the
  layout, and version 1 implements the desktop layout, with the session list
  beside the conversation and no session tabs.
- [x] The first version of the portable UI specification exists at the
  cross-package specification location. As numbered portable requirements
  that carry no completion state, it describes surfaces and navigation, the
  layout model, the connection model by reference, message rendering,
  transcript and composer behavior, the theme contract, and nonfunctional
  qualities. It also states the per-host platform capability matrix and the
  design principles, such as test identifiers.
- [x] The shared UI package holds the web UI specification, which records how
  the portable requirements apply to it and its platform-specific
  requirements, and its technical contract in a technical specification that
  is first written as soon as the platform boundary exists. It carries
  separate implementation, verification, and documentation states. Platform
  specifics form a clearly separated layer inside it (separate sections, or
  separate pages when they grow large) that can be split out later.
- [x] New behavior is covered by component tests and by at least one
  real-backend integration test that renders the production UI over the
  public HTTP API with the production transport and backend.
- [x] The user can choose the agent for a new session when the server offers
  more than one, as the reference applications do.
- [x] The user can set the start and the end of the loaded message range,
  the "Message limit" of the reference applications, and the range is kept
  per session while the UI runs.
- [x] The new package and shell have README and agent guidance sufficient to
  install, run, test, and build them, and their documentation is registered
  in the documentation site.

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

## Supporting details

- **Fact:** The core loop is already expressed by shared, DOM-agnostic code:
  `FetchTransport`, `RestAgentBackend`, `useSessionsController`,
  `useChatController` (default history range `DEFAULT_HISTORY_RANGE`),
  `useSessionEvents`, `useAgentsController`, and `loadConnections` /
  `saveConnections` with `ManualConnectionRecord`.
- **Fact:** The shared `Theme` interface is declared in
  `packages/frontend-rn-components/src/theme.ts`, which has a React Native
  peer dependency, so the DOM package cannot import it without pulling React
  Native in.
- **Fact:** Message display-content selection is shared
  (`selectDisplayContent`, `selectSingleLineContent`). The role dispatch rules
  and collapsed-by-default tool and reasoning behavior are specified in
  `mobile/crystal-lattice-control-rn/AGENTS.md` section 2.
- **Fact:** The real-backend harness
  (`packages/frontend-sdk/src/integration/harness.ts`) exports
  `startBackendServer`, `startBackendViaCLI`, `startBridgeForE2E`,
  `startCloudOrchestratorForE2E`, and test transports. It is not exported from
  the SDK index; existing consumers follow their own import pattern.
- **Fact:** Existing non-hosted integration tests, for example
  `packages/frontend-sdk/src/integration/__tests__/sessionRequestStatus.integration.test.ts`,
  run without provider credentials. They use the core-packaged
  `deterministic_stream` provider, which streams text chunks and makes no
  tool calls. The SDK's `backend.integration.test.ts` obtains a tool result
  through the existing `inject_pending_tool_call` test-control route.
- **Fact:** `startBackendServer` uses `PYTHON` when set, else the `.venv` of
  the repository root it finds by walking up to the directory containing
  `core/python`, else `python`. It waits for `/api/hello`, and the
  `/__test/*` routes exist only under `--enable-test-control`. The worktree
  has no `.env`; non-hosted tests do not need one, and the hosted suites used
  in 040 do.
- **Fact:** `scripts/repo_run.py` runs commands in the repository Python
  environment and needs an existing `.venv` or an active `VIRTUAL_ENV`
  (`npm run install:venv`, then `npm run install:all`).
- **Fact:** Workspace packages are source-only (`main` points at
  `src/index.ts`, no build step). Tailwind class detection must therefore scan
  the shared package's sources from the consuming shell.
- **Fact:** Workspace packages define no lint, format, or typecheck scripts.
  The mobile and desktop applications run `eslint .` and `tsc --noEmit`, and
  their `tsc` covers the workspace sources they consume. No ESLint or
  Prettier configuration is committed anywhere in the repository (searched
  2026-12-13).
- **Fact:** The shared SDK sources have no Node-only imports, `process`,
  `Buffer`, or `require` outside the integration tests, and `BridgeTransport`
  uses the global `WebSocket` or an injected factory. The SDK has only been
  bundled by Metro and run in Node, never by a browser bundler.
- **Fact:** `chat-transcript-navigation` and
  `frontend-connection-lifecycle` already specify transcript behavior and the
  connection model. The portable specification links to them.
- **Fact:** The connection-lifecycle specification is a target with partial
  implementation: the SDK has no shared lifecycle controller yet. The mobile
  connection setup keeps the active transport until the candidate validates,
  and cancellation invalidates the attempt before cleanup
  (`mobile/crystal-lattice-control-rn/AGENTS.md` section 3).
- **Fact:** Reference default light theme values are in `defaultLightTheme`
  in `packages/frontend-rn-components/src/theme.ts`.
- **Decision:** Several frontends may implement the portable specification, so
  its requirements carry no completion state. Completion is tracked in the
  web UI specification held by `packages/frontend-web-ui`, which references
  the portable requirement IDs. Platform specifics are the third layer:
  clearly separated sections (or pages when large) inside the web UI
  specification, with a later option to split.
- **Constraint:** Task requirements and specification requirements are
  independent; the parent task records the decision. Do not derive
  specification requirements mechanically from the task checklists or treat
  the task as owning them.
- **Fact:** A package specification that refines a cross-package specification
  lives at `<package>/docs/development/specifications/<capability>/` and must
  link the broader specification without silently weakening it
  (`docs/development/crystal-lattice-documentation.md`).
- **Fact:** The documentation site is assembled from maintained sources:
  `docs_site/packages.toml` registers each documented package and
  `docs_site/mkdocs.yml` lists specification pages in its navigation
  explicitly. A new page is not in the published navigation until both are
  updated. Never edit `docs_site/prepared` or `docs_site/dist`.
- **Fact:** Requirement rows use a fixed state vocabulary: implementation
  (`Not started`, `In progress`, `Implemented`, `Deferred`, `Removed`),
  verification (`Unverified`, `Automated`, `Human verified`,
  `Not applicable`), and documentation (`Pending`, `Documented`,
  `Not applicable`), from `docs/development/crystal-lattice-documentation.md`.
- **Constraint:** Creating a new cross-package specification requires explicit
  approval of its scope, location, and file set
  (`docs/development/documentation.md`). Approving this plan is that approval
  for both specifications.
- **Fact:** This work runs on branch `task/20261211-crystal-lattice-web-ui` in
  the worktree `ai-agent-platform-worktrees/20261211-crystal-lattice-web-ui`,
  cut from `develop`, until the branch merges.
- **Constraint:** The main checkout and other worktrees hold unrelated
  in-progress work. Do not stage, revert, or reformat work that is not part
  of this task.

## Execution plan

Status: Approved

### Design

**Packages and responsibilities**

- `packages/frontend-web-ui` (`@crystal-lattice/frontend-web-ui`, private,
  source-only like the other workspace packages):
  - `src/ui/`: shadcn/ui-style component sources on Base UI primitives,
    styled with Tailwind utilities over CSS-variable tokens. Only the
    components the core loop needs are added.
  - `src/theme/`: CSS custom properties for the color roles and typography
    scale of the shared `Theme` interface, a light default, and a React hook
    that exposes resolved values. The role names mirror the React Native
    `Theme` without importing that package; the portable specification is the
    record that keeps the two aligned.
  - `src/platform/`: the `PlatformAdapters` interface (key-value store, open
    an external URL, optional capabilities declared unavailable by default)
    and the default web implementation backed by IndexedDB with a
    localStorage fallback.
  - `src/app/`: `CrystalLatticeApp`, the connection, sessions, and
    conversation views, message renderers, the composer, and navigation state.
  - `src/styles/`: the Tailwind entry and token stylesheet that shells import.
- `web/crystal-lattice-web`: a Vite shell whose entry renders
  `CrystalLatticeApp` with the web adapters. It sets a relative base so the
  build can be served from any origin or path.

**Composition.** A shell supplies a `backend` built from SDK pieces, the
platform adapters, and a layout. The application package never reads
`window`, `navigator`, or host globals at its top level; browser access stays
inside the web adapter implementation. The Electron and VS Code shells (020,
030) reuse the renderer entry pattern.

**Styling.** Tailwind v4 is configured in CSS. Each shell's entry stylesheet
imports Tailwind, the shared package's stylesheet, and declares the shared
package's `src` as a content source. If class detection across workspace
source does not work reliably, the package exports a shared Vite and Tailwind
preset instead; either way the component sources stay in the package.

**Components.** The shadcn CLI is written for applications. If it cannot
initialize inside a source-only package, it runs against the Web shell, and
the generated component sources and `components.json` aliases move into the
shared package.

**Layouts.** The views (connection, sessions, conversation) are built once. A
layout decides how they are arranged and where the important actions sit, and
the host selects it. Version 1 implements one layout, the desktop layout: a
sidebar holding the connection switcher and the session list beside the
conversation, with no session tabs and no history or watchlist rail. The Web
and Electron shells use it. The narrow layout VS Code needs, with the
important actions at the top, is designed in 030 against this boundary. A
narrow layout for small browser windows is a later addition.

**Core loop data flow.** The connection view takes a server address, builds
`FetchTransport` and `RestAgentBackend` as a candidate, validates it with
`listAgents()`, and only then makes it the active backend and persists a
`ManualConnectionRecord` through the SDK connection store, so a failed
attempt leaves the current connection untouched. The sessions view uses
`useSessionsController`. The conversation view uses `useChatController` with
the shared default history range plus `useSessionEvents` for streaming,
following the reference apps' composition. Production rows and action
triggers carry stable test identifiers based on entity or action IDs.

**Message rendering, version 1.** One dispatcher and one small component per
role (user, system, tool, assistant). Display content is chosen with
`selectDisplayContent`. Tool results and assistant reasoning are separate
collapsible blocks, collapsed by default with a short hint. Text is plain
text with preserved whitespace in a monospace family, which is what the
reference apps show for message text.

**Transcript, version 1.** A native DOM scroll container, newest at the
bottom, that follows the bottom while streaming only when the user is already
at the bottom. The fuller contract stays owned by
`chat-transcript-navigation`.

**Specifications.** Three layers:

1. The generic frontend UI specification (portable, at
   `docs/development/specifications/frontend-ui/`) states what any Crystal
   Lattice UI must do and is written from the reference implementations. Its
   requirements carry no completion state because several frontends may
   implement it.
2. The web UI specification (at
   `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`)
   records how the portable requirements apply to the web-based UI and its
   technical details, with completion state.
3. The platform-specific specification stays inside the web UI specification
   as clearly separated sections, one per platform (Web, Electron, VS Code).
   A section moves to its own page when it grows large, and a platform
   specification can later be split into its own specification.

Later subtasks (020, 030, 040, 050) add behavior to the portable
specification, and application, technical details, platform requirements, and
state to the web UI specification.

**Tests.** Component tests use Vitest with jsdom and Testing Library. The
real-backend integration test starts a real server with the shared harness
(`startBackendServer`), renders `CrystalLatticeApp` over `FetchTransport` and
`RestAgentBackend`, and asserts on what the user sees. It uses the
credential-free deterministic stream provider that the SDK's non-hosted
integration tests use, and the existing test-control injection that the
SDK's `backend.integration.test.ts` uses to obtain a real tool result. It
lives in the package's own integration test directory with its own Vitest
integration config, matching the SDK's convention.

**Test-environment risk.** Rendering React needs a DOM environment while the
harness needs Node. Under Vitest's jsdom environment, Node's `fetch` can be
incompatible with jsdom's `AbortSignal` and `AbortController`. One small
request verifies this before the full test is written; the alternatives are
happy-dom or a per-file environment override.

**Technical specification.** Its first useful point is step 6, right after
the package layout and the `PlatformAdapters` contract exist and before views
are built on them. That contract is what the later steps and the Electron and
VS Code shells depend on, so it is written down while it is designed instead
of being reconstructed from code later. The technical specification then
grows with the work: shell composition after the Web shell runs, and the test
setup after the tests exist.

**Worktree environment.** A new worktree has no installed dependencies. Setup
installs the npm workspaces and creates the worktree's own Python environment
(`python -m venv .venv`, then the editable installs of the core and
application packages). The harness starts the backend with the worktree's
`.venv` when present. Using another checkout's environment would run that
checkout's sources instead of this branch's.

**Agent choice and message range (added on 2026-12-13, after the
specification review).** Both follow the reference applications. The mobile
application asks which agent a new session uses when the server offers more
than one, then creates the session with `createSession({ agentId })`. Both
reference applications have a "Message limit" action that opens a "Message
range" dialog with Start and End fields, defaulting to `-50` and empty,
applied through the SDK's `setHistoryRangeFromRangeText` and
`loadMessagesFromRangeText`. This UI has no actions menu yet, so "New
session" opens the picker from the sessions view and a "Message limit"
action sits in the conversation header. Two limits of this version: the
picker lists agent identifiers, because display titles need application
configuration that is not loaded yet, and the range is kept per session only
for as long as the UI runs, where the reference applications also persist
it. The SDK's range parser treats non-numeric text as empty, so the dialog
validates its fields itself.

### Steps

- [x] 1. Set up the worktree environment: install the npm workspaces and
  create the worktree Python environment.
- [x] 2. Confirm the toolchain on the repository Node version, the current
  Base UI package name, and the shadcn CLI flags for Base UI.
- [x] 3. Scaffold `packages/frontend-web-ui` and `web/crystal-lattice-web` in
  the root workspaces with Vite, TypeScript, Tailwind v4, and shadcn/ui
  initialized on Base UI.
- [x] 4. Add theme tokens, the shared stylesheet, and the components the core
  loop needs.
- [x] 5. Define `PlatformAdapters` and implement the web key-value store.
- [x] 6. Write the first technical specification: package responsibilities,
  shell composition, the `PlatformAdapters` contract, the styling and build
  approach, and the layout model.
- [x] 7. Implement the connection, sessions, and conversation views, message
  renderers, and composer in the desktop layout.
- [x] 8. Implement the Web shell entry and its scripts (dev, build, preview,
  test, typecheck, lint, format).
- [x] 9. Add component tests and the real-backend integration test, and
  record the test setup in the technical specification.
- [x] 10. Write the portable specification and the web UI specification, and
  link the portable one from the development index.
- [x] 11. Agent choice for a new session, following the reference
  applications: when the server offers more than one agent, "New session"
  opens a picker; with one agent the session is created directly. Add
  component tests.
- [x] 12. Message limit, following the reference applications: an action in
  the conversation header opens a "Message range" dialog with Start and End
  fields; Apply loads that range through the SDK, and the range is kept per
  session while the UI runs. Add component and real-backend tests.
- [x] 13. Write the package README and agent guidance, add the root README
  and agent-guide pointers and root scripts, and register the new pages in
  the documentation site sources.
- [x] 14. Run the verification lane (typecheck, lint, format, tests,
  production build, documentation site build) and record the evidence.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 1 | Approve this plan and decide the remaining item in the decisions section. Approval also authorizes creating the two new specifications. | Waits |
| 2. First look | After step 8 | Use the running Web shell in a real browser against your local server, complete the core loop, and judge the desktop layout and the default styling | Waits |
| 3. Specification review | After step 10 | Review the portable specification, the web UI specification, and its technical specification | Waits |
| 4. Completion acceptance | After step 14 | In a real browser, try the agent picker and the message range; confirm the manual checks; review the README and agent guidance; request commits if you want them | Ends |
| On demand | Any step | Answer a question I raise: a change to shared SDK code, a change outside the planned locations, or a finding that contradicts an approved decision | Waits |

Every step not listed in the table runs without a checkpoint. Commits are made
only when you ask; natural points are after steps 3, 8, 9, and 11.

### Implementation decisions and open questions

Decided on 2026-12-13 and recorded in the parent task: the desktop layout
first with no session tabs and layouts selected per host; plain text before
Markdown; the package and shell names; and the specification locations.

- **Lint and format (decided 2026-12-13):** `tsc --noEmit` in the Web shell
  as the required gate, plus Prettier and a small ESLint flat config committed
  for the new package and shell only.
- **Technical specification timing (decided 2026-12-13):** first written at
  step 6, when the platform boundary exists (see Design).
- **Navigation (local):** in-memory navigation state inside the application
  package. URL routing is deferred until 040 needs a login redirect target.
- **Test environment (verify first):** jsdom with Node `fetch` may not mix;
  see the test-environment risk in Design.
- **Dark mode and final visual design (exclusion):** out of scope. Tokens make
  both possible later; default shadcn styling with the reference color roles
  is the starting look.
- **Platform layer (decided; file layout is a local choice):** one clearly
  separated section per platform inside the web UI specification. Exact file
  names are chosen while writing it, and a section becomes its own page when
  it grows large.

### Documentation

- New, portable specification:
  `docs/development/specifications/frontend-ui/index.md` (purpose, status,
  ownership, scope, relationship to other specifications, and the behavior
  sections listed in the requirements, including the layout model) and
  `docs/development/specifications/frontend-ui/requirements.md` (`FUI-###`
  portable requirement statements only, with no implementation, verification,
  or documentation state).
- Updated: `docs/development/index.md` lists the new portable specification.
- New, the web UI specification:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/index.md`
  (how the portable requirements apply to this UI and a clearly separated
  platform-specific section per platform: Web, Electron, VS Code), its
  `technical-spec.md` (first written at step 6 with the package
  responsibilities, shell composition, `PlatformAdapters` contract, styling
  and build approach, and layout model; extended with the proven shell
  composition and the test setup), and its `requirements.md` (`WUI-###`
  rows, including the platform-specific ones, that reference the portable
  `FUI-###` IDs they apply and carry implementation, verification,
  documentation, and primary evidence).
- New: `packages/frontend-web-ui/README.md` and
  `packages/frontend-web-ui/AGENTS.md`; `web/crystal-lattice-web/README.md`.
- Updated: root `README.md` architecture overview and root `AGENTS.md` gain
  short, accurate entries for the new package and shell.
- Updated, documentation site sources: `docs_site/packages.toml` registers
  the new package (and the Web shell if it carries documentation), and
  `docs_site/mkdocs.yml` lists the new specification pages in its navigation.
  The generated `docs_site/prepared` and `docs_site/dist` trees are never
  edited.

### Task checklist

- [x] Worktree environment installed
- [x] Toolchain confirmed and packages scaffolded
- [x] Tokens, stylesheet, and core components in place
- [x] Platform adapters and web key-value store implemented
- [x] First technical specification written
- [x] Desktop layout with core loop views, message renderers, and composer
      implemented
- [x] Web shell entry and scripts in place
- [x] Human checkpoint 2 passed: first look confirmed by you
- [x] Component tests and real-backend integration test passing
- [x] Portable specification and the web UI specification written and linked
- [x] Human checkpoint 3 passed: the three specification documents reviewed
      by you
- [x] README, agent guidance, root pointers, and documentation site
      registration written
- [x] Verification lane, including the documentation site build, run and
      evidence recorded
- [x] Human checkpoint 4 passed: completion accepted by you

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Shared DOM UI package on the approved stack | Typecheck and lint pass; the first `vite build` of the Web shell succeeds, which is also the first time a browser bundler sees the shared SDK; inspection shows component sources on Base UI primitives in the package |
| Web shell completes the core loop on the production SDK path | Real-backend integration test: production `CrystalLatticeApp` over `FetchTransport` and `RestAgentBackend` against a server started by the shared harness; asserts session created and listed, sent request, streamed assistant content rendered, tool result rendered collapsed. Also your real-browser run at checkpoint 2 with your own provider configuration |
| Platform capabilities injected | Component tests render the shell with a test adapter; integration test runs on the web adapter; inspection shows no host-global access at package top level |
| Views separated from layout, desktop layout first | Inspection shows the shell receives its layout from the host; component tests render the same views under a second, test-only arrangement at the layout boundary; your first look at checkpoint 2 confirms the desktop layout |
| Portable specification without completion state | Your review at checkpoint 3: the portable requirements contain no state columns or progress notes and match the reference implementations; link from `docs/development/index.md` resolves |
| Web UI specification with completion state and a separated platform layer | Your review at checkpoint 3: the portable requirements this UI applies are referenced from `WUI-###` rows that carry implementation, verification, and documentation states; platform specifics are clearly separated sections |
| Technical specification written at the platform boundary | Your review at checkpoint 3: it describes the package responsibilities, shell composition, `PlatformAdapters` contract, styling and build approach, layout model, and test setup as implemented |
| Agent choice for a new session | Component tests: the picker opens with more than one agent and the session is created with the chosen one; with one agent the session is created directly; your check in a real browser at checkpoint 4 |
| Message limit | Component test: Apply requests the chosen start and end, and the range is kept per session; real-backend test: after limiting to the last message, only that message is in the transcript; your check in a real browser at checkpoint 4 |
| Component and real-backend coverage | Component test run and the integration test run exit successfully |
| README, agent guidance, and documentation site registration | Your review at checkpoint 4; documented commands run as written; the documentation site build succeeds and lists the new pages |

Requirements whose evidence comes from you stay incomplete until that
checkpoint is passed.

### Additional implementation verification

- The first Vite build is the first time a browser bundler sees the shared
  SDK. A failure there is raised at once rather than worked around quietly.
- Manual, checkpoint 2: run the Web shell in a real browser against
  `crystal-lattice --server` and complete the core loop.
- Manual, checkpoint 4: I serve the production build from a subpath of an
  unrelated static server; you confirm it loads and runs.

## Implementation Notes

- **2026-12-13 — Status:** plan approved with `tsc`, Prettier, and ESLint. Steps
  1 to 8 are executed. Human checkpoint 2 passed: the user tried the UI and
  accepted it as a first experience. Steps 9 and 10 are executed. The
  human reviewed the specifications at checkpoint 3 and the review's changes
  are applied. All fourteen steps are executed. Execution is stopped at
  human checkpoint 4, completion acceptance.
- **Environment (step 1).** The worktree has its npm workspaces and its own
  `.venv` with the editable installs of the core and application packages. The
  integration harness resolves that `.venv`.
- **Operating constraint (learned the hard way).** Background commands start
  in the main checkout, not in this worktree. Prefix every command, background
  or not, with an explicit `cd` to the worktree. Three misfired background
  installs ran in the main checkout; one left its `node_modules` incomplete,
  which was restored with `npm ci` there. Verified afterwards: `npm ls --all`
  clean, the main `.venv` intact, no tracked file touched.
- **Toolchain (step 2).** Versions are in the technical specification. Two
  constraints decided them: the current Vitest 5 and jsdom 31 require Node 22
  while the machine runs Node 20.19.5, and typescript-eslint does not support
  TypeScript 7. The repository pins no Node version; an earlier note claiming
  an `.nvmrc` was wrong and is corrected in the parent task.
- **React types must be a single copy.** Two versions of `@types/react` in the
  tree (a nested 19.2.10 and a root 19.3.3) made Base UI's prop types
  incompatible with React's. Both packages now use `^19.2.10` and resolve to
  the one root copy.
- **shadcn CLI 4.24.1 (step 3).** Base UI is selected with `-b base`; the
  preset is `nova`. `init` requires a framework, so it ran once with a
  temporary `vite.config.ts` that was removed; `add` then works in the package
  without it. `components.json` maps the `ui` alias to `src/ui`.
- **Styling (step 4).** `@source '..'` in the package stylesheet works: a shell
  imports one stylesheet and Tailwind detects the classes used in the package.
  The shared preset fallback was not needed.
- **Local decisions.** No bundled web font (system font stack). The `shadcn`
  package is a dev dependency; only its stylesheet is used at build time.
  Package sources use relative imports. `noUnusedLocals` and
  `noUnusedParameters` are off because the type-check includes SDK sources.
  ESLint's `react-hooks` recommended config includes the compiler rules; two
  findings were fixed by deriving state from its key instead of setting it in
  an effect.
- **Plan gap found and closed (step 8).** A page served by the dev server is
  on another origin than the server, and the server sends no CORS headers, so
  a direct connection from the dev page is blocked by the browser. The dev
  server now proxies the SDK's API path prefixes to `CRYSTAL_LATTICE_DEV_API`,
  and the shell prefills the connect form with the page's own address in
  development. Server CORS and the `--web` flag remain in 040.
- **Lockfile.** 464 entries added and none removed. 25 existing packages were
  re-resolved to newer versions their ranges already allow, because the new
  dependencies require them. An `npm dedupe` attempt was reverted. The
  existing workspace suites pass on the result: frontend-sdk 442 tests
  including the new transport regression test, frontend-sdk-react 31,
  frontend-rn-components 76.
- **Finding and fix: the SDK's transports did not run in a browser.** They kept
  a detached reference to `fetch` and called it as a method; a browser rejects
  that with `Illegal invocation`. Found by a real-browser run, not by type
  check, lint, or build. The same default was in `FetchTransport`,
  `HttpBridgeTransport`, and `CloudTransport`. With the user's approval, all
  three now default to `globalFetch` in
  `packages/frontend-sdk/src/transport/`, with a regression test that fails
  when a transport is given a detached reference. The first workaround in the
  web adapter was removed.
- **Verification so far.** `ui:tsc`, `ui:lint`, `ui:format`, `web:tsc`,
  `web:lint`, `web:format`, and `web:build` pass. The production build mounts
  in headless Chrome. A one-off headless Chrome run over the DevTools protocol
  completed the core loop through the dev proxy against a server running the
  deterministic stream provider: connect, list sessions, create a session,
  send, and see the streamed reply become a message. That driver script was
  temporary and is not retained.
- **Tests (step 9).** 26 component tests and 2 real-backend tests pass, and
  both suites passed twice in a row. The real-backend tests render the
  production UI against a server started by the shared harness: connect, a
  created session listed, a reply observed while streaming and then as a
  message, the draft cleared, and a real tool result collapsed until opened.
  They run in Node with a DOM added by a setup file, because the plain DOM
  test environment hands the UI an abort controller that Node's `fetch`
  rejects; this was the test-environment risk recorded in the plan.
- **Found by the tests and fixed.** A race in the connection logic: a
  connection made before saved connections finished loading was overwritten
  by the stored list, leaving the UI connected but shown as not connected.
  Fixed and covered by a regression test. A tool message without a server
  summary showed no hint when collapsed. The Connect button now connects
  through its own handler instead of relying on form activation behavior.
- **Evidence boundary.** No credential-free provider emits reasoning, so
  reasoning in an in-progress reply is verified at component level only.
  Append, a failed request's error display, scroll following, the keyboard
  shortcuts, the dev proxy, and serving the build from a subpath have no
  automated test; their requirement rows say so.
- **Specifications (step 10).** The portable specification has 37 requirements
  (`FUI-001` to `FUI-037`) with no completion state. The web UI specification
  has one `WUI` row per applied portable requirement plus six platform rows
  (Web, Electron, VS Code). Two facts came from the source while writing:
  the mobile session list has no selected-row highlight, and creating a session
  there asks which agent to use first, which this UI does not do yet
  (`WUI-004` in progress). Markdown is a reference behavior, so it is a
  portable requirement that this UI has not started by decision.
- **Commits.** Five commits were made with the user's approval, through the
  first specifications.
- **Checkpoint 3 review and what it changed.** The human found padded tables
  hard to read, wanted automated evidence to link its test, judged some
  requirements not worth a requirement or a test, and ruled that exact styling
  is an implementation detail rather than a portable requirement.
  - Prettier aligns Markdown tables and has no option to stop, so Markdown is
    now excluded from Prettier in both packages.
  - The portable set went from 37 requirements to 30. Seven were left out and
    their content moved to design principles, the scope statement, or the
    technical specification; three pairs were merged; one was split; three
    nonfunctional requirements were added (theme customizable without
    changing components, legible text, fixed-width font for code blocks and
    plain-text views). IDs were renumbered before their first publication.
  - The web UI specification has 34 rows: one per applied portable
    requirement and four platform rows. Every automated row links its test by
    name; a script confirmed each linked name is an exact test name.
  - Five tests were added: a failed request's error, Append, the keyboard
    shortcuts, and two comparisons of the theme with the React Native source
    file, read as text. The comparison was checked by changing one value in
    that file and seeing the test fail on that role.
  - Requirement wording in this task was aligned with the approved inventory
    (the scope change the human approved).
- **Finding from the nonfunctional pass.** In the reference palette, secondary
  text on the background is about 2.9:1 contrast, where WCAG AA asks 4.5:1
  for normal text. `WUI-029` is in progress until that is decided.
- **Awaiting the human.** Confirmation of the revised specifications, and the
  visual and interactive checks marked `Unverified`.
- **Scope added on 2026-12-13.** After the specification review the human
  asked for two additions before checkpoint 4, for a basic but functional
  first version: agent choice for a new session (`WUI-005`), and a message
  range the user sets (`WUI-021`, expanded). They are steps 11 and 12; the
  documentation and verification steps moved to 13 and 14.
- **Agent choice and message range (steps 11 and 12).** Both are implemented
  with the shared SDK's own calls: `createSession({ agentId })`, the agents
  controller, `setHistoryRangeFromRangeText`, and `loadMessagesFromRangeText`.
  A dialog primitive from the component library was added for them.
  - Finding and fix: the SDK caches agents by key. With a constant key, a
    second server would have been offered the first server's agents. The key
    now names the connection, and a test covers switching between two
    servers that offer different agents.
  - With one agent the session is created with that agent, which is closer
    to the reference than creating it without one. The picker shows the
    titles the server provides, and falls back to identifiers.
  - Six component tests and one real-backend step were added. The real
    server confirms that limiting to the newest message leaves only that
    message in the transcript.
  - Two limits remain, as planned: the range is kept only while the UI runs,
    and is not persisted.
- **Checkpoint 2 (passed 2026-12-13).** The user ran the dev server at
  `http://127.0.0.1:5173/`, proxied to their own server on port 57889. To
  start it again: `CRYSTAL_LATTICE_DEV_API=http://127.0.0.1:57889 npm run
  web:dev`, then open the page and press Connect.
- **Documentation and registration (step 13).** Written: the package README
  and `AGENTS.md`, the Web shell README and `AGENTS.md`. Root `README.md` and
  `AGENTS.md` gained additive pointers only (10 and 15 lines, each anchored to
  an existing line, because unrelated work in the main checkout touches these
  files). The package is registered in `docs_site/packages.toml` and its pages
  in `docs_site/mkdocs.yml`. Registering a package means approving it in the
  site's registry guard (`docs_site/tests`), which now lists it too.
  - The documentation named `ui:format` and `web:format`, which did not
    exist. Both root scripts were added; every documented command was then
    run as written.
  - Evidence links were first written as reference-style definitions. The
    site's prepare script rewrites inline links only, so the build reported
    36 unresolved links. They are inline relative references now, and the
    build turns them into repository links to the test files.
- **Verification lane (step 14).** Type check, lint, format, and build pass
  for both packages; 38 component tests and 2 real-backend tests pass; the
  documentation site builds and its 19 tests pass.
  - The documentation build is two steps, per `docs_site/README.md`: the
    prepare script, then `npm run docs:build`. This worktree's Python
    environment has no `mkdocs`, so the build command was pointed at the
    main checkout's existing environment for that one command, read-only,
    with bytecode writing disabled. Nothing was installed.
  - The site build prints 14 warnings, all in pages that predate this work
    (plugin development and bridge deployment pages). None concerns the new
    pages.
- **Found by the lane and fixed.** The dialog primitive added for agent
  choice and the message range imported through the `@` alias, which only
  resolves inside the package. It broke the Web shell's type check and its
  production build, while the package's own checks stayed green. Rewritten to
  a relative import. ESLint now rejects alias imports in package sources;
  the rule was checked by putting the defect back and seeing it fail.
- **Real-browser check of the build from a subpath.** The production build
  served under `/web/` on a plain static server loads its script relative to
  the page and mounts in headless Chrome with no console error, exception, or
  failed load. A one-off run, not a retained test.
- **Operating mistake, corrected.** A helper script opened this file for
  writing before computing its new content, and a failed anchor left it
  empty. It was restored from the last commit, which held all content; only
  the ticks being applied at that moment were redone. Rule: compute first,
  write last, and never write an empty file.
- **Ready for checkpoint 4.** Two addresses are served for the human:
  `http://127.0.0.1:5173/` (development page, proxied to the human's own
  server on port 57889) for the agent picker, the message range, and the
  visual checks; and `http://127.0.0.1:4174/web/` (the production build under
  a subpath) for the load check. From the second address a connection is not
  expected to work, because that origin has no proxy to a server.
- **Checkpoint 4 (2026-12-13).** The human chose to proceed to the Electron
  and VS Code shells with this version. Three things were decided or asked:
  - The secondary text contrast is poor and is to be corrected. A proposal
    with measured values was requested first; legibility (`WUI-029`) stays
    in progress until it is decided.
  - Per-view specification passes are not part of this task. The first
    version is deliberately minimal.
  - The manual checks of this checkpoint were not individually reported, so
    their rows stay `Unverified`. Completion notes follow the contrast
    decision.
- **Contrast corrected (2026-12-13).** The human's direction, applied in the
  shared theme so every frontend gets it: a lighter gray surface, darker gray
  text, and tool output on that surface with a recognizable outline.
  - Values: the gray surface `#F2F2F7` becomes `#F7F7FA` (background and
    alternate surface); secondary and muted text `#8E8E93` become `#636366`;
    the tool bubble takes the gray surface; its outline role, which the
    reference applications already share between tool and system bubbles,
    `#E5E5EA` becomes `#8E8E93`.
  - Measured: secondary and muted text 2.9 → 5.6:1 on the app background and
    3.3 → 6.0:1 on a white panel; bubble outlines 1.1 → 3.1:1.
  - Two contrast tests were added to the theme tests and were checked by
    putting the old values back. The three copies of the values (the shared
    React Native theme, the web reference values, the tokens) agree, and the
    shared package's own 76 tests still pass.
  - Not reached by this change, and awaiting the human's decision: primary as
    text (3.8:1), the white label on the primary fill (4.0:1), danger as text
    (3.6:1), and input outlines (1.3:1). `WUI-029` stays in progress.
  - The mobile and desktop applications take the new values through the
    shared package when their dependencies are reinstalled.
- **Adjustments after the contrast change (2026-12-13).** The human reviewed
  the result and asked for four adjustments, all applied.
  - The server host and port inputs are no longer gray: they were
    transparent over a gray container and now carry the white surface.
  - Reasoning shows a one-line preview while collapsed, as `Reasoning: …`,
    like the desktop application. This is a requirement change: `FUI-015`
    now states the preview. It is covered by three component tests.
  - The user bubble is full width; the width cap of 85 percent is gone.
  - Text sides are aligned, not element sides: bubbles extend into the gutter
    by their own padding, so the text inside lines up with plain text on both
    sides.
  - Evidence boundary: the preview is tested. The other three are visual.
    The built stylesheet contains the new rules and the old width cap is
    gone, and they await the human's look.
- **Box standard (2026-12-15).** The human set one standard for every box and
  had it applied to the messages: 8px padding inside the box, the box edge
  8px from its list edge, and text 16px in; other values kept. The padding is
  one named value, `--cl-box-padding`, read by the session row and every
  bubble. The session list already matched.
  - Measured in a real browser against the human's own server, read-only:
    session row, user bubble, and tool bubble all match the standard;
    messages are 12px apart and session rows 2px apart; plain assistant text
    is 16px in, level with the text inside bubbles.
  - Found by measuring: the user bubble had a 10px corner radius from a
    different class than the other boxes. It is 8px now.
  - A system bubble was not in the measured session. It uses the same
    classes as a tool bubble.

## Completion Notes

### Outcome

The web-based UI foundations are complete: the shared package
`packages/frontend-web-ui`, the Web shell `web/crystal-lattice-web`, the two
specifications, and the documentation and site registration. Completion was
accepted at checkpoint 4, and the look was accepted on 2026-12-15 after the
palette correction and the first-look adjustments. The Electron shell (020)
and the VS Code shell (030) build on this.

### Requirement evidence

| Requirement | State | Evidence |
| --- | --- | --- |
| Shared package with the approved stack | Complete | `packages/frontend-web-ui`; type check, lint, and build pass |
| Web shell completes the core loop on the production SDK path | Complete | Real-backend tests in `src/integration/coreLoop.integration.test.tsx`; your first look at checkpoint 2 |
| Capabilities injected through adapters | Complete | The `PlatformAdapters` contract; the Electron shell consumes it unchanged |
| Views separated from layout; desktop layout first | Complete | Component tests render the same views under a layout; your first look |
| Portable specification without completion state | Complete | `docs/development/specifications/frontend-ui/`; your review at checkpoint 3 |
| Web UI specification with completion state and a separated platform layer | Complete | `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`; your review at checkpoint 3 |
| Component tests and a real-backend integration test | Complete | 41 component tests and 2 real-backend tests pass |
| Agent choice for a new session | Complete | Component tests for the picker; the real-backend test |
| User-set message range | Complete | Component tests for the dialog; the real-backend test |
| README, agent guidance, and site registration | Complete | Your review at checkpoint 4; the documentation site builds and its 19 tests pass |

### Verification performed

Recorded in the Implementation Notes and in the commit history of 010: type
check, lint, format, and build for the package and the Web shell; the
component and real-backend tests; the documentation site tests and build;
and real-browser runs for the subpath mount, the SDK `fetch` fix, and the
box spacing.

### Plan deviations and findings

- The SDK's transports called a detached `fetch`, which fails in a browser.
  Fixed in the SDK, with a regression test.
- A race in the connection hook could drop a connection made before the
  saved connections loaded. Fixed, with a regression test.
- The palette was corrected on your direction after the first look, and
  four visual adjustments followed. A one-line reasoning preview became a
  requirement change.
- Markdown is excluded from the shared Prettier run in both packages,
  because Prettier pads requirement tables.
- An `@/` alias import from a generated component broke the Web shell's
  build; package sources use relative imports, and lint enforces it.
- A helper of mine truncated this task file once; it was restored from the
  last commit and nothing was lost.

### Deferred

- `WUI-029`: primary and danger used as text, the white label on the primary
  fill, and input outlines, remain below what WCAG AA asks. You accepted the
  palette as it is on 2026-12-15; the measured values stay recorded.
- `WUI-030`: a fixed-width font for code blocks and a plain-text view waits
  for Markdown.
- `WUI-101`: serving the build from a subpath rests on a one-off
  real-browser run, not a retained test.
- A narrow layout for small browser windows.
- Per-view passes on the specification: not part of this task, by decision.
