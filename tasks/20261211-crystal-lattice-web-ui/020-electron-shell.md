# Electron desktop shell

Wrap the shared UI in an Electron desktop application for macOS (and any
further platform approved in Q1) that replaces the React Native macOS desktop
application as the Crystal Lattice desktop product.

## Requirements checklist

- [x] An Electron desktop application hosts the shared UI unchanged, using the
  same renderer code as the Web shell, and completes the core loop against a
  real server.
- [ ] Electron platform adapters provide what the core loop needs from the
  host: storage that persists across restarts, opening external links in the
  system browser, and basic application integration (one main window with the
  packaged renderer, an application menu, and the "Crystal Lattice" product
  name). Implemented, except for one part that is deferred. Storage across
  restarts is proven by the end-to-end test; the menu, the window behavior,
  and the product name were checked by you on 2026-12-15. Deferred, by your
  decision: opening a link in the system browser, until the UI shows a link.
- [x] The renderer runs with Electron's security defaults (context isolation,
  no Node integration in the renderer, a content security policy) and host
  capabilities are exposed only through a narrow preload bridge.
- [x] Direct connections to local-network servers over plain HTTP work in the
  Electron shell.
- [x] A packaged desktop build for each platform in the approved matrix (Q1)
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
- **Fact:** The shared SDK `Transport` is request-shaped:
  `request({ method, path, headers, body, timeoutMs, signal })` returns
  `{ status, data }`. `RestAgentBackend` holds all endpoint logic and takes
  any `Transport`. The SDK is shipped as TypeScript sources and has no
  Node-only imports, so the Electron main process can bundle and run the
  existing `FetchTransport`.
- **Fact (2026-12-15):** `application/python/agent_terminal_app` contains no
  CORS handling. The Web shell reaches a server in development only through
  the Vite proxy, which makes the calls same-origin.
- **Fact:** The real-backend harness
  (`packages/frontend-sdk/src/integration/harness.ts`) can start a server for
  an end-to-end test.
- **Fact (spike, 2026-12-15):** A renderer loaded from the app's own origin
  cannot fetch a plain-HTTP server, on loopback or on the local network. With
  the product policy the request is blocked by `connect-src 'none'` and never
  leaves the renderer; with the policy relaxed, the engine blocks the response
  by CORS because the server sends no CORS header. The same request made by
  the main process succeeds for both addresses. Details under Implementation
  Notes.
- **Constraint:** Signing, notarization, the bundle identifier, and
  publication are owned by 050. This subtask produces an unsigned packaged
  build.

## Execution plan

Status: Approved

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

**Where the transport lives (decided 2026-12-15).** In the shared SDK, as a
transport that takes a `send` function and knows nothing about Electron, so
the VS Code shell reuses it unchanged. It is added next to the other
transports and exported with them; no existing SDK code path changes.

**Transport contract.** The shared transport sends one message per request
and awaits its reply. A request message carries an id and the request fields
the SDK already defines; the reply carries the same id and either a response
or an error. Cancelling is a second message that names the id. The
main-process side accepts `http` and `https` URLs only and runs the shared
`FetchTransport`, which applies the shared timeout rules. The transport is
written from its unit tests before the Electron side exists.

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

- Shared SDK: unit tests (Vitest) for the message-channel transport with a
  recorded `send` function. The SDK's existing suites stay green.
- Electron package: unit tests (Vitest) for the Electron adapters and the
  bridge contract.
- An end-to-end test launches the real application with Playwright's Electron
  support, against a server started by the shared harness: connect, create a
  session, send, and observe the streamed reply; the stored connection
  survives an application restart; the renderer's security configuration is
  read back and asserted. The test runs against the packaged output on macOS.
- A plain-HTTP request to a server on a non-loopback interface is covered by
  the test where the runner allows the bind, otherwise by the named manual
  check.

### Steps

- [x] 1. Run the spike outside the repository's sources; record the outcome
  and settle the request approach.
- [x] 2. Add the message-channel transport to the shared SDK, with unit
  tests, and export it.
- [x] 3. Scaffold the package: main, preload, bridge, adapters, renderer
  entry, scripts, and the quality gates (`tsc`, Prettier with Markdown
  excluded, ESLint) with root scripts.
