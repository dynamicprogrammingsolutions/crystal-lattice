# Electron desktop shell

Wrap the shared UI in an Electron desktop application for macOS (and any
further platform approved in Q1) that replaces the React Native macOS desktop
application as the Crystal Lattice desktop product.

## Requirements checklist

- [ ] An Electron desktop application hosts the shared UI unchanged, using the
  same renderer code as the Web shell, and completes the core loop against a
  real server.
- [ ] Electron platform adapters provide what the core loop needs from the
  host: storage that persists across restarts, opening external links in the
  system browser, and basic application integration (one main window with the
  packaged renderer, an application menu, and the "Crystal Lattice" product
  name).
- [ ] The renderer runs with Electron's security defaults (context isolation,
  no Node integration in the renderer, a content security policy) and host
  capabilities are exposed only through a narrow preload bridge.
- [ ] Direct connections to local-network servers over plain HTTP work in the
  Electron shell.
- [ ] A packaged desktop build for each platform in the approved matrix (Q1)
  launches outside the development tooling and completes the core loop.

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

Depends On: `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`

## Supporting details

- **Fact:** The current desktop application is
  `desktop/crystal-lattice-control-desktop-rn` (React Native macOS). Its
  release path is a signed, notarized universal DMG published through a
  two-stage GitHub workflow (`.github/workflows/desktop-release.yml`) using
  the `APPLE_TEAM_ID` organization variable and a Developer ID Application
  identity.
- **Fact:** The reference desktop owns a localhost callback receiver for
  provider browser logins (`src/browserAuth/`). The SDK contract is
  `SessionBrowserAuthNativeAdapter` in `packages/frontend-sdk`. Whether the
  first Electron delivery includes it is Q8.
- **Fact:** The shared SDK `Transport` is request-shaped
  (`request({ method, path, headers, body, timeoutMs, signal })`), so a
  main-process request proxy would be a small adapter if one is needed.
- **Fact:** The real-backend harness
  (`packages/frontend-sdk/src/integration/harness.ts`) can start a server for
  an end-to-end test.
- **Assumption (verify by spike):** A renderer loaded from a secure custom
  scheme is a secure context, so Chromium's mixed-content rules are expected
  to block `fetch` to plain-HTTP private addresses unless the packaged app
  opts out. Whether Chromium's allow-insecure-content switch covers `fetch`,
  or a main-process proxy is required, is unknown until tested.
- **Constraint:** Signing, notarization, the bundle identifier, and
  publication are owned by 050. This subtask produces an unsigned packaged
  build.

## Execution plan

Status: Draft

### Design

**Package.** `desktop/crystal-lattice-desktop-electron`, added to the root
workspaces by its exact path:

- `electron/main.ts`: application lifecycle, one main window, an application
  menu, the renderer protocol, and IPC handlers for the two host capabilities.
- `electron/preload.ts`: a `contextBridge` API with exactly three operations:
  key-value get, set, and delete; open an external URL; and send one request.
- `electron/transport.ts`: the main-process side of the request operation.
- `src/adapters.ts`: the `PlatformAdapters` for Electron, built on the bridge.
- `src/main.tsx`: the renderer entry. It mounts `CrystalLatticeApp` with the
  Electron adapters and the default desktop layout.
- Packaging configuration for `electron-builder`.

**Security boundary.** The window keeps Electron's defaults: context
isolation on, no Node integration in the renderer, and a content security
policy that allows scripts only from the app's own origin and no network
connections from the renderer. The renderer never talks to the network; a
request travels over the bridge to the main process.

**Requests.** The direct backend is the shared `RestAgentBackend` over a
message-channel transport: the backend logic stays in the renderer, and only
the HTTP request runs in the main process. Timeouts are resolved in the
transport with the shared timeout rules; a cancel message aborts the request
in the main process.

**Where the transport lives.** Recommended: in the shared SDK as a transport
that takes a `send` function and knows nothing about Electron. The VS Code
shell can then reuse it unchanged. This is shared SDK code, so it is a
decision for the human. The alternative keeps it in the Electron package
until 030 needs it.

**Renderer loading.** The main process serves the built renderer from a
registered custom scheme with a stable origin, marked standard and secure,
using `protocol.handle`. Because the renderer makes no network requests of
its own, the origin does not need a CORS exception from the server (040).

**Storage.** The packaged renderer keeps the web storage adapter (IndexedDB,
with the localStorage fallback), which persists in the app's user-data
directory across restarts. The preload bridge carries storage only if the
persistence test shows a problem.

**Spike (step 1).** A throwaway check, outside the repository's sources,
confirms two facts before anything is built: that a renderer from the app's
origin cannot fetch a plain-HTTP server directly, and that the same request
succeeds through the main process. The outcome is recorded in this task. If
the first fact turns out false, the human is asked before the design changes,
because the security boundary depends on it.

**Exclusions for this subtask.** Platforms other than macOS; secondary
windows, which the reference desktop opens; automatic updates; tray
integration; signing, notarization, and publication (050); the provider
browser-login callback receiver (Q8); Markdown.

**Tests.**

- Unit tests (Vitest) for the Electron adapters and the bridge contract, and
  for the message-channel transport with a recorded `send` function.
