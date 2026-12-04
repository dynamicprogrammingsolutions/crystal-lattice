# Local-Network OS Notification Delivery

Deliver device-local operating-system notifications from directly reachable
Crystal servers without requiring bridge connectivity, account login, or push
providers. Authenticated remote push has moved to the modular bridge task tree.

## Requirements checklist

### Functional requirements

- [ ] Important authoritative Crystal notification transitions can produce a
  provider-neutral OS-delivery candidate.
- [ ] A mobile device can present OS notifications from a directly reachable
  local-network server without bridge connectivity or account login.
- [ ] Opening an OS notification can focus the relevant saved connection and
  session, then hydrate authoritative notification state.
- [ ] Local delivery remains independently useful and optional.

### Non-functional requirements

- [ ] The authoritative notification owns content, revisions, dismissal,
  resolution, retention, and history; OS delivery owns only targeting,
  attempts, deduplication, and tap routing.
- [ ] No account, entitlement, payment, bridge, or private hosted-service
  implementation is required.
- [ ] Public task files, code, configuration, and documentation contain no
  dependency on private repositories.
- [ ] Local and pairing-based operation remains available without Authentik or
  push-provider credentials.
- [ ] Notification and identity secrets are excluded from ordinary logs,
  diagnostics, and OS payloads.
- [ ] Platform scheduling and delivery guarantees are documented honestly and
  verified on real devices.
- [ ] Self-hosters can enable or omit local OS delivery independently.

## Open requirement questions

1. What content should an OS-delivery candidate carry?
   - Recommendation: stable transition identity, safe generic title/body,
     owning server/session destination, expiry, and category; fetch full
     authoritative content after opening the app.
## Subtasks

- [ ] `tasks/20260824-os-level-notification-delivery/010-local-network-os-notifications.md`
- [ ] `tasks/20260824-os-level-notification-delivery/020-community-authentik-bridge-identity.md`
  — **SUPERSEDED BY**
  `tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`
- [ ] `tasks/20260824-os-level-notification-delivery/030-account-and-device-notification-routing.md`
  — **SUPERSEDED BY**
  `tasks/20260821-modular-bridge-access-platform/176-account-routed-push-notification-delivery.md`
- [ ] `tasks/20260824-os-level-notification-delivery/040-bridge-apns-fcm-push-delivery.md`
  — **SUPERSEDED BY**
  `tasks/20260821-modular-bridge-access-platform/176-account-routed-push-notification-delivery.md`

## Relationship to earlier work

This task supersedes the useful delivery goals in:

`tasks/20260516-auth-notifications-staged-rollout/000-main.md`

Mapping:

- old local notification polling → subtask 010;
- old Authentik integration → modular bridge Task 175;
- old bridge push delivery → modular bridge Task 176.

Authenticated bridge identity and remote push are outside this local
notification task and remain owned by the modular bridge task tree.

## Supporting facts

- Crystal application/session notifications already provide authoritative
  persistence, revisions, lifecycle, events, retention, and follow-up actions.
- The global-attention task will define stable attention transition identity,
  expiry, explicit View destinations, and local acknowledgement.
- Local OS notifications can be posted by the mobile app after a successful
  refresh but cannot guarantee arbitrary background or terminated-app network
  execution.
- Remote APNs/FCM delivery and authenticated device routing are specified by
  modular bridge Task 176.

## Execution plan

Status: Draft

Execute subtask 010 as the independently useful local-network capability.
Authenticated bridge identity and remote push must not be implemented through
this task; they are planned in Tasks 175 and 176.

Stop for user review if local delivery starts requiring Authentik, a bridge,
account login, or a push provider.

### Implementation decisions and open questions

- Decision: attention eligibility is the source transition; it is not an OS
  delivery receipt.
- Decision: OS close/tap does not dismiss the authoritative notification.
- Decision: local delivery remains account-free.
- Decision: authenticated remote push moved to modular bridge Task 176.
- Open: approve the local candidate payload and foreground presentation
  recommendations before implementation.

### Documentation

- Add a cross-package OS-delivery specification only when subtask 010 begins
  and the shared candidate/receipt contract is approved.
- Keep mobile background/native guidance with the mobile package.
- Keep authenticated bridge and push guidance with Tasks 175/176 and their
  owning packages.
- Preserve the old task concept documents as historical research until their
  current replacements are published.

### Task checklist

- [ ] Approve shared delivery-candidate and routing decisions.
- [ ] Execute and verify local-network OS notification subtask 010.
- [ ] Complete real-device iOS and Android checkpoints for local delivery.
- [ ] Verify local delivery remains independent of login/bridge/push setup.
- [ ] Reconcile old task relations and current documentation.

### Requirement verification

- Local mode produces OS notifications from a directly reachable server with
  no bridge or login.
- Dismissal and resolution remain authoritative server operations rather than
  OS-delivery side effects.

### Additional implementation verification

- Duplicate polling/events/provider retries do not duplicate OS delivery.
- Missing Authentik, bridge, or push configuration cannot break direct/local
  notification operation.