- [x] 4. Implement the window, menu, renderer loading, storage, and
  open-external adapters, with their unit tests.
- [x] 5. Add the end-to-end test on the real application and the real-server
  harness.
- [x] 6. Add packaging configuration for macOS and produce an unsigned
  packaged build; make the end-to-end test run against it.
- [x] 7. Record the Electron platform facts in the portable specification;
  update the web UI specification's Electron section, its requirement rows,
  and the technical specification; write the package README and agent
  guidance; add root pointers; register the package in the documentation
  site.
- [x] 8. Run the verification lane, including the documentation site build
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

- **Decided (2026-12-15), platforms:** macOS only in this subtask, as a
  universal build, because the current desktop product is macOS-only. Other
  platforms follow when 050 sets the matrix.
- **Decided (2026-12-15): the message-channel transport lives in the shared
  SDK.** See the design.
- **Electron version (implementation decision, 2026-12-15):** Electron 45,
  the current line. Electron 40 and newer declare Node 22.12 as a requirement,
  and this machine runs Node 20.19.5. Electron 45.7.0 installed and ran on it
  in the spike, with engine warnings from npm. Electron 39 is the last line
  that declares Node 20; its final patch was on 2026-05-05, so it is out of
  its support window. The package declares the Node version Electron requires.
- **Decided (2026-12-15), exclusions:** secondary windows, automatic
  updates, tray, Markdown, and the provider browser-login callback receiver
  stay out of the first Electron delivery.
- **Contrast:** landed on 2026-12-15. The packaged build inherits the
  corrected theme.

### Documentation

- New: `desktop/crystal-lattice-desktop-electron/README.md` and `AGENTS.md`.
- Updated, portable: `docs/development/specifications/frontend-ui/` gains the
  Electron facts the spike establishes, in the platform table. No completion
  state.
- Updated, the web UI specification's Electron platform section and its
  requirement rows (`WUI-201` and the rows that change state on Electron):
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.
- Updated: the shared SDK's README, for the new transport.
- Updated: root `README.md` and root `AGENTS.md` entries, additive.
- Updated: the documentation site registry, its navigation, and its registry
  guard test, as in 010.
- Release documentation is owned by 050.

### Task checklist

- [x] Spike completed and outcome recorded
- [x] Message-channel transport added to the shared SDK with unit tests
- [x] Electron shell scaffolded with scripts and quality gates
- [x] Window, menu, renderer loading, and adapters implemented with unit tests
- [x] End-to-end test on the real application passing
- [x] Unsigned packaged macOS build produced; end-to-end test runs against it
- [x] Portable and web UI specifications, README, agent guidance, root pointers, and site registration updated
- [x] Verification lane, including the documentation site build, run and recorded
- [x] Human checkpoint 1 passed: plan approved by you (2026-12-15)
- [x] Human checkpoint 2: not triggered. The spike confirmed the planned approach, so there was nothing to confirm
- [x] Human checkpoint 3 passed: first look confirmed by you (2026-12-15: the five menu and window items, and a send against your own server)
- [x] Human checkpoint 4 passed: you commented on the Electron requirement rows, with WUI-202 staying open by your decision, and asked for the task to be closed (2026-12-15)
- [x] Human checkpoint 5 passed: completion accepted by you (2026-12-15)

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Hosts the shared UI unchanged and completes the core loop | `desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts`: "completes the core loop, keeps the saved connection, and keeps its renderer away from the network" launches the real application, connects to a harness-started server, creates a session, sends a message, and reads the streamed reply. `src/main.tsx` differs from the Web shell's entry by the adapters alone |
| Host adapters: persistent storage, external links, window basics | The same end-to-end test relaunches and finds the saved connection and the session; `src/adapters.test.ts` covers the adapters over a fake bridge; the address check is in `desktop/crystal-lattice-desktop-electron/electron/transport.test.ts`. Not automated: opening a link and the menu, which wait for your first look |
| Security defaults and narrow preload bridge | The same end-to-end test reads back the window's settings, finds no Node in the renderer, finds exactly the three bridge operations, and reads the engine's statement that the renderer's own request was stopped by `connect-src 'none'`. Putting the sandbox off, or letting the renderer reach a server, makes it fail; both were tried |
| Direct plain-HTTP connections | `desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts`: "connects to a server on the local network over plain HTTP" connects the real application to a server bound to the machine's own local-network address, and that server records the request. Skipped where the machine has no such address. The spike covers the same fact for the application process |
| Packaged build launches and completes the loop | Both end-to-end tests pass against `release/mac-universal/Crystal Lattice.app` (`npm run test:e2e:packaged` in the package); your launch of the unsigned build at checkpoint 5 |

