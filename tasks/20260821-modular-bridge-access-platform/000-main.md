# Modular Bridge Access Platform

Build a public, replaceable bridge access platform that secures user-deployed
bridges, supports configurable authentication and pairing, proves entitlement
and limit enforcement without production payment providers, adds end-to-end
encryption, and exposes stable contracts for separately operated hosted
services.

## Requirements checklist

### Functional requirements

- [ ] **P1** — Bridge deployments support explicit, validated access profiles
  covering static-token authentication and configurable pairing policy across
  WebSocket, HTTP, and hybrid transports.
- [ ] **P1** — Public replaceable identity, entitlement, quota, usage, and
  scaling contracts are proven by working non-production implementations.
- [ ] **P1** — Public clients and bridge transports consume and enforce the
  same normalized identity, access-grant, entitlement, ownership, quota,
  E2EE, and usage contracts.
- [ ] **P1** — An invited-user hosted release lets terminal/server, desktop,
  and mobile users discover bridge authentication, log in through Authentik,
  register active servers under the authenticated account, discover only that
  account's servers, and connect with pairing required or disabled over
  HTTPS/WSS without purchase, challenge, quota, E2EE, or production-metering
  prerequisites.
- [ ] **P2** — Authenticated servers can optionally produce account-routed OS
  push notifications selected by an application plugin, with safe
  session/message destinations and push-disabled compatibility.
- [x] **P2** — Restricted administrators can invite users, approve or decline
  registrations and manage bridge access through a hosted Crystal Lattice
  portal. Authentik handles enrollment and outbound email.
- [x] **P2** — A single bridge address serves the public site, user portal
  and restricted administration with isolated relay traffic and a separate
  identity issuer.
- [ ] **P2** — Public AWS deployment components expose the configuration,
  metrics, and lifecycle hooks needed by community and hosted deployments.

### Non-functional requirements

- [ ] **P1** — Hosted bridge content is end-to-end encrypted between the
  frontend and the user's server before production launch. The approved
  invited-user authentication release uses HTTPS/WSS with accurate
  relay-visibility guidance and is exempt from that E2EE release gate.
- [ ] **P1** — Public documentation and contracts preserve the public/private
  implementation boundary and do not expose private operational context.

## Roadmap status updates

Roadmap:
[Open Source and iOS Release](../../roadmaps/open-source-and-ios-release.md)

Instructions:
[Updating a roadmap through CSV](../../roadmaps/docs/updating-roadmaps.md)

Do not read the linked roadmap or instructions, inspect roadmap state, or
update the roadmap as part of routine task execution or completion. Do so only
when the user explicitly requests a roadmap status update, for example:
“update the task status in the roadmap as per the instructions in the main
task.”

That explicit request authorizes reading the linked files, updating the
authored CSV and generated Markdown, and synchronizing the configured Google
Sheet as required by the instructions. It does not authorize unrelated roadmap
changes. If the user limits the request to local files, do not mutate the
sheet.

## Subtasks

- [ ] `tasks/20260821-modular-bridge-access-platform/010-static-token-bridge-security.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/020-configurable-bridge-access-and-pairing-profiles.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/030-replaceable-access-providers-and-demo-challenge-service.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/040-demo-entitlement-limits-and-client-integration.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/050-demo-connection-autoscaling-and-load-harness.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/060-e2ee-protocol-and-threat-model.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/070-e2ee-implementation.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/080-authentik-client-identity-and-account-linking-contracts.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/130-production-quota-metering-contracts-and-bridge-hooks.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/140-hosted-access-grant-enforcement.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/150-terminal-server-login-and-ownership.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/160-mobile-login-purchase-and-subscription-ux.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/170-mixed-transport-access-e2ee-and-metering-alignment.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/176-account-routed-push-notification-delivery.md`
- [x] `tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/178-android-login-acceptance.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/179-native-ios-bridge-sign-in.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/180-public-aws-bridge-template-modularization.md`
- [x] `tasks/20260821-modular-bridge-access-platform/185-unified-bridge-portal.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/200-production-autoscaling-public-metrics-and-validation-tools.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/210-public-privacy-terms-store-and-e2ee-documentation.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/220-public-sandbox-integration-harness.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/230-public-trial-and-paid-release-client-readiness.md`
- [ ] `tasks/20260821-modular-bridge-access-platform/240-community-operations-and-provider-runbook.md`

## Related existing work

- **COMPLETED BASELINE:**
  `tasks/20260421-distribution-release-workstreams/055-aws-fargate-external-bridge.md`
  supplies stateless pairing tokens, public AWS bridge deployment, clustering,
  optional CPU autoscaling, and guarded AWS smoke tests.
- **SUPERSEDED IN PART:**
  `tasks/20260516-auth-notifications-staged-rollout/030-authentik-auth-integration.md`
  remains useful for OIDC, PKCE, and JWKS decisions, but authentication for
  bridge access is owned here independently of notification work.
