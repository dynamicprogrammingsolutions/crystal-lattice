# Web UI foundations and walking skeleton

Create the shared DOM UI package and the Web shell, run the reference apps'
core loop against a real server through the existing shared SDK, and write
the first version of the portable UI specification and of the web-based UI's
own specification from what the reference implementations do.

## Requirements checklist

- [ ] A shared DOM UI workspace package provides the component library,
  application shell, theme tokens, and platform-adapter boundaries, built with
  React 19, TypeScript, Vite, Tailwind CSS, and shadcn/ui components on Base
  UI primitives.
- [ ] The Web shell mounts the shared UI unchanged and completes the core loop
  against a real server through the production SDK path: direct connection,
  session list, session transcript with streamed assistant, tool, and
  reasoning content, and composing and sending a message.
- [ ] Platform-specific capabilities, starting with key-value storage, are
  injected through adapters so the same shell can run under other hosts.
- [ ] The first version of the portable UI specification exists at the
  cross-package specification location and describes surfaces and navigation,
  the connection model by reference, message rendering, transcript and
  composer behavior, theme tokens, the per-host platform capability matrix,
  and test identifiers, as numbered portable requirements that carry no
  completion state.
- [ ] The web-based UI has its own package specification that records how
  each portable requirement applies to it, its technical details, and its
  platform-specific requirements, with separate implementation, verification,
  and documentation states.
- [ ] New behavior is covered by component tests and by at least one
  real-backend integration test that renders the production UI over the
  public HTTP API with the production transport and backend.
- [ ] The new package and shell have README and agent guidance sufficient to
  install, run, test, and build them.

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
  run without provider credentials.
- **Fact:** Workspace packages are source-only (`main` points at
  `src/index.ts`, no build step). Tailwind class detection must therefore scan
  the shared package's sources from the consuming shell.
- **Fact:** `chat-transcript-navigation` and
  `frontend-connection-lifecycle` already specify transcript behavior and the
  connection model. The portable specification links to them.
- **Decision:** Several frontends may implement the portable specification, so
  its requirements carry no completion state. Completion is tracked in the
  web-based UI's own package specification, which references the portable
  requirement IDs.
- **Fact:** A package specification that refines a cross-package specification
  lives at `<package>/docs/development/specifications/<capability>/` and must
  link the broader specification without silently weakening it
  (`docs/development/crystal-lattice-documentation.md`).
- **Constraint:** Creating a new cross-package specification requires explicit
  approval of its scope, location, and file set
  (`docs/development/documentation.md`). Approving this plan is that approval
  for both specifications.
- **Constraint:** The working tree is on `develop` with unrelated uncommitted
  changes. Do not stage, revert, or reformat them.

## Execution plan

Status: Draft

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

**Composition.** A shell supplies a `backend` built from SDK pieces and the
platform adapters. The application package never reads `window`, `navigator`,
or host globals at its top level; browser access stays inside the web adapter
implementation. The Electron and VS Code shells (020, 030) reuse the renderer
entry pattern.

**Styling.** Tailwind v4 is configured in CSS. Each shell's entry stylesheet
imports Tailwind, the shared package's stylesheet, and declares the shared
package's `src` as a content source. If class detection across workspace
source does not work reliably, the package exports a shared Vite and Tailwind
preset instead; either way the component sources stay in the package.

**Core loop data flow.** The connection view takes a server address, builds
`FetchTransport` and `RestAgentBackend`, validates with `listAgents()`, and
persists a `ManualConnectionRecord` through the SDK connection store. The
sessions view uses `useSessionsController`. The conversation view uses
`useChatController` with the shared default history range plus
`useSessionEvents` for streaming, following the reference apps' composition.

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

**Specifications.** The portable specification states what any Crystal
Lattice UI must do and is written from the reference implementations. Its
requirements carry no completion state because several frontends may
implement it. The web-based UI's own specification sits with the shared
package: it maps each portable requirement to how this UI applies it, records
the UI's technical details and its Web, Electron, and VS Code
platform-specific requirements, and is the only one of the two that carries
completion state. Later subtasks (020, 030, 040, 050) add behavior to the
portable specification and application, platform requirements, and state to
the UI's own specification.

**Tests.** Component tests use Vitest with jsdom and Testing Library. The
real-backend integration test starts a real server with the shared harness,
renders `CrystalLatticeApp` over `FetchTransport` and `RestAgentBackend`, and
asserts on what the user sees. It lives in the package's own integration test
directory with its own Vitest integration config, matching the SDK's
convention.

### Steps

- [ ] Confirm the toolchain on the repository Node version, the current Base
  UI package name, and the shadcn CLI flags for Base UI.