Requirements whose evidence comes from you stay incomplete until that
checkpoint is passed.

### Additional implementation verification

- Manual: install and launch the unsigned packaged build on macOS and
  complete the core loop against a server on your local network.

## Implementation Notes

### Spike (step 1, 2026-12-15)

Run outside the repository's sources, in `/tmp/cl-electron-spike`, and removed
after the package was scaffolded. Electron 45.7.0, started by Node 20.19.5.

A throwaway application loaded one page from `app://spike`, a scheme
registered as standard and secure, in a window with the default security
settings. The page tried `fetch` to a plain-HTTP server that sends no CORS
header, once directly and once through the main process.

| From the renderer | `127.0.0.1:45671` | `192.168.8.10:45671` (local network) |
| --- | --- | --- |
| Direct, product policy (`connect-src 'none'`) | Blocked by the policy; the server saw no request | Same |
| Direct, policy relaxed to the server | Blocked by CORS; the server saw the request | Same |
| Through the main process | 200 | 200 |

Read back from the running window: `contextIsolation` true, `sandbox` true,
`nodeIntegration` false, Node not reachable from the renderer,
`isSecureContext` true.

- The engine's message for a blocked direct request, with the policy relaxed:
  "Access to fetch at '<url>' from origin 'app://spike' has been blocked by
  CORS policy: No 'Access-Control-Allow-Origin' header is present on the
  requested resource."
- No mixed-content message appeared for either address. CORS was the rule
  that blocked the response in both cases.
- An inline `<script>` in the page was blocked by `script-src 'self'`. The
  first spike run passed the server address that way and measured nothing;
  the address was then moved into the script file.

Outcome: the planned approach stands. The renderer makes no requests of its
own, and every request travels over the bridge to the main process.

### Message transport in the shared SDK (step 2)

- **Decision:** the transport lives in
  `packages/frontend-sdk/src/transport/messageTransport.ts` and is exported
  with its message types. The SDK README has a "Message transport" section.
- **Contract.** A channel is two functions: `send` carries a message to the
  performing side, `onReply` delivers replies. A request message is
  `{ id, baseUrl?, method, path, headers?, body?, timeoutMs? }`; a reply is
  `{ id, ok: true, status, data }` or `{ id, ok: false, error, name? }`; a
  cancel is `{ id, cancel: true }`. `baseUrl` was added so that one bridge
  can serve several servers.
- **Tests:** 13 in `messageTransport.test.ts`, over a recorded channel and
  over a loopback whose other side is a real `FetchTransport`.
- **Found by the adapters test:** request ids were counted per transport, so
  two backends over one bridge both sent id 1 and a reply could settle the
  other backend's request. Ids now come from one counter for the module.
  Regression test: "never names two requests alike when transports share a
  channel"; it fails with per-transport ids.
- **Mutation checks:** the cancel message, the carried timeout, id matching,
  and the shared counter; each was caught.
- The SDK's type check reports 58 errors; all are in older test files. The
  new files report none.

### Electron package (steps 3 to 6)

- **Location:** `desktop/crystal-lattice-desktop-electron`, registered as a
  root workspace by its exact path. Root scripts use the `electron:` prefix:
  the `desktop:` prefix already belongs to the React Native desktop app.
- **Versions:** Electron 45.7.0, electron-vite 6.0.0, electron-builder
  26.18.0, playwright-core 1.66.0.
- **Electron version:** Electron 40 and newer declare Node 22.12, and this
  machine runs Node 20.19.5. Electron 39 is the last line that declares an
  older Node; its final patch was on 2026-05-05. Electron 45.7.0 installed,
  was built, tested, and packaged on Node 20.19.5, with engine warnings from
  npm. The package declares `>=22.12.0`, as Electron does.
