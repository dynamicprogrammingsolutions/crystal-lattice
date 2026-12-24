# Bridge Auth Application Plugin

This first-party application plugin owns terminal/server bridge-account login
and refresh credentials. It discovers public OIDC settings from the configured
bridge URL, starts the provider's device authorization flow, persists the
resulting credential privately, and supplies short-lived access tokens to the
registered-server bridge adapter.

Current implementation:

- `crystal-lattice auth login bridge`
- `crystal-lattice auth status bridge`
- both take `--json` and print each result as one JSON line, flushed, for a
  program that follows them (Crystal Lattice Manage does)
- device authorization discovered from `/bridge/v1/authentication` and the
  issuer's OIDC discovery document
- foreground status polling
- private atomic credential storage
- refresh and logout
- application-level login/status/logout actions for desktop delegation

On Desktop, connect directly to the running server and choose **Log in to
bridge** in the Sessions header or the **Bridge sign-in required** banner.
Desktop opens the system browser and receives the redirect on the Mac. Leave
the login status window open until sign-in finishes. The server exchanges the
code, saves the credential and reconnects. Closing the status window cancels
that attempt. Terminal login uses device authorization and continues to offer a
code when the provider requires manual entry.

On first login or after **Log out of bridge**, enter your credentials in the
browser. A fresh sign-in returns directly to Crystal Lattice. Your server
saves a credential to keep you signed in and renews it automatically while
the provider allows it.

If the browser already has a signed-in account during recovery, check the
address or username on **Continue as …?**. Choose **Continue** to use that
account, or **Not you?** to sign in with another one. Canceling before approval
keeps the previous account unchanged.

Terminal device login always asks you to authorize the requesting device,
even immediately after entering credentials. Only approve a login you started.

If access is denied or a request expires, start a new login. Desktop closes
that attempt and offers login again through the server's sign-in notification
when needed. In a terminal, run `crystal-lattice auth login bridge` again.
A failed authorization leaves the saved credential intact.

The saved login remains usable across access-token expiry while the identity
provider permits refresh. Both the token provider and **Bridge login status**
renew an expiring access token and atomically save any rotated refresh token.
The bundled Authentik blueprint defaults to ten-minute access tokens and
thirty-day refresh tokens; an access-token deadline is not a request to sign in
again.

The running server renews its credential even when no requests are arriving.
Servers and CLI processes sharing a credential file coordinate rotation, login
and logout. Checking status uses the same renewal schedule. During a temporary
issuer outage, the server retains the grant, continues using unexpired access,
and spaces retries up to one minute apart. A definitive grant denial stops
refresh and join requests. Sign in again from the same project with
`crystal-lattice auth login bridge`. The running server detects the new login
and reports **Bridge reconnected** after registration succeeds.

For a private HTTPS issuer, set `REQUESTS_CA_BUNDLE` in the server process to a
trusted PEM CA bundle. Verification remains enabled. This affects provider
HTTP requests, not trust settings on the phone.

Desktop uses browser/PKCE application login. The mobile app owns its separate
account credential. Hosted Apple/Google acceptance remains in Task 175.

The plugin is host-specific and imports the process-local token-provider
registry from `crystal-lattice-cli`. Install the terminal application before
running this package's tests; the plugin does not declare the host application
as a PyPI dependency because path plugins are installed into isolated targets.

Focused regression tests:

```bash
pytest plugins/bridge-auth-app/tests -q
```

Real Authentik, bridge, CLI and native UI verification is shared under
`test/fixture/bridge-auth/`. Its [README](../../test/fixture/bridge-auth/README.md)
describes the Detox and XCTest commands and their disposable resources.