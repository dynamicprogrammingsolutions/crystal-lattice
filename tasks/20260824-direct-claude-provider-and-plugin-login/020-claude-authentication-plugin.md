# Anthropic OAuth Authentication Plugin

Implement plugin-owned Anthropic subscription OAuth credential acquisition,
persistence, status, refresh, cancellation, and logout through the direct
Anthropic provider contract delivered by subtask 010.

## Requirements checklist

### Functional requirements

- [x] The plugin exposes OAuth login, status, cancel, refresh, and logout
  application actions.
- [x] A completed login stores credentials in the provider-consumable contract
  defined by subtask 010.
- [x] The provider can select `oauth` and `auto` authentication modes without
  changing the API-key configuration contract.
- [x] Login attempts have explicit identity, progress, completion, failure,
  expiry, cancellation, and supersession behavior.
- [x] Browser callbacks support the verified provider-compatible variants:
  generic action-deep-link routing for app frontends and an attempt-scoped
  plugin-owned loopback callback server for terminal flows when permitted.
- [x] The action lifecycle can drive one complete foreground terminal login
  operation: start authorization, expose safe instructions/progress, wait for
  callback, handle interruption, and return a terminal result.
- [x] Logout and revocation remove or invalidate saved OAuth credentials.

### Non-functional requirements

- [x] Credentials use configurable secure persistence and atomic replacement.
- [x] OAuth state, PKCE verifier, refresh token, authorization code, and access
  token values never enter ordinary displays, notifications, or logs.
- [x] A stale callback or polling result cannot overwrite a newer login
  attempt.
- [x] OAuth protocol behavior remains inside the auth plugin and narrow
  provider credential/transport hooks.
- [x] Deterministic fixtures cover every lifecycle before manual/provider
  validation.
- [x] The local `../pi` implementation is used as a protocol and behavior
  reference, with deviations documented and tested.

## Scope and workstreams

### Approved backend and terminal work

- Add a first-party Anthropic auth package containing the application plugin,
  request-time auth feature, OAuth protocol client, credential store, and
  deterministic tests.
- Add only the direct provider hooks needed to consume an OAuth access token,
  apply the approved `pi`-compatible subscription request identity and
  shaping, and request one plugin-owned pre-output refresh/retry.
- Expose backend actions plus one action-backed top-level command and one
  action-backed slash command through the merged generic foreground-command
  contract.
- Add the approved provider-registered UUID client profile, configurable
  fixture client support, provider specification updates, and current
  terminal/backend documentation. Keep existing default agents and API-key
  defaults unchanged.

### Mobile adoption after the shared contract

- The `session_browser_auth` contract and iOS native receiver work from
  `tasks/20261016-provider-login-experience/010-codex-browser-login-and-method-selection.md`
  are committed and merged.
- Declare an Anthropic
  `session_browser_auth` element that binds the UI-owned loopback receiver to
  the existing `session_action_callback` completion action. Reuse the same
  backend attempt and credential contracts; do not put OAuth exchange logic in
  mobile or desktop.
- Keep hosted Anthropic claims pending until the approved physical-device flow
  passes. Android and remote-backend desktop support remain separate native
  adapter work.

### Exclusions

- No public callback relay, raw embedded WebView, frontend token exchange, or
  persisted callback URL/code/state.
- No change to OpenRouter Claude agents or credentials.
- No default-agent switch.
- No hosted sign-in, token exchange, refresh, or paid model request during
  planning or implementation without a later explicit approval for the real
  human hosted flow.
- No substitution of a free-form Crystal Lattice string for the
  provider-registered UUID `client_id`.
- No compatibility improvisation after a real-flow failure.
- Provider-login notifications and global attention remain owned by
  `tasks/20261016-provider-login-experience/020-provider-login-notifications-and-anthropic-adoption.md`
  and its follow-up; they do not gate the backend credential lifecycle.

## Open requirement questions

No material implementation ambiguity remains. The user approved the
compatibility profile, callback/manual behavior, credential contract,
refresh-race policy, one-flow terminal UX, authorization-URL exception, and
backend/mobile workstream split recorded below.

The hosted execution gate is now granted for the user-assisted acceptance
requested on 2026-10-20. Mobile adoption uses the merged provider-neutral
contract and does not introduce another protocol or UI contract.

Any real-flow failure still follows the strict compatibility stop rule before
another attempt or behavior change.

Parent Task:
`tasks/20260824-direct-claude-provider-and-plugin-login/000-main.md`

Depends On:

- `tasks/20260824-direct-claude-provider-and-plugin-login/010-direct-claude-provider-runtime.md`

## Repository reassessment

### Facts at the planning baseline

- Repository HEAD is `b376f7d1b79bc4440b2675f5673ee11450282e3b`
  (`Merge Codex browser login`).
- Subtask 010 is complete. `AnthropicProvider` currently accepts
  `auth_mode` in schema but resolves only `config["api_key"]` and the
  `ANTHROPIC_API_KEY` fallback. Both SDK and requests transports send
  `x-api-key`; neither consumes OAuth credentials.
- The direct provider specification reserves `oauth` and `auto`, requires
  config-first API-key behavior, and assigns acquisition, refresh, status, and
  logout to an application plugin. OAuth detail is intentionally absent.
- The merged generic command baseline supplies validated `cli_command` and
  `slash_command` bindings, foreground start/status/cancel polling,
  interruption, conditional local browser opening, `--no-open`, and
  `session_action_callback`.
- There is no runtime implementation of `session_browser_auth` at this HEAD.
  The only occurrences are in the uncommitted target plan. Current production
  mobile therefore must not be treated as capable of owning the Anthropic
  loopback receiver.
- The current ChatGPT implementation is a useful action/command/lifecycle
  precedent, but its credential write/refresh paths do not provide the
  cross-process single-refresh contract required here.