- **Electron's binary** is downloaded the first time the package is used.
  It has no install script in this version.
- **Packaging:** `electron-builder` refuses a version range for `electron`,
  so it is pinned. `universal` is an architecture, not a target: the target
  is a zip built for `universal`. With `mac.identity: null` the packaged
  executable keeps an ad-hoc signature, so it runs on Apple Silicon.
- **The shared SDK is bundled into the application process.** It ships as
  TypeScript sources; left as an outside dependency, the application failed
  to start with `ERR_MODULE_NOT_FOUND`.
- **Lockfile:** adding the workspace made npm raise 13 `@babel/*` packages
  to newer patch versions. They were set back to the versions in `HEAD`, and
  npm kept them. The lock adds 302 paths and removes none.
- **Unit tests:** `electron/transport.test.ts` (7) and `src/adapters.test.ts`
  (4).
- **End-to-end tests:** `test/e2e/desktop.e2e.test.ts` (2), run by
  `npm run electron:test:e2e`, and against the packaged application by
  `npm run test:e2e:packaged` in the package.
- **Development mode** was checked once with a browser-automation driver: the
  shared UI loads from the dev server, the bridge is present, and a request to
  an outside address is stopped by the development policy, which names its
  directive. A one-off run, not a retained test.

### What the end-to-end test had to learn (2026-12-15)

- **"Blocked" proves nothing on its own.** With the policy relaxed so that
  the renderer could reach a server, the first version of the test still
  passed: the engine refuses the response by CORS, because the server sends
  no CORS header, after the request has gone out.
- **The server's log is not available to the test.** The harness exposes the
  server's standard output only, and access lines go to its error stream.
- **The network events of the renderer do not report it.** A request stopped
  by the policy produced no `Network.loadingFailed` event.
- **What works:** the engine's statement on the page's console. It names the
  directive: "Connecting to '<url>' violates the following Content Security
  Policy directive: \"connect-src 'none'\". The action has been blocked."
  The test asserts that statement and the absence of a CORS statement.
- **Window settings** are read with `webContents.getLastWebPreferences()`,
  which exists at runtime in Electron 45.7.0 but is absent from its typings.
  The test fails with a clear message if the reader is gone.
- **Mutation checks on the application:** the sandbox switched off, and the
  renderer allowed to reach a server. Both are caught; both were tried after
  the test was corrected.

### First look, as reported (2026-12-15)

- **Menu and window behavior: passed.** You checked the five items and
  reported none as failing: copy and paste in the text fields, the
  application name in the menu bar, closing the window and reopening it from
  the Dock, quitting, and reloading.
- **Web links: deferred, by your decision.** The requirement stays open in
  the specification until the UI shows a link, and is checked with real
  links at that stage.
- **Core loop: confirmed.** You tried a send against your own server and
  asked for the task to be closed. Which build you launched was not stated.
- **Completion: accepted.** You asked for the task to be closed on
  2026-12-15.

### Other corrections (2026-12-15)

- Root `AGENTS.md`: the web-based UI block under "Where to Change What" had
  been inserted inside the terminal app's bullet list. It now follows that
  section.
- `createFetchDirectBackend`'s comment said it works in an Electron renderer.
  With the policy, it does not; the comment is corrected.
- **The link check was not actionable.** The first-look instructions asked
  for a click on a web link, and the UI shows none in this version. The
  requirement row and the technical specification now say so, and the check
  runs from the developer-tools console.
- Ten dates in this file, and one each in `000-main.md`, `010`, and the
  technical specification, were written on 2026-12-15 and dated 2026-12-13.
  They are corrected. Records from before 2026-12-15 21:30 were left as they
  are.

### Verification lane (step 8, 2026-12-15)

