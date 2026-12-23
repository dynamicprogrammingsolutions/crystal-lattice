# VS Code shell

Provide the same UI inside VS Code as an extension that hosts the shared
renderer in a webview and connects to servers through an approved transport
approach (Q2).

## Requirements checklist

- [x] A VS Code extension hosts the shared UI unchanged in a webview panel and
  completes the core loop against a real server. The end-to-end test runs the
  core loop in the real webview against a server started by the shared
  harness, from the sources and from the installed VSIX.
- [x] Extension requests reach servers through the approved transport
  approach (Q2), implemented against the shared SDK `Transport` contract.
  The extension host performs every request over the shared
  `MessageTransport` and `MessageRequestHandler`; the unit tests of the
  bridge cover a round trip, an error, a timeout, and an abort against a real
  server, and the end-to-end test shows that the page's own attempt is
  stopped by its policy.
- [x] The webview loads only the extension's own scripts and styles under a
  content security policy, with assets resolved through webview URIs. The
  unit tests of the page composition and the end-to-end test's reading of
  the live page cover it.
- [ ] The VS Code shell uses a narrow layout suited to a side panel, with the
  important actions at the top. Implemented, and tested. Your first look
  found the dialogs over the conversation strange, so the layout changes
  under the requirement below.
- [x] The extension contributes a command that opens the UI, and activates on
  that command. Every end-to-end test opens the view with it.
- [x] The extension can be packaged into a VSIX that installs into VS Code and
  runs the core loop. Both end-to-end tests pass against the VSIX installed
  into a temporary profile.

Added on 2026-12-15, after your first look. Approved, not started:

- [ ] In the narrow layout, the conversation, the sessions, and the
  connection are pages of their own, reached from the action bar; the message
  range and the agent choice open next to their control. (`WUI-008`,
  `WUI-009`)
- [ ] Text comes from an open set of named roles, each derived from the `ui`
  or the `content` base, and new roles can be added without changing
  components. Markdown headings follow a named heading scale. (`WUI-040` to
  `WUI-042`)
- [ ] In VS Code, message text takes the editor's font size and the other
  text `window.fontSize`; both follow the settings while the view is open;
  code and message text use the editor's font family. (`WUI-312`)
- [ ] A command opens the UI in an editor tab, which can be moved into a
  window of its own. (`WUI-311`)

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

Depends On: `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`
(views and layout boundary), `tasks/20261211-crystal-lattice-web-ui/020-electron-shell.md`
(the shared message transport)

## Supporting details

- **Fact (2026-12-15):** The shared SDK exports `MessageTransport`, for a
  frontend that cannot reach the network itself. Its channel is two functions,
  `send` and `onReply`. A request message carries an id, the server's base
  URL, and the request's fields; the reply carries the same id. The Electron
  shell's adapters use it unchanged.
- **Fact (2026-12-15):** The piece that reads, checks, and performs such
  messages lives in the Electron shell: `electron/transport.ts` and
  `electron/urlPolicy.ts`. It holds no Electron code; it takes a `fetch`
  implementation.
- **Fact:** A webview runs in an isolated origin. It loads scripts and styles
  only through `asWebviewUri`, under a content security policy that admits
  scripts by nonce. The page calls `acquireVsCodeApi()` once and exchanges
  serialized messages with the extension host, which posts messages back.
- **Fact:** A view in a side bar (`WebviewView`) is created when it becomes
  visible and is disposed when it is hidden, unless it retains its context. A
  panel in the editor area (`WebviewPanel`) lives while its tab is open.
- **Fact:** VS Code theme colors reach a webview as CSS custom properties
  named `--vscode-*`. The shared UI declares its tokens as custom properties
  on `:root` (`src/styles/tokens.css`) and writes no token styles inline, so
  a shell can map them with a stylesheet.
- **Fact:** The extension host runs on Node with a global `fetch`, outside
  the browser's cross-origin and mixed-content rules.
  `ExtensionContext.globalState` persists across restarts; `SecretStorage`
  holds secrets.
- **Fact (2026-12-15):** The layout boundary is
  `LayoutSlots { connection, sessions, conversation }` in
  `packages/frontend-web-ui/src/app/layout/types.ts`. The desktop layout is
  the only layout.
- **Fact (2026-12-15):** VS Code stable is 1.151.0, and VS Code 1.142.0 is
  installed on the development machine. `@vscode/vsce` 4.1.1 and
  `@vscode/test-electron` 3.1.0 declare Node 22; their previous majors, 3.9.2
  and 2.5.2, declare Node 20 and Node 16. The machine runs Node 20.19.5.
- **Fact:** The real-backend harness
  (`packages/frontend-sdk/src/integration/harness.ts`) can start a server for
  tests.
- **Assumption (verify by spike):** Playwright can launch the VS Code build
  that the test tool downloads, with a temporary profile, and drive the
  workbench and the webview of an extension. If it cannot, the core loop in
  the real webview is a manual check.
- **Assumption (verify by spike):** `@vscode/vsce` 4 and
  `@vscode/test-electron` 3 run on Node 20.19.5, as Electron 45 does.
- **Assumption (verify by spike):** Keys typed into a text field inside the
  webview reach it, and Enter and Shift+Enter are not captured by VS Code.
- **Constraint:** Publication, the publisher identity, and the marketplace
  are owned by 050 (Q6). This subtask produces a VSIX with a provisional
  publisher, which installs into VS Code.