- **OVERLAP / TRACKED DEPENDENCY:**
  `tasks/20260610-mobile-message-refresh-performance/050-plain-http-bridge-large-payload-path.md`
  owns the mixed WebSocket/HTTPS transport implementation. Its access,
  transfer, and capability contracts must be aligned here rather than
  duplicated.

## Scope and ownership

This public umbrella owns the bridge, SDK, mobile, terminal/server, E2EE,
provider interfaces, reference/demo providers, public tests, and community
deployment components.

The first invited-user authentication release is owned directly by 175.
Authentik supplies identity, invitations, Apple/Google login, and access policy;
the bridge validates OIDC tokens behind a provider-neutral verifier and binds
active registrations to the verified subject. No additional Crystal account,
ownership, entitlement, or grant-service process is required for that
milestone.

Task 178 owns physical Android acceptance for bridge, Apple/Google, Codex
and Anthropic login. Its results are tracked independently of the invited
release in 175.

The signed iOS social-login test in
`tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`
passed on December 25, 2026. The owner accepted Apple and Google sign-in
through the system browser and hosted Authentik chooser. Native Apple and
Google sign-in is a separate follow-up in
`tasks/20260821-modular-bridge-access-platform/179-native-ios-bridge-sign-in.md`.
The invited release can finish independently of native iOS integration.

Task 176 owns the optional account-routed remote-push vertical slice after 175.
The application plugin selects push-worthy lifecycle actions; the bridge owns
device routing and provider delivery.

Task 177 owns the [hosted administration portal](../../bridge-admin/docs/development/specifications/administration/product-spec.md)
using the Authentik baseline from 175. Its first delivery includes restricted
operator access, invitations, open-registration review, welcome and pending
pages and Authentik email. The earlier CLI proposal is independent of hosted
acceptance. The portal adds no relay authorization dependency to 175 or 176.
The December 15 local release verified scoped operator actions, captured
mail, invitation-to-SDK connectivity and registration review. The subsequent
disposable CloudFormation and prepared-host checks verified the same workflows,
real access expiry, rollback, isolated database recovery and cleanup. The
invitation-only portal went live on December 16. The owner accepted the
hosted workflow on December 18 and confirmed invited-user access on December 20. See the completion evidence in
`tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md`.

Task 185 owns the unified bridge website, user portal, administration routes
and safe integration with the existing relay and deployment profiles. It builds
on the completed administration delivery without reopening its acceptance.
The December 21 qualification passed on local Compose, disposable single-host
CloudFormation and prepared-host SSH, including browser relay isolation,
account states, real expiry, rollback and cleanup.

Commercial account/control-plane storage, payment-provider adapters,
commercial entitlement administration, private infrastructure composition,
fraud operations and commercial support tooling remain separately operated
hosted-service responsibilities. Public code communicates through versioned
contracts and public keys.

The demo profile is the required proof that the replaceable contracts support
trial access, challenge-earned access, tiered limits, expiration, and
enforcement before production providers are integrated.

## Specification ownership and rollout

