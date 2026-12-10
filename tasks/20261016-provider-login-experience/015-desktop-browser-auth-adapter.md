# Desktop Browser Authentication Adapter

Add provider-neutral macOS browser-auth orchestration so the desktop app can
own a localhost callback while connected to a local or remote backend.

## Requirements checklist

- [x] The macOS desktop app discovers applicable `session_browser_auth`
  elements and exposes them through the normal session-action interface.
- [x] Desktop binds the declared one-shot `127.0.0.1` receiver before invoking
  the provider-owned start action and passes only the resulting approved
  localhost redirect URI to the backend.
- [x] Desktop opens the authorization URL in the user's default system browser,
  not an embedded WebView or app-specific authentication browser.
- [x] Desktop captures one opaque callback URL and forwards it to the named
  connection, session, plugin, and `session_action_callback` element without
  parsing OAuth fields or exchanging tokens.
- [x] Cancellation, expiry, callback completion, app activation, connection
  loss/recovery, and teardown close the local receiver and cannot redirect a
  callback or cancel request to another connection or attempt.
- [x] Existing plugin-owned same-host terminal/backend browser login remains
  usable, and mobile iOS behavior is unchanged.
- [x] Android remains explicitly unavailable until its separate Custom Tabs
  and localhost receiver implementation is delivered.
- [x] Callback URLs, authorization codes, OAuth state, PKCE values, and tokens
  are absent from desktop persistence, logs, diagnostics, ordinary UI, and
  process-restoration state.

Parent Task:
`tasks/20261016-provider-login-experience/000-main.md`

Depends On:

- `tasks/20261016-provider-login-experience/010-codex-browser-login-and-method-selection.md`

## Open requirement questions

No material requirement question remains. The user approved the default system
browser as the macOS presentation surface. An app-owned authentication browser
is outside this task unless real provider behavior proves the default-browser
flow unusable.

## Supporting details

- The frontend SDK already validates `session_browser_auth` elements and owns
  provider-neutral bind-before-start, status polling, cancellation,
  callback forwarding, expiry, and reconnect behavior.
- Mobile iOS already supplies a production localhost receiver and system
  authentication adapter. Desktop currently has neither controller wiring nor
  a macOS native adapter.
- Codex and Anthropic both use provider-owned actions and callback elements;
  this task must not add provider-specific protocol logic to the desktop app.
- The existing desktop same-host path lets a backend-owned listener receive a
  callback opened in the default browser. This task adds the complementary
  UI-owned path needed when the backend is remote.
- The current `session_browser_auth.presentation` contract declares iOS and
  Android presentation. macOS support needs an explicit portable declaration
  and validation rather than frontend inference.

## Execution plan

Status: Approved

Extend the provider-neutral browser-auth contract with an optional macOS
presentation declaration whose approved kind opens the default system browser.
Existing declarations without macOS support remain valid and unavailable on
desktop rather than changing behavior.

Integrate `SessionBrowserAuthController` into the desktop connection/session
shell using the same connection-scoped ownership model as mobile. Add browser
elements to the existing desktop session-action surface only when the
declaration is valid and the native adapter is available.

Implement a small macOS native adapter that:

1. binds one declared port on `127.0.0.1` before backend start;
2. advertises the exact `http://localhost:<port><path>` URI;
3. opens the returned authorization URL through the default system browser;
4. accepts one bounded callback request and retains the complete callback URL
   only in memory;
5. signals the shared controller, which forwards the callback through the
   existing public backend API;
6. closes on completion, cancellation, expiry, teardown, or failed
   presentation.

Keep protocol parsing, state/PKCE validation, exchange, refresh, and credential
persistence in provider plugins. Do not add a public relay, custom callback
scheme, embedded browser, or desktop credential store.

Verify the contract and controller through shared SDK tests, desktop component
tests, a real HTTP backend plus production `RestAgentBackend`, deterministic
native listener tests, and a macOS application checkpoint. Cover direct and
bridge-connected ownership where the production harness supports the actual
transport.

### Implementation decisions and open questions

- Decision: desktop opens login in the default system browser.
- Decision: macOS presentation is explicit in the portable UI declaration and
  optional for backward compatibility.
