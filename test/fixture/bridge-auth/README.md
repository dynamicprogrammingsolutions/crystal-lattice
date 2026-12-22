# Saved bridge login integration fixture

This fixture starts the repository's Authentik/PostgreSQL/bridge Compose
deployment with isolated resource names and loopback ports. It creates a
regular `bridge-users` account, uses real Chromium and the normal
`crystal-lattice auth login bridge` device flow, and starts the Python server
through its public CLI with the saved credential.

The disposable provider uses 30-second access tokens. The deployed defaults
remain unchanged. The native tests connect to the Python server through
production UI and run **Bridge login status** before and after actual token
expiry. They stop the bridge and then the identity provider, recover both,
restart the Python server, and verify authenticated discovery/proxying through
`HttpBridgeTransport`. The SDK verifier reads the server's real saved access
grant; it does not establish a separate mobile-owned account session.

Prerequisites are Docker, the repository Python environment with Playwright
and Chromium, installed Node workspaces, and the platform build tools. Keep
macOS XCTest and Detox execution sequential because they share window focus.

From the repository root, build and test iOS:

```bash
npm --prefix mobile/crystal-lattice-control-rn run detox:build:ios
npm --prefix mobile/crystal-lattice-control-rn run detox:test:bridge-auth:ios
```

Set `DETOX_IOS_DEVICE_ID` to an isolated simulator when another simulator is in
use. The macOS test signs out, starts browser login from the default-pinned
Sessions action, then repeats from the application banner after a second logout.
XCTest drives the system browser opened by Desktop. It checks the disposable
issuer's origin, fills the visible username and password fields with the fixture
account on both explicit logout/login attempts and waits for the callback
without clicking another approval. A subsequent lost grant is
recovered through the shared browser without typing credentials, while explicitly
approving Authentik's account-confirmation page. Repeated same-account login
also must wait on that page.
Leave the Mac unlocked and let XCTest control the windows. The test handles
credential entry and follows the real redirect to the Mac listener. It verifies
that the banner resolves, the server registers, and the production SDK proxies
before and after a server restart. Safari is the verified macOS browser.
The test uses a packaged Release build with its own bundle identifier
and does not connect to a running Metro server:

```bash
npm --prefix desktop/crystal-lattice-control-desktop-rn run test:macos-ui:bridge-auth
```

Each command normally creates a fresh deployment and removes its own
containers, volumes, network and bridge image during teardown. Credentials
and logs remain in the private temporary fixture directory for investigation.
The fixture does not access AWS or the deployed demo.

To investigate a failure or share one deployment between sequential runs:

```bash
.venv/bin/python test/fixture/bridge-auth/fixture.py start \
  --directory /tmp/crystal-bridge-auth-check

BRIDGE_AUTH_FIXTURE_DIR=/tmp/crystal-bridge-auth-check \
  npm --prefix mobile/crystal-lattice-control-rn run detox:test:bridge-auth:ios

BRIDGE_AUTH_FIXTURE_DIR=/tmp/crystal-bridge-auth-check \
  npm --prefix desktop/crystal-lattice-control-desktop-rn run test:macos-ui:bridge-auth

.venv/bin/python test/fixture/bridge-auth/fixture.py stop \
  --directory /tmp/crystal-bridge-auth-check
```

With a running fixture, exercise the server half independently of a graphical
Desktop session. This uses the public action and notification APIs, Chromium,
a real loopback redirect and bridge proxying:

```bash
.venv/bin/python test/fixture/bridge-auth/fixture.py check-browser-login --directory /tmp/crystal-bridge-auth-check
```

The broader login-policy test keeps a browser session across two invited users.
It expects a direct return after a fresh password login and approval on each
reused browser session. It checks account switching through **Not you?**, old
clients requesting consent, cancellation, cleared cookies, replay, changed
state, expiration after a 62-second delay and policy failure. It checks that standard first-party approval pages
omit the permissions list. A real CLI running under a pseudo-terminal must still
wait for device approval after a fresh login and during recovery.

All account and token operations belong to the disposable fixture:

```bash
.venv/bin/python test/fixture/bridge-auth/fixture.py check-login-policy --directory /tmp/crystal-bridge-auth-check
```

The iOS account runner builds both Detox and XCTest consumers. When shared
browser authentication presents iOS domain consent, a small XCTest driver accepts
the actual system alert while Detox checks the issuer handoff. The full account
XCTest then signs in through the browser, repeats explicit logout/login, and
recovers after the issuer rejects the phone's refresh grant. No test-only login
route or injected phone credential is used.