- A feature can update shared provider state before the request transport is
  created. Model discovery runs before feature initialization, so the provider
  must also be able to consume an already-valid saved OAuth token without
  making the provider own refresh.

### Product context and explicit implementation decision

- Anthropic officially documents Claude Pro/Max OAuth for its first-party
  Claude Code product.
- No public third-party OAuth client-registration path for Crystal Lattice was
  found.
- Anthropic states that Claude subscriptions and general Anthropic API usage
  are separate products.
- Local `pi` revision `e44d75c2` and local `opencode-app` revision
  `1c7c0333` are MIT-licensed. `pi` contains the concrete functioning
  Anthropic OAuth implementation. The inspected OpenCode checkout advertises
  Claude Pro/Max support but does not expose the same in-tree OAuth code.
- The user explicitly authorizes Crystal Lattice to reuse the functioning
  open-source `pi` method and prioritizes working subscription login over the
  prior conservative client-identity boundary.
- This decision removes the unsupported requirement for an Anthropic-issued
  Crystal Lattice client. It does not change the separate requirement to
  preserve API-key and OpenRouter behavior or the later approval gate for a
  real human hosted flow.

### Read-only `pi` reference

The inspected local `pi` revision is
`e44d75c20a51142abc056c243b13c1d7bb4be687`. Its Anthropic flow is the approved
technical compatibility baseline and currently uses:

- client ID `9d1c250a-e61b-44d9-88ed-5944d1962f5e`;
- authorization endpoint `https://claude.ai/oauth/authorize`;
- token and refresh endpoint
  `https://platform.claude.com/v1/oauth/token`;
- scopes `org:create_api_key user:profile user:inference
  user:sessions:claude_code user:mcp_servers user:file_upload`;
- PKCE S256, plus `code=true`, `response_type=code`, client ID, redirect,
  scopes, challenge, and state in the authorize query;
- JSON authorization-code exchange containing `grant_type`, `client_id`,
  `code`, `state`, `redirect_uri`, and `code_verifier`;
- JSON refresh containing only `grant_type=refresh_token`, `client_id`, and
  `refresh_token` (no scope);
- a fixed `http://localhost:53692/callback` redirect while binding
  `127.0.0.1:53692`;
- a race between loopback completion and manual input accepting a full URL,
  `code#state`, query parameters, or a bare code;
- rotated access and refresh tokens with an effective five-minute expiry
  margin;
- bearer auth, `user-agent: claude-cli/2.1.251`, `x-app: cli`,
  `claude-code-20250219`, and `oauth-2025-04-20`;
- a fixed Claude Code system identity and canonical casing for known Claude
  Code tool names.

Reuse the provider-registered UUID client ID, exact six-scope set, endpoints,
fixed callback, exchange/refresh contracts, `claude-cli`/`x-app` headers,
required OAuth/Claude Code beta identifiers, fixed system identity, and known
tool-name shaping wherever the reference flow requires them. A registered
UUID field remains that exact UUID; use `crystal-lattice` only for genuinely
free-form app/originator identity fields.

Retain two deliberate security deviations from `pi`:

- generate independent high-entropy OAuth state and PKCE verifier values
  instead of reusing the verifier as state;
- require state-bearing manual input and reject a bare authorization code.

Both deviations require deterministic coverage. If either causes a real-flow
failure, apply the strict compatibility stop rule rather than reverting it
silently.

## Execution plan

Status: Approved

Implement the backend and terminal slice now under the approved compatibility
profile. Keep the mobile browser presentation as a separate blocked adoption
stage so this work can proceed in parallel with `session_browser_auth` without
inventing another frontend contract.

### Staged authorization gates

#### Stage 1: approved deterministic implementation

Implement and verify the backend/provider/terminal contracts entirely against
local fixtures first. Fixture settings may replace the client ID, scopes,
authorize/token endpoints, callback URI, transport, clock, and provider
responses, but the production compatibility profile uses the exact approved
`pi` values.

This stage implements the complete attempt, callback, state-bearing manual
continuation, credential, refresh, mode-selection, provider-consumption,
command, request-shaping, and redaction machinery. Deterministic tests must
prove both the exact compatibility profile and the two deliberate security
deviations before any real flow.

#### Stage 2: approved local acceptance

Exercise the public `AgentApplication`, direct provider, requests and SDK
transports, real loopback socket, top-level CLI subprocess, and interactive
slash dispatcher against local fixtures. Run API-key, compatible-endpoint,
Ollama where applicable, and OpenRouter regressions. No hosted request is
authorized by this stage.

#### Gate 3: separately approved human hosted acceptance

After Stages 1 and 2 pass, stop and request explicit approval for a
human-assisted hosted plan. The request must identify the exact sign-in,
callback, token exchange, reload, refresh/logout, and minimal model-use steps,
their bounds, and the credential cleanup policy. Use the approved `pi`
compatibility profile and `crystal-lattice` only for genuinely free-form
app/originator fields.

Any real-flow failure triggers the strict stop rule:

1. Do not improvise, retry with an unreviewed variation, remove a security
   deviation, or change compatibility behavior.
2. Report the failing stage and exact safe classification.
3. Report the Crystal Lattice behavior and the original `pi` behavior.
4. Enumerate every observed or configured difference, including client ID
   representation, scopes/order, authorize parameters, callback host/port/
   path, body encoding/fields, headers, beta identifiers, system identity,
   tool-name shaping, timeout, expiry margin, and state/PKCE handling.
5. Explain why each difference could matter.
6. Request confirmation before changing any compatibility behavior or opening
   a new hosted attempt.

### Design

#### Package and ownership boundary

Create a first-party `plugins/anthropic-auth-app` package with two registered
entries:

- `AnthropicAuthAppPlugin` owns login attempts, loopback listeners, OAuth
  exchange, explicit refresh, cancellation, status, logout, displays, and
  command/action UI.
- `AnthropicOAuthFeature` owns request-time credential resolution, refresh
  admission, effective mode selection, and runtime-only injection into the
  shared provider state.