- Decision: one desktop controller owns at most one in-memory browser-auth flow
  across open connections.
- Decision: the desktop adapter owns only browser presentation and the
  localhost receiver; provider plugins own every OAuth operation.
- Decision: the existing backend-owned same-host flow remains available.
- Decision: the native receiver uses a small BSD socket plus GCD dispatch
  source, which fits the current React Native macOS Objective-C++ toolchain
  without another dependency.

### Documentation

- Document default-browser presentation and the local-versus-remote backend
  ownership distinction in the desktop user guide.
- Extend frontend SDK browser-auth development documentation with the macOS
  presentation and adapter boundary.
- Keep provider documentation focused on contributed actions and callback
  ownership rather than desktop implementation details.

### Task checklist

- [x] Extend and test the portable macOS presentation declaration.
- [x] Integrate browser-auth discovery, controller ownership, status UI, and
  cancellation into the desktop application.
- [x] Implement the macOS default-browser plus localhost receiver adapter.
- [x] Add desktop component and lifecycle tests.
- [x] Add a real-backend callback integration through `RestAgentBackend`.
- [x] Verify the supported direct connection path plus shared
  reconnect/wrong-connection ownership; record that desktop has no production
  bridge transport to exercise.
- [x] Complete a macOS native application checkpoint.
- [x] Update maintained SDK and desktop documentation.

### Requirement verification

- A real backend contributes a browser-auth element; the production desktop
  app binds locally, starts the exact provider action, opens the default
  browser, captures the callback, crosses `RestAgentBackend` and the public
  callback-element route, and reaches the provider's terminal authenticated
  result.
- A remote backend cannot bind or receive the desktop-local callback directly;
  the UI-owned path completes without a public relay or frontend token logic.
- Cancellation, expiry, reconnect, wrong-connection, duplicate callback, late
  callback, and teardown tests prove one attempt cannot affect another and
  leave no listener or persisted OAuth material.
- Existing terminal/backend-owned browser login and mobile iOS browser login
  retain their established tests and behavior.

### Additional implementation verification

- Port conflicts fail before provider start and release any partial native
  state.
- Authorization presentation failure cancels the matching backend attempt when
  reachable and retains at most one bounded in-memory cancellation while the
  named connection is unavailable.
- App restart or process death does not restore callback URLs, authorization
  URLs, attempt secrets, or an apparently active login.
- Desktop accessibility identifiers and status labels remain stable across
  pending, authenticated, failed, canceled, and expired outcomes.

## Implementation Notes

- 2026-10-24: Execution began from the approved plan. The existing
  host-neutral controller already owns bind-before-start ordering, exact
  connection/session/callback routing, bounded in-memory reconnect and cancel
  handling, expiry, and teardown. Desktop implementation extended that
  boundary with optional explicit macOS presentation, one app-level
  controller, normal session-action discovery, and a native default-browser
  plus localhost receiver adapter. Existing unrelated worktree changes,
  including authentication/plugin changes and this task group's tracking
  updates, are being preserved.
- 2026-10-24: Implemented optional, backward-compatible
  `presentation.macos.kind = default_system_browser` validation and explicit
  provider declarations for ChatGPT/Codex and Anthropic. Existing elements
  without macOS presentation still validate but remain unavailable on
  desktop. Android remains on the unavailable adapter and the mobile iOS
  adapter/controller composition was not changed.
- 2026-10-24: Added one desktop-root controller across open connections and
  integrated validated browser-auth rows into the existing Session actions
  menu. The desktop host resolves the backend only by the recorded connection
  ID. Connection closure closes native state immediately and queues only the
  matching attempt cancellation until that connection returns; removal,
  cancellation, expiry, callback completion, presentation failure, and
  teardown clear native and private callback state.
- 2026-10-24: Added the macOS native adapter and sandbox server entitlement.
  The native module binds only declared ports on `127.0.0.1`, advertises the
  exact `localhost` URI, opens authorization URLs with `NSWorkspace` (the
  default system browser), enforces one GET for the exact path and Host with a
  16 KiB header bound and 10-second accepted-request timeout, returns a fixed
  no-store response, and retains one opaque URL only until consumption. A
  fixed rejection classification is the only browser-auth diagnostic; it
  contains no callback URL, query, code, state, verifier, or token.