- **Constraint:** Automated tests do not touch the VS Code installation or
  the profile of the person running them. They use a downloaded build and
  temporary profile directories.

## Execution plan

Status: Approved

### Design

**Package.** `vscode/crystal-lattice-vscode`, a root workspace by its exact
path, with root scripts under the `vscode:` prefix. The identity is
provisional until 050 sets it: publisher `crystal-lattice`, name
`crystal-lattice`. The extension requires VS Code 1.100 or newer, so the
VS Code on the development machine can install it.

- `src/extension.ts`: activation, the open command, the view provider.
- `src/webviewHtml.ts`: composes the page: a nonce, the policy, and asset
  URIs.
- `src/hostBridge.ts`: routes what the webview sends. Requests go to the
  request handler, storage to the host store, and links to
  `env.openExternal`.
- `src/hostStore.ts`: the SDK's three-method `KeyValueStore` over
  `globalState`.
- `src/webview/`: the renderer entry, the adapters, the host-call helper,
  and the theme mapping.
- `icons/`: the Activity Bar icon. A simple glyph until branding assets
  exist.
- `test/`: the unit tests, the extension-host test, and the end-to-end test.

**Transport (Q2).** The extension host performs every request, and the
webview makes none. The webview uses the shared `MessageTransport` over the
webview channel: `send` posts a message to the host, and `onReply` listens to
the page's `message` events. A direct request from the webview would also
need the server to admit a webview origin, which is neither stable nor
predictable.

**One channel, two kinds of message.** The page and the host exchange
transport messages and host calls on the same channel. A host call carries a
`kind` (`storage.get`, `storage.set`, `storage.delete`, `openExternal`) and a
string id. A transport message carries no `kind`, and its ids are numbers.
Each side routes by that rule, so a reply cannot reach the wrong waiter.

**Storage.** Saved connections live in `globalState` and outlive VS Code. The
webview's storage adapter sends the three storage calls to the host.

**Placement.** A view in a side bar: a Crystal Lattice container in the
Activity Bar with one view, which can also be dragged into the Secondary Side
Bar. The view retains its context while it is hidden, so an open conversation
and a draft survive; VS Code documents a memory cost for that. The command
"Crystal Lattice: Open" shows the view and focuses it. The extension activates
on that command and when the view becomes visible.

**Narrow layout.** It is built in the shared UI package, on the layout
boundary:

```text
+----------------------------------+
| o Not connected v   Sessions   + |   action bar
+----------------------------------+
| Session title             limit  |   conversation header, as on the desktop
|                                  |
| transcript                       |
|                                  |
| composer                         |
+----------------------------------+
```

- The action bar is always at the top. The connection button shows the
  status and opens the connection view. "Sessions" opens the session list.
  "+" creates a session.
- The session list and the connection view open in a dialog that fills the
  width and most of the height. Choosing a session closes the list. They are
  the views built in 010, unchanged.
- Without an open session, the main area shows the conversation placeholder,
  as on the desktop.
- `LayoutSlots` gains three optional members: `connectionStatus` and
  `newSessionAction`, which are nodes for an action bar, and
  `selectedSessionId`, which lets the layout close the list when the
  selection changes. The desktop layout ignores them.

**Theme.** The shell maps the shared tokens to VS Code's theme colors in one
stylesheet. Background, surface, text, secondary text, primary with its
label, danger, borders, and the three bubble roles take the VS Code colors
that theme authors design as pairs, so each pair keeps its intended contrast.
Typography stays the shared one. You judge the result in your own light and
dark themes at the first look. If it is not good enough, the mapping file is
removed, and the shell ships the shared default theme.

**Page and policy.** The host composes the page: one script with a nonce and
one stylesheet, both through webview URIs. The policy admits the extension's
own resources for styles, images, and fonts; inline style attributes, which
React writes; and no network connection.

**Request handler.** It moves from the Electron shell into the shared SDK,
next to the transport, with its tests. Both shells then use the same code,
and the Electron shell imports it.

**Toolchain.** The current tools: `@vscode/vsce` 4 and
`@vscode/test-electron` 3, which declare Node 22. The package declares the
same, as the Electron shell does. If the spike shows that they do not run on
Node 20, the fallback is their previous majors, which declare Node 20. The
extension is bundled as CommonJS; the webview is built with Vite.

**Tests.**

- **Unit tests** (Vitest): the page composition (nonce, policy, URIs); the
  host bridge over a simulated channel; the host store; the webview adapters
  over a fake `acquireVsCodeApi`; the narrow layout.
- **Host bridge against a real server:** a round trip, an error, a timeout,
  and an abort, with a server started by the shared harness.
- **The real webview, if the spike succeeds:** Playwright launches the
  downloaded VS Code build with a temporary profile and the extension from
  source, opens the view, and drives the real webview. It connects, creates a
  session, sends, reads the streamed reply, and finds the saved connection
  after the view is closed and reopened. It reads the webview's policy and
  the engine's statement for a request the page tries to make.
- **If the spike does not succeed:** an extension-host test
  (`@vscode/test-electron`) runs the open command and checks that the view
  was resolved with the expected page. The core loop in the real webview is
  then your manual check, with these steps: install the VSIX, run "Crystal
  Lattice: Open", connect to a server, send a message, and read the reply.
- **The built artifact:** the VSIX is installed into a temporary profile with
  the command-line tool of the downloaded build, and the core-loop test runs
  on the installed extension.

**Spike (step 1).** Run outside the repository's sources, with a throwaway
extension:

1. Do the current packaging and test tools run on Node 20.19.5?
2. Can Playwright drive the downloaded VS Code build and the webview of an
   extension?
3. Do Enter and Shift+Enter reach a text field inside the webview?
4. Does `fetch` in an extension host reach a server started by the harness?

The outcomes are recorded here. If (2) fails, the plan keeps the manual
check for the core loop and says so.

**Exclusions.** An editor-area panel, a status-bar item, keybindings and
settings contributed by the extension, workspace-trust customization, the use
of secret storage (040), more than one view, and publication (050).

### Steps

- [x] 1. Run the spike; record the outcomes; settle the toolchain and whether
  the core loop can be automated.
- [x] 2. Move the request handler and the address check into the shared SDK
  with their tests; point the Electron shell at it; run both shells' checks.
- [x] 3. Build the narrow layout in the shared UI package, with the three
  optional slots and its component tests.
- [x] 4. Scaffold the extension package: workspace, scripts, quality gates,
  and the build of the extension and the webview.
- [x] 5. Implement the host side: page composition, host bridge, host store,
  view provider, and command, with unit tests.
- [x] 6. Implement the webview side: adapters, host-call helper, renderer
  entry, and theme mapping, with unit tests.
- [x] 7. Add the real-webview test, or the extension-host test and the named
  manual check, as the spike decided.
- [x] 8. Package the VSIX; install it into a temporary profile and run the
  core-loop test on the installed extension.
- [x] 9. Record VS Code in the portable specification's platform facts;
  write the VS Code platform rows and the technical specification section;
  write the package README and agent guidance; add root pointers; register
  the package in the documentation site.
- [x] 10. Run the verification lane, including the documentation site build
  and its tests, and record the evidence.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 1 | Approve this plan and decide the open items below | Waits |
| 2. After the spike | After step 1 | Confirm the approach if the spike changed the picture | Waits if it changed |
| 3. First look and theme | After step 7 | Open the view in your VS Code, in your light and dark themes; complete the core loop against your server; decide whether the theme mapping stays | Looked on 2026-12-19; the colors are judged at the second look |
| 4. Specification review | After step 9 | Review the VS Code section of the web UI specification and the README and agent guidance | Due since 2026-12-21 |
| 5. Completion acceptance | After step 10 | Install the VSIX and complete the core loop; accept completion | After the second look |
| On demand | Any step | Answer a question I raise: a change to shared code, a change outside the planned locations, or a finding that contradicts an approved decision | Waits |

### Implementation decisions and open questions

- **Decided (2026-12-15), transport:** the extension host performs every
  request. The webview makes none.
- **Decided (2026-12-15), placement:** a view in the side bar.
- **Decided (2026-12-15), narrow layout:** the action bar, the conversation,
  and the two dialogs as drawn above.
- **Decided (2026-12-15), theme:** the tokens are mapped to the VS Code
  theme, and you judge the result at the first look. If it is not good
  enough, the mapping is removed and the shell ships the shared default
  theme.
- **Request handler: not a decision.** It is platform-neutral logic, so the
  task's requirement N2 places it in a shared package. The Electron plan put
  it in the Electron shell on the expectation that it would be a small,
  Electron-specific piece; it is not. Step 2 corrects that.
- **Decided (2026-12-15), toolchain:** the current tools, with Node 22.12
  declared, as in the Electron shell. The fallback to their previous majors
  stays available if the spike shows that they do not run on Node 20.
- **Decided (2026-12-15), name:** `vscode/crystal-lattice-vscode`. The
  publisher and the extension id are provisional until 050.
- **Decided (2026-12-15), exclusions:** as listed under Design.
- **Keyboard (risk).** The spike settles it. Any limitation is recorded and
  shown to you at the first look.

### Documentation

- New: `vscode/crystal-lattice-vscode/README.md`, `AGENTS.md`, and `LICENSE`
  (Apache-2.0, which the packaging tool requires).
- Updated, portable: `docs/development/specifications/frontend-ui/` gains
  the VS Code facts the spike establishes, in the platform table. No
  completion state.
- Updated, the web UI specification: the VS Code platform rows (`WUI-301`
  and the rows that change state), `WUI-007` for the narrow layout, and the
  technical specification (a VS Code shell section, the narrow layout, and
  the optional slots of the layout contract).
- Updated: the Electron shell's README, agent guidance, and the text about
  the request handler's home, since it moves to the shared SDK.
- Updated: the shared SDK README, for the request handler.
- Updated: root `README.md` and root `AGENTS.md` entries, additive.
- Updated: the documentation site registry, its navigation, and its registry
  guard test.
- Release and marketplace documentation is owned by 050.

### Task checklist