The package also owns one internal credential-store module and one OAuth
protocol client used by both entries. This avoids separate app/feature
implementations of token parsing, expiry, locking, and persistence.

`plugins/anthropic-compatible` remains the transport owner. Its narrow OAuth
changes are limited to:

- recognizing the effective auth values injected by the auth feature;
- reading an already-valid saved credential for model discovery;
- constructing SDK and requests clients with mutually exclusive API-key or
  OAuth authorization;
- applying the approved `pi`-compatible Claude Code headers, beta identifiers,
  fixed system identity, and known-tool name shaping only in effective OAuth
  mode;
- invoking an auth-feature-supplied refresh adapter once after a pre-output
  401, then rebuilding the client and retrying once;
- redacting OAuth values anywhere the current API-key redactor operates.

The provider must not generate PKCE/state, open listeners, call the refresh
endpoint directly, persist credentials, or expose login UI.

#### Credential target and contract

Use one credential target for the official direct Anthropic provider. The
default path is `${CONFIG_DIR}/auth/anthropic-oauth.json`, configurable through
both the application plugin and provider-facing
`anthropic_oauth_credentials_path`; configuration validation requires the two
resolved paths to agree.

Recommended version-1 file:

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

The provider-consumable minimum is `schema_version`, `provider`,
`credential_type`, non-empty `access_token`, non-empty `refresh_token`,
`token_type`, `obtained_at`, `expires_at`, and positive integer `revision`.
Do not store the authorization URL, OAuth state, PKCE verifier/challenge,
authorization code, callback URL, attempt ID, listener address, client
identity, or credential path in the file.

Write through a temporary file in the same directory, flush and atomically
replace it, and enforce owner-only file permissions (`0600`) plus a private
directory where the platform permits. Reads reject malformed, unsupported, or
over-permissive files with an actionable auth result instead of partially
using them. Document that this initial store is owner-only plaintext, not
keychain encryption.

#### Attempt and process model

Use one active attempt per resolved credential target. A managed process owns
the worker/listener and closes with the application generation. Private
attempt state contains the attempt ID, method, verifier, state, redirect URI,
timestamps, cancellation flag, callback claim, and worker/listener handles.
Public status contains only:

```text
state, login_id, method, started_at, expires_at, safe_error_code
```

The login-start result may additionally carry the authorization URL only in
the intentional ephemeral `open_url` display action. Status polling never
echoes it. Terminal states are `authenticated`, `failed`, `canceled`,
`expired`, and `superseded`; pending states are `pending_callback` and, if
the manual method is selected, `manual_input_required`.

A new login atomically marks the prior pending attempt `superseded`, closes
its listener/process, and only then publishes the new attempt. Callback
completion first validates attempt identity, method, expiry, exact redirect,
state, and one-shot ownership, then claims the attempt before exchange. The
credential commit rechecks that the same attempt still owns the target while
holding the credential lock.

#### OAuth protocol

Implement an injectable HTTP transport for deterministic tests, with verified
TLS and a bounded 30-second request timeout in production. Fixture
configuration may replace protocol values locally, while the production
compatibility profile fixes:

- UUID client ID `9d1c250a-e61b-44d9-88ed-5944d1962f5e`;
- scopes `org:create_api_key user:profile user:inference
  user:sessions:claude_code user:mcp_servers user:file_upload` in that order;
- authorize endpoint `https://claude.ai/oauth/authorize`;
- token/refresh endpoint `https://platform.claude.com/v1/oauth/token`;
- redirect URI `http://localhost:53692/callback`, binding
  `127.0.0.1:53692`;
- authorize parameters and JSON exchange/refresh fields matching the
  inspected `pi` flow.

Do not replace the registered UUID with `crystal-lattice` or any other string.
Use `crystal-lattice` for genuinely free-form app/originator fields if such a
field exists in the final request shape. The configurable credential
destination remains separate from protocol identity.

Generate independent high-entropy PKCE verifier and OAuth state values. Use
S256 and compare state in constant time. Perform JSON exchange and refresh as
described in the provider decisions below. Require non-empty access and refresh
tokens and positive `expires_in`; preserve neither an old refresh token nor an
unbounded token when a successful provider response is malformed.

Store the actual provider expiry. Trigger request-time refresh when less than
five minutes remain rather than subtracting five minutes from the persisted
timestamp. Classify `invalid_grant`, revoked/invalid refresh, and equivalent
401 responses as permanent reauthentication requirements; classify bounded
network, 429, and 5xx failures as transient without deleting a still-usable
credential.

Logout is local deletion under the credential lock because the inspected
reference provides no revocation endpoint. A permanent refresh rejection
removes or invalidates secrets under that same lock and fails the current
request; it must not silently retry with an API key or route through
OpenRouter.

#### Refresh and stale-write concurrency

Use a per-path in-process mutex plus a cross-process advisory lock file with
Unix and Windows implementations. Every login commit, refresh, invalidation,
and logout is serialized through that boundary.

Request-time refresh uses double-checked locking:

1. Read and validate the credential.
2. If it is outside the five-minute window, use it without a write.
3. Otherwise acquire the lock, reread, and skip refresh if another actor
   already advanced `revision` and expiry.
4. Hold the lock through the bounded refresh request because refresh-token
   rotation makes duplicate exchanges unsafe.
5. Atomically persist both returned tokens with `revision + 1`.

The same ordering makes logout-after-refresh delete the refreshed credential,
logout-before-refresh prevent refresh from resurrecting it, and a newly
completed login intentionally replace an older credential. A callback or
refresh may commit only if its expected attempt/credential revision still
owns the operation. Lock acquisition and network calls are bounded and
cancellable.

#### Authentication selection and provider transport

Preserve these approved rules:

| Requested mode | Official Anthropic base URL | Saved OAuth credential | Result |
|---|---:|---:|---|
| `api` | either | ignored | Existing config-first API-key behavior |
| `oauth` | yes | required and refreshable | OAuth only; actionable failure otherwise |
| `oauth` | no | any | Reject before sending a subscription token |
| `auto` | yes | present | OAuth owns this request; no API-key fallback after refresh/request failure |
| `auto` | yes | absent | Existing API-key behavior |
| `auto` | no | any | Existing API-key behavior only |

Normalize the official host narrowly enough that subscription tokens cannot
be sent to arbitrary Anthropic-compatible endpoints. Never mutate
`config["api_key"]`; inject separate runtime-only effective mode/access
values and clear them before anything is persisted to session/native history.

For OAuth, SDK transport uses bearer-token support rather than passing the
token as an API key. Requests transport emits `Authorization: Bearer ...` and
omits `x-api-key`. Generated auth headers override/reject conflicting
configured `Authorization` or `x-api-key` values.

In effective OAuth mode, apply the working reference contract:

- `user-agent: claude-cli/2.1.251`;
- `x-app: cli`;
- required beta identifiers `claude-code-20250219` and
  `oauth-2025-04-20`, composed with other applicable provider betas;
- prepend the fixed system identity
  `You are Claude Code, Anthropic's official CLI for Claude.`;
- canonicalize known Claude Code tool names consistently in schemas, calls,
  deferred references, results, and native history.

Use `crystal-lattice` only for any genuinely free-form app/originator identity
field not fixed by the compatibility contract. API mode and compatible
endpoints retain their current SDK, headers, system messages, beta behavior,
and tool names byte-for-byte where practical. OAuth compatibility shaping
must never leak into API-key or OpenRouter requests.

#### Actions and one-flow terminal UX

Expose ordinary application actions:

```text
login_start
complete_login
check_status
cancel_login
refresh
logout
```

The approved command grammar is intentionally provider-specific and avoids
confusing direct Anthropic with OpenRouter-hosted Claude:

```text
crystal-lattice auth login anthropic [--method browser|manual] [--no-open]
/login anthropic method=browser|manual
```

Default to `browser`. Do not add a `claude` alias. Both command elements bind
the same `login_start`, status, cancel, and terminal-state declarations and
remain active until one terminal result. Ctrl-C cancels exactly the returned
attempt; standalone CLI exits 130 through the existing generic behavior.

Always render a safe clickable/copyable authorization URL once. Best-effort
automatic opening is limited to the existing local-interactive test and is
disabled by `--no-open`; manual, noninteractive, SSH/remote, and headless
flows do not auto-open.

The approved `method=manual` fallback uses the same registered localhost
redirect but does not bind a listener. Add the smallest
provider-neutral foreground continuation contract needed for the terminal to
prompt once using a secret/multiline input and invoke `complete_login` before
resuming status polling. Accepted manual values are:

- the exact localhost callback URL with one code and one state;
- `code#state`;
- a query string containing one code and one state.

Reject a bare code, duplicate fields, a mismatched URL target, missing state,
and conflicting code/error values. Never place pasted input in argv, command
history, output, action results, events, or logs. Browser method keeps the
current foreground contract unchanged and accepts one strict loopback GET at
the approved host/port/path.

#### Deferred frontend adoption

Backend actions include a `session_action_callback` completion element so the
future browser workflow has a provider-neutral target. Do not expose that
callback element in ordinary menus.

After `session_browser_auth` merges:

1. Add an Anthropic browser-auth declaration with the approved fixed
   localhost receiver, bind-before-start behavior, start/status/cancel
   actions, and callback-element reference.
2. Let the UI forward the complete callback URL opaquely to the named
   connection/session/element. The backend still validates state and performs
   exchange/persistence.
3. Keep manual terminal completion separate from mobile deep-link routing.
4. Verify direct and bridge-backed named connections plus native lifecycle
   behavior before checking the mobile requirement.

Do not use a custom scheme or Crystal Lattice HTTPS URL as the provider
redirect unless later provider evidence explicitly accepts it. An app-return
link, if required by the native dependency, carries only its opaque in-memory
flow ID and no OAuth material.

#### Verification strategy

Use deterministic local issuer/token fixtures and real production boundaries:

- protocol tests assert the complete authorize query, JSON exchange/refresh
  bodies for the exact approved client UUID, six-scope order, endpoints, and
  fixed callback plus configurable fixture overrides, independent
  state/verifier, token rotation, timeout, TLS setup, redaction, and every
  accepted/rejected callback form;
- credential-store tests use actual temporary files and concurrent actors to
  prove permissions, atomicity, revisions, single refresh, login/refresh/logout
  ordering, cancellation, and stale-write prevention;
- application-plugin tests exercise public actions, managed-process cleanup,
  status/result redaction, supersession, expiry, callback claim, and reload;
- provider tests cover SDK and requests bearer construction, exact
  `claude-cli`/`x-app` headers, required beta composition, fixed system
  identity, consistent known-tool canonicalization, OAuth model discovery
  with a valid saved credential, preflight refresh, one pre-output 401
  refresh/retry, official-host restriction, API-mode noninterference, and no
  token leakage;
- one public `AgentApplication` integration uses the production auth feature
  and provider against a local fake Anthropic endpoint, consumes the saved
  fixture credential through an ordinary request, and proves no
  session/native/event artifact contains credential canaries;
- standalone CLI subprocess and production slash-dispatch tests complete a
  login through the real loopback socket and the real provider-neutral manual
  continuation prompt without a separate status command;
- existing API-key provider tests and a focused OpenRouter configuration/
  request regression prove those paths remain independent.

After deterministic and local public-boundary evidence passes, execute no
network request automatically. Gate 3 may run only its separately approved
human flow and minimal hosted acceptance. Any failure follows the strict stop
and difference-reporting rule; no compatibility variation is attempted without
confirmation.

### Implementation decisions and open questions

All material implementation decisions are approved:

1. **Open-source compatibility baseline.** Reuse the functioning MIT-licensed
   `pi` Anthropic OAuth method. Record MIT-licensed OpenCode Pro/Max support as
   corroborating product evidence, not as the source of missing in-tree OAuth
   code.
2. **Client and scopes.** Use UUID client ID
   `9d1c250a-e61b-44d9-88ed-5944d1962f5e` and the exact ordered six-scope set
   `org:create_api_key user:profile user:inference
   user:sessions:claude_code user:mcp_servers user:file_upload`. Never replace
   the registered UUID with a free-form string.
3. **Endpoints and callback.** Use `https://claude.ai/oauth/authorize`,
   `https://platform.claude.com/v1/oauth/token`, and
   `http://localhost:53692/callback`; bind `127.0.0.1:53692` and advertise
   `localhost`.
4. **Exchange and refresh.** Match the reference authorize parameters and JSON
   authorization-code exchange, including `state`, redirect URI, and
   `code_verifier`. Refresh with JSON `grant_type`, UUID `client_id`, and
   `refresh_token` only; require rotated access/refresh tokens, store actual
   expiry, and refresh within five minutes.
5. **Request compatibility.** In OAuth mode use bearer auth,
   `user-agent: claude-cli/2.1.251`, `x-app: cli`,
   `claude-code-20250219`, `oauth-2025-04-20`, the fixed Claude Code system
   identity, and consistent known-tool canonicalization where the reference
   flow applies them.
6. **Free-form identity.** Use `crystal-lattice` for genuinely free-form
   app/originator identity fields. Do not use it for registered or
   protocol-fixed fields such as the UUID `client_id`.
7. **Security deviations.** Use independent OAuth state and PKCE verifier
   values. Manual completion accepts only a state-bearing exact callback URL,
   `code#state`, or query form and rejects a bare code. Cover both deviations
   deterministically.
8. **One-flow terminal UX.** Use `auth login anthropic` and
   `/login anthropic`, default browser method, explicit manual method, one
   foreground operation, local-interactive best-effort opening, always-visible
   URL, `--no-open`, and attempt-scoped Ctrl-C cancellation.
9. **Credential persistence.** Use the approved version-1 owner-only atomic
   JSON contract at `${CONFIG_DIR}/auth/anthropic-oauth.json`, with configurable
   path agreement and no persisted attempt/protocol secrets beyond the token
   credential fields.
10. **Mode isolation.** Preserve the approved `api` / `oauth` / `auto` table,
    official-host restriction, no same-request fallback, and complete
    separation from compatible endpoints and OpenRouter.
11. **Refresh races.** Use per-path in-process and cross-process locking,
    double-check under lock, hold the lock through bounded refresh, atomically
    rotate both tokens/revision, and serialize login, invalidation, and logout.
12. **Authorization URL exception.** The complete authorization URL may appear
    once as an intentional ephemeral open/copy action. State is not displayed
    separately or retained in polling results, notifications, logs, events, or
    diagnostics; callback/code/token values remain private.
13. **Strict real-flow stop rule.** On any real-flow failure, make no
    unapproved compatibility change. Report the failing stage, safe
    classification, Crystal Lattice behavior, original `pi` behavior, every
    difference, and why each difference could matter; request confirmation
    before another variation or attempt.
14. **Hosted approval boundary.** Deterministic and local implementation is
    approved. Real human hosted sign-in, token operations, and model use still
    require separate explicit approval.
15. **Mobile boundary.** Backend/terminal implementation is approved now.
    Production mobile browser UI, native receiver, bridge lifecycle, and
    support claims wait for `session_browser_auth` to merge.

No new material ambiguity remains. The later hosted and mobile gates are
explicit execution dependencies rather than unresolved implementation
decisions.

### Documentation

- Add package-user documentation for installation, `api` / `oauth` / `auto`,
  credential path and plaintext/permission limitations, login/status/refresh/
  logout actions, exact CLI/slash grammar, loopback/manual behavior,
  troubleshooting, redaction, approved compatibility provenance, and the fact
  that deterministic completion is not hosted validation.
- Update the Anthropic provider README and package specification with the
  approved credential contract, effective-mode table, official-host
  restriction, OAuth compatibility headers/betas/system/tool shaping,
  refresh ownership, official Claude-subscription/API product context, and
  API-key/compatible/OpenRouter distinctions.
- Update generic command/UI documentation for the approved manual foreground
  continuation contract when it is implemented.
- Document current terminal/backend support separately from deferred mobile
  `session_browser_auth` adoption. Do not publish mobile browser login as
  current behavior before production native evidence.
- Record `pi` as the MIT-licensed implementation/provenance source and
  OpenCode as MIT-licensed corroborating Pro/Max product evidence without
  claiming OpenCode contains the same OAuth code.
- Keep deterministic evidence and later human hosted acceptance evidence
  separate. Record only reviewed parameters and redacted classifications—
  never secrets, full authorization/callback URLs, or provider response
  bodies.

### Task checklist

- [x] Reassess the clean repository at `b376f7d1`, completed subtask 010,
  package guidance/specification, merged generic command/login baseline,
  provider credential hooks, and local `pi` revision `e44d75c2`.
- [x] Record user approval for material decisions 1 through 15, the
  MIT-licensed `pi`/OpenCode provenance, and the strict real-flow stop rule.
- [x] Create the Anthropic auth application/feature package and shared
  protocol/credential-store boundary with the exact production compatibility
  profile and configurable fixture overrides.
- [x] Implement the versioned owner-only atomic credential store, per-path
  thread/process locking, serialized login/refresh/logout storage operations,
  private attempt-state primitives, and state-bearing manual parser.
- [x] Add and pass the focused deterministic foundation tests plus
  package-owned current documentation, specification, and provenance.
- [x] Implement deterministic login, completion, status, cancel, explicit
  refresh, logout, expiry, supersession, and attempt-runtime cleanup.
- [x] Implement the approved loopback variants and provider-neutral manual
  terminal continuation.
