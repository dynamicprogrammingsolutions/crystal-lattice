# Mobile session browser-auth integration

Mobile session chat discovers validated `session_browser_auth` declarations
separately from ordinary `session_action` elements. Browser login and device
code therefore appear as independent action rows; the device-code row
continues through the ordinary action runner with fixed
`method=device-code`.

Session notification follow-ups with `kind: "invoke_ui_element"` enter this
same path. The chat host resolves the exact plugin, element ID, and UI type
from its current normalized elements before calling the shared controller.
Stale, inapplicable, wrong-type, or unavailable references do not invoke a
backend action and never bypass receiver bind-before-start.

The app-level `SessionBrowserAuthProvider` owns the host-neutral controller
across session-screen remounts and tab changes. It resolves a backend only
when the flow's recorded connection ID is the currently open connection. It
does not select a connection, change tabs, focus a session, or navigate in
response to a callback.

Current iOS builds link `IOSSessionBrowserAuthNativeAdapter`, backed by the
local `CrystalLatticeBrowserAuth` pod. Production composition supplies that
adapter whenever the native module is linked. Android links the Kotlin
`CrystalLatticeBrowserAuth` module through its local React package and uses
`AndroidSessionBrowserAuthNativeAdapter`. Builds without their platform
module receive the unavailable adapter. A validated, backend-contributed
`session_browser_auth` element is the sole feature-exposure gate in ordinary
session UI; native capability alone does not create an action. Device code
remains independently usable on both platforms. The deterministic native
harness remains available and uses the same production adapter factory.

The iOS module:

- binds `127.0.0.1` on `1455`, then `1457`;
- advertises `localhost` and accepts one request at `/auth/callback`;
- requires GET, one valid localhost Host header, no request body, and bounded
  headers;
- applies a 10-second accepted-request timeout and a 15-minute receiver
  lifetime bound;
- stores the complete callback URL only in native memory until one
  `consumeCallback(...)`;
- retains an existing listener across activation and, when that listener has
  failed, been cancelled, or gone missing, rebinds only the originally
  advertised port and callback path with the same in-memory flow identity;
- never tries the alternate approved port after authorization has started;
  an unavailable original port terminates the attempt and requires a new
  login;
- returns a fixed no-store text response without reflecting query data;
- presents only `ASWebAuthenticationSession` with
  `prefersEphemeralWebBrowserSession = false`;
- closes listener, connection, timers, browser session, and callback memory on
  terminal cleanup.

It does not use embedded Python, an iOS background task or mode,
`SFSafariViewController`, a WebView, or a public callback relay.

The Android module uses the same adapter contract. It binds a one-shot
`ServerSocket` to `127.0.0.1` using the provider-declared ports and path, before
the start action runs. Codex declares `1455` then `1457` at `/auth/callback`;
Anthropic declares `53692` at `/callback`. GET, Host, path, body declarations,
the 16 KiB header bound, the absolute 10-second request deadline, and the
15-minute native lifetime bound are enforced locally. Address reuse allows
subsequent attempts after a connection closes; simultaneous active listeners
cannot share a port.

Presentation resolves an installed AndroidX Custom Tabs provider explicitly;
it never falls back to a plain browser intent or WebView. Each browser
activity result belongs to its own attempt. Dismissal cancels only that
attempt; closing the flow finishes its browser activity and releases sockets,
timers, and callback memory. Activity callbacks do not independently own the
receiver. If recreation replaces the React root, its teardown retires the
flow; process death also loses the flow safely. Recovery requires a new login.
No Android service, background-execution permission, embedded Python, or
callback persistence is added.

The local callback response is a fixed no-store response with a redirect to
`crystal-lattice://auth-return/<opaque-flow-id>`. The app intent contains no
callback URL, code, OAuth state, or token. The native module recognizes only
a matching in-memory callback-ready flow; an app-return link cannot complete
OAuth or revive a flow after process death. OAuth validation and token
exchange remain backend-owned.

Flow state is memory-only. The public modal contains fixed status text and
Cancel or Close controls, never an authorization URL, callback URL, OAuth
state, code, verifier, token, or account identifier. One opaque callback URL
may remain privately in memory while the exact connection reconnects, bounded
by the backend attempt expiry. App process death loses the flow safely and
does not persist recovery data.

The embedded iOS transport now mirrors the public HTTP callback adapter at:

```text
POST /sessions/<session-id>/action-callbacks/<callback-element-id>
```