- [x] Spike completed and outcomes recorded
- [x] Request handler in the shared SDK; the Electron shell uses it
- [x] Narrow layout implemented with component tests
- [x] Extension package scaffolded with scripts and quality gates
- [x] Host side implemented with unit tests
- [x] Webview side implemented with unit tests
- [x] Real-webview test, or the extension-host test and the named manual check, in place
- [x] VSIX packaged, installed into a temporary profile, and tested
- [x] Specifications, README, agent guidance, root pointers, and site registration updated
- [x] Verification lane, including the documentation site build, run and recorded
- [x] Human checkpoint 1 passed: plan approved by you (2026-12-15)
- [x] Human checkpoint 2: not triggered. The spike confirmed the plan on 2026-12-15
- [ ] Human checkpoint 3 passed: first look and theme decided by you. The look brought three observations, which became approved changes; whether the colors that follow the theme are good enough is still open
- [ ] Human checkpoint 4 passed: specification reviewed by you
- [ ] Human checkpoint 5 passed: completion accepted by you

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Hosts the shared UI and completes the core loop | The real-webview test, if the spike succeeds: connect, create a session, send, and read the streamed reply against a harness-started server. Otherwise your manual check: install the VSIX, run "Crystal Lattice: Open", connect to a server, send a message, read the reply. In both cases, inspection shows the renderer entry differs from the Web shell's by the adapters and the layout |
| Requests reach servers through the approved approach over the shared `Transport` | The host-bridge tests against a harness-started server: a round trip, an error, a timeout, and an abort. The real-webview test or your manual check covers the whole path |
| Only the extension's own scripts and styles, under a policy, through webview URIs | The unit test of the page composition: the nonce, the policy, and that every reference is a webview URI. The real-webview test reads the policy of the live page and the engine's statement for a request the page tries to make |
| Narrow layout with the important actions at the top | Component tests: the action bar precedes the main content, "Sessions" and the connection button open their views, and choosing a session closes the list. Your check that it is usable at side-panel width |
| A command opens the UI, and the extension activates on it | The extension-host test or the real-webview test runs the command and finds the view resolved |
| A VSIX installs and runs the core loop | The VSIX is installed into a temporary profile and the core-loop test runs on the installed extension, or you install it and run the manual check |

Requirements whose evidence comes from you stay incomplete until that
checkpoint is passed.

### Additional implementation verification

- Manual: the UI is usable at side-panel width, in a light and in a dark
  theme.
- Manual: typing, Enter, and Shift+Enter in the composer behave as on the
  desktop.

## Implementation Notes

### Spike (step 1, 2026-12-15)

Run outside the repository's sources, in `/tmp/cl-vscode-spike`, and removed
after the package was scaffolded. Host Node 20.19.5; VS Code 1.142.0, the
version installed on the development machine, downloaded by
`@vscode/test-electron` 3.1.0.

| Question | Outcome |
| --- | --- |
| Do the current tools run on Node 20.19.5? | Yes. `@vscode/vsce` 4.1.1 reports its version, and `@vscode/test-electron` 3.1.0 downloaded VS Code |
| Can Playwright drive the downloaded build and a webview? | Yes. With a temporary profile and a throwaway extension loaded from source, the workbench came up in 16 seconds, the Command Palette ran the extension's command, and the webview's frame was reachable |
| Do keys reach a text field in the webview? | Yes. Typed text arrived, and the field saw Enter, Shift+Enter, and Tab |
| Does `fetch` in an extension host reach a server? | Yes: status 200, and the server logged the request |

Read back from the running webview:

- The page's policy was readable, and a `fetch` from the page was blocked by
  it.
- The extension host of VS Code 1.142.0 runs Node v24.21.0.
- About 930 theme variables (`--vscode-*`) are available in the webview and
  follow the theme. Under Default Dark Modern: `editor-background`
  `#1f1f1f`, `foreground` `#cccccc`, `button-background` `#0078d4`,
  `button-foreground` `#ffffff`, `errorForeground` `#f85149`. Under Default
  Light Modern: `#ffffff`, `#3b3b3b`, `#005fb8`, `#ffffff`, `#f85149`.

Outcome: the toolchain stays as planned, and the core loop in the real webview
is automated.

### Request handler in the shared SDK (step 2, 2026-12-15)

`electron/transport.ts`, `electron/urlPolicy.ts`, and the handler's tests
moved to `packages/frontend-sdk/src/transport/` as
`messageRequestHandler.ts`, `httpUrl.ts`, and
`messageRequestHandler.test.ts`. Two tests for `parseHttpUrl` were added. The
refusal message no longer names the desktop application. The Electron shell
imports the handler from the SDK; its bundle still requires only Electron and
two Node built-ins.

### Narrow layout (step 3, 2026-12-15)

Built in `packages/frontend-web-ui/src/app/layout/NarrowLayout.tsx` and
exported from the package, with `ConnectionIndicator`.

- **A deviation from the plan: two optional slots, not three.** `LayoutSlots`
  gains `connectionStatus` and `newSessionAction`. The planned third member,
  `selectedSessionId`, was not needed: the layout closes the session list
  when a row in it is clicked. That also covers tapping the session that is
  already open, which a change of the selection would not have noticed.
  Session rows carry `data-session-id`.
- **An addition: a "Back to conversation" bar.** Planning the end-to-end
  steps showed that a dialog which fills the view has no visible way back.
  Both dialogs now end with that bar.
- **Tests:** six for the layout and one in the application that runs the core
  loop under it. Three deliberate breaks were caught: the conversation above
  the action bar, the list not closing on a choice, and rows without their
  id.

### Extension package (steps 4 to 6, 2026-12-15)

`vscode/crystal-lattice-vscode`, a root workspace by its exact path, with
seven `vscode:*` scripts at the root. Its identity is provisional: publisher
`crystal-lattice`, name `crystal-lattice`.

- `src/extension.ts` registers the view and the command, composes the page,
  and answers the page's messages.
- `src/webviewHtml.ts` composes the page from the webview build's manifest.
- `src/hostBridge.ts` routes what the page sends. A host call carries a
  `kind` and a string id; a transport message carries neither. A malformed
  host call is answered with an error, so the page stops waiting.