External-fixture mode leaves teardown to its owner. The `status`,
`expire-offline`, `recover`, `expire-provider`, `recover-provider` and
`restart` commands control only the recorded disposable deployment. Native UI
tests request these operations from the host test runner. XCTest uses a separate
key-protected loopback control server because its sandbox cannot operate Docker.
That fixture server runs outside the application and only controls its recorded
test deployment. Application status and registration use the ordinary production
HTTP, plugin and bridge paths.

## Mobile account profiles

From the repository root, run the iOS account suite with:

```bash
npm --prefix mobile/crystal-lattice-control-rn run test:ios-ui:accounts
```

The runner creates a simulator and a disposable CA. Two HTTPS issuer
origins and three bridges exercise separate accounts and compatible
issuer/client reuse. Detox follows the global account and connection-wizard
banner into the real authorization endpoints. XCTest completes both browser
sign-ins, checks discovery on all three bridges, signs out of the global
profile and creates a session on the independently authenticated server.
XCTest also approves the separate bridge login from the saved card and the
Sessions menu with the server disconnected. The combined run then hands the
same installation to Detox using `--reuse`. Detox exercises both action bars,
relaunches to check pin persistence, opens a session from the card menu and
checks that the menu's login reaches the selected issuer. The host checks the
new sessions through that server's public API after each phase.
The default run removes its simulator and Compose resources. A supplied
simulator or fixture is caller-owned. Use a fresh simulator or fixture for
an initially signed-out run because Keychain entries survive app reinstall.

For Android Detox, start a dedicated emulator with an HTTPS browser. Run
the following from the repository root, choosing a new fixture directory
and replacing the serial with the one from `adb devices`:

```bash
export BRIDGE_AUTH_FIXTURE_DIR="$(mktemp -d)/fixture"
export DETOX_ANDROID_DEVICE_ID=emulator-5554
.venv/bin/python test/fixture/bridge-auth/fixture.py start --tls --directory "$BRIDGE_AUTH_FIXTURE_DIR"
(
  cd mobile/crystal-lattice-control-rn/android
  ./gradlew --init-script ../../../test/fixture/bridge-auth/android.gradle \
    :app:assembleE2e :app:assembleE2eAndroidTest -DtestBuildType=e2e
)
(
  cd mobile/crystal-lattice-control-rn
  ./node_modules/.bin/detox test -c android.emu.e2e e2e/accountProfiles.e2e.test.ts --cleanup
)
.venv/bin/python test/fixture/bridge-auth/fixture.py stop --directory "$BRIDGE_AUTH_FIXTURE_DIR"
```

The Gradle init script adds the fixture CA to the E2E APK for `127.0.0.1`.
Detox forwards the fixture ports and verifies the native settings, the
login-required banner and the HTTPS browser handoff for each issuer.
The browser has its own trust store. The Android test ends at the browser
handoff. The iOS XCTest covers credential entry and callback completion.

## Server renewal and outage recovery

Run from the repository root. The metered profile adds a loopback reverse proxy
that counts requests while either upstream is stopped. `check-recovery` starts
a second real CLI server sharing the primary credential, waits for two channel
expirations on each, revokes the grant at Authentik, checks that receiver-side
counts stay constant during repeated status reads, then signs in through a
separate CLI and proxies through both servers. `check-outages` stops and
restores each service, measures retries at the proxy, and verifies relay use.

```bash
fixture_dir="$(mktemp -d)/fixture"
python=.venv/bin/python
fixture=test/fixture/bridge-auth/fixture.py
"$python" "$fixture" start --directory "$fixture_dir" --metered
"$python" "$fixture" check-recovery --directory "$fixture_dir"
"$python" "$fixture" check-outages --directory "$fixture_dir"
"$python" "$fixture" stop --directory "$fixture_dir"
```


For a busy build host, prefix the account runner with `ACCOUNT_XCODE_JOBS=1` to
limit Xcode build concurrency. Keep the Mac unlocked for native macOS XCTest.
This does not change the simulator browser or application behavior under test.


The fixture copies the deployment blueprints into its private directory and sets
its token lifetime to thirty seconds there. This keeps the worker's managed
configuration consistent with the expiry tests. The repository deployment's
ten-minute default is unchanged.
