# Bridge Auth Application Plugin

This first-party application plugin owns terminal/server bridge-account login
and refresh credentials. It discovers public OIDC settings from the configured
bridge URL, starts the provider's device authorization flow, persists the
resulting credential privately, and supplies short-lived access tokens to the
registered-server bridge adapter.

Current implementation:

- `crystal-lattice auth login bridge`
- device authorization discovered from `/bridge/v1/authentication` and the
  issuer's OIDC discovery document
- foreground status polling
- private atomic credential storage
- refresh and logout
- application-level login/status/logout actions for desktop delegation

When Desktop starts **Log in to bridge**, open the verification link and
approve it in the browser. The server polls Authentik until the attempt
finishes or expires and saves the login even if the Desktop dialog is closed.
**Copy code** appears only when the provider requires manual code entry.
After **Bridge reconnected** appears in the server terminal, the saved login
is available on restart.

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

Browser/PKCE application-level login, mobile-owned credentials, Authentik
deployment, and hosted provider acceptance remain part of Task 175 follow-up.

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