- [ ] Scaffold `packages/frontend-web-ui` and `web/crystal-lattice-web` in
  the root workspaces with Vite, TypeScript, Tailwind v4, and shadcn/ui
  initialized on Base UI.
- [ ] Add theme tokens, the shared stylesheet, and the components the core
  loop needs.
- [ ] Define `PlatformAdapters` and implement the web key-value store.
- [ ] Implement the connection, sessions, and conversation views, message
  renderers, and composer.
- [ ] Implement the Web shell entry and its scripts (dev, build, preview,
  test, typecheck, lint).
- [ ] Add component tests and the real-backend integration test.
- [ ] Write the portable specification and the UI's own specification, and
  link the portable one from the development index.
- [ ] Write the package README and agent guidance, and add the root
  README and agent-guide pointers and root scripts.

### Implementation decisions and open questions

- **Responsive layout (user-visible, needs approval):** recommended: on wide
  viewports show the session list beside the conversation; on narrow
  viewports show one view at a time with back navigation, like the mobile
  tabs. The alternative is a fixed wide layout in version 1.
- **Navigation (local):** in-memory navigation state inside the application
  package. URL routing is deferred until 040 needs a login redirect target.
- **Markdown (needs approval):** version 1 renders plain text. Basic Markdown
  is the first follow-up after the skeleton, not part of this subtask.
- **Dark mode and final visual design (exclusion):** out of scope. Tokens make
  both possible later; default shadcn styling with the reference color roles
  is the starting look.
- **Names (confirm):** `packages/frontend-web-ui` /
  `@crystal-lattice/frontend-web-ui` and `web/crystal-lattice-web`.
- **Specification locations (confirm):** capability name `frontend-ui`, giving
  `docs/development/specifications/frontend-ui/` for the portable
  specification and
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/` for
  the UI's own specification.
- **Platform-specific requirements (confirm):** one UI specification with a
  section per shell (Web, Electron, VS Code). A shell that grows apart can get
  its own package specification later.

### Documentation

- New, portable specification:
  `docs/development/specifications/frontend-ui/index.md` (purpose, status,
  ownership, scope, relationship to other specifications, and the behavior
  sections listed in the requirements) and
  `docs/development/specifications/frontend-ui/requirements.md` (`FUI-###`
  portable requirement statements only, with no implementation, verification,
  or documentation state).
- Updated: `docs/development/index.md` lists the new portable specification.
- New, the UI's own specification:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/index.md`
  (how each portable requirement applies to this UI, technical details, and
  platform-specific behavior per shell) and its `requirements.md` (`WUI-###`
  rows that reference the portable `FUI-###` IDs they apply and carry
  implementation, verification, documentation, and primary evidence).
- New: `packages/frontend-web-ui/README.md` and
  `packages/frontend-web-ui/AGENTS.md`; `web/crystal-lattice-web/README.md`.
- Updated: root `README.md` architecture overview and root `AGENTS.md` gain
  short, accurate entries for the new package and shell.

### Task checklist

- [ ] Toolchain and scaffolding confirmed and committed
- [ ] Tokens, stylesheet, and core components in place
- [ ] Platform adapters and web key-value store implemented
- [ ] Core loop views, message renderers, and composer implemented
- [ ] Web shell entry and scripts in place
- [ ] Component tests and real-backend integration test passing
- [ ] Portable specification and the UI's own specification written and
  linked
- [ ] README and agent guidance written

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Shared DOM UI package on the approved stack | Typecheck and lint pass; `vite build` of the Web shell succeeds; inspection shows component sources on Base UI primitives in the package |
| Web shell completes the core loop on the production SDK path | Real-backend integration test: production `CrystalLatticeApp` over `FetchTransport` and `RestAgentBackend` against a server started by the shared harness; asserts session created and listed, sent request, streamed assistant content rendered, tool result rendered collapsed |
| Platform capabilities injected | Component tests render the shell with a test adapter; integration test runs on the web adapter; inspection shows no host-global access at package top level |
| Portable specification without completion state | Human review of the two portable files; the portable requirements contain no state columns or progress notes; link from `docs/development/index.md` resolves |
| The UI's own specification with completion state | Human review of the two UI files: every portable requirement this UI applies is referenced from a `WUI-###` row that carries implementation, verification, and documentation states |
| Component and real-backend coverage | Component test run and the integration test run exit successfully |
| README and agent guidance | Human review; documented commands run as written |

### Additional implementation verification

- Manual: run the Web shell in a real browser against
  `crystal-lattice --server` and complete the core loop.
- Manual: serve the production build from a subpath of an unrelated static
  server and confirm it loads and runs.
