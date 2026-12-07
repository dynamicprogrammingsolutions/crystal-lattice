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

The saved login remains usable across access-token expiry while the identity
provider permits refresh. Both the token provider and **Bridge login status**
renew an expiring access token and atomically save any rotated refresh token.
The bundled Authentik blueprint defaults to ten-minute access tokens and
thirty-day refresh tokens; an access-token deadline is not a request to sign in
again.

Refresh requests within the server process are serialized. A short-lived grant
uses a proportionally smaller renewal margin to avoid refreshing on every
status read. During a temporary provider outage, an unexpired access token
remains usable and the saved credential is retained. Once that access token
expires, status reports **Bridge login temporarily unavailable**; retrying after
the outage renews the saved login. A rejected refresh grant reports that
reauthentication is required. Logout is serialized with refresh so an in-flight
renewal cannot restore the removed credential.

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