- `src/hostStore.ts` keeps the shared storage in `globalState`, under the
  prefix `keyValue.`.
- `src/webview/` holds the page: `bridge.ts` (the page's side, with a
  ten-second wait for the answer to a host call), `adapters.ts`, `theme.css`,
  and `main.tsx`.
- **Theme mapping.** Twenty color roles are mapped to VS Code colors and
  thirteen keep their shared value. A unit test fails when a role is neither
  mapped nor listed as kept. The mapping applies under a class that the page
  adds only when it finds the theme's variables.
- `@types/vscode` is pinned to 1.100.0, the version in `engines.vscode`.
- The Vite and Vitest configuration files carry the `.mts` extension, because
  the package is CommonJS and the configurations are ESM.
- **Unit tests: 26.** Six deliberate breaks were caught on the two sides of
  the bridge, on the page composition, and on the adapters. The first
  version of one test let a wrong route through, because no host call was
  pending when the reply arrived; the test now has one pending, and the
  break is caught.

### What the end-to-end test had to learn (step 7, 2026-12-15)

- **The policy's evidence comes from the page.** The test has the page try
  to reach the server by itself, and reads the violation event that the
  browser fires in the page. A cross-origin stop fires no such event, so
  this tells the two apart. The event names the directive that was in
  effect, `connect-src`, and the full address.
- **Opening the view was not reliable.** With Enter pressed after a fixed
  delay, the view failed to open in about two of a dozen launches: keys
  typed while the palette is still opening can be dropped, and Enter then
  runs whichever command is focused. Setting the query in one action did
  not make VS Code filter as typed keys do. The test now types, waits
  briefly for the focused row to be the command, and otherwise opens the
  palette again; if the palette does not offer the command, it presses the
  view's entry in the Activity Bar.
- **A false "caught".** The break "the host does not answer storage calls"
  was first reported as caught, because the view had failed to open, not
  because of the break. A timeline diagnostic on both builds showed it.
  After the opening step was fixed, the same break was caught for the right
  reason: the saved connection is missing after the relaunch.
- **A frame that disappears.** A webview's content frame is replaced while
  it loads. The test's polling skipped it badly once and failed; it now
  skips such a frame on purpose.
- **Three other breaks were caught:** the page ignoring the theme, the
  policy letting the page connect, and, inside the packaged VSIX, the theme
  again.
- **The machine was busy.** The development machine ran virtual machines and
  a simulator, with a load average up to 780, and VS Code took longer than
  90 seconds to start once. The test allows 240 seconds for a launch and 60
  for a step.
- **ESLint ran out of its heap** on the downloaded VS Code build, about 300
  MB of scripts. `.vscode-test/` is now kept from the linter, the
  formatter, and the VSIX.

### Packaging (step 8, 2026-12-15)

- The packaging tool refused the relative links in the README, which would
  be broken in an installed extension's page. The README names the other
  packages by path instead: the repository has no address in this package.
- The tool does not create its output directory; the script does.
- `release/crystal-lattice-0.0.0.vsix` holds 11 files, 141 KB: the
  extension bundle, the page and its manifest, the icon, and the documents.
  No test build, source map, source, test, or dependency.
- Both end-to-end tests pass against the VSIX installed into a temporary
  profile with the downloaded build's own command-line tool. A VSIX packaged
  with the theme removed fails them, so the tests exercise the package.

### Specifications and documents (step 9, 2026-12-15)

- Portable specification: the VS Code column of the platform facts is
  corrected from the spike, and two rows are added: the theme's colors, and
  typing in a text field.
- Web UI specification: the status line, the layout model row, the shells
  table, and the VS Code platform bullets. `WUI-007` and `WUI-301` to
  `WUI-309` are implemented with their evidence linked to the tests.
  `WUI-308`, the colors that follow the theme, is in progress until the
  first look. `WUI-310`, opening a web link, stays open by decision, as
  `WUI-202` does.
- Technical specification: a VS Code shell section, the two optional slots
  and the narrow layout in the layout model, the VS Code adapters in the
  contract, the toolchain and the quality gates, the verification
  boundaries, and three limitations. The request handler's home is now the
  shared SDK.
- The Electron shell's README, agent guidelines, and requirement link follow
  the request handler to the shared SDK.
- Root README and agent guidelines: the VS Code shell, its commands, and
  where to change what. The documentation site registers the package.

### First look, as reported (2026-12-15)

Three observations, to be turned into approved changes. Nothing is changed
yet; the investigation is reported in the conversation.

1. **Dialogs over the conversation are strange.** Sessions and connection
   should be pages of their own, and the message range a popover.
2. **The text is too large.** VS Code's UI font size setting should be the
   base font size, with an architecture that lets each platform customize
   it.
3. **Markdown** is to be added: renderer, code highlighter, tables, and
   math, with the packages and parameters selectable per platform. In VS
   Code, file references, including file names in backticks, should open.

**Refinement, the same day.** Most of the proposal is agreed, with one
change. The text-size variables must be easy to extend, as the React Native
theme's are (`packages/frontend-rn-components/src/theme.ts` and
`src/markdownDisplayPreferences.tsx`: ten text steps, a preset per base
size of 14 to 17, a Markdown body and six headings, and a normal or small
heading size). On VS Code, message text should take the **editor** font size
and the other UI text the **layout** font size. A shell should be able to
choose the size of each Markdown heading, for flatter scales.

Facts established by the investigation (2026-12-15), in VS Code 1.142.0:

- A view in the side bar cannot be moved into a window of its own; an
  editor tab can ("View: Move Editor Group into New Window", or dragging
  the tab out).
- The webview receives `--vscode-font-size` (13px), which did not change
  when `window.fontSize` was set to 16; `--vscode-editor-font-size`, which
  followed `editor.fontSize`; `--vscode-font-family`;
  `--vscode-editor-font-family`; and a type scale (`--vscode-fontSize-body1`
  13px to `label3` 10px, `heading2` 18px, `heading1` 26px), a spacing scale
  (`--vscode-spacing-size20` 2px to `size400` 40px), and corner radii
  (`--vscode-cornerRadius-small` 4px to `xLarge` 12px), all fixed values.
- The Agents window is a preview whose extension API is experimental.
- The page's message text is a fixed 15px and its UI text 14px.

### Verification lane (step 10, 2026-12-15)

Run on the final sources. The development machine was busy with other work
throughout, and the limits of the VS Code tests were chosen for that.

| Check | Result |
| --- | --- |
| Shared SDK unit tests | 464 passed |
| sdk-react, rn-components | 31 and 76 passed |
| Shared UI: type check, lint, format | Passed |
| Shared UI component tests | 49 passed |
| Shared UI against a real server | 2 passed |
| Web shell: type check, lint, format, build | Passed |
| Electron shell: type check, lint, format | Passed |
| Electron shell unit tests | 4 passed |
| Electron end-to-end, build output and repackaged application | 2 and 2 passed |
| VS Code shell: type check, lint, format | Passed |
| VS Code shell unit tests | 26 passed |
| VS Code end-to-end, sources | 2 passed, in three consecutive runs on the final test |
| VS Code end-to-end, installed VSIX | 2 passed, in three consecutive runs on the final test |
| Documentation site | 19 tests passed; build passed with the same 14 warnings as before |
| Every relative link in the three specification documents | 69 checked, none broken |

Deliberate breaks, each caught by the final test: on the page's side, the
theme ignored, the policy letting the page connect, and the host not
answering storage calls; inside the packaged VSIX, the theme ignored again.

### Outside the repository

- The spike's directory under `/tmp` was removed.
- The VS Code build that the tests download, 866 MB, is kept in the package's
  `.vscode-test/`, which is not committed.
- The tests' temporary profiles are removed by the tests. A failed run can
  leave one under the system's temporary directory.
- The end-to-end test briefly binds a test server to the machine's
  local-network address.

### Adjustments after the first look (steps 11 to 16, 2026-12-18)

Steps 11 to 16 are done. Step 17, the documents and the verification on the
final sources, waits for the second look, so that it describes what the look
leaves.

**The text roles.** One table, `src/theme/typography.ts`, imports nothing. A
script, `npm run generate:typography`, transpiles it with the TypeScript
compiler the package already has and writes `src/styles/typography.css`: the
two bases, the two font families, every role, the two heading scales, and one
style utility per role. A test fails when the file is out of date. At the
default bases the rules give today's values exactly.

- **Fact.** Chromium 142 resolves a custom property that refers to another
  where it is declared, lazily: the computed value of a role on the root is
  still `max(calc(16px - 2px), 11px)` with the inline base substituted. The
  roles are nevertheless declared wherever a base or a heading scale can be
  set (`:root` and `[data-cl-typography]`), which is correct either way.
- **Fact.** The style framework's own `text-xs`, `text-sm`, and `text-base`
  now take their size from the roles `small`, `normal`, and `large`, and keep
  the framework's line-height ratios, which is what they had. One text had a
  size of its own: the small button, `0.8rem`, 12.8px. It takes the `small`
  role now, 12px: a fifth of a pixel less on Web and Electron. **Deviation,
  reported.**
- **Fact.** The class merge did not know the roles: it takes `text-cl-small`
  for a color, keeps both it and `text-sm`, and the later rule wins, so the
  small button rendered at the normal size. The UI package now owns its merge,
  `src/ui/cn.ts`, made with the helper's own factory and told that every
  `text-cl-<role>` is a size. The helper package stays; it accepts the object
  and function values the components pass. My first attempt replaced it with
  the other merge tool, which does not; that was reverted.
- The provider writes a theme's own lengths as inline properties on an
  element that carries the roles, and marks a named heading scale there. A
  theme of references alone adds no element, so nothing changed for the
  shells.

**The two font sizes of VS Code.** The page asks for them when it starts,
with the host call `settings.get`; the host sends them again when either
setting changes. **Fact:** a message the host posts right after composing the
page is not heard, since the page's script is not listening yet. That was
the first design, and it did not work. **Fact:** the content base follows
`editor.fontSize` by two paths, the webview's own variable and the host, so
only the interface base depends on the host: `window.fontSize` does not
reach the webview. A break that drops the host's interface base is caught;
one that drops the content base is not, because nothing is lost.

**Pages, popovers, and the editor tab.** Three pages stay mounted and are
hidden; the arrow keys move between them; choosing a session shows the
conversation. The message range is a popover on its own header button; the
agent choice is a popover on whichever control asked for it, the "New
session" button of the list in the desktop layout and the new-session action
in the narrow one, because the desktop layout shows neither optional slot.
The editor tab has a button in the title bar of the view and the command
"Crystal Lattice: Open in Editor Tab"; there is one tab, and the command
shows the one that exists, where it is.

**What the end-to-end test had to learn, the second time.**

- A profile under the system's temporary folder with the label `editor-tab`
  made a path past 104 characters, and VS Code cannot keep its socket there:
  it exited at once. The labels stay short.
