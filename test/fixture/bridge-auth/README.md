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
use. The macOS test uses a packaged Release build with its own bundle identifier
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

External-fixture mode leaves teardown to its owner. The `status`,
`expire-offline`, `recover`, `expire-provider`, `recover-provider` and
`restart` commands control only the recorded disposable deployment. Native UI
tests request these operations from the host test runner. XCTest uses a separate
key-protected loopback control server because its sandbox cannot operate Docker.
That fixture server runs outside the application and only controls its recorded
test deployment. Application status and registration use the ordinary production
HTTP, plugin and bridge paths.