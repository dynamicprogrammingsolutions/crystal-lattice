# Account-Routed Push Notification Delivery

Deliver optional OS push notifications from authenticated Crystal servers to
their account's mobile devices. A notification application plugin selects
request and terminal lifecycle actions for delivery; the bridge owns
account/device routing and provider delivery without changing authoritative
session or notification state.

## Requirements checklist

### Push policy and candidate production

- [ ] **P1** — A first-party notification application plugin decides which
  application lifecycle actions produce remote push candidates.
- [ ] **P1** — The first implementation supports successful request completion
  and request failure, with independently configurable enablement and safe
  presentation policy.
- [ ] **P1** — The plugin emits provider-neutral, idempotent candidates with
  server, session, request, event category, occurrence, expiry, and optional
  destination message information without including model responses, tool
  output, credentials, or complete session content by default.
- [ ] **P1** — Push submission is failure-contained and does not make request
  completion/failure authority depend on bridge or push-provider availability.

### Account/device routing and provider delivery

- [ ] **P1** — A logged-in mobile installation has a stable notification-device
  identity distinct from rotating APNs/FCM provider tokens and can register,
  refresh, disable, and revoke that device against its authenticated bridge
  account.
- [ ] **P1** — The bridge stores provider tokens and account/device routing
  state durably, protects it at rest, and excludes it from logs, diagnostics,
  ordinary connection records, and public deployment output.
- [ ] **P1** — Candidates from an authenticated server route only to eligible
  active devices belonging to the same verified account, subject to user and
  operator category preferences.
- [ ] **P1** — Provider delivery supports idempotency, bounded retry, terminal
  invalid-token handling, token rotation, attempt state, and retention without
  blocking ordinary bridge proxy traffic.
- [ ] **P1** — FCM HTTP v1 is the first sender for Android and iOS, with the
  selected Firebase project configured to forward iOS delivery to APNs.
- [ ] **P1** — Push can be disabled globally or per device/category while
  authenticated bridge login, discovery, pairing, and proxying remain
  operational without push-provider credentials.

### Tap routing and compatibility

- [ ] **P1** — A push may carry an opaque destination for the owning bridge,
  server, session, and optional message index. Opening it selects or restores
  the matching saved bridge/account, reconnects, opens the session, and fetches
  current authoritative state.
- [ ] **P1** — A stale or missing message index falls back to the owning
  session; a stale session/server/account route fails safely without opening a
  different connection.
- [ ] **P1** — Push tap does not dismiss, resolve, or otherwise mutate
  authoritative application/session notification state unless the user later
  performs an explicit supported action.
- [ ] **P1** — Logout, account disablement, device revocation, provider-token
  invalidation, and server account change stop subsequent delivery within a
  documented bound.
- [ ] **P1** — Backgrounded and terminated physical iOS and Android devices
  receive and route the supported notification categories through the
  production mobile application.

### Non-functional requirements

- [ ] **P1** — Provider credentials remain bridge-side and no private hosted
  control plane or additional notification-service process is required for the
  first single-node deployment.
- [ ] **P1** — Cross-account delivery is prevented by the same verified
  account/server identity established by Task 175 and by durable routing
  constraints.
- [ ] **P1** — Push payloads use generic or explicitly approved safe content;
  full current state is fetched after the app opens.
- [ ] **P1** — Bridge restart and provider retry do not intentionally duplicate
  one candidate to one device, and incomplete delivery attempts recover
  predictably.

Parent Task: `tasks/20260821-modular-bridge-access-platform/000-main.md`

Depends On:

- `tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`

Supersedes the account-routed remote-push scope in:

- `tasks/20260824-os-level-notification-delivery/030-account-and-device-notification-routing.md`
- `tasks/20260824-os-level-notification-delivery/040-bridge-apns-fcm-push-delivery.md`

The local-network-only notification outcome in
`tasks/20260824-os-level-notification-delivery/010-local-network-os-notifications.md`
remains independent and is not a prerequisite.