- The palette: the title is inserted as one input event, as a paste is; keys
  typed one by one are dropped while it opens. The field holds the previous
  query when it reopens, so it is selected first, and the `>` that keeps the
  palette in its command mode comes back with the title. A row's accessible
  label is the title, with a badge after a comma once a command was used.
  With one of the extension's pages in focus, F1 goes to that page: the
  focus is given to the active editor tab first.
- A tooltip of the workbench intercepts a click: the pointer that pressed
  the view's button stays on it, and the tooltip opens over the top of the
  tab. The pointer moves away, as a person's would.
- In this VS Code, a webview's frames are in one layer over the workbench,
  not inside the part that shows them. Where a page is shown is read from
  its box and the part it lies over. The view's own header is hidden; its
  title and buttons are merged into the bar at the top of the side bar.
- A box the automation reports is in the coordinates of the whole workbench,
  where the side bar starts 49 pixels from the left. The popover's place is
  read in the page's own coordinates. A first assertion mixed the two and
  reported an overflow that did not exist; a sizing change made on that
  false premise was reverted.

**Breaks, each one alone, on the final test.** Caught: the host does not
resend on a change; the page sets no interface base; the conversation page is
unmounted while hidden (the draft is gone); the popover far from its control;
the tab that exists is not shown; a tab for every call. Not caught, for the
reasons above: the content base dropped; the popover's edge aligned with the
start instead of the end, which in a panel this narrow lands in the same
place. **Not verified by any test:** which edge of the popover lines up with
its control.

**Verification on these sources.** Shared UI: 76 tests, types, lint, format.
VS Code shell: 37 unit tests, types, lint, format; the three end-to-end
tests from the sources in three consecutive runs, about 20 seconds each, and
the three against the VSIX installed into a fresh profile. The Electron and
Web shells are checked again with step 17.

### The look (2026-12-19)

**The user's look at the adjustments, 2026-12-19:** "Mostly good and I would
accept as it is." The one observation was about a Markdown table and is
recorded in `035`. The colors, which were left to the user's judgment
(WUI-029 and WUI-308, in progress), are accepted as they are by the same
word.

**Still open here:** step 17, the documents and the verification on the
final sources, which can be written now; then the review of the
specification and the completion acceptance.

## Adjustment plan

Status: Approved

Approved on 2026-12-15, with all of the recommended decisions.

Covers the scope added after your first look. The Markdown work, including
file references that open, is `035-markdown-rendering.md`.

### Design

**Typography as one table.** `src/theme/typography.ts` in the shared UI
becomes the only source of the text roles: two bases (`ui`, `content`), the
roles with a short rule each for its size and line height, a floor for the
smallest steps, and the heading scales. A script writes the CSS variables
and the style utilities from the table, so they cannot drift, and a test
fails when the generated file is out of date. Adding a role is adding a row.

- The rules give today's values on Web and Electron: `ui` 14px, `content`
  15px.
- The thirteen places that use the style framework's text sizes directly go
  through the roles.
- Font families become roles: the UI font and the code font.
- The `Theme` object keeps its shape, with the role names it has today.
- Spacing, icon sizes, and corner radii get the same treatment, as open
  sets. This is what the React Native theme's layout sizes correspond to.

**VS Code bases from the extension host.** The host reads `window.fontSize`
and `editor.fontSize`, sends both when the view appears and when either
changes, and the page sets the two bases. The shell's stylesheet maps the
code font to the editor's font family and the UI font to the workbench's.

**Pages in the narrow layout.** The action bar becomes a switch with three
pages: conversation, sessions, connection. A page stays mounted while
another is shown, so it keeps its place. The connection page's entry shows
its status. The new-session action stays in the bar.

**Popovers.** A popover component is added to the shared UI, from the
component library it already uses. The message range and the agent choice
use it in every layout, anchored to the control that opens them.

**An editor tab.** The command "Crystal Lattice: Open in Editor Tab" opens
the same page with `createWebviewPanel`. The code that composes the page and
answers its messages is shared with the view. The two do not share state.

### Steps

- [x] 11. Put the text roles in one table with its generator, in the shared
  UI; route the direct uses through it; check that Web and Electron are
  unchanged.
- [x] 12. In the VS Code shell, send the two font sizes from the extension
  host and set the bases; map the font families.
- [x] 13. Make the narrow layout's three pages, with component tests.
- [x] 14. Add the popover and move the message range and the agent choice
  onto it, in every layout, with component tests.
- [x] 15. Add the editor tab, sharing the page composition and the bridge
  with the view.
- [x] 16. Extend the end-to-end test: the sizes under two set font sizes,
  the pages, the popovers, and the core loop in the editor tab.
- [x] 17. Update the specifications, the package documents, and the root
  pointers; run the verification on the final sources and record it.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 11 | Approve this plan and its decisions below | Waits |
| 2. Second look | After step 16 | Open the view in your VS Code: the text sizes under your settings, the pages, the popovers, and the editor tab; judge the colors that follow the theme | Due since 2026-12-21 |
| 3. Specification review | After step 17 | Review the rows that changed state and the technical specification's section | Due since 2026-12-21 |
| 4. Completion acceptance | After checkpoint 2 | Accept the VS Code shell as complete | After checkpoint 2 |
| On demand | Any step | Answer a question I raise: a change to shared code outside this plan, or a finding that contradicts an approved decision | Waits |

### Implementation decisions and open questions