| Check | Result |
| --- | --- |
| SDK tests | 455 passed (442 before, plus 13) |
| SDK React, React Native components | 31 and 76 passed |
| Web-based UI: type check, lint, format | Pass |
| Web-based UI tests, real-backend tests | 41 and 2 passed |
| Web shell: type check, lint, format, build | Pass |
| Electron shell: type check, lint, format | Pass |
| Electron unit tests | 11 passed |
| Electron end-to-end tests, build output | 2 passed |
| Electron end-to-end tests, packaged application | 2 passed |
| Documentation site tests | 19 passed |
| Documentation site build | Pass; 14 warnings, all older and on other pages |

## Completion Notes

### Outcome

The Crystal Lattice desktop application exists as an Electron shell at
`desktop/crystal-lattice-desktop-electron`: the shared UI, unchanged, in an
application for Apple silicon and Intel. It was accepted and closed on
2026-12-15, with one part of one requirement deferred by decision.

### Requirement evidence

| Requirement | State | Evidence |
| --- | --- | --- |
| Hosts the shared UI unchanged and completes the core loop | Complete | The end-to-end test "completes the core loop, keeps the saved connection, and keeps its renderer away from the network"; your send against your own server |
| Host adapters: storage, external links, window, menu, product name | Complete, except opening a link | Storage: the same test relaunches and finds the saved connection. Menu, window behavior, and product name: you checked the five items. Opening a link is deferred, because the UI shows no link |
| Security defaults and a narrow bridge | Complete | The same test reads back the window settings, finds no Node and exactly three bridge operations in the renderer, and reads the engine's statement that the renderer's own request was stopped by `connect-src 'none'`. Two weakenings of the product make it fail |
| Direct plain-HTTP connections to local-network servers | Complete | The end-to-end test "connects to a server on the local network over plain HTTP"; the spike |
| Packaged build launches and completes the loop | Complete | Both end-to-end tests pass against `release/mac-universal/Crystal Lattice.app` |

### Verification performed

Recorded in full under "Verification lane (step 8, 2026-12-15)" in the
Implementation Notes. In short: the SDK's 455 tests, the other shared
packages, the web-based UI and the Web shell, the Electron shell's type
check, lint, format, 11 unit tests, and 2 end-to-end tests on both the build
output and the packaged application, and the documentation site's 19 tests
and its build.

### Plan deviations and findings

- The spike confirmed the planned request approach. The design did not
  change.
- Electron 45 is used on Node 20.19.5, and the package declares Node 22.12
  as Electron does. Recorded as an implementation decision.
- A defect in the shared transport was found by the Electron adapters test
  and fixed in the SDK: request ids are now unique across transports.
- The first version of the end-to-end test passed while the renderer could
  reach a server. It now reads the engine's own statement.
- The first-look instruction to click a web link was not actionable: the UI
  shows no link.
- Thirteen dates written on 2026-12-15 had been dated 2026-12-13, and were
  corrected.

### Deferred

- Opening a web link in the system browser (`WUI-202`). By your decision the
  requirement stays open in the specification until the UI shows a link, and
  is checked with real links at that stage.
- By the approved exclusions: secondary windows, automatic updates, tray
  integration, Markdown, and the provider browser-login callback receiver.
- By ownership: signing, notarization, the disk image, the release identity,
  and publication, which belong to 050.

## Post-completion follow-up

- **The request handler moves to the shared SDK (030, step 2).** The plan
  placed the piece that reads, checks, and performs the renderer's requests
  in this package, on the expectation that it would be a small,
  Electron-specific piece. It holds no Electron code, and the VS Code shell
  needs the identical piece, so by the task's requirement N2 it belongs in
  the shared SDK. This shell will import it from there.

- **Opening a web link, the deferred part of the host-adapter requirement
  (`WUI-202`), closed on 2026-12-21.** The UI shows links since the Markdown
  rendering (`035`), which is the stage the deferral waited for. The
  end-to-end test "completes the core loop, keeps the saved connection, and
  keeps its renderer away from the network" now sends a message with a link,
  clicks the link in the transcript, and finds that the application process
  handed the link's address to the system's opener. That one call is replaced
  in the process for the run, so the test proves the whole path and opens
  nothing outside the application (`e456fa690` added the step). It passed on
  the final sources on 2026-12-21: both end-to-end tests, on the build
  output. The specification's row `WUI-202` reads Implemented, Automated,
  Documented. Not exercised, by design: the system browser itself, which is
  the platform's.

