# Local Provider Authentication on iOS

Make both subscription logins accessible from **Local provider settings**,
before a chat session exists, and keep the provider form usable while typing.

## Requirements checklist

- [x] ChatGPT uses native browser sign-in as the primary action and keeps
  device code as a separate alternative. API key and ChatGPT remain
  independent credential paths and selectable provider defaults.
- [x] Anthropic offers separate **API key** and **Login** defaults. Native
  browser login works with a local Anthropic subscription, without requiring
  an API key or offering a device-code option.
- [x] Account login and logout do not change the selected default or delete
  the API key. The selected default survives relaunch; **Test** validates
  the selected method without saving edits itself.
- [x] The software keyboard does not block reaching the bottom provider
  controls or closing Local provider settings.

Parent Task: tasks/20261016-provider-login-experience/000-main.md

## Scope and supporting details

- Owns the iOS in-process runtime and Local provider settings. Connected
  server login, desktop presentation, Android, and global attention are
  unchanged. This task can proceed independently of the Claude tool defaults.
- The existing iOS browser adapter already owns native presentation and the
  loopback listener. The embedded runtime already exposes application actions
  and stores provider API keys in Keychain.

## Execution plan

Status: Approved

Expose each auth plugin's browser and account controls to Local provider
settings independently of the selected default and without creating a chat
session. Reuse the shared browser-auth flow and native iOS adapter; route
start, status, cancellation, and the callback through the owning embedded
application plugin. Bundle the Anthropic auth plugin and request-time feature
and resolve the same sandboxed credential path for both. Keep Android and
desktop adapters out of this change. Use the modal's keyboard avoidance and
scrollable layout to keep the footer controls and Close reachable.

### Implementation decisions and open questions

- Plugin UI elements describe the controls; plugin actions remain callable
  procedures. React Native does not exchange tokens or persist OAuth secrets.
  Callback completion must target the original local provider and attempt,
  never the active remote connection.
- Render Anthropic manual continuation only when the plugin offers it as a
  follow-up; do not add a second sign-in button for it.
- Upgrades keep Anthropic in API-key mode until the user selects Login.
  Anthropic login maps to `oauth` and uses the provider's existing official
  endpoint restriction; preserve custom API-key settings.
- No open requirement question. Simulator settings and keyboard checks
  passed; physical-device acceptance was confirmed on December 1, 2026.

### Documentation

- Update the mobile Local agent help and embedded iOS configuration docs
  with the browser-first flow, device-code alternative, and saved defaults.

### Task checklist

- [x] Wire both auth plugins into the embedded runtime and build the
  embedded archive; verify imports and status actions from the archive.
- [x] Implement the local settings controls and keyboard-aware layout; add
  component and embedded-runtime coverage.
- [x] Make the Detox helper wait for provider content readiness rather than
  just modal visibility. Rerun and diagnose any remaining scroll or layout
  failure without weakening the assertion.
- [x] Verify native localhost callback completion with the simulator fixture,
  callback and cancellation routing in Local provider settings, and the
  ChatGPT device-code simulator start/cancel flow.
- [x] Review and commit the focused change separately from the Claude tool
  defaults; verify real provider login and requests on a physical iPhone.

### Requirement verification

- Run `npm run detox:test:local-provider-settings:ios` from the mobile
  package against its Release simulator build. Verify both browser controls,
  the ChatGPT-only device-code alternative, mode selection and persistence,
  and that a bottom input can be edited with the software keyboard visible
  while **Test** and **Close** remain reachable. Cover native callback
  completion and cancellation with deterministic regression tests.
- On a physical iPhone, use **Home → Local provider settings** to sign in to
  each provider through the native browser, select its login default, open
  **Local agent**, and send a request with the corresponding agent. Verify
  ChatGPT device code as the alternative and API-key mode for both providers.
  Check that relaunch and logout preserve the chosen default and other
  credential path. These checks use the same on-device runtime the settings
  control, not a connected server.

## Implementation Notes

- 2026-11-19: In-worktree implementation is not yet committed. The embedded
  runtime/configuration tests passed (43), the mobile Jest suite passed (377),
  and TypeScript, the embedded archive smoke, and the Release simulator build
  passed. These do not establish hosted sign-in success or keyboard layout.
- The Detox readiness wait now uses rendered provider controls instead of a
  fixed delay after opening the modal. The Release simulator settings test
  passed, including both saved modes after relaunch and reaching **Test** and
  **Close** while software keyboard geometry was still active. ChatGPT
  device-code start/cancel and the native browser-to-localhost callback
  fixture passed separately. Component tests check both local callback
  targets and native cancellation. The native fixture does not perform real
  provider login.
- The **Test** action now rejects ChatGPT mode without a valid locally saved
  login even if the model is in the catalog; discovery remains available
  before sign-in. Embedded runtime/configuration tests passed (44).
  Real on-device sign-in and requests remain unverified.
- 2026-11-29. Built and verified the development-signed iOS Release app,
  version `0.10.0` build `1`, from the current `develop` worktree at
  `5bc15e66` with local follow-up changes and concurrent OpenAI provider
  changes. The signed ARM64 app includes the JavaScript bundle and both
  embedded auth plugins. The provisioning profile includes the paired
  iPhone. The local artifact is
  `artifacts/provider-login-iphone-5bc15e66/CrystalLattice.app`.
  Installation and real-account acceptance are pending.
- December 1, 2026: Commit verification passed TypeScript, all 20 focused
  settings/native-adapter component tests, and all 45 embedded-runtime and
  configuration tests. Two reviewer-model expectations were brought into
  line with the separately updated maintained model; no runtime behavior
  changed during this verification. Ruff and whitespace checks passed.

## Completion Notes

- December 1, 2026: The user confirmed that the prepared physical-device
  build works after receiving the Local provider settings acceptance
  checklist, and requested the changes be committed.
- Both providers use their plugin-contributed browser and account controls.
  ChatGPT retains its device-code alternative; API-key credentials and saved
  authentication defaults remain independent of account actions.
- Verification includes embedded runtime/configuration tests, component
  callback and cancellation coverage, TypeScript, the embedded archive
  import/action smoke, Release simulator and device builds, Detox settings
  and keyboard checks, and native localhost callback coverage. The native
  callback fixture is automated browser/listener evidence; real-provider
  acceptance is the user's physical-device confirmation.
- No material plan deviation. Refreshed internal TestFlight review and
  publication remain owned by
  `tasks/20261020-provider-login-release.md`; this completion does not
  authorize a `develop`-to-`main` merge.
