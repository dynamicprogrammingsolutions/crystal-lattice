# VS Code shell

Provide the same UI inside VS Code as an extension that hosts the shared
renderer in a webview panel and connects to servers through an approved
transport approach (Q2).

## Requirements checklist

- [ ] A VS Code extension hosts the shared UI unchanged in a webview panel and
  completes the core loop against a real server.
- [ ] Extension requests reach servers through the approved transport
  approach (Q2), implemented against the shared SDK `Transport` contract.
- [ ] The webview loads only the extension's own scripts and styles under a
  content security policy, with assets resolved through webview URIs.
- [ ] The VS Code shell uses a narrow layout suited to a side panel, with the
  important actions at the top.
- [ ] The extension contributes a command that opens the UI, and activates on
  that command.
- [ ] The extension can be packaged into a VSIX that installs into VS Code and
  runs the core loop.

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

Depends On: `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`

## Supporting details

- **Fact:** The SDK `Transport` contract is a single request-shaped method
  (`request({ method, path, headers, body, timeoutMs, signal })`), and the
  SDK's event streaming is polling-based (`PollingEventSource`). A message
  bridge that carries requests and responses therefore needs no streaming
  channel.
- **Fact:** VS Code webviews run in an isolated origin, must load scripts and
  styles through `asWebviewUri`, and require a nonce-based content security
  policy for scripts. Webview state is not reliably persisted across updates,
  so durable state belongs in the extension host.
- **Fact:** From an extension host, Node `fetch` is not subject to browser
  CORS or mixed-content rules, and `SecretStorage` holds secrets outside the
  webview.
- **Fact:** The real-backend harness
  (`packages/frontend-sdk/src/integration/harness.ts`) can start a server for
  tests.
- **Constraint:** Packaging publication is owned by 050. This subtask
  produces a locally packageable VSIX.

## Execution plan

Status: Draft

### Design

**Package layout.** `vscode/crystal-lattice-vscode/` with:

- `src/extension.ts`: activation, the open command, and the webview panel
  provider that generates the webview HTML with a nonce and resolved URIs.
- `src/hostBridge.ts`: request and response correlation over webview
  messages, abort forwarding, and execution of requests in the extension host
  (the recommended approach for Q2).
- `src/stateBridge.ts`: key-value storage backed by extension host global
  state, and credential storage backed by `SecretStorage` for 040.
- `webview/`: a Vite build that renders `CrystalLatticeApp` with VS Code
  adapters: `VsCodeMessageTransport` (implements the SDK `Transport`) and the
  host-backed key-value store.
- Packaging configuration for a VSIX.

**If Q2 selects direct webview HTTP instead:** the webview uses
`FetchTransport`, and the server CORS allowlist must admit the webview origin.
Webview origins are not stable or predictable, which makes an exact-origin
allowlist impractical. That is the main reason for the recommendation.

**Theme.** The webview maps the shared CSS-variable tokens to VS Code theme
variables so the UI follows the user's color theme.

**Narrow layout.** The extension selects VS Code's narrow layout on the
layout boundary from 010: one column with the conversation as the main
content and the important actions (send, new session, connection) in a bar at
the top, because a side panel has no room for a sidebar beside the
conversation. The session list and the connection view are reached from that
bar. The views themselves are the ones built in 010.

**Tests.** A Vitest suite drives the real host-bridge module with a simulated
webview message channel against a server started by the shared harness: a
request/response round trip, an HTTP error, a timeout, and an abort. An
extension-host test (`@vscode/test-electron`) opens the panel through the
registered command. The visual core loop inside the real webview is a named
manual check because no maintained tool drives real webview content here.

### Steps

- [ ] Resolve Q2; if the recommendation is kept, proceed as designed.
- [ ] Scaffold the extension and webview build with scripts (dev, build,
  package, test, typecheck, lint).
- [ ] Implement the host bridge (correlation, abort, timeouts) and its tests
  against a harness-started server.
- [ ] Implement the webview panel provider (HTML, content security policy,
  asset URIs) and the open command.
- [ ] Implement the VS Code adapters (`VsCodeMessageTransport`, host-backed
  storage, theme mapping) and the renderer entry.
- [ ] Design and implement the narrow layout on the layout boundary from 010,
  with its component tests.
- [ ] Add the extension-host test that opens the panel.
- [ ] Package a VSIX and verify it installs and runs.
- [ ] Add the VS Code capability row to the portable specification; record the
  transport approach, theme mapping, how the portable requirements apply to
  VS Code, platform-specific requirements, and state in the web UI
  specification's VS Code platform section; write package README and agent
  guidance.

### Implementation decisions and open questions

- **Q2 (from the parent):** transport approach. Recommended: extension-host
  bridge.
- **Theme (user-visible, confirm):** follow the VS Code color theme through
  variable mapping (recommended) versus fixed default tokens.
- **Narrow layout (decided 2026-12-13; arrangement designed here):** the
  arrangement described in Design is confirmed when this plan is approved.
- **Placement (user-visible, confirm):** the UI opens through a command. A
  narrow layout suits a sidebar view, an editor-area panel, or both; the
  recommended first delivery is an editor-area panel, with a sidebar entry
  point added later.
- **Keyboard (risk to verify):** confirm that composer shortcuts are not
  captured by VS Code inside the webview; record any limitation.
- **Exclusions (confirm):** no sidebar view, status-bar item, or
  workspace-trust customization in the first delivery.

### Documentation

- New: `vscode/crystal-lattice-vscode/README.md` and `AGENTS.md`.
- Updated, portable: `docs/development/specifications/frontend-ui/`
  (VS Code capability row and portable behavior notes; no completion state).
- Updated, the web UI specification's VS Code platform section:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`
  (how the portable requirements apply to VS Code, the transport approach,
  and platform-specific requirements with completion state).
- Updated: root `README.md` and root `AGENTS.md` entries added in 010.
- Release and marketplace documentation is owned by 050.

### Task checklist

- [ ] Q2 resolved
- [ ] Extension and webview build scaffolded with scripts
- [ ] Host bridge implemented and tested against a real server
- [ ] Panel provider and open command implemented
- [ ] VS Code adapters and renderer entry implemented
- [ ] Narrow layout implemented with its component tests
- [ ] Extension-host test passing
- [ ] VSIX packaged and verified
- [ ] Portable and web UI specifications, README, and agent guidance updated

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Hosts the shared UI and completes the core loop | Manual check in the Extension Development Host: open the panel, connect to a harness-started or local server, send a message, observe the streamed reply; inspection shows the renderer entry differs from the Web shell only by adapters |
| Requests use the approved transport | Host-bridge tests: request and response round trip, error, timeout, and abort against a real server started by the harness |
| Narrow layout with the important actions at the top | Component tests render the shared views under the narrow layout and assert that the action bar precedes the main content; the manual core-loop check confirms it is usable at side-panel width |
| Content security policy and webview URIs | Extension-host test asserts the generated HTML references only webview URIs and a nonce-based policy; the manual check confirms the panel renders with the policy enforced |
| Open command and activation | Extension-host test runs the registered command and asserts the panel opens |
| Packageable VSIX that installs and runs | Packaged VSIX installed into VS Code; the manual core-loop check repeated on the installed extension |

### Additional implementation verification

- Manual: confirm the UI is usable under a light and a dark VS Code theme.
