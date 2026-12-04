# Provider Login Notifications And UI-Element Follow-Ups

Publish stable actionable authentication notifications for Codex and
Anthropic in each provider's owning connection or session, reusing the
delivered login actions and browser-auth UI elements without requiring global
attention.

## Requirements checklist

- [x] Missing, expired, revoked, or invalid provider authentication can create
  one stable actionable notification in the owning connection or session.
- [x] Provider-owned actions exposed from the notification can start or resume
  login, show useful progress, cancel the active attempt, retry where valid,
  and log out.
- [x] Codex browser/device method selection and Anthropic browser login use the
  same provider-neutral action and display conventions.
- [x] Anthropic subscription OAuth is available from mobile, desktop,
  top-level CLI, and the interactive terminal without frontend-owned protocol
  logic.
- [x] Login completion, refresh, cancellation, and logout invalidate or
  refresh affected action/provider state without requiring an unrelated user
  message.
- [x] Browser callbacks and pending continuation preserve connection and login
  attempt ownership.
- [x] API-key Anthropic configurations remain usable without OAuth prompts.
- [x] OpenRouter Claude configurations do not show direct-Anthropic
  authentication requirements.
- [x] Owning-surface notifications and login correctness work when
  application-global attention is unavailable or disabled.
- [x] Repeated authentication failures do not create notification spam or
  expose provider credentials and callback secrets.
- [x] Authentication notifications reuse the existing application/session
  notification lifecycle, immediate event delivery, and action-display
  follow-up contract; no notification-listing command or parallel notification
  subsystem is introduced.
- [x] A browser-login notification follow-up activates the applicable
  `session_browser_auth` UI element so the frontend binds localhost before the
  provider start action. It does not invoke `login_start` directly on a remote
  backend.

Parent Task:
`tasks/20261016-provider-login-experience/000-main.md`

Depends On:

- `tasks/20261016-provider-login-experience/010-codex-browser-login-and-method-selection.md`
- `tasks/20261016-provider-login-experience/015-desktop-browser-auth-adapter.md`
- `tasks/20260824-direct-claude-provider-and-plugin-login/020-claude-authentication-plugin.md`

## Resolved requirement decisions

The user approved the reassessed plan on 2026-11-12.

1. Use session-scoped auth-required projections, one stable occurrence per
   provider and affected session. Do not introduce a shared application
   notification plus projection bookkeeping.
2. Resolve silently after successful login, refresh, or a successful
   authenticated request. Logout does not publish proactively; the next
   auth-required request creates a new occurrence.
3. Add the public follow-up shape `kind: "invoke_ui_element"` with `plugin`,
   `element_id`, and `ui_type`. The initial implemented target is
   `session_browser_auth`.
4. This task consumes the browser-auth adapters available to each host but
   does not implement a new native adapter. Pre-existing concurrent Android
   adapter work in this worktree remains outside this task.

Browser-login follow-up ownership is resolved: the notification must target an
existing browser-auth UI element rather than bypassing UI orchestration with a
bare provider action.

## Repository reassessment

- Current HEAD is `f4689f879e190c729987e68ab35d1a7d4cf58b61`
  (`Merge browser login updates`).
- This worktree contains pre-existing uncommitted Android browser-auth changes
  plus task-010 tracking changes. They are user-owned concurrent work and must
  be preserved.
- Stable-key session/application notifications, lifecycle events,
  authoritative hydration, dismissal conflicts, and notification UI refresh
  effects are already implemented. Interactive terminal notification
  hydration and authoritative `run_action` references also already exist.
- Codex and Anthropic both declare applicable `session_browser_auth` elements.
  The shared `SessionBrowserAuthController` already owns receiver
  prepare-before-start, callback forwarding, polling, cancellation, expiry,
  and connection/attempt identity. Production iOS and macOS hosts already
  invoke it from ordinary session action rows.
- Display follow-ups currently support `run_action`, `open_url`, `copy_text`,
  attachment download, and dismissal. There is no UI-element reference, and
  converting browser login into `run_action(login_start)` would bypass the
  controller's bind-before-start guarantee.
- `request_prepare`, `request_error`, and `request_complete` lifecycle actions
  already receive the affected session and effective config. The auth
  application plugins do not yet use those hooks or publish notifications.
  Request errors currently expose only a safe message, so auth publication
  should re-evaluate provider-owned credential state rather than parse error
  text. Codex must invalidate unusable credentials on permanent refresh
  rejection for that check to be decisive; Anthropic already invalidates on
  permanent refresh failure.
- Existing real-backend browser-auth integrations cross public HTTP,
  `RestAgentBackend`, the callback-element route, and provider fixture token
  exchange. They start from a discovered UI element directly; this task must
  extend one such path to start from a hydrated notification follow-up.

## Supporting details

- The authoritative notification substrate, action displays, dialogs, deep
  links, and disconnected pending callback handling already exist.
- Notifications already arrive through lifecycle events and authoritative
  hydration, and they already render generic `run_action` follow-up buttons.
  This task adopts that substrate; it does not migrate or replace it.
- Existing `run_action` follow-ups remain sufficient for status, retry,
  cancellation, logout, and device-code actions. UI-owned browser login needs
  a generic follow-up binding to the existing `session_browser_auth` element
  because receiver binding must occur before provider start.
- Global attention is a temporary cross-application presentation and is not
  required to persist or act on an owning notification.
- Anthropic OAuth lifecycle and secure credential persistence belong to
  `tasks/20260824-direct-claude-provider-and-plugin-login/020-claude-authentication-plugin.md`.
- Final Anthropic cross-entrypoint verification belongs to
  `tasks/20260824-direct-claude-provider-and-plugin-login/030-claude-client-and-terminal-integration.md`.

## Execution plan

Status: Approved

Use existing application-plugin lifecycle actions to publish one stable
session notification when a request in that session requires Codex or direct
Anthropic authentication. On `request_prepare` and `request_error`, each auth
plugin checks the effective provider/auth mode and its own credential state;
it does not infer auth state from generic error text. This lets missing
credentials publish before runtime rebuilding can fail. On `request_complete`,
successful auth actions, and successful refresh, resolve matching active
occurrences and emit the existing notification/session refresh effects.
Successful application-scoped login may inspect stored session summaries to
resolve matching
projections without requiring another request. Dismissal remains presentation
only, and logout creates no notification until authentication is required
again.

Extend action-display follow-ups with one generic UI-element reference. The
`invoke_ui_element` payload names the contributing plugin, element ID, and
expected UI type but carries no provider action ID or OAuth inputs. For a
session notification, mobile and desktop resolve the reference against the
current session application UI schema, require the exact element to pass the
existing `session_browser_auth` normalizer and native availability rules, then
call the existing browser-auth controller. Missing, disabled, ambiguous,
stale, or unsupported targets fail locally and never fall back to
`login_start`. The terminal reports this follow-up as unavailable on that
surface and retains its existing complete `/login` flow; ordinary status,
cancel, logout, retry, and Codex device-code follow-ups continue to use
`run_action`.

Keep provider/config applicability plugin-owned. Codex notifications apply
only to OpenAI Responses sessions whose effective auth mode needs ChatGPT;
Anthropic notifications apply only to the official direct provider in OAuth
mode. API-key, compatible-endpoint, and OpenRouter Claude sessions neither
publish nor expose direct-provider OAuth recovery.

### Implementation decisions and open questions

- Decision: provider auth plugins remain the executable source of truth.
- Decision: owning notifications are independently useful and do not carry
  global-attention dependencies.
- Decision: callback routing is provider-neutral while state validation and
  token exchange remain plugin-owned.
- Decision: notification arrival never navigates automatically.
- Decision: no notification-listing command or notification-center UX is
  added; pending notifications appear as they are received or hydrated.
- Decision: actions remain callable procedures and UI elements remain
  interface declarations. A notification follow-up may invoke a declared UI
  element but does not merge those contracts.
- Decision: direct `run_action` follow-ups remain valid for non-browser auth
  operations; UI-owned browser login uses the applicable browser-auth element.
- Decision: session projections resolve silently after successful auth, and
  permanent auth failure is detected through provider credential state rather
  than generic request-error text.
- Decision: the generic follow-up is named `invoke_ui_element` and requires
  `plugin`, `element_id`, and `ui_type`.
- Decision: native adapter implementation is outside this task; notification
  invocation uses the adapter availability reported by the existing host.

### Documentation

- Extend the notification/action-display contract with the generic
  UI-element follow-up, applicability rules, and unsupported-surface behavior.
- Document provider auth notification lifecycle, safe content, silent
  resolution, and dismissal semantics.
- Document Codex browser/device recovery and Anthropic browser recovery,
  including API-key, compatible endpoint, OpenRouter, and current platform
  distinctions.
- State explicitly that global attention is optional presentation.

### Task checklist

- [x] Approve scope, resolution, follow-up shape, and native-adapter boundary.
- [x] Add and document the generic `invoke_ui_element` display-follow-up type.
- [x] Resolve exact applicable browser-auth targets and dispatch them through
  the existing mobile and desktop controllers without a backend-action
  fallback.
- [x] Add lifecycle-triggered stable Codex notification publication,
  progress updates, resolution, and permanent-refresh invalidation.
- [x] Add the equivalent direct-Anthropic lifecycle while excluding API-key,
  compatible-endpoint, and OpenRouter configurations.
- [x] Resolve matching session projections after successful auth mutations
  and emit existing refresh effects.
- [x] Make terminal and unsupported native surfaces report the UI follow-up
  safely without registering or invoking a bare action.
- [x] Add focused backend, SDK, mobile, desktop, terminal, and production-path
  integration coverage.
- [x] Update maintained plugin, notification, SDK, mobile, desktop, and
  terminal documentation.

### Requirement verification

- Provider fixture requests with missing, malformed, expired, revoked, and
  permanently unrefreshable credentials create or update one stable
  notification in the affected session; repeated failures retain the same
  active occurrence and expose no credential or callback secrets.
- A real backend plus production `RestAgentBackend` hydrates the notification,
  the production session notification host resolves its
  `invoke_ui_element` target, and the existing controller proves native
  receiver preparation occurs before the provider start action and completes
  through the public callback-element route.
- The same contract reaches the existing mobile and desktop controllers; an
  inapplicable, stale, unavailable, or wrong-type element causes no backend
  start call. Terminal coverage proves it does not register the UI reference
  as `run_action`.
- Successful login/refresh resolves all matching active projections and makes
  a subsequent provider request succeed without an unrelated message.
  Cancellation restores actionable auth-required state, while dismissal does
  not cancel the attempt or mutate credentials.
- Config-matrix tests prove API-key Anthropic, compatible endpoints,
  OpenRouter Claude, and OpenAI API-key sessions do not publish or expose the
  direct OAuth recovery notification.

### Additional implementation verification

- Preserve all existing notification lifecycle, hydration, dismissal,
  `run_action`, browser-auth controller, mobile iOS, and macOS adapter suites.
- Verify application-scoped CLI login can resolve matching stored-session
  projections without changing focus or navigation.
- Verify logout produces a new occurrence only after authentication is
  required again and one connection/attempt cannot complete or cancel
  another.

## Implementation Notes

- 2026-11-12: Execution began from the approved reassessed plan in the
  `ai-agent-platform-android-browser-auth` worktree. Existing Android native
  adapter and task-010 changes are concurrent user-owned work. This task will
  avoid modifying those files unless an unavoidable overlap is identified.
- 2026-11-12: Added the generic `invoke_ui_element` display action, exact
  normalized browser-auth resolution, mobile/desktop controller dispatch, and
  terminal-safe unsupported rendering. Added stable provider-owned session
  notifications through existing request lifecycle actions, provider/config
  exclusions, silent cross-session resolution after auth success, and
  secret-free Codex credential invalidation after permanent refresh failure.
  Real-backend verification exposed that explicit missing credentials can
  fail while rebuilding the runtime before `request_error`; publication
  therefore also uses the existing `request_prepare` lifecycle. This is still
  plugin-owned and adds no request-error taxonomy or notification subsystem.

## Completion Notes

- Delivered stable session-owned Codex and direct-Anthropic authentication
  notifications using existing notification records, revisions, lifecycle
  events, hydration, dismissal, resolution, and UI refresh effects.
- Added the generic `invoke_ui_element` follow-up contract. Mobile and desktop
  resolve one exact current `session_browser_auth` declaration and call the
  existing controller; missing, stale, wrong-type, ambiguous, or unsupported
  references never fall back to a provider action. Terminal rendering reports
  the UI follow-up unavailable and retains provider `/login` commands.
- Provider lifecycle actions publish during `request_prepare`/`request_error`,
  update one stable occurrence with progress and management actions, and
  resolve matching projections after login, refresh, logout, or a successful
  request. Codex permanent refresh rejection replaces secrets with a safe
  invalidation marker before notification re-evaluation.
- Applicability tests cover missing, malformed, expired, revoked/permanently
  invalidated credentials and exclude API-key, compatible-endpoint,
  OpenRouter, and usable `auto` API-key configurations. Notification content
  and public controller state contain no credentials or callback secrets.
- Decisive integration starts a public request through a real FastAPI backend
  and production `RestAgentBackend`, hydrates the resulting notification,
  resolves its UI-element follow-up, proves receiver preparation precedes
  provider start, completes the public callback-element route and fixture
  token exchange, and observes notification resolution without another
  message.
- Verification passed: frontend SDK 57 files/431 tests; Anthropic auth 102
  tests; ChatGPT auth 42-test full suite plus the final focused environment-key
  regression; OpenAI credential/refresh 7 tests; terminal and application
  action endpoint 51 tests; mobile browser-auth UI 4 tests plus TypeScript;
  desktop browser-auth UI 4 tests plus TypeScript; real-backend browser-auth
  integration 2 tests; Ruff, Python compilation, and `git diff --check`.
- Existing uncommitted Android adapter files and task-010 changes were
  preserved and were not implemented or completed by this task. Global
  attention remains the separate subtask 030. No commit was created.

## Post-completion follow-up

- December 1, 2026: Extracted the completed notification changes into focused
  commit `fa69519a` and integrated them with current `develop`, preserving
  newer Codex session-UI refresh effects and the desktop native status-window
  behavior. Unfinished Android adapter changes remain outside the merge.
- Integration verification passed: frontend SDK 434 tests; Anthropic auth
  102 tests; ChatGPT auth 44 tests with the two manual hosted tests excluded;
  credential/refresh, terminal, and application-action endpoint slice 46
  tests; mobile browser-auth UI and iOS adapter nine tests; desktop
  browser-auth UI five tests; real-backend Codex and Anthropic browser-auth
  integrations two tests; mobile and desktop TypeScript; Ruff and whitespace
  checks.
- The first unfiltered ChatGPT run included manual hosted tests, failed on
  stale saved test credentials, and was interrupted. The explicitly scoped
  local suite above completed successfully. The desktop suite also passed
  on an isolated rerun after an initial five-second test timeout.
- Local provider authentication is separately complete in `2a6302fc`,
  including the user's physical-device confirmation. Global attention and
  Android acceptance remain separate tasks.