- 2026-10-24: The deterministic macOS XCUITest built and launched the real app
  on an arm64 Mac, bound `127.0.0.1:1455`, completed one raw HTTP callback
  through the production adapter, verified the fixed response contains no
  callback canaries, and verified a duplicate connection is refused. The
  first realistic callback exposed that accepted sockets inherited
  `O_NONBLOCK`; clearing that flag before applying the bounded receive timeout
  fixed the race. The final focused native run passed.
- 2026-10-24: A real FastAPI backend plus production `FetchTransport` and
  `RestAgentBackend` discovered the macOS declaration, bound before start,
  crossed the public callback-element route, performed fixture token
  exchange, reached `authenticated`, and exposed no secrets in controller
  state. Desktop currently has only manual/direct REST connection composition,
  so no desktop bridge transport can be exercised; exact multi-connection and
  reconnect ownership remain covered in the shared transport-neutral
  controller and desktop lifecycle tests without claiming a desktop bridge
  product path.
- 2026-10-24: Verification passed the complete frontend SDK suite (57 files,
  428 tests), desktop TypeScript, the focused desktop component/adapter slice
  (4 files, 11 tests), the real-backend desktop integration (1), the focused
  macOS native application test (1), the Anthropic auth package (93), the
  ChatGPT auth package excluding manual integration (35 passed, 2 deselected),
  provider contract tests, plist/project
  validation, Prettier checks for the new browser-auth TypeScript files, and
  `git diff --check`. Mobile TypeScript and the focused unchanged iOS
  browser-auth component/adapter slice (2 files, 8 tests) also passed. The
  complete desktop Jest suite executed all 225 assertions successfully but
  exited nonzero after completion because the existing `DependencyFlatList`
  test scheduled a React Native timer after environment teardown; the focused
  affected/regression slice exits successfully.

## Completion Notes

- Delivered provider-neutral macOS browser-auth orchestration using the
  existing shared controller, an optional `default_system_browser`
  presentation declaration, and a desktop-native one-shot localhost receiver.
- The desktop app opens authorization URLs through `NSWorkspace`, retains
  callback URLs only in memory, and forwards them opaquely through the named
  connection, session, plugin, and callback element. Provider plugins retain
  state, PKCE, exchange, refresh, and credential ownership.
- The native receiver binds only `127.0.0.1`, advertises `localhost`, accepts
  unique unprivileged ports and a bounded unambiguous path, validates one
  bounded GET with an exact Host, and closes on completion, cancellation,
  expiry, failure, or teardown.
- Decisive evidence includes the real FastAPI/`RestAgentBackend` callback flow
  and the arm64 macOS application/XCUITest using the production native module.
  Focused component, adapter, reconnect, wrong-connection, and regression
  suites passed.
- Desktop currently provides direct/manual REST connections and has no
  production bridge transport. Bridge-backed desktop verification was
  therefore not claimed; the shared transport-neutral controller retains
  connection identity and reconnect coverage.
- The complete desktop Jest command executed all assertions but exited
  nonzero because an existing unrelated `DependencyFlatList` timer fired
  after teardown. Focused affected and regression commands exited
  successfully.
- No commit was created.

## Post-completion follow-up

- 2026-10-24: Review found that the initial focused browser-auth XCUITest
  command inherited the production desktop bundle identifier, so it could not
  coexist with a running Release app. The maintained command now uses a
  dedicated browser-auth test bundle identifier and DerivedData directory,
  consistent with the desktop native-harness policy. The Release app is not
  terminated or modified by the test. The corrected command passed its native
  one-shot callback test while the existing Release process remained running.
- 2026-10-20: A separately identified full Release acceptance build connected
  to a clean local backend while the ordinary Release app remained open. The
  user completed real Anthropic browser OAuth through the desktop-owned
  localhost callback and confirmed that an ordinary `claude-sonnet-5` request
  succeeded with the resulting dedicated credential.