- **Generated tokens (decide).** Recommended: the table is the source and a
  script writes the CSS and the style utilities. The alternative is a hand-
  written file with a test that keeps it in step with the table, as today.
- **Pages stay mounted (decide).** Recommended: yes, so each keeps its
  scroll position and state. The alternative is to mount a page when it is
  shown, which loses the transcript's position on every switch.
- **View and editor tab share nothing (decide).** Recommended: each has its
  own bridge and loads the saved connections for itself. The alternative is
  to keep one active connection for both, which needs a shared state that
  does not exist yet.
- **Heading scale in VS Code (decide).** Recommended: the normal scale, with
  no setting of its own in this step. Headings exist only with Markdown, and
  a setting can follow there.
- **Exclusion reversed.** The editor tab was excluded with the VS Code plan.
  You approved it on 2026-12-15.

### Documentation

- Updated: the theme and layout sections of the technical specification,
  and its section "Decided adjustments, not implemented", which then
  describes what exists.
- Updated: the VS Code shell's README and agent guidance, for the editor tab
  and the two font sizes.
- Updated: the root README and agent guidelines, for the editor tab.

### Task checklist

- [x] Human checkpoint 1 passed: adjustment plan approved by you (2026-12-15)
- [x] Text roles in one table, with its generator; Web and Electron unchanged
- [x] VS Code sends the two font sizes and sets the bases
- [x] Narrow layout has three pages, with component tests
- [x] Message range and agent choice are popovers, with component tests
- [x] Editor tab opens the UI
- [x] End-to-end test covers sizes, pages, popovers, and the editor tab
- [x] Specifications and documents updated
- [x] Verification on the final sources run and recorded
- [ ] Human checkpoint 2 passed: second look
- [ ] Human checkpoint 3 passed: specification reviewed by you
- [ ] Human checkpoint 4 passed: completion accepted by you

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Pages of their own in the narrow layout; choices open next to their control | Component tests render the three pages from the action bar, check that a page keeps its scroll position, and check that the popover opens on its control and leaves the conversation in place. The end-to-end test switches pages in the real view |
| An open set of text roles | A unit test lists the roles and checks that each defines a size and a line height from one base, and that the generated file matches the table. A component test adds a role and uses it without touching a component |
| VS Code sizes follow the two settings | The end-to-end test sets `window.fontSize` and `editor.fontSize` in its profile and reads the computed size of a label and of a message |
| An editor tab | The end-to-end test runs the command and completes the core loop in the tab |

### Additional implementation verification

- Manual: the pages, the popovers, and the sizes in a light and a dark
  theme, in your own VS Code.

## Implementation notes of the adjustment plan

### 2026-12-21: the documents completed, and the verification on the final sources

**Documents.** The root README and the root agent guidelines now say that
the view can open in an editor tab and that the extension connects by itself
to a server that runs for the workspace. The portable overview's platform
table carries the two rows of the font sizes and the editor tab. The VS Code
shell's README and agent guidelines, and the technical specification's
sections on the layout, the theme, and the adjustments after the first looks,
were already updated on 2026-12-20.

**Verification on the final sources**, after the merge of `develop`:

| Check | Result |
| --- | --- |
| Shared UI unit tests (`npm run ui:test`) | 134 passed |
| Shared UI lint, format, type check | pass |
| Web shell lint, format, type check, build | pass |
| Electron unit tests | 3 passed |
| Electron lint, format, type check | pass |
| Electron end-to-end tests, on the build output | 2 passed |
| VS Code unit tests | 87 passed |
| VS Code lint, format, type check | pass |
| Frontend SDK tests | 464 passed |
| VS Code end-to-end tests, on the build output | 4 of 5 passed. The live-development-server test did not open the view within its 44 seconds; run alone on the same build it passed in 7 seconds. The known timing flake, noted in `036` |
| Documentation site build | pass; 14 warnings, the same count as on 2026-12-15 |

Not run again for this record: the packaged Electron application and the
packaged VSIX, both older than the merged sources; the documentation site's
own tests; and the manual checks, which are yours.

**What remains is yours:** checkpoint 2, the second look (the sizes under
your settings, the pages, the popovers, the editor tab, and whether the
colors that follow the theme are good enough); checkpoint 3, the review of
the rows and the technical specification; checkpoint 4, the acceptance. The
Completion Notes are written after them.

**How to pass them.** All are due since 2026-12-21. Answer each with
"passed", or with what has to change first.

1. **Second look.** A server first, in a folder of yours:
   `.venv/bin/crystal-lattice --server --host 127.0.0.1 --config ~/.crystal/config.test-minimal.json`
   from the worktree root (the first start in a new home takes a few
   minutes). Then from the worktree root `npm run vscode:install`, then
   **Developer: Reload Window**; open that folder and run **Crystal Lattice:
   Open**.
   Check the text sizes under your own `window.fontSize` and
   `editor.fontSize`; switch the three pages from the action bar; open the
   message range and the agent choice; run **Crystal Lattice: Open in Editor
   Tab** and complete a conversation there. Judge the colors that follow
   your theme, in a light and in a dark one.
2. **Specification review.** In
   `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`:
   the rows under "## Layout model" of `requirements.md`, and in `technical-spec.md`
   the sections "VS Code shell", "Layout model", "Theme tokens", "Adjustments after the first looks". All thirteen rows under "VS Code
   platform" read Implemented.
3. **Completion acceptance.** Say "accepted" when the two above passed.