It forwards `plugin` and the opaque `redirect_url` to
`AgentApplication.execute_session_action_callback(...)` and returns the same
safe action envelope. This is transport parity only: embedded Python does not
own or bind the mobile localhost receiver.

Maintainer entry points:

- `src/browserAuth/SessionBrowserAuthContext.tsx`
- `src/browserAuth/sessionBrowserAuthNativeAdapter.ts`
- `src/SessionChatScreen.tsx`
- `ios/CrystalLatticeBrowserAuth/Sources/CrystalLatticeBrowserAuth.swift`
- `ios/CrystalLatticePythonRuntime/Python/crystal_lattice_mobile_runtime.py`
- `android/app/src/main/java/com/dynamicprogrammingsolutions/crystallatticecontrolrn/CrystalLatticeBrowserAuthModule.kt`

Focused verification:

```bash
npm run tsc
npm test -- --runInBand --runTestsByPath \
  __tests__/SessionBrowserAuthUi.test.tsx
npm run test:components:integration -- --runTestsByPath \
  __integration__/SessionBrowserAuth.realBackend.integration.test.ts
npm run detox:test:browser-auth-native:ios
DETOX_ANDROID_COLD_BOOT=1 DETOX_ANDROID_HEADLESS=1 \
  DETOX_ANDROID_AVD=CLC_HTTP_Bridge_API35_20261010 \
  npm run detox:test:browser-auth-native:android
pytest python_tests/test_crystal_lattice_mobile_runtime.py -q \
  -k session_action_callbacks
```

The Android suite requires a root-capable Google APIs emulator for inspecting
private app stores. It guards against physical-device execution and uses ADB
root only for that emulator inspection; the app keeps its normal release
permissions. Modal assertions and repeated action-menu taps after Custom Tabs
use Android's accessibility hierarchy and the production control IDs, avoiding
Espresso's stale underlying-window selection. The complete flow still starts
from the ordinary app connection wizard and session menu, uses the real native
adapter, and reaches the real Codex plugin through `RestAgentBackend` and the
public callback route against local authorization/token fixtures.

The iOS primary adapter has passed deterministic simulator callback completion.
The real-native simulator harness also verifies the fixed no-store response
without canary reflection, one-shot closure, 1455-to-1457 fallback, Host and
GET enforcement, the 16 KiB header bound, and the 10-second accepted-request
timeout. Simulator lifecycle fault injection additionally proves a refused
callback while backgrounded followed by successful retry after
exact-original-port foreground recovery, plus terminal failure when that
original port cannot be rebound while the alternate port remains unused. The
fault injection is simulator-only and launch-argument gated; it does not add a
React Native API or affect device builds.

One physical-device normal-completion check also passed on an iPhone 12 mini
running iOS 26.6.2. The physical check used a signed development build and
local deterministic authorize fixture; `ASWebAuthenticationSession` returned
through the phone-local listener and the harness reached `completed` without
an app-return deep link or background execution request.

The rebuilt foreground-recovery build passed a second physical checkpoint on
the same device and OS. The authentication page remained open while the user
switched to Mail for one minute, then returned to Crystal Lattice and completed
the callback; the harness reached `completed` through the original callback
identity. The physical checkpoint also confirmed explicit cancellation,
Home/background/foreground completion, lock/unlock completion, and a
five-minute foreground interaction delay. Deterministic native fault injection
continues to own proof of actual listener loss, exact-original-port retry, and
occupied-original-port terminal failure.

The remaining competing-auth-session, process-termination/relaunch, physical
port-conflict, duplicate/late-callback, secret-store/log inspection, and
hosted forced-refresh checks are not complete. Android physical-device
acceptance remains a separate pending checkpoint; emulator success does not
establish that evidence. Background mechanisms and every fallback browser
surface remain unimplemented. Device code remains an independently supported
production alternative.

Android verification passed all 16 cases in one cold, headless API 35 Google
APIs emulator run. Coverage includes strict HTTP validation and bounds,
one-shot cleanup, Codex port fallback/conflicts, the Anthropic port/path,
explicit cancellation, tab dismissal, task switching with a bounded fixture
delay, process-death cleanup, and a stale app return. The combined ordinary-app
case verifies PKCE, the real Codex plugin's token exchange and owner-only
credential write, safe visible completion, and absence of canaries from app
stores, logs, completed activity intents, and the accessibility tree. Denial
preserves the credential without another exchange. Font-scale-driven Activity
recreation retires the pending flow without killing the process or replacing
the saved credential. These local fixture checks do not establish physical
device, long MFA, hosted provider, or forced-refresh acceptance.

