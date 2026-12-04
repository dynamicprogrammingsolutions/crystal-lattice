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

For a private HTTPS issuer, set `REQUESTS_CA_BUNDLE` in the server process to a
trusted PEM CA bundle. Verification remains enabled. This affects provider
HTTP requests, not trust settings on the phone.

Browser/PKCE application-level login, mobile-owned credentials, Authentik
deployment, and hosted provider acceptance remain part of Task 175 follow-up.

The plugin is host-specific and imports the process-local token-provider
registry from `crystal-lattice-cli`. Install the terminal application before
running this package's tests; the plugin does not declare the host application
as a PyPI dependency because path plugins are installed into isolated targets.