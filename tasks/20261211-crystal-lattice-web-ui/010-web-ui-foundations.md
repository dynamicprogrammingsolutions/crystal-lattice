# Web UI foundations and walking skeleton

Create the shared DOM UI package and the Web shell, run the reference apps'
core loop against a real server through the existing shared SDK, and write
the first version of the portable UI specification and of the web UI
specification from what the reference implementations do.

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
- [ ] The shared UI package holds the web UI specification, which records how
  the portable requirements apply to it, its technical details, and its
  platform-specific requirements, with separate implementation, verification,
  and documentation states. Platform specifics form a clearly separated layer
  inside it (separate sections, or separate pages when they grow large) that
  can be split out later.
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
- **Constraint:** Creating a new cross-package specification requires explicit
  approval of its scope, location, and file set
  (`docs/development/documentation.md`). Approving this plan is that approval
  for both specifications.
- **Constraint:** Other checkouts may hold unrelated in-progress changes. Do
  not stage, revert, or reformat work that is not part of this task.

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

**Worktree environment.** A new worktree has no installed dependencies. Setup
installs the npm workspaces and creates the worktree's own Python environment
(`python -m venv .venv`, then the editable installs of the core and
application packages). The harness starts the backend with the worktree's
`.venv` when present. Using another checkout's environment would run that
checkout's sources instead of this branch's.

### Steps

- [ ] 1. Set up the worktree environment: install the npm workspaces and
  create the worktree Python environment.
- [ ] 2. Confirm the toolchain on the repository Node version, the current
  Base UI package name, and the shadcn CLI flags for Base UI.
- [ ] 3. Scaffold `packages/frontend-web-ui` and `web/crystal-lattice-web` in
  the root workspaces with Vite, TypeScript, Tailwind v4, and shadcn/ui
  initialized on Base UI.
- [ ] 4. Add theme tokens, the shared stylesheet, and the components the core
  loop needs.
- [ ] 5. Define `PlatformAdapters` and implement the web key-value store.
- [ ] 6. Implement the connection, sessions, and conversation views, message
  renderers, and composer.
- [ ] 7. Implement the Web shell entry and its scripts (dev, build, preview,
  test, typecheck, lint).
- [ ] 8. Add component tests and the real-backend integration test.
- [ ] 9. Write the portable specification and the web UI specification, and
  link the portable one from the development index.
- [ ] 10. Write the package README and agent guidance, and add the root
  README and agent-guide pointers and root scripts.
- [ ] 11. Run the verification lane (typecheck, lint, tests, production
  build) and record the evidence.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 1 | Approve this plan and decide the open items in the decisions section. Approval also authorizes creating the two new specifications. | Waits |
| 2. First look | After step 7 | Use the running Web shell in a real browser against your local server, complete the core loop, and judge the default styling and the responsive layout | Waits |
| 3. Specification review | After step 9 | Review the portable specification and the web UI specification | Waits |
| 4. Completion acceptance | After step 11 | Confirm the manual checks and review the README and agent guidance; request commits if you want them | Ends |
| On demand | Any step | Answer a question I raise: a change to shared SDK code, a change outside the planned locations, or a finding that contradicts an approved decision | Waits |

Every step not listed in the table runs without a checkpoint. Commits are made
only when you ask; natural points are after steps 3, 7, 8, and 10.

### Implementation decisions and open questions

Items marked for approval are decided at human checkpoint 1. You may instead
defer the responsive layout to checkpoint 2 and judge it on the running UI.

- **Responsive layout (user-visible, for approval):** recommended: on wide
  viewports show the session list beside the conversation; on narrow
  viewports show one view at a time with back navigation, like the mobile
  tabs. The alternative is a fixed wide layout in version 1.
- **Navigation (local):** in-memory navigation state inside the application
  package. URL routing is deferred until 040 needs a login redirect target.
- **Markdown (for approval):** version 1 renders plain text. Basic Markdown
  is the first follow-up after the skeleton, not part of this subtask.
- **Dark mode and final visual design (exclusion):** out of scope. Tokens make
  both possible later; default shadcn styling with the reference color roles
  is the starting look.
- **Names (for approval):** `packages/frontend-web-ui` /
  `@crystal-lattice/frontend-web-ui` and `web/crystal-lattice-web`.
- **Specification locations (for approval):** capability name `frontend-ui`,
  giving `docs/development/specifications/frontend-ui/` for the portable
  specification and
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/` for
  the web UI specification with its platform-specific sections.
- **Platform layer (decided; file layout is a local choice):** one clearly
  separated section per platform inside the web UI specification. Exact file
  names are chosen while writing it, and a section becomes its own page when
  it grows large.

### Documentation

- New, portable specification:
  `docs/development/specifications/frontend-ui/index.md` (purpose, status,
  ownership, scope, relationship to other specifications, and the behavior
  sections listed in the requirements) and
  `docs/development/specifications/frontend-ui/requirements.md` (`FUI-###`
  portable requirement statements only, with no implementation, verification,
  or documentation state).
- Updated: `docs/development/index.md` lists the new portable specification.
- New, the web UI specification:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/index.md`
  (how the portable requirements apply to this UI, technical details, and a
  clearly separated platform-specific section per platform: Web, Electron,
  VS Code) and its `requirements.md` (`WUI-###` rows, including the
  platform-specific ones, that reference the portable `FUI-###` IDs they
  apply and carry implementation, verification, documentation, and primary
  evidence).
- New: `packages/frontend-web-ui/README.md` and
  `packages/frontend-web-ui/AGENTS.md`; `web/crystal-lattice-web/README.md`.
- Updated: root `README.md` architecture overview and root `AGENTS.md` gain
  short, accurate entries for the new package and shell.

### Task checklist

- [ ] Worktree environment installed
- [ ] Toolchain confirmed and packages scaffolded
- [ ] Tokens, stylesheet, and core components in place
- [ ] Platform adapters and web key-value store implemented
- [ ] Core loop views, message renderers, and composer implemented
- [ ] Web shell entry and scripts in place
- [ ] Human checkpoint 2 passed: first look confirmed by you
- [ ] Component tests and real-backend integration test passing
- [ ] Portable specification and the web UI specification written and linked
- [ ] Human checkpoint 3 passed: both specifications reviewed by you
- [ ] README, agent guidance, and root pointers written
- [ ] Verification lane run and evidence recorded
- [ ] Human checkpoint 4 passed: completion accepted by you

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Shared DOM UI package on the approved stack | Typecheck and lint pass; `vite build` of the Web shell succeeds; inspection shows component sources on Base UI primitives in the package |
| Web shell completes the core loop on the production SDK path | Real-backend integration test: production `CrystalLatticeApp` over `FetchTransport` and `RestAgentBackend` against a server started by the shared harness; asserts session created and listed, sent request, streamed assistant content rendered, tool result rendered collapsed. Also your real-browser run at checkpoint 2 with your own provider configuration |
| Platform capabilities injected | Component tests render the shell with a test adapter; integration test runs on the web adapter; inspection shows no host-global access at package top level |
| Portable specification without completion state | Your review at checkpoint 3: the portable requirements contain no state columns or progress notes and match the reference implementations; link from `docs/development/index.md` resolves |
| Web UI specification with completion state and a separated platform layer | Your review at checkpoint 3: the portable requirements this UI applies are referenced from `WUI-###` rows that carry implementation, verification, and documentation states; platform specifics are clearly separated sections |
| Component and real-backend coverage | Component test run and the integration test run exit successfully |
| README and agent guidance | Your review at checkpoint 4; documented commands run as written |

Requirements whose evidence comes from you stay incomplete until that
checkpoint is passed.

### Additional implementation verification

- Manual, checkpoint 2: run the Web shell in a real browser against
  `crystal-lattice --server` and complete the core loop.
- Manual, checkpoint 4: I serve the production build from a subpath of an
  unrelated static server; you confirm it loads and runs.
