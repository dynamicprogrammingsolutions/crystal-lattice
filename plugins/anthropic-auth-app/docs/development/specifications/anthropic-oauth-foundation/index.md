# Anthropic OAuth lifecycle specification

## Status and scope

The deterministic foundation is implemented by:

- `src/anthropic_auth_app/protocol.py`;
- `src/anthropic_auth_app/credentials.py`;
- `src/anthropic_auth_app/attempts.py`;
- `src/anthropic_auth_app/lifecycle.py`;
- `src/anthropic_auth_app/plugins.py`.

This specification covers protocol construction, token parsing, credential
persistence and concurrency, private attempt state, public application actions,
strict loopback serving, foreground terminal commands, backend/desktop
callback declarations, and direct-provider credential consumption. Hosted
acceptance, `session_browser_auth`, and mobile adoption are not implemented.

## Compatibility profile

The production profile fixes:

| Field | Value |
|---|---|
| Client ID | `9d1c250a-e61b-44d9-88ed-5944d1962f5e` |
| Scopes | `org:create_api_key user:profile user:inference user:sessions:claude_code user:mcp_servers user:file_upload` |
| Authorize endpoint | `https://claude.ai/oauth/authorize` |
| Token endpoint | `https://platform.claude.com/v1/oauth/token` |
| Redirect URI | `http://localhost:53692/callback` |
| Bind address for later listener | `127.0.0.1:53692` |
| Messages/discovery user agent | Optional provider `user_agent` setting; omitted when unconfigured |
| App header for later OAuth provider wiring | `x-app: cli` |
| Required OAuth betas for later provider wiring | `claude-code-20250219`, `oauth-2025-04-20` |
| Fixed system identity for later provider wiring | `You are Claude Code, Anthropic's official CLI for Claude.` |

The authorize query contains `code=true`, the UUID client ID,
`response_type=code`, redirect URI, the ordered scope string, PKCE S256
challenge, and OAuth state.

Authorization-code exchange posts JSON containing `grant_type`, `client_id`,
`code`, `state`, `redirect_uri`, and `code_verifier`. Refresh posts only
`grant_type=refresh_token`, `client_id`, and `refresh_token`. A successful
response must rotate both tokens and provide a positive `expires_in`.

Fixture configuration can override protocol values and inject a transport and
clock. OAuth acquisition protocol constants are not read from ordinary
application configuration. The Messages/discovery user-agent is owned by the
direct provider's optional `user_agent` configuration instead.

## Security deviations and transport policy

Crystal Lattice intentionally:

- generates independent high-entropy OAuth state and PKCE verifier values;
- accepts only state-bearing manual completion forms and rejects a bare code.

The JSON transport:

- verifies HTTPS with Certifi roots;
- uses a 30-second default timeout;
- never follows redirects;
- limits response bodies to 64 KiB;
- maps failures to bounded classifications without provider response bodies;
- never includes codes, state, verifier, or tokens in exception text.

`AuthorizationRequest`, `OAuthTokenSet`, `OAuthCredential`, and
`ExchangeContext` representations redact sensitive fields.

## Credential contract

The default future credential path is
`${CONFIG_DIR}/auth/anthropic-oauth.json`.

```json
{
  "schema_version": 1,
  "provider": "anthropic",
  "credential_type": "oauth",
  "access_token": "<secret>",
  "refresh_token": "<secret>",
  "token_type": "Bearer",
  "obtained_at": "2026-01-01T00:00:00Z",
  "expires_at": "2026-01-01T01:00:00Z",
  "scope": "optional provider-returned scope",
  "revision": 1
}
```

Unknown fields, missing required fields, incompatible identity/schema values,
invalid timestamps, nonpositive revisions, and nonfuture expiry are rejected.
On POSIX, credential and lock files use mode `0600`; a newly created private
parent directory uses `0700`. Symlink and nonregular credential files are
rejected.

Writes use a temporary file in the same directory, flush and `fsync`, atomic
replacement, and best-effort parent-directory `fsync`. A failed replacement
leaves the previous complete credential intact.

## Concurrency

Every login replacement, refresh commit/exchange, and logout acquires:

1. one process-local reentrant lock keyed by absolute credential path;
2. one OS-backed advisory lock on `<credential>.lock`.

`refresh_if_needed` rereads under both locks and holds them through the refresh
callback because refresh-token rotation makes duplicate exchanges unsafe.
Only one concurrent actor refreshes an expiring revision. Stale explicit
refresh commits return the newer credential without overwriting it. Logout
serialized after refresh deletes the refreshed credential and prevents
resurrection. An explicit refresh rejected with HTTP 400 or 401 invalidates
the same saved credential revision under the refresh lock and reports
reauthentication required.

## Attempt and callback lifecycle

`AttemptRegistry` owns one active private attempt and retains redacted terminal
status for older attempts. Supported states are:

- `pending_callback`;
- `manual_input_required`;
- `authenticated`;
- `failed`;
- `canceled`;
- `expired`;
- `superseded`.

A new attempt supersedes the old active attempt. Callback claim validates
active identity, expiry, pending state, constant-time state equality, and
one-shot ownership. Public status includes only state, login ID, method,
timestamps, and a safe error code.

One `LoginLifecycle` owns the active attempt for a resolved credential path.
Process-local path ownership supersedes an older lifecycle instance using the
same path, and credential locking prevents stale cross-process writes.

Browser mode binds `127.0.0.1:53692` and advertises
`http://localhost:53692/callback`. The listener accepts only GET with the exact
`Host`, path, allowed query keys, cardinality, state, and one-shot attempt.
Wrong host, malformed query, and wrong state return a fixed safe failure;
wrong path returns a fixed 404; POST and HEAD return a fixed 405. Every
response is plain text with `Cache-Control: no-store`, `Pragma: no-cache`, a
deny-all content-security policy, and no callback values.

Success, provider denial, exchange failure, cancellation, timeout,
supersession, logout, and plugin close all stop the listener and timeout
monitor.

## Actions and terminal commands

`AnthropicAuthAppPlugin` exposes:

- `login_start`;
- `complete_login_callback`;
- `complete_manual_login`;
- `check_status`;
- `cancel_login`;
- `refresh`;
- `logout`.

It contributes `auth login anthropic` and `/login anthropic` through the
generic foreground command contract. Browser mode uses the existing
local-interactive auto-open policy and `--no-open`. Manual mode enters
`manual_input_required`; the terminal requests one mandatory secret
continuation and invokes `complete_manual_login` without putting the value in
arguments, history, output, events, logs, or diagnostics.

Applicable direct Anthropic sessions receive login/status/cancel/refresh/logout
actions plus `session_action_callback` and `session_browser_auth`. The browser
declaration fixes the UI-owned receiver to `127.0.0.1:53692`, advertises
`http://localhost:53692/callback`, binds before start, and forwards the opaque
callback URL to the named callback element.

When `login_start` receives that exact redirect URI for browser mode, the
plugin retains the attempt, PKCE, state, exchange, and credential lifecycle but
does not bind its own listener. Omitting the parameter preserves terminal and
same-host backend listener ownership. Other redirect targets and redirect
parameters on manual login are rejected before an attempt starts.

## Provider credential consumption

`AnthropicOAuthFeature` resolves the provider and application credential paths
to the same absolute file and injects an `OAuthRuntimeAuth` object under the
private shared-state key `_anthropic_oauth_runtime`. It never writes tokens or
refresh adapters into provider config. Missing or invalid auth is represented
by a redacted private `auth_required` marker so session/history operations and
login actions remain usable; the actual provider request then fails with safe
login guidance.

Mode selection is:

| Requested mode | Official host | Saved OAuth | Effective mode |
|---|---:|---:|---|
| `api` | either | ignored | API key |
| `oauth` | yes | required | OAuth |
| `oauth` | no | any | authentication-required failure |
| `auto` | yes | present | OAuth |
| `auto` | yes | absent | API key |
| `auto` | no | any | API key |

Official OAuth accepts only HTTPS `api.anthropic.com` on the default/443 port
with the root or `/v1` base path. An expiring credential refreshes under the
credential lock. Concurrent preflight and 401 recovery use revision checks so
one rotated refresh token is exchanged once.

The direct provider consumes the private runtime object for SDK and requests
bearer auth, model discovery, the fixed Claude Code identity system block,
required OAuth betas, and known-tool canonicalization. It retries one 401 only
before any response event has been emitted. API-key and compatible endpoint
requests retain their existing auth, headers, system messages, betas, and tool
names.

Runtime auth objects redact their representation and are absent from provider
config, session metadata, native messages, action results, logs, and
diagnostics.

## Verification

Package tests cover exact protocol constants/query/body shapes, fixture
overrides, token rotation and expiry margin, malformed and oversized
responses, redirects, HTTP classifications, redaction, atomic persistence,
permissions, schema validation, stale refresh, thread/process serialization,
logout ordering, attempt supersession/expiry/claim behavior, and plugin
registration. Lifecycle tests additionally use a real local callback socket,
local token issuer, public `AgentApplication` actions, production slash
dispatch, and a pseudo-terminal CLI subprocess. A production-path mobile
integration starts the real HTTP backend, discovers the contributed browser
element through `RestAgentBackend`, binds a fixture UI receiver before start,
forwards the callback through the public callback-element route, and commits a
fixture credential without exposing callback or token values.

The only network tests use an in-process loopback HTTP fixture. Hosted
Anthropic authentication and model requests require separate explicit
approval.

## Deferred integration

Later slices own:

- hosted acceptance under the strict compatibility stop rule;
- Android Custom Tabs plus localhost receiver support;
- a macOS UI-owned listener/browser adapter for remote-backend browser login.