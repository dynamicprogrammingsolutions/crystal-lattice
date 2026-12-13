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

**Layout.** `desktop/crystal-lattice-desktop-electron/` with:

- `electron/main.ts`: application lifecycle, window creation, an application
  menu, and IPC handlers for host capabilities.
- `electron/preload.ts`: a `contextBridge` API exposing only the adapter
  operations (key-value storage, open external URL).
- `electron/adapters.ts`: the `PlatformAdapters` implementation that calls
  the preload bridge.
- `renderer/`: a Vite renderer build that renders `CrystalLatticeApp` with
  the Electron adapters, reusing the renderer entry pattern from 010.
- Packaging configuration for `electron-builder`.

**Renderer loading.** The main process serves the built renderer over a
registered custom scheme with a stable origin (for example
`app://crystal-lattice`), marked standard and secure. A stable origin also
gives the server CORS allowlist (040, Q4) one exact Electron origin to admit.

**Storage.** The packaged renderer keeps using IndexedDB through the web
adapter, which persists in Electron's user-data partition. The preload bridge
carries storage only if that proves insufficient.

**Direct LAN connections.** Step 1 of execution is a spike: load the renderer
from the custom scheme in a packaged-like build and call a plain-HTTP private
address. Primary approach if blocked: enable Chromium's allow-insecure-content
behavior for this application, which loads only its own content. Fallback: a
main-process `Transport` proxy reached over IPC, which also keeps the server
origin allowlist unnecessary for Electron. Record the outcome in the portable
specification's capability matrix and in the web UI specification's Electron
platform section.

**Exclusions for this subtask.** Secondary windows (the reference desktop
opens many separate windows), automatic updates, tray integration, and the
provider browser-login callback receiver (Q8).

**Tests.** An end-to-end test drives the real application binary with
Playwright's Electron support against a server started by the shared harness:
connect, create or open a session, send, and observe the streamed reply. The
same test covers that storage survives an application restart. The plain-HTTP
LAN case is covered against a server bound to a non-loopback interface where
the runner allows it, otherwise by the named manual check.

### Steps

- [ ] Spike the renderer origin and plain-HTTP access; record the outcome and
  choose the approach.
- [ ] Scaffold the Electron shell (main, preload, adapters, renderer build)
  and its scripts (dev, build, start, test, typecheck, lint).
- [ ] Implement the window, menu, custom-scheme loading, storage, and
  open-external adapters.
- [ ] Add renderer build packaging configuration for the approved platform
  matrix and produce an unsigned packaged build.
- [ ] Add the end-to-end test on the real application binary and the
  real-server harness.
- [ ] Add the Electron capability row and portable direct-connection behavior
  to the portable specification; record the renderer origin, how the portable
  requirements apply to Electron, platform-specific requirements, and state in
  the web UI specification's Electron platform section; write package README
  and agent guidance.

### Implementation decisions and open questions

- **Q1 (from the parent):** platform matrix for the first release.
- **Q8 (from the parent):** provider browser-login callback receiver now or
  at parity. Recommended: parity.
- **Plain-HTTP LAN access (after spike):** Chromium opt-out versus a
  main-process proxy. The proxy is the more robust boundary; the opt-out is
  the smaller change.
- **Exclusions (confirm):** no secondary windows, automatic updates, or tray
  in the first delivery.

### Documentation

- New: `desktop/crystal-lattice-desktop-electron/README.md` and
  `AGENTS.md`.
- Updated, portable: `docs/development/specifications/frontend-ui/`
  (Electron capability row and portable behavior notes; no completion state).
- Updated, the web UI specification's Electron platform section:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`
  (how the portable requirements apply to Electron, the renderer origin, and
  platform-specific requirements with completion state).
- Updated: root `README.md` and root `AGENTS.md` entries added in 010.
- Release documentation is owned by 050.

### Task checklist

- [ ] Spike completed and approach recorded
- [ ] Electron shell scaffolded with scripts
- [ ] Window, menu, renderer loading, and adapters implemented
- [ ] Unsigned packaged build produced per platform
- [ ] End-to-end test on the application binary passing
- [ ] Portable and web UI specifications, README, and agent guidance updated

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Hosts the shared UI unchanged and completes the core loop | End-to-end test launches the real application binary, connects to a harness-started server, sends a message, and observes the streamed reply; inspection shows the renderer entry differs from the Web shell only by adapters |
| Host adapters (persistent storage, external links, window basics) | End-to-end test asserts stored state survives a restart; component tests cover the adapter bridge; manual check of external links and menu |
| Security defaults and narrow preload bridge | Inspection of window and preload configuration; the renderer content security policy is asserted in the end-to-end test |
| Direct plain-HTTP LAN connections | Spike record plus automated test where the runner allows a non-loopback bind, otherwise the named manual check |
| Packaged build launches and completes the loop | The end-to-end test runs against the packaged output, not the development server |

### Additional implementation verification

- Manual: install and launch the unsigned packaged build on each target
  platform and complete the core loop against a LAN server.