## Physical-device checkpoint

Do not infer this checkpoint from the simulator result. A tester must:

1. Connect a development iPhone, select it in
   `ios/CrystalLatticeControlRN.xcworkspace`, configure signing, and install
   the current app without adding background capabilities.
2. Start the native authorize fixture on the Mac:

   ```bash
   CLC_BROWSER_AUTH_FIXTURE_PORT=8765 \
   CLC_BROWSER_AUTH_FIXTURE_MANUAL_COMPLETION=1 \
   npm run browser-auth:fixture
   ```

   In the Xcode Run scheme, add `-clcBrowserAuthHarness 1` and
   `-clcBrowserAuthAuthorizeUrl http://<mac-lan-ip>:8765/authorize`. Run the
   app on the phone and accept the system authentication prompt. Leave the
   fixture's **Complete sign-in** page open, switch to Mail for one minute,
   then return to Crystal Lattice and select **Complete sign-in**. Require the
   harness status to become `completed` through the originally advertised
   port and path. Confirm neither canary appears in the app UI or device logs
   and both callback ports are closed afterward.
3. For the complete product path, start the deterministic authorize/token
   fixture and backend on the Mac, using the Mac's LAN address for
   device-reachable backend endpoints while preserving the advertised OAuth
   callback as `http://localhost:<1455|1457>/auth/callback`. No browser-auth
   rollout launch argument is required.
4. Connect the app to that exact backend, open an applicable OpenAI Responses
   session, and select **Sign in with ChatGPT in browser**. Confirm that
   `ASWebAuthenticationSession`, not Safari view controller or a WebView,
   appears.
5. Complete the deterministic normal redirect and verify automatic return to
   Crystal Lattice, one callback exchange, safe terminal status, and closed
   ports.
6. Repeat with denial, user cancellation, a long MFA-style delay, Home and
   foreground transitions, lock/unlock, another authentication session,
   process termination/relaunch, port 1455 occupied with 1457 fallback, both
   ports unavailable, and duplicate/late callbacks. The focused foreground
   recovery checkpoint uses the one-minute Mail switch above, not a
   five-minute wait.
7. Capture device model, iOS version, native timestamps, app lifecycle,
   listener state, browser-session state, and a passing foreground control.
   Inspect device/app logs and persisted stores for seeded callback canaries.

Only separately approved hosted acceptance may replace the deterministic
fixture with OpenAI sign-in. A reproducible physical-device failure with the
required control evidence is necessary before considering any fallback.

## Hosted human sign-in checkpoint

Hosted ordinary-app acceptance passed on an iPhone 12 mini running iOS 26.6.2.
The signed app ran without harness or rollout arguments, connected to an
isolated backend, and exposed browser login and device-code login as separate
backend-contributed rows. Real ChatGPT sign-in completed through
`ASWebAuthenticationSession` and the phone-local receiver. The backend saved
the credential, reloaded it after restart, discovered supported models, and
completed a `gpt-5.6-sol` request initiated from the mobile app. Forced token
refresh remains a separate unchecked acceptance item.

## Android physical-device checkpoint

This checkpoint is pending and must not be inferred from emulator results.
Install the current Android build on a development device with a Custom Tabs
provider. Use the local authorization/token fixture and a backend reachable at
the workstation's LAN address, while keeping the OAuth callback on the phone
at the provider-declared `http://localhost:<port>/<path>`.

Start from the ordinary session browser-login row. Verify completion, denial,
tab dismissal, explicit cancellation, delayed MFA-style interaction, Home and
task switching, lock/unlock, Activity recreation, process termination and
relaunch, preferred-port conflict, both ports unavailable, and duplicate/late
callbacks. Require safe status, one backend exchange on success, and released
listeners on every terminal outcome. Capture the device/OS and native
lifecycle evidence, and inspect app intents, logs, preferences, databases,
saved state, and accessibility text for fixture canaries.

Keep the device-code action independently available. Do not add a service,
background mechanism, alternative browser surface, or hosted-provider sign-in
as part of this checkpoint without its separate approval. The existing generic
HTTP bridge coverage and transport-neutral reconnect tests remain the bridge
boundary; a provider-specific real-bridge OAuth run is not required.