## Approved scope and ownership

The task placement and product direction were approved on November 12, 2026.
The implementation plan was approved on November 13, 2026. Provider deployment
remains separately gated by the provider-owner and hosted-enablement
checkpoints below.

This task owns the first account-routed remote push vertical slice. It reuses
Task 175's bridge account identity and active server ownership. It does not
require demo allowances, normalized commercial grants, E2EE, metering,
subscription state, local-network polling, or a generic global-attention
pipeline.

The application plugin is the policy owner: lifecycle-triggered actions decide
whether to emit a delivery candidate. The bridge is the routing/delivery owner:
it validates server identity, resolves devices, records idempotency/attempts,
and invokes the provider. Authoritative session and in-app notification state
remain on the Crystal server.

## Resolved requirement decisions

- Request completion/failure pushes use generic safe title/body. Richer
  non-model-derived text requires a future approved scope change.
- The first single-node deployment uses bridge-owned SQLite on a private
  mounted volume. Shared PostgreSQL and clustered push workers are deferred.

## Supporting facts and selected design

- `AgentApplication` already dispatches application-plugin actions for
  `request_complete` and `request_error`, so the initial plugin policy does not
  require a generic event subscription hook.
- Message projection currently has a stable session-global index rather than a
  durable message UUID. The first destination therefore uses optional
  `message_index` with session fallback.
- OS push tap is an explicit user action and may change focus. It is separate
  from in-app notification `ui_effects`, which correctly avoid asynchronous
  navigation.
- Provider tokens are routing credentials, not account refresh credentials.
  Route records contain stable device identity, account subject, platform,
  provider token, preferences, timestamps, and revocation state.
- The first deployment is single-node. The public route/candidate/sender
  contracts remain provider-neutral so clustered persistence and direct APNs
  can be added later without changing plugin candidate production.

## Execution plan

Status: Approved

Build the delivery path in order from policy to routing to native receipt:

```text
request_complete/request_error
  -> notification application-plugin policy
  -> idempotent push candidate
  -> authenticated bridge submission
  -> account/device route lookup
  -> FCM HTTP v1
  -> APNs/FCM device delivery
  -> explicit tap
  -> bridge/account/server/session restoration
  -> authoritative refresh
```

Keep candidate creation non-blocking and failure-contained. A small
plugin-owned outbox/worker or equivalent bounded asynchronous sender may be
used so provider or bridge latency cannot extend request completion. The
bridge owns durable route and provider-attempt state; the application plugin
does not store device tokens.

**Implementation order**

1. **Specification and candidate contract**
   - Record the resolved generic-payload and bridge-owned SQLite decisions.
   - Define stable candidate identity, categories, safe payload fields,
     destination, expiry, submission authentication, route identity,
     preference, attempt, idempotency, and tap-routing contracts.
2. **Application plugin**
   - Add request-complete and request-error lifecycle actions.
   - Add configuration for category enablement, safe text policy, expiry, and
     bridge submission.
   - Add bounded asynchronous submission, retry/idempotency identity, shutdown,
     and redaction.
3. **Bridge route persistence and APIs**
   - Add authenticated device registration/update/revoke and preference APIs.
   - Add durable route/token/attempt storage in the selected first store.
   - Add authenticated server candidate submission and account/server checks.
4. **Provider-neutral sender and FCM**
   - Add provider classification, bounded retry/backoff, invalid-token
     invalidation, delivery-attempt transitions, and FCM HTTP v1 implementation.
   - Keep provider workers isolated from proxy request capacity.
5. **Mobile native token lifecycle**
   - Add permission state, stable device identity, FCM token acquisition,
     registration, rotation, logout/revocation, and category/device settings.
   - Configure Firebase/APNs capabilities for production iOS and Android builds.
6. **Tap routing and deep links**
   - Add an opaque internal push destination contract separate from action
     callback deep links.
   - Resolve bridge authentication profile, account session, saved server,
     connection lifecycle, session, and optional message index in that order.
   - Fetch current server state and fail safely on stale identity or ownership.
7. **Integrated and hosted verification**
   - Run deterministic sender fixtures, real local bridge/server/mobile
     integration, provider sandbox/real device checks, restart/retry scenarios,
     then authorized hosted deployment.

**Work that can proceed together**

- After the candidate and route contracts are fixed, application-plugin work
  and bridge device-route persistence can proceed in parallel.
- FCM sender implementation and mobile provider-token acquisition can proceed
  in parallel against deterministic fixtures.
- Tap-routing frontend work can proceed with signed fixture payloads while
  provider delivery is developed, after the destination contract is stable.
- Documentation drafts and operator Firebase/APNs setup preparation can
  proceed alongside implementation, but real credentials and signed
  capabilities remain human-gated.
- Real-device provider delivery cannot be replaced by simulator/component
  coverage and remains a release checkpoint.

**Minimum required human checkpoints**

1. **Contract/privacy checkpoint**
   - Resolve payload content and durable-store questions.
   - Accept categories, default privacy, retention, tap behavior, and fallback.
2. **Provider-owner checkpoint**
   - Create/approve Firebase project, Android app, iOS app/APNs association,
     credentials, bundle/package identities, and secret-entry path.
   - A human completes Apple/Firebase owner-console operations.
3. **Real-device checkpoint**
   - Confirm permission UX, foreground/background/terminated delivery, visible
     content, tap routing, logout/revocation, and duplicate behavior on physical
     iOS and Android devices.
4. **Hosted enablement checkpoint**
   - Review exact provider credentials, persistent volume/backup, retry limits,
     payload policy, categories, initial devices/users, and rollback.
   - Explicitly approve enabling push in the hosted deployment.

**Testing strategy**

- **Plugin unit/integration:** lifecycle trigger selection, category settings,
  safe content, candidate identity, expiry, failure containment, outbox retry,
  duplicate lifecycle observation, shutdown, and no request-result mutation.
- **Bridge unit:** route constraints, stable device versus rotating token,
  account/server checks, preferences, idempotency, attempt transitions,
  retention, retry classification, invalid-token removal, and redaction.
- **Bridge HTTP/channel integration:** authenticated device registration,
  candidate submission, wrong-account rejection, provider-disabled behavior,
  restart recovery, and proxy traffic independence.
- **Provider fixtures:** FCM success, transient error, quota/backoff, invalid
  token, malformed response, timeout, duplicate retry, and credential
  redaction without real provider cost.
- **SDK/mobile component:** permission/settings states, token rotation,
  registration/logout, multiple bridges/accounts, incoming destination
  parsing, stale routes, connection selection, session open, and
  message-index fallback.
- **Production boundary integration:** real plugin lifecycle through Python
  server, authenticated bridge, durable route store, production frontend
  adapter, and deterministic sender fixture in one flow.
- **Native deterministic:** iOS/Android production components plus native token
  and tap adapters with fixture notifications.
- **Physical-device provider:** real FCM/APNs background and terminated
  delivery, tap routing, token rotation, invalidation, account logout, and
  server disablement on signed/test builds.
- **Hosted failure/recovery:** bridge restart between candidate and send,
  provider outage, duplicate submission, route-store backup/restore, disabled
  push startup, and log/artifact inspection.

**Deployment options**

- **Recommended first deployment:** add route storage and FCM sender to the
  same single-node bridge container/process, with a mounted private SQLite
  volume and bridge-side provider secret. This adds no service process.
- **Shared PostgreSQL deployment:** use a separate database/schema on the
  existing deployment PostgreSQL service when operational backup/inspection
  requirements outweigh the simpler SQLite boundary.
- **Future clustered deployment:** move the same route/attempt contracts to
  shared durable storage and coordinated workers before enabling more than one
  push-sending bridge node.
- **Push-disabled deployment:** omit provider credentials and disable the
  sender; authenticated bridge operation must start and run unchanged.

### Implementation decisions and open questions

