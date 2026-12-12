# Anthropic Auth App

Backend and terminal lifecycle package for Anthropic Claude Pro/Max
subscription OAuth in Crystal Lattice.

The current package provides:

- approved `pi`-compatible OAuth constants and request construction;
- an injectable, bounded JSON token transport that rejects redirects;
- versioned owner-only credential persistence with atomic replacement;
- per-path in-process and cross-process credential locking;
- serialized login, refresh, and logout storage operations;
- private in-memory login-attempt lifecycle primitives;
- browser and state-bearing manual login actions;
- an attempt-scoped strict localhost callback listener;
- status, cancellation, explicit refresh, and logout actions;
- `crystal-lattice auth login anthropic` and `/login anthropic` foreground
  commands;
- session actions, one provider-neutral `session_action_callback`, and a
  `session_browser_auth` declaration for UI-owned localhost callbacks;
- request-time `api` / `oauth` / `auto` credential resolution for the direct
  Anthropic provider;
- preflight refresh, one provider-owned pre-output 401 refresh/retry, and
  OAuth bearer/identity/beta/system/tool shaping, with the Messages/discovery
  user-agent supplied by provider configuration.

The production iOS app consumes the browser-auth declaration through its
localhost receiver and `ASWebAuthenticationSession` adapter. The macOS app
uses the default system browser and its native localhost receiver. Android
browser login remains unavailable until its Custom Tabs adapter is delivered.
API-key, compatible-endpoint, Ollama, and OpenRouter behavior remain separate.

## Installation and tests

From the repository root:

```bash
python -m pip install -e core/python
python -m pip install -e "plugins/anthropic-auth-app[dev]"
pytest plugins/anthropic-auth-app/tests -q
```

The tests use injected responses and local loopback HTTP fixtures only. They
do not contact Anthropic.

## Package entrypoints

`agent_plugin.json` registers:

- `anthropic_auth_app.AnthropicAuthAppPlugin`;
- `anthropic_auth_app.AnthropicOAuthFeature`.

The application plugin owns the complete backend login lifecycle. The feature
owns request-time credential path matching, mode selection, saved-credential
validation, preflight refresh, and private runtime auth injection.

## Provider configuration

OAuth-only direct Anthropic:

```json
{
  "provider": "anthropic",
  "auth_mode": "oauth",
  "base_url": "https://api.anthropic.com",
  "anthropic_oauth_credentials_path": "${env:CONFIG_DIR}/auth/anthropic-oauth.json",
  "model": "<model id>"
}
```

`auto` uses saved OAuth on the official Anthropic host when present and uses
the existing API-key path only when no OAuth credential exists. A failed OAuth
refresh or request never falls through on the same request. Explicit `oauth`
is rejected for compatible hosts.

The direct provider's optional `user_agent` setting controls the `User-Agent`
header for model discovery and Messages requests. There is no built-in Claude
Code version or user-agent default; an unconfigured header is omitted. See the
[provider configuration](../anthropic-compatible/README.md#user-agent-configuration)
for examples and precedence with explicit `headers`.

## Terminal login

Same-host browser flow:

```bash
crystal-lattice auth login anthropic --method browser
```

Manual state-bearing continuation:

```bash
crystal-lattice auth login anthropic --method manual --no-open
```

In a direct Anthropic session configured with `auth_mode: oauth` or `auto`:

```text
/login anthropic method=browser
/login anthropic method=manual
/logout
```

The manual callback value is collected through a secret foreground prompt
after the command starts. It is never accepted as a command argument.
`/logout` is session-scoped and invokes the same provider-owned logout action
as the graphical session action.

## Frontend browser login

Applicable direct Anthropic sessions contribute **Sign in to Anthropic in
browser** through the provider-neutral `session_browser_auth` contract. The
frontend binds `127.0.0.1:53692` before invoking `login_start`, advertises
`http://localhost:53692/callback`, and forwards the complete callback URL
opaquely through `anthropic_oauth_callback`.

The backend validates the exact redirect, OAuth state, attempt ownership, and
one-shot callback before exchanging and persisting credentials. It does not
bind its own listener when the UI supplies the approved redirect. The frontend
does not receive tokens, the PKCE verifier, or exchange behavior.

When an applicable direct OAuth request cannot proceed because its credential
is missing, malformed, expired, revoked, or permanently unrefreshable, the
plugin publishes one stable notification in that session. Its browser action
references the current `session_browser_auth` element, so receiver
bind-before-start remains mandatory. Repeated failures update the same active
occurrence; successful login, refresh, or an authenticated request resolves
it silently. Dismissal does not cancel login or mutate credentials. API-key,
compatible-endpoint, and OpenRouter sessions do not receive this direct OAuth
notification.

The production iOS adapter uses `ASWebAuthenticationSession`. The production
macOS adapter opens the authorization URL in the default system browser and
owns the declared localhost receiver, so it also works with a remote backend.
Android reports browser login as unavailable until its Custom Tabs plus
localhost receiver implementation is added.

## Development documentation

See the [OAuth lifecycle specification](docs/development/specifications/anthropic-oauth-foundation/index.md)
for the exact protocol constants, security deviations, credential contract,
locking semantics, listener policy, action/command lifecycle, provider
consumption, mobile callback ownership, and deferred hosted/platform work.

Third-party implementation provenance is recorded in
[PROVENANCE.md](PROVENANCE.md).