- [x] Add narrow SDK/requests provider consumption, effective-mode,
  OAuth compatibility shaping, model-discovery, redaction, and
  one-refresh-retry hooks.
- [x] Add plugin/default configuration without changing API-key/OpenRouter
  defaults or changing the default agent.
- [x] Add deterministic protocol, lifecycle, persistence, race, provider,
  exact-profile, security-deviation, public-application, CLI, and slash-command
  evidence.
- [x] Run focused API-key, Anthropic provider, terminal/application, and
  OpenRouter regression suites.
- [x] Update maintained package, provider, terminal, and plugin-author
  documentation for delivered behavior.
- [x] Add deterministic lifecycle, real-socket, public-application,
  CLI-subprocess, slash-dispatch, interruption, supersession, cleanup, and
  secret-redaction evidence for the backend/terminal slice.
- [x] Update package, terminal, and plugin-author documentation for the
  delivered lifecycle while keeping provider transport and mobile behavior
  explicitly deferred.
- [x] Obtain another separate approval for Gate 3 human hosted acceptance.
- [x] Run only the approved Gate 3 sign-in, callback, reload, refresh/logout,
  and minimal-request checks; apply the strict stop report before any
  compatibility change or retry.
- [x] After `session_browser_auth` merges, implement the iOS mobile adoption
  stage through the existing native adapter and callback-element route.

### Requirement verification

- **Actions and lifecycle:** public `AgentApplication` tests execute all six
  actions and prove pending, authenticated, failed, canceled, expired, and
  superseded outcomes through the production action boundary.
- **Provider-consumable credential:** a real temporary version-1 credential is
  produced by fixture-backed login and consumed by the production auth feature
  plus direct provider for an ordinary local HTTP request; bearer auth, exact
  compatibility headers/betas/system identity/tool shaping, and
  `crystal-lattice` use only in free-form fields are asserted at the receiving
  fixture.
- **Client and scope contract:** deterministic tests prove the production
  profile uses the exact UUID client ID and ordered six-scope set, never
  substitutes a string client ID, and allows configurable client/scope values
  only through explicit fixture configuration.
- **Mode preservation:** provider contract tests prove `api` retains
  config-first/environment-fallback behavior, `oauth` never uses an API key,
  `auto` follows the approved table, compatible endpoints never receive the
  OAuth canary, and an OpenRouter Claude request remains on OpenRouter.
- **One-flow terminal login:** standalone subprocess and production slash
  dispatch each start one command, print/open the safe authorization URL,
  complete through a real loopback socket or approved manual continuation,
  and return one final result without a user-issued status command.
- **Attempt safety:** deterministic concurrent callbacks, duplicate callback,
  callback-after-cancel/expiry/supersession, and old-attempt completion cannot
  write credentials; every listener/process closes.
- **Refresh/logout:** concurrent public requests cause one token refresh and
  both use the rotated credential; logout and permanent revocation prevent
  resurrection and make an OAuth-only request return actionable auth-required
  failure.
- **Persistence/security:** real-file tests prove atomic replacement,
  supported permissions, schema rejection, lock ordering, and absence of
  state/verifier/code/token canaries from displays, status, notifications,
  events, logs, exceptions, sessions, and native history, subject only to the
  approved ephemeral authorization-URL exception.
- **Hosted authority and stop behavior:** Gate 3 evidence exists only after
  its distinct approval. Any failed real stage produces the complete safe
  Crystal Lattice-versus-`pi` difference report and no compatibility change or
  retry occurs before confirmation.
- **Mobile adoption:** only after its dependency merges, a production-adapter
  native test must bind the approved receiver before start, forward the opaque
  callback through the named `session_action_callback`, cross
  `RestAgentBackend` and public HTTP routing, and complete against the same
  backend credential contract. Separate direct and bridge lifecycle evidence
  covers cancellation, reconnect, duplicate/late callback, app return, and
  secret non-persistence.

### Additional implementation verification

- Token exchange and refresh reject malformed success bodies, duplicate JSON
  fields where observable, non-JSON errors, redirects to unapproved origins,
  oversized bodies, timeout, cancellation, 429, and 5xx without leaking raw
  bodies.
- Configured secret headers cannot override the selected auth mode, and OAuth
  runtime-only values do not enter normalized config caches or persisted
  config/session data.
- A process crash can leave at most an old complete credential plus a stale
  temporary/lock file; startup reconciliation never treats either as a valid
  newer credential or refreshes twice.
- Model discovery with a valid OAuth credential uses bearer identity; an
  expired credential never causes a token to be sent to a compatible host.
  OAuth uses the approved compatibility profile while API-key and compatible
  modes retain current provider semantics.
- API-key SDK and requests tests, local Ollama-compatible behavior, prompt
  caching/beta composition, tools, reasoning, and current request redaction
  remain green.
- Deterministic and Gate 3 evidence are stored separately and record only the
  approved parameters, pass/fail classifications, status class, safe provider
  request ID, protocol field names, and required compatibility-difference
  analysis—never token, code, state, verifier, full authorization URL,
  callback URL, or response body.

## Implementation Notes

### 2026-10-20 — Deterministic foundation slice

- Added `plugins/anthropic-auth-app` with registered inert
  `AnthropicAuthAppPlugin` and `AnthropicOAuthFeature` entrypoints. They expose
  no public actions, commands, callback listener, or provider mutation in this
  slice.
- Added the approved `pi`-compatible protocol constants, exact authorize URL
  construction, configurable fixture overrides, JSON exchange/refresh client,
  bounded verified transport, redirect rejection, strict JSON parsing, token
  rotation, actual expiry storage, and five-minute refresh margin.
- Implemented the two approved security deviations: independent OAuth state
  and PKCE verifier, plus state-bearing exact-URL / `code#state` / query manual
  parsing with bare-code rejection.
- Added the version-1 credential model and store with strict schema validation,
  symlink/size/permission checks, `0600` credential and lock creation,
  same-directory atomic replacement, parent `fsync`, per-path in-process
  locking, OS-backed cross-process locking, stale-refresh protection, and
  serialized login/refresh/logout behavior.
- Added private attempt lifecycle primitives covering pending callback/manual,
  one-shot state claim, completion, failure, cancellation, expiry, and
  supersession without exposing secrets in public status or representations.
- Added package README, development specification, and MIT-reference
  provenance. No hosted Anthropic request, provider transport change,
  API-key/OpenRouter change, real loopback server, public login action/command,
  or mobile adoption was performed.
- Verification:
  - `pytest plugins/anthropic-auth-app/tests -q` — 63 passed.
  - `ruff check plugins/anthropic-auth-app/src plugins/anthropic-auth-app/tests`
    — passed.
  - `black --check plugins/anthropic-auth-app/src
    plugins/anthropic-auth-app/tests` — passed.
  - `pyright plugins/anthropic-auth-app/src
    plugins/anthropic-auth-app/tests` — 0 errors.
  - Python compilation, plugin descriptor JSON parsing, and
    `git diff --check` — passed.

### 2026-10-20 — Backend and terminal lifecycle slice

- Promoted `AnthropicAuthAppPlugin` to the public lifecycle with
  `login_start`, `complete_login_callback`, `complete_manual_login`,
  `check_status`, `cancel_login`, `refresh`, and `logout`.
- Added one active process-local attempt owner per credential path, strict
  supersession and stale-commit protection, attempt-scoped
  `127.0.0.1:<configured-port>` listeners advertising `localhost`, timeout
  monitors, cancellation, logout, and idempotent plugin-close cleanup.
  Production defaults remain `127.0.0.1:53692` and
  `http://localhost:53692/callback`; tests use explicit local fixture ports.
- Added strict GET/Host/path/query/state/cardinality/one-shot callback
  handling with fixed safe 200/400/404/405 plain-text responses,
  `Cache-Control: no-store`, `Pragma: no-cache`, deny-all CSP, and no callback
  values.
- Added browser and state-bearing manual methods, credential commit under the
  store lock, forced serialized refresh, logout, provider-denial/error
  terminal states, same-lock permanent-refresh credential invalidation,
  real-socket cleanup, and supersession during an in-flight token exchange.
- Added applicable backend/same-host desktop session actions and
  `session_action_callback`. No `session_browser_auth` declaration or mobile
  adoption was added.
- Added `auth login anthropic` and `/login anthropic` using the existing
  foreground contract. Extended that generic contract with one statically
  validated `secret: true` continuation binding for
  `manual_input_required`; standalone and interactive terminals collect the
  value after start, never from command arguments, and redact it from output
  and action errors. Commands without a continuation retain their prior path.
- Added package Apache-2.0 `LICENSE` and updated package, terminal, and
  plugin-author documentation. The Anthropic provider transport and all
  API-key/OpenRouter code remain unchanged.
- Verification:
  - `pytest plugins/anthropic-auth-app/tests -q` — 74 passed.
  - `pytest application/python/tests/test_anthropic_auth_terminal_lifecycle.py
    application/python/tests/test_terminal_plugin_actions.py
    core/python/tests/test_application_layer_app_plugins_basic.py -q` —
    49 passed.
  - Combined focused package/application/core matrix — 123 passed.
  - Ruff and targeted Black checks — passed.
  - Package/new-integration Pyright — 0 errors.
  - Python compilation, plugin descriptor JSON parsing, and
    `git diff --check` — passed.
  - Broader `pytest application/python/tests -vv --timeout=30 -x` — incomplete:
    109 passed before the unchanged default-config system-message test timed
    out while dynamically installing `codex-tools` dependencies. This was a
    test-environment/plugin-install timeout, not a lifecycle assertion
    failure.
- No hosted Anthropic request, provider transport change, default-agent
  change, OpenRouter change, or mobile implementation was performed.

### 2026-10-20 — Provider-consumption slice

- Promoted `AnthropicOAuthFeature` to the request-time credential owner. It
  enforces matching application/provider credential paths, the approved
  `api` / `oauth` / `auto` table, official-host restriction, saved-credential
  validation, preflight refresh, permanent-refresh invalidation, and safe
  actionable auth-required failures.
- Added private `OAuthRuntimeAuth` and revision-aware `OAuthRefreshAdapter`
  objects. Tokens and adapters are injected only under
  `_anthropic_oauth_runtime`; provider config remains unchanged and
  representations redact token material.
- Updated direct Anthropic SDK, requests transport, model discovery, ordinary
  requests, and streams to consume mutually exclusive API-key or OAuth bearer
  auth. OAuth mode applies the approved `claude-cli` / `x-app` headers,
  required OAuth betas, fixed system identity, and known-tool canonicalization.
  API-key and compatible endpoint requests retain their prior behavior.
- Added one plugin-owned pre-output HTTP 401 refresh/rebuild/retry for model
  discovery, ordinary requests, and streams. Revision checks collapse
  concurrent 401 refreshes to one token exchange. A 401 after any stream event
  is emitted is never retried, and an OAuth-owned request never falls through
  to API key, compatible hosts, or OpenRouter.
- Added the auth package to the non-mobile default terminal configuration
  while leaving the direct Anthropic provider default at `auth_mode: api`.
  Embedded/mobile configuration was not changed.
- Tightened the generic secret-continuation validator so `states` must be
  non-empty; existing valid commands and non-continuation behavior are
  unchanged.
- Added deterministic SDK, requests, local HTTP, model-discovery,
  auth-precedence, official-host, path-matching, concurrent refresh, 401
  timing, redaction, native-history non-persistence, and actionable-failure
  tests. Updated auth/provider package docs, implementation docs, security and
  technical specifications, and provider requirement `ANTH-021`.
- Verification:
  - `pytest plugins/anthropic-compatible/tests
    plugins/anthropic-auth-app/tests -q` — 182 passed, 26 deselected.
  - Focused core/application/terminal/default-config slice — 64 passed,
    4 deselected.
  - Default-config and cloud bundle slice — 26 passed, 4 deselected.
  - Local Anthropic-compatible Ollama slice — 12 passed.
  - OpenRouter default non-hosted suite — 135 passed, 100 deselected.
  - Ruff and targeted Black checks — passed.
  - Auth/provider/new-integration Pyright — 0 errors.
  - Python compilation, descriptor/default-config JSON parsing, and
    `git diff --check` — passed.
- No hosted Anthropic request or mobile adoption was performed.

### 2026-10-20 — iOS mobile browser adoption

- Added the provider-neutral `session_browser_auth` declaration for applicable
  direct Anthropic OAuth sessions. It fixes the UI-owned receiver to
  `127.0.0.1:53692`, advertises
  `http://localhost:53692/callback`, binds before start, and references the
  existing `anthropic_oauth_callback` element.
- Extended `login_start` with one optional, exact-allow-listed
  `redirect_uri`. Supplying the approved URI in browser mode keeps the
  provider-owned attempt, state, PKCE, exchange, and credential lifecycle but
  suppresses the backend listener. Omitting it preserves the terminal and
  same-host backend listener flow. Other targets and manual-mode redirect
  parameters fail before an attempt starts.
- Kept the authorization URL as an ephemeral start result and existing
  open/copy display action. Status polling still contains no authorization
  URL, callback, code, state, verifier, or token.
- Extended the real mobile production-path integration to start the Python
  HTTP backend, discover and validate the Anthropic browser element through
  `RestAgentBackend`, execute start through the public session action route,
  forward the callback through the public callback-element route, exchange
  against a local JSON token issuer, and commit credentials without exposing
  callback or token canaries.
- Verification:
  - Anthropic auth/provider deterministic suites — 205 passed, 30 deselected.
  - Focused application terminal and action/callback endpoint suites — 19
    passed.
  - Real-backend mobile browser-auth integration — two passed, covering Codex
    regression and Anthropic adoption.
  - Focused mobile browser-auth component tests — three passed.
  - Mobile TypeScript, package/new-integration Pyright, Black, Ruff, Prettier,
    and `git diff --check` — passed.
- No hosted Anthropic sign-in or model request was made. The production iOS
  adapter is ready for the approved physical-device checkpoint. Android still
  injects the unavailable adapter, and remote-backend macOS browser login
  still needs a desktop controller plus native listener/browser adapter.

### 2026-10-20 — hosted terminal and physical-device acceptance

- Completed the provider-compatible hosted browser sign-in through the
  terminal loopback flow. The resulting owner-only credential supported model
  discovery, an ordinary SDK Messages request, explicit refresh, native
  Anthropic server web search with citations, process/session reload, a
  provider-native follow-up, and logout.
- Completed the production iOS `ASWebAuthenticationSession` flow through the
  UI-owned `127.0.0.1:53692/callback` receiver and public
  `session_action_callback` route. The saved credential supported an ordinary
  mobile request and Anthropic-native server web search with visible citation
  data.
- Restarted the acceptance backend while preserving the credential and
  session stores. The mobile app reloaded the same session and credential, and
  the user confirmed the post-reload follow-up completed successfully without
  another server web-search call.
- Physical-device interruption checks covered cancellation, normal
  completion, app switching, and return after one and five minutes. The
  receiver resumed or completed correctly without requiring background
  execution time.
- Acceptance output and persisted public metadata contained only safe status,
  source, citation, and server-tool lifecycle fields. Credential and callback
  material remained confined to the plugin/native private boundaries.
- The production-default SDK transport is the hosted accepted request path.
  The optional custom requests transport is not claimed as hosted-accepted:
  after adding deterministic EOF/terminal-event validation, its real hosted
  resend still ended as `interrupted`.

## Completion Notes

- Delivered the Anthropic subscription OAuth application plugin, request-time
  auth feature, credential contract, lifecycle actions, complete foreground
  terminal commands, terminal loopback/manual variants, and iOS
  provider-neutral browser-auth adoption.
- Deterministic and integration coverage proves state/PKCE safety, attempt
  ownership, atomic owner-only persistence, refresh serialization, logout,
  redaction, API-key/OpenRouter preservation, public HTTP callback routing,
  and SDK/requests credential shaping.
- Hosted acceptance proves the provider-compatible browser login, credential
  reload, explicit refresh/logout, ordinary direct-provider request, native
  server web search, citations, persisted native history, and post-reload
  follow-up on terminal and physical iOS.
- Android browser authentication remains outside this task. Remote-backend
  macOS browser presentation is owned by
  `tasks/20261016-provider-login-experience/015-desktop-browser-auth-adapter.md`.
- The optional requests transport still needs separate hosted diagnosis before
  it is described as a hosted-accepted OAuth transport. The supported
  production-default SDK path passed.

## Post-completion follow-up

- December 2, 2026: The user approved exposing Anthropic authentication mode
  through the generic provider configuration UI. Official Anthropic endpoints
  now declare API key, Anthropic account, and Auto choices; compatible
  endpoints expose API key only. Because terminal `/set`, mobile, and desktop
  already consume provider-contributed config elements, no frontend-specific
  UI implementation was added.
- Applicable direct Anthropic OAuth sessions now contribute `/logout`, bound
  to the existing provider-owned logout action. The existing
  `/login anthropic` command remains unchanged.
- Logout verification exposed and fixed stale completed-attempt status:
  logout now clears retained attempt records after deleting credentials, so a
  subsequent status check reports `logged_out` rather than the previous
  authenticated attempt.
- Deterministic verification passed the complete Anthropic auth local suite,
  focused provider UI tests, real terminal slash dispatch, generic command
  completion tests, Ruff, Black, and diff checks. No hosted API or OAuth
  request was performed for this follow-up.