The [connectivity contract](../../docs/development/specifications/bridge-connectivity/index.md) covers transport and authorization.
The [account contract](../../docs/development/specifications/bridge-account-authentication/index.md) owns client login, renewal and hosted
sign-in. Task 175 uses both, plus the [deployment specification](../../bridge-elixir/docs/development/specifications/bridge-deployment/index.md).
Task 177 owns the [portal](../../bridge-admin/docs/development/specifications/administration/index.md). The original BRG-024 outcome requires both
[BRG-024A](../../docs/development/specifications/bridge-account-authentication/requirements.md#managed-issuer)
for issuer behavior and [BRG-024B](../../bridge-elixir/docs/development/specifications/bridge-deployment/requirements.md#identity-deployment)
for deployment and recovery. Both remain in progress.

**BRG-014 rollout checkpoint.** Automated mobile verification precedes human
review of the HTTP product default. Desktop bridge transport rollout waits
for explicit owner confirmation of that review. The previous automated
SDK, cluster, restart and native checks and the availability of review builds
do not establish that confirmation. Desktop delegation of server login and
the December iOS account review cover separate behavior.

## Approved delivery grouping — November 12, 2026

The user approved replacing the prior bounded demo prerequisite chain with one
direct authenticated-bridge vertical slice. Scope approval does not approve the
Draft execution plans or deployment.

- 175 owns public bridge auth discovery, Authentik deployment/invitations,
  global mobile login, terminal/server login, desktop-triggered server login,
  direct OIDC verification, active account/server isolation, pairing
  required/disabled, and the hosted invited-user release.
- 175 uses Authentik identity directly through provider-neutral code
  interfaces. It does not require 030/040 demo challenges, the separate
  community account/grant service, normalized hosted grants, durable server
  claims, purchase, E2EE, quota, or metering.
- 020 retains generic local/static access-profile work; 080 retains later
  canonical accounts and cross-provider identity linking; 140 retains
  normalized hosted grants/entitlements; 150 retains durable server
  claim/transfer credentials.
- 176 owns optional account-routed remote push after 175. It replaces the
  account/device routing and remote provider-delivery scope previously placed
  in the OS-level notification tree.
- 060/070 still own E2EE, 130 owns production quota/metering, and 170 owns their
  later mixed-transport integration. None gates the invited-user
  authentication release or the first optional push slice.
- 160 retains purchase/subscription delivery and consumes the global login
  baseline only after 175 supplies evidence.
- The invited-user release uses HTTPS/WSS and accurately states that the relay
  can read application content during processing.

## Required reading

- `bridge-elixir/AGENTS.md`
- `bridge-elixir/docs/index.md` when available on the active transport branch
- `packages/frontend-sdk/README.md`
- `mobile/crystal-lattice-control-rn/AGENTS.md`
- `application/python/AGENTS.md`
- `tasks/20260421-distribution-release-workstreams/055-aws-fargate-external-bridge.md`
- `tasks/20260516-auth-notifications-staged-rollout/030-authentik-auth-integration.md`
- `tasks/20260610-mobile-message-refresh-performance/050-plain-http-bridge-large-payload-path.md`
- `docs/development/repository/specifications.md`

## Execution plan

Status: Draft

Implement the platform as independently useful vertical increments. Preserve
local/static security profiles, then deliver the direct Authentik-backed
invited-user path in 175 without waiting for demo allowances, normalized
grants, durable claims, billing, E2EE, or metering. Add account-routed push in
176 as an optional consumer of the authenticated account/server identity.
Then implement E2EE, production quota/metering and their shared transport
integration before production commercial launch. Keep invited-release
availability and privacy claims aligned with HTTPS/WSS protection and relay
visibility.

The bridge remains an HTTP-agnostic relay. It consumes normalized access grants
and quota decisions; it does not import Apple, Google, Authentik tenant, or
commercial account implementation code. Public defaults remain useful for
self-hosters and fail safely when a selected security profile is incomplete.

### Implementation decisions and open questions

- `local-open` is explicit local/development behavior and cannot silently
  result from missing production credentials.
- The first static-token implementation uses one deployment-level token for
  trusted app and server clients; later role-specific credentials may refine
  this without changing the transport contract.
- Pairing is either required or disabled per deployment when another
  authentication mechanism is active. Production hosted pairing remains a
  deployment choice; 175's authenticated hosted default is disabled while the
  six-digit flow remains supported.
- The demo provider is intentionally unsuitable for production and must be
  rejected by production configuration without an explicit test override.
- Hosted production requires E2EE. The approved invited-user authentication
  release uses HTTPS/WSS without E2EE or production quota/metering. Community
  deployments may choose whether to require E2EE.
- Exact commercial limits, quota windows, AWS region, and EC2 versus Fargate
  remain outside this public umbrella's decisions.

### Documentation

- Create or update a cross-package target specification when the first
  implementation subtask begins, with stable requirements for security
  profiles, provider contracts, E2EE, and compatibility.
- Keep bridge protocol and deployment documentation with `bridge-elixir`.
- Keep frontend transport contracts with `packages/frontend-sdk`.
- Keep mobile and terminal user workflows with their owning applications.
- Public documentation describes delivered behavior only and does not mention
  private task paths, production topology, fraud rules, or internal operations.

### Task checklist

- [ ] Approve and execute each subtask independently.
- [ ] Keep this main checklist synchronized with subtask completion evidence.
- [ ] Reconcile overlapping transport work before modifying shared HTTP/hybrid
  protocol files.
- [ ] Preserve public/private source and audience boundaries throughout.
- [ ] Record material protocol, cryptography, persistence, and compatibility
  decisions in the owning specification.

### Requirement verification

- Static-token deployments reject unauthenticated app and server clients over
  every supported transport.
- Demo-provider E2E proves replaceable identity, entitlement, limits, expiry,
  and access grants without production services.
- E2EE tests prove the relay cannot read protected request and response
  contents.
- Community and hosted-style access grants exercise the same public bridge
  enforcement contract.
- Public AWS tests prove cluster compatibility, metrics, draining, and
  configurable providers without production credentials.
- Operator administration is owned by 177. Its decisive connection check
  `bridge-admin-hosted-e2e` exercises the actual hosted portal, Authentik
  flows, worker and test mailbox, then checks the resulting access through
  normal login, server registration and the production SDK proxy path.
- Task 185 owns `unified-bridge-portal-e2e` for the single address. Use the
  deployed edge, browser, portal, Authentik and production SDK with a registered
  Python server to verify enrollment, role enforcement and relay isolation.
- Public mobile, desktop, and terminal tests prove global/provider-discovered
  login, active account/server isolation, pairing-policy, and error UX at
  their public boundaries.
- Push tests prove plugin policy, account/device routing, provider
  idempotency, physical-device receipt, and tap restoration without making
  push credentials mandatory for ordinary bridge operation.