- Approved: push is a separate sibling task after authenticated bridge login.
- Approved: an application plugin selects push-worthy lifecycle actions.
- Approved: the first categories are request completion and request failure.
- Approved: account/server identity comes from Task 175; no commercial control
  plane or separate notification service is required.
- Approved: destinations may include session and optional message index, with
  authoritative refresh and safe fallback.
- Approved: FCM HTTP v1 is the planned first provider for both platforms,
  subject to provider-owner setup and real-device acceptance.
- Decision: the first payload policy is generic-only safe text.
- Decision: the first durable route/attempt store is bridge-owned SQLite.

### Documentation

- Create a focused cross-package target specification under
  `docs/development/specifications/push-notification-delivery/` with the
  smallest useful initial set:
  - `index.md` for scope, ownership, and links;
  - `requirements.md` for stable delivery/routing/privacy/tap requirements;
  - `technical-spec.md` for candidate, route, attempt, provider, and tap
    contracts;
  - `testing-strategy.md` because provider and physical-device boundaries are
    expensive and cannot be represented by ordinary unit coverage.
- Link rather than duplicate the existing authoritative in-app notification,
  bridge-connectivity, frontend connection-lifecycle, and chat transcript
  navigation specifications.
- Update application-plugin documentation for lifecycle push policy and
  failure containment.
- Update bridge user/developer/operations documentation for device routes,
  provider credentials, storage, retries, push-disabled mode, backups, and
  troubleshooting.
- Update mobile user/developer documentation for permissions, device/category
  settings, account binding, privacy, token rotation, and tap behavior.
- Keep provider-console secrets, tokens, private tester/device lists, and raw
  payload evidence out of public source and task completion notes.

### Task checklist

- [x] Resolve payload-content and durable-store questions.
- [ ] Create the push-delivery specification and stable requirements.
- [ ] Implement the notification application plugin and failure-contained
  candidate submission.
- [ ] Implement authenticated device routes, preferences, durable attempts,
  and candidate APIs.
- [ ] Implement provider-neutral sender behavior and FCM HTTP v1.
- [ ] Implement mobile permission, device identity, provider-token lifecycle,
  registration, and settings.
- [ ] Implement tap routing, session open, authoritative refresh, and message
  fallback.
- [ ] Complete deterministic, production-boundary, native, physical-device,
  and hosted failure/recovery verification.
- [ ] Complete all human checkpoints and publish verified guidance.

### Requirement verification

- Plugin-policy requirements: real `request_complete` and `request_error`
  lifecycles through `AgentApplication` create exactly the configured
  candidates without changing request success/failure results when submission
  fails.
- Routing requirements: two authenticated accounts and multiple devices prove
  that each candidate reaches only eligible devices for the server owner;
  wrong-account registration/submission is rejected at the real bridge API and
  durable constraints.
- Provider requirements: deterministic fixtures prove retries,
  classification, invalidation, and idempotency; physical signed/test iOS and
  Android builds prove actual background/terminated delivery through FCM/APNs.
- Tap requirements: opening a real push restores the exact bridge/account and
  server, opens the owning session, fetches current state, reveals the message
  index when valid, and falls back or fails safely when stale.
- Revocation requirements: logout, device disable/revoke, invalid provider
  token, server account change, and Authentik user disablement stop future
  delivery within the approved bounds.
- Compatibility requirements: push-disabled and missing-provider deployments
  start normally and preserve authenticated discovery, pairing on/off, and
  proxy traffic.
- Security requirements: inspect route storage, logs, metrics, diagnostics,
  OS payloads, deployment output, and backups for credentials or disallowed
  content.

### Additional implementation verification

- Confirm provider backoff and route-store contention cannot exhaust bridge
  proxy worker/connection capacity.
- Restore route storage from backup and prove stale/revoked tokens do not
  silently reactivate.
- Exercise duplicate candidate submission before, during, and after bridge
  restart.
- Verify multiple devices per account, multiple servers per account, and
  account switch without orphaned active routes.