- An end-to-end test launches the real application with Playwright's Electron
  support, against a server started by the shared harness: connect, create a
  session, send, and observe the streamed reply; the stored connection
  survives an application restart; the renderer's security configuration is
  read back and asserted. The test runs against the packaged output on macOS.
- A plain-HTTP request to a server on a non-loopback interface is covered by
  the test where the runner allows the bind, otherwise by the named manual
  check.

### Steps

- [ ] 1. Run the spike outside the repository's sources; record the outcome
  and settle the request approach.
- [ ] 2. Add the message-channel transport with unit tests, in the location
  the human approved.
- [ ] 3. Scaffold the package: main, preload, bridge, adapters, renderer
  entry, scripts, and the quality gates (`tsc`, Prettier with Markdown
  excluded, ESLint) with root scripts.
- [ ] 4. Implement the window, menu, renderer loading, storage, and
  open-external adapters, with their unit tests.
- [ ] 5. Add the end-to-end test on the real application and the real-server
  harness.
- [ ] 6. Add packaging configuration for macOS and produce an unsigned
  packaged build; make the end-to-end test run against it.
- [ ] 7. Record the Electron platform facts in the portable specification;
  update the web UI specification's Electron section, its requirement rows,
  and the technical specification; write the package README and agent
  guidance; add root pointers; register the package in the documentation
  site.
- [ ] 8. Run the verification lane, including the documentation site build
  and its tests, and record the evidence.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 1 | Approve this plan and decide the open items below | Waits |
| 2. Approach after the spike | After step 1 | Confirm the request approach if the spike changed the picture | Waits |
| 3. First look | After step 4 | Launch the app on your Mac, complete the core loop against your server, and judge it | Waits |
| 4. Specification review | After step 7 | Review the Electron section of the web UI specification and the two README and guidance files | Waits |
| 5. Completion acceptance | After step 8 | Launch the unsigned packaged build and complete the core loop; accept completion | Ends |
| On demand | Any step | Answer a question I raise: a change to shared SDK code, a change outside the planned locations, or a finding that contradicts an approved decision | Waits |

### Implementation decisions and open questions

- **Q1 (platform matrix).** Recommended: macOS only in this subtask, as a
  universal build, because the current desktop product is macOS-only and the
  development machine is a Mac. Other platforms follow when 050 sets the
  matrix.
- **Location of the message-channel transport.** Recommended: the shared SDK.
  It carries no Electron code, 030 reuses it, and it is unit-tested with a
  recorded `send` function. The alternative keeps it in the Electron package.
- **Q8 (provider browser-login callback receiver).** Recommended: at parity,
  not in this subtask.
- **Exclusions (confirm):** secondary windows, automatic updates, tray, and
  Markdown stay out of the first Electron delivery.
- **Contrast.** Electron inherits the shared theme. The correction proposed
  in 010 should land before or during this subtask, so the packaged build
  does not ship the low-contrast palette.

### Documentation

- New: `desktop/crystal-lattice-desktop-electron/README.md` and `AGENTS.md`.
- Updated, portable: `docs/development/specifications/frontend-ui/` gains the
  Electron facts the spike establishes, in the platform table. No completion
  state.
- Updated, the web UI specification's Electron platform section and its
  requirement rows (`WUI-201` and the rows that change state on Electron):
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.
- Updated: root `README.md` and root `AGENTS.md` entries, additive.
- Updated: the documentation site registry, its navigation, and its registry
  guard test, as in 010.
- Release documentation is owned by 050.

### Task checklist

- [ ] Spike completed and outcome recorded
- [ ] Message-channel transport implemented with unit tests
- [ ] Electron shell scaffolded with scripts and quality gates
- [ ] Window, menu, renderer loading, and adapters implemented with unit tests
- [ ] End-to-end test on the real application passing
- [ ] Unsigned packaged macOS build produced; end-to-end test runs against it
- [ ] Portable and web UI specifications, README, agent guidance, root pointers, and site registration updated
- [ ] Verification lane, including the documentation site build, run and recorded
- [ ] Human checkpoint 1 passed: plan approved by you
- [ ] Human checkpoint 2 passed: approach confirmed by you
- [ ] Human checkpoint 3 passed: first look confirmed by you
- [ ] Human checkpoint 4 passed: specification reviewed by you
- [ ] Human checkpoint 5 passed: completion accepted by you

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Hosts the shared UI unchanged and completes the core loop | End-to-end test launches the real application, connects to a harness-started server, sends a message, and observes the streamed reply; inspection shows the renderer entry differs from the Web shell only by adapters |
| Host adapters: persistent storage, external links, window basics | End-to-end test asserts the saved connection survives an application restart; unit tests cover the adapters and the bridge contract; your manual check of external links and the menu at checkpoint 3 |
| Security defaults and narrow preload bridge | The end-to-end test reads back the window's security configuration and the renderer's content security policy; inspection shows the bridge exposes three operations |
| Direct plain-HTTP connections | The spike record; the end-to-end test against a server on a non-loopback interface where the runner allows the bind, otherwise the named manual check |
| Packaged build launches and completes the loop | The end-to-end test runs against the packaged output; your launch of the unsigned build at checkpoint 5 |

Requirements whose evidence comes from you stay incomplete until that
checkpoint is passed.

### Additional implementation verification

- Manual: install and launch the unsigned packaged build on macOS and
  complete the core loop against a server on your local network.
