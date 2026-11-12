# Authenticated Bridge Login And Invited User Release

Deliver a deployable Authentik-backed bridge where terminal/server, desktop,
and mobile users can log in, discover currently connected servers belonging to
the same account, and connect with pairing either required or disabled.
Operator invitations and account disablement control access; demo challenges,
allowances, quotas, billing, and push delivery are outside this task.

## Requirements checklist

### Authentication discovery and client login

- [ ] **P1** — A bridge exposes an unauthenticated, versioned public descriptor
  containing its effective authentication mode, public OIDC client settings,
  supported login flows, pairing policy, and capability version without
  exposing credentials or private provider configuration.
- [ ] **P1** — The mobile application has a configured default bridge URL,
  permits additional bridge URLs, and can discover each bridge's authentication
  configuration before connecting to or selecting a Crystal server.
- [ ] **P1** — Mobile bridge login, logout, account status, and account switch
  are global application actions. Login can start before any server connection
  exists and is offered when an authenticated bridge is opened without a valid
  account session.
- [ ] **P1** — The hosted Authentik flow offers working Apple and Google login.
  Hosted iOS acceptance verifies that Apple remains available whenever Google
  login is offered.
- [ ] **P1** — A terminal/server configured with only its bridge URL can
  discover the bridge's public authentication settings and complete interactive
  browser login or an appropriate headless/device flow.
- [ ] **P1** — Desktop can initiate bridge-account login through a directly
  connected Crystal server; success authenticates that server for bridge
  registration without copying the server's refresh credential into desktop
  storage.

### Authenticated bridge behavior

- [ ] **P1** — Server registration requires the credential selected by the
  effective bridge profile: a valid OIDC access token in authenticated mode or
  an operator-controlled static server token in login-disabled private mode.
- [ ] **P1** — Authenticated server registrations are bound to the verified
  account subject, and an authenticated frontend discovers only currently
  connected servers registered under the same subject.
- [ ] **P1** — The authenticated bridge supports deployment-level
  `required` and `disabled` pairing policies. Pairing-disabled operation is
  rejected unless account authentication is enabled.
- [ ] **P1** — When pairing is disabled, selecting an owned server
  automatically issues the account-bound connection credential needed by the
  existing proxy path and never prompts for a six-digit code.
- [ ] **P1** — When pairing is required, the existing six-digit
  request/confirm flow remains available and issues an account-bound pairing
  credential after successful confirmation.
- [ ] **P1** — Pairing/connection resume and proxy access require current
  account authorization and matching account/server ownership; a saved pairing
  credential cannot cross accounts or bypass account expiry.
- [ ] **P1** — Account access has no challenge, allowance, purchase, bridge
  usage quota, or application-level rate-limit policy in this milestone.
  Existing authentication-provider protections and pairing-attempt protection
  remain intact.

### Invitation, compatibility, and deployment

- [ ] **P1** — The operator can invite a trusted user, grant bridge access
  through Authentik policy/group membership, and revoke future access by
  disabling the user or removing the required membership.
- [ ] **P1** — Authentik, its required persistence, and the authenticated bridge
  can be deployed reproducibly behind HTTPS/WSS without an additional Crystal
  account, ownership, entitlement, or grant-service process.
- [ ] **P1** — Authentication is replaceable at code and protocol boundaries:
  bridge enforcement and clients consume normalized public authentication
  descriptors and verified subjects rather than Authentik administration APIs.
- [ ] **P1** — Local-open development and login-disabled static-server-token
  profiles remain explicit and operational without Authentik. Unsafe
  open-plus-no-pairing configuration fails validation.
- [ ] **P1** — Access and refresh credentials are excluded from ordinary
  connection records, logs, diagnostics, URLs, public deployment output, and
  requests forwarded to the local backend.
- [ ] **P1** — Mobile refresh credentials use platform secure storage; server
  refresh credentials use a private serialized credential store; desktop keeps
  only in-memory short-lived access obtained through the connected local server.
- [ ] **P1** — Long-lived authenticated connections reauthenticate or close no
  later than the documented authorization bound.
- [ ] **P1** — Public guidance accurately distinguishes HTTPS/WSS transport
  protection from end-to-end encryption and describes active-server-only
  discovery, pairing policy, invitation, revocation, and credential ownership.

Parent Task: `tasks/20260821-modular-bridge-access-platform/000-main.md`

Depends On: None beyond the current maintained bridge transport, pairing,
frontend connection, and application-plugin baselines.

Coordinates With:

- `tasks/20260821-modular-bridge-access-platform/020-configurable-bridge-access-and-pairing-profiles.md`
- `tasks/20260821-modular-bridge-access-platform/080-authentik-client-identity-and-account-linking-contracts.md`
- `tasks/20260821-modular-bridge-access-platform/140-hosted-access-grant-enforcement.md`
- `tasks/20260821-modular-bridge-access-platform/150-terminal-server-login-and-ownership.md`
- `tasks/20260821-modular-bridge-access-platform/160-mobile-login-purchase-and-subscription-ux.md`
- `tasks/20260610-mobile-message-refresh-performance/050-plain-http-bridge-large-payload-path.md`
- `tasks/20260823-frontend-connection-lifecycle/030-mobile-connection-race-and-cancellation-cleanup.md`

## Approved scope and ownership

The revised outcome, simplification, and implementation plan were approved on
November 12, 2026. Deployment remains separately gated by the deployment
checkpoint below.

This task owns the first complete authenticated bridge vertical slice:
provider discovery, Authentik deployment, invited-user access, global mobile
login, server/terminal login, desktop-triggered server login, direct OIDC token
verification, active-registration ownership, account-filtered discovery,
pairing required/disabled behavior, and hosted acceptance.

The task deliberately uses the Authentik account subject as the milestone
account identity and validates Authentik-issued OIDC access tokens directly
through a provider-neutral verifier interface. It does not add a separate
Crystal account/grant service or durable server-claim database.

Later tasks retain the following scope:

- 080: canonical product accounts, cross-provider identity linking, and
  provider-independent account semantics beyond the initial Authentik subject.
- 140: normalized hosted grants, entitlement-aware access, stronger revocation,
  and hosted control-plane separation.
- 150: durable server claims, unclaim/transfer/replacement behavior, and
  dedicated role-scoped server credentials.
- 040: independent demo challenge/allowance experimentation.
- 160: purchase, restore, subscription, paywall, and commercial deletion UX.
- 176: account-routed OS push notification delivery.

Task
`tasks/20260824-os-level-notification-delivery/020-community-authentik-bridge-identity.md`
is superseded for this baseline: no additional community account/ownership/
grant adapter is required by the selected milestone.

## Resolved requirement decisions

- Mobile exposes one global `Log in` action that opens the Authentik-hosted
  source chooser. The selected hosted flow visibly offers Apple and Google.
- The initial revocation bound is access-token expiry. The deployment default
  is a configurable ten-minute access-token lifetime; authenticated
  connections reauthenticate or close at expiry. Immediate introspection or
  active revocation is deferred.

## Supporting facts and selected design

- The current bridge admits app/server sockets without account
  authentication, registers servers without a credential, and lists all active
  registrations. The existing six-digit and signed pairing-token paths are the
  compatibility baseline.
- The current HTTP product path must preserve application `Authorization`.
  Account authentication therefore needs a distinct bridge-owned credential
  header on HTTP requests and an authenticated channel-join field on
  WebSockets; account credentials must be removed before backend forwarding.
- The bridge publishes only public identity metadata. Clients retrieve the
  issuer's standard OIDC discovery document after reading the bridge
  descriptor.
- Login state is keyed by a normalized authentication-profile identity such as
  issuer plus public client ID. Multiple bridges sharing that profile can reuse
  one mobile account session; different profiles remain isolated.
- Server discovery in this milestone is active-registration discovery only.
  Offline inventory and durable server ownership are deferred to Task 150.
- Pairing remains one deployment-level policy. In authenticated
  pairing-disabled mode, server selection automatically issues a signed,
  account-bound connection credential so existing proxy/session machinery can
  remain structurally consistent.
- Apple and Google source definitions may be public deployment configuration,
  but their credentials remain operator-supplied secrets. The selected hosted
  deployment must demonstrate both real providers before invitation release.
- Authentik and the bridge may share one Compose deployment project and edge,
  but remain separate services. Decoupling is achieved through code interfaces,
  not by embedding identity storage into the relay.

## Execution plan

Status: Approved

Implement one end-to-end authenticated path before adding optional profiles or
hosted deployment polish. The decisive production flow is:

```text
bridge URL
  -> public authentication/pairing descriptor
  -> Authentik login
  -> account token
  -> account-filtered active servers
  -> select server
  -> automatic account-bound connection token or six-digit pairing
  -> authenticated proxy request
```

Use a normalized bridge identity contract in Elixir and shared client auth
contract in the frontend SDK. The first verifier is OIDC/JWKS and the first
deployment is Authentik, but registration, discovery, pairing, and proxy code
receive only a verified subject and expiry. The Python application plugin owns
server login and credentials. Mobile owns its account credentials globally.
Desktop delegates login and token refresh to the directly connected local
server.

Do not implement challenge allowances, persistent server claims, commercial
accounts, push delivery, E2EE, or usage metering as part of this task.

**Implementation order**

1. **Contract and specification foundation**
   - Record the resolved provider-chooser and ten-minute revocation decisions.
   - Extend the maintained bridge-connectivity specification with the public
     authentication descriptor, account credential separation, verified
     subject, pairing-required/disabled state machine, server visibility,
     expiry, errors, and compatibility rules.
   - Add stable requirement IDs and the risk-based testing matrix before code
     changes make the contract implicit.
2. **Bridge identity and policy core**
   - Add normalized effective authentication/pairing policy and startup
     validation.
   - Add provider-neutral identity-verifier behavior with `disabled`,
     `static-server-token`, and OIDC implementations.
   - Add discovery/JWKS caching, issuer/audience/time validation, normalized
     subject extraction, expiry timers, and redacted failures.
   - Publish the versioned public authentication descriptor through HTTP and
     WebSocket capability paths.
3. **Authenticated registration, discovery, and connection authorization**
   - Authenticate server registration and bind active registry entries to a
     subject.
   - Authenticate frontend discovery and filter by subject.
   - Bind pairing requests, confirmation, automatic connection-token issuance,
     resume, legacy sessions, HTTP proxy, and hybrid paths to matching subject.
   - Preserve existing six-digit pairing and issue the same account-bound
     credential shape in both pairing policies.
4. **Shared SDK and saved-state boundary**
   - Add public descriptor types, auth-session/provider interfaces, account
     credential injection, pairing-policy negotiation, errors, and migration.
   - Separate public connection metadata from secure credentials. Add a secure
     credential reference rather than embedding new account credentials in
     ordinary connection records.
   - Keep HTTP as product default and preserve explicit WebSocket/hybrid
     diagnostics.
5. **Server/terminal authentication**
   - Add a first-party bridge-auth application plugin with login, status,
     refresh, and logout actions plus foreground terminal commands.
   - Resolve OIDC settings from the configured bridge URL, support browser and
     headless/device flows, serialize refresh-token rotation, and provide
     short-lived tokens to `BridgeClient`.
   - Reconnect or reauthenticate registration before access-token expiry.
6. **Desktop-triggered server login**
   - Expose application-scoped bridge login/status/logout through the connected
     local backend.
   - Generalize only the browser/status UI pieces needed for application-level
     authentication; do not create a fake session login.
   - Keep the refresh credential server-owned and supply desktop with in-memory
     short-lived access when desktop uses that bridge identity.
7. **Global mobile authentication and bridge UX**
   - Seed the default bridge URL and preserve add/remove additional bridge
     behavior.
   - Add global account actions before connection setup, provider discovery,
     PKCE/system-browser callback handling, secure refresh storage, account
     state, logout, and account switch.
   - Offer login automatically on first authenticated bridge use, then list
     owned servers and skip pairing UI when the descriptor disables pairing.
   - Preserve six-digit UI when required and repair saved records when policy
     or account identity changes.
8. **Authentik and deployment composition**
   - Add reproducible Authentik plus persistence and bridge composition,
     public-secret boundaries, health checks, backup/restore inputs, and TLS
     edge guidance.
   - Add declarative provider/application, invitation enrollment, required
     access group/policy, Apple source, and Google source configuration.
   - Keep real provider credentials and tester records outside the repository.
9. **Integrated verification and invited release**
   - Run deterministic issuer fixtures first, then a real local Authentik
     deployment, then the authorized hosted deployment.
   - Exercise terminal, desktop, iOS, Android, pairing on/off, two-account
     isolation, expiry, disablement, restart, backup/restore, and log redaction.
   - Complete the minimum human checkpoints below before inviting testers.

**Work that can proceed together**

- After the descriptor and credential-boundary contract is fixed, bridge OIDC
  verification and Authentik Compose/blueprint preparation can proceed in
  parallel.
- Shared SDK descriptor/auth-session work can proceed alongside server plugin
  credential work using deterministic issuer fixtures.
- Desktop application-scoped login UI and mobile global login UI can proceed
  in parallel after the shared auth-session states and error taxonomy are
  stable.
- Pairing-policy bridge changes and client pairing UI changes can proceed in
  parallel after the required/disabled state machine and automatic credential
  issuance are specified.
- Documentation for user flows can be drafted with visible `Not implemented`
  markers while implementation proceeds; deployment instructions must wait for
  verified commands and effective configuration.
- Hosted provider setup, signed mobile distribution, and deployment mutation
  cannot proceed merely because local implementation work is parallelizable;
  they remain gated by the human checkpoints.

**Minimum required human checkpoints**

1. **Contract checkpoint before implementation**
   - Resolve the two open requirement questions.
   - Accept the public descriptor, pairing default, account identity key,
     active-server-only discovery, and documented revocation bound.
2. **Provider-owner checkpoint**
   - Create or approve Authentik administration ownership, public domains,
     Apple/Google provider registrations, callback URIs, and secret-entry
     method.
   - A human enters provider credentials through the approved secret boundary.
3. **Deployment checkpoint**
   - Review exact hosts/domains, Compose resources, persistent volumes,
     backups, TLS routing, rollback, expected spend, and deployment commands.
   - Explicitly approve any remote/server mutation before it occurs.
4. **Real-login and product checkpoint**
   - On actual signed/test builds, confirm global mobile login before server
     connection, visible Apple and Google choices, desktop-triggered server
     login, owned-server discovery, pairing-disabled connection, and the
     preserved pairing-required flow.
5. **Invitation-release checkpoint**
   - Confirm two-account isolation, disablement behavior, relay-visibility
     wording, support/recovery procedure, and the exact initial invited cohort
     before sending invitations.

No additional human checkpoint is required for deterministic fixtures, local
unit/integration work, documentation drafts, or reversible code changes within
the approved implementation plan.

**Testing strategy**

- **Elixir unit/component:** policy validation; descriptor normalization; JWT
  signature, issuer, audience, time and subject checks; JWKS refresh/rotation;
  registry subject filtering; account-bound pairing/connection token issuance;
  expiry timers; redaction; unsafe profile startup rejection.
- **Elixir route/channel integration:** authenticated/unauthenticated HTTP and
  WebSocket registration, discovery, pairing required/disabled, resume, proxy,
  transfer, legacy path, wrong-account, stale-token, provider outage, and
  capability equivalence.
- **Python unit/component:** bridge-auth application-plugin actions, browser
  and device attempt lifecycle, credential-file permissions/atomicity,
  serialized refresh rotation, logout, bridge descriptor validation, and
  `BridgeClient` reauthentication.
- **Frontend SDK unit:** descriptor parsing, provider/profile identity,
  auth-session state, token injection/removal, pairing-policy routing,
  connection migration, secure-credential references, and stable error
  classification.
- **Mobile/desktop component:** global mobile action placement, default and
  additional bridge accounts, login-required setup, Apple/Google source
  presentation, pairing UI suppression/presence, account switch/logout,
  desktop delegation, and no refresh-token exposure.
- **Real-boundary integration:** production SDK adapter through a real bridge
  and Python server against deterministic OIDC/JWKS fixtures; do not satisfy
  subject isolation with per-side mocks.
- **Local Authentik E2E:** real authorization, refresh, issuer discovery,
  invitation/group access, server registration, mobile/desktop/terminal
  account equivalence, two accounts, expiry, user disablement, restart, and
  key rotation.
- **Native UI:** iOS and Android global login before connection, callback or
  device-flow completion, secure credential recovery, server listing,
  pairing-disabled connection, pairing-required fallback, logout, and account
  switch. Existing browser-auth harnesses may be generalized but must continue
  to render production components.
- **Hosted acceptance:** actual HTTPS/WSS traffic, Apple and Google, real
  terminal and desktop login, signed/test mobile builds, two-account negative
  case, revocation bound, restart/backup recovery, and log/public-artifact
  inspection.
- **Compatibility regression:** local-open plus pairing required;
  static-server-token plus pairing required; existing saved pairings;
  WebSocket/HTTP/hybrid explicit modes; direct/Bonjour connections; backend
  `Authorization` forwarding; bridge-disabled startup.

**Deployment options**

- **Recommended initial hosted deployment:** one remote Docker host and one
  Compose project containing Authentik services/persistence and the bridge,
  behind the existing Nginx TLS edge on separate public hostnames. This is the
  smallest operable invited-user deployment and reuses the current remote
  bridge deployment pattern.
- **Local acceptance deployment:** the same Compose topology on a developer or
  CI-capable host with deterministic provider credentials and local DNS/TLS as
  needed. It proves configuration and recovery without touching a hosted
  server.
- **AWS deployment:** extend the existing EC2/Fargate bridge deployment only
  after the single-host profile is accepted. Authentik persistence, provider
  callbacks, secrets, and backups make this materially larger and it is not
  the recommended first path.
- **External Authentik:** supported by the same descriptor/verifier contract
  when an operator already runs Authentik. Only the bridge is deployed by this
  repository; issuer/client settings point to the external instance.
- **Not selected:** a separate Crystal account/grant-service container or
  embedding Authentik state into the bridge. Neither is required for this
  milestone.

### Implementation decisions and open questions

- Approved: global mobile login exists before server connection and is scoped
  to the selected bridge authentication profile.
- Approved: the bridge carries public Authentik/OIDC discovery information;
  clients do not require environment-specific issuer configuration.
- Approved: Apple and Google are both required in the selected hosted
  deployment; iOS cannot offer Google without Apple.
- Approved: desktop login delegates to the directly connected server and makes
  that server authenticated.
- Approved: pairing remains supported and is deployment-configurable when
  authentication is enabled; authenticated hosted operation defaults to
  pairing disabled.
- Approved: pairing-disabled selection automatically issues an account-bound
  connection credential so the existing proxy-token boundary remains.
- Approved: Authentik is decoupled through in-process provider interfaces; no
  additional Crystal identity/account service is deployed.
- Approved: active server discovery is account-filtered; offline inventory and
  durable claims are deferred.
- Decision: mobile uses the Authentik-hosted provider chooser.
- Decision: the initial revocation bound is the configurable access-token
  lifetime, defaulting to ten minutes.

### Documentation

- Update the existing cross-package
  `docs/development/specifications/bridge-connectivity/` specification rather
  than create a competing bridge-authentication specification.
- Add an authentication-focused page within that specification if the
  descriptor, token boundaries, pairing state machine, and identity-provider
  abstraction would make the existing protocol or technical pages unwieldy.
- Update its product, protocol, frontend behavior, technical, deployment/
  operations, requirements, and testing coverage for authenticated discovery
  and pairing on/off.
- Update bridge user/developer documentation for profiles, public descriptor,
  issuer/JWKS behavior, headers/join payloads, redaction, TLS, Authentik
  composition, invitations, recovery, and troubleshooting.
- Update frontend SDK documentation for auth providers, descriptor parsing,
  secure credential injection, pairing negotiation, and migration.
- Update terminal/server documentation for bridge URL discovery, login,
  status, logout, credential ownership, desktop delegation, and headless use.
- Update mobile and desktop user/developer documentation for global login,
  default/additional bridges, Apple/Google behavior, pairing policy, account
  switching, and secure storage.
- Keep target-only user text visibly marked `Not implemented` until verified;
  remove the marker only with implementation evidence.

### Task checklist

- [x] Resolve the provider-chooser and revocation-bound questions.
- [ ] Update the bridge-connectivity specification and stable requirements.
- [ ] Implement public authentication/pairing discovery and profile validation.
- [ ] Implement provider-neutral verification and Authentik OIDC/JWKS support.
- [ ] Bind registration, discovery, pairing/automatic authorization, resume,
  and proxy paths to account identity across all transports.
- [ ] Add SDK auth-session, credential-boundary, policy, migration, and error
  support.
- [ ] Add server/terminal bridge-auth plugin and authenticated `BridgeClient`.
- [ ] Add desktop-triggered server login without desktop refresh-token
  persistence.
- [ ] Add global mobile login, default/additional bridge accounts, secure
  storage, Apple/Google flow, and pairing-aware connection UX.
- [ ] Add Authentik invitation/group/provider deployment and recovery assets.
- [ ] Complete deterministic, local Authentik, native, compatibility, and
  hosted verification.
- [ ] Complete all required human checkpoints and publish verified guidance.

### Requirement verification

- Authentication discovery requirements: an unconfigured production mobile
  build starts from its default bridge URL, reads the real public descriptor,
  offers global login before server selection, and keeps additional bridges
  independently addressable.
- Apple/Google requirement: actual hosted Authentik login on the signed/test
  iOS build visibly offers and completes both Apple and Google; Android
  completes the applicable real-provider flow.
- Terminal/desktop requirements: a server configured only with the bridge URL
  logs in and registers; the production desktop UI triggers login through that
  local server and the server reconnects authenticated without desktop storing
  its refresh credential.
- Ownership/discovery requirements: two real accounts register separate
  servers; each production frontend lists only its own account's currently
  connected servers over the normal HTTP product path and the explicit legacy
  path.
- Pairing requirements: with authenticated pairing disabled, selecting an
  owned server connects without a code; with pairing required, the existing
  six-digit production flow succeeds; wrong-account, account-token-only, and
  stale-pairing cases fail at the actual bridge boundary.
- Invitation/revocation requirements: an operator invitation grants access
  through normal Authentik policy, removal/disablement blocks renewal and
  access within the approved bound, and no challenge/allowance/rate-limit
  service participates.
- Compatibility requirements: local-open and static-server-token profiles run
  without Authentik; unsafe configurations fail startup; direct/Bonjour and
  existing bridge transport behaviors remain usable.
- Security/deployment requirements: inspect real saved state, logs, proxy
  headers, deployment output, backups, and public artifacts; credentials are
  absent, HTTPS/WSS is effective, and restart/restore preserves only the
  approved identity state.

### Additional implementation verification

- Rotate Authentik signing keys with an overlap window and prove cached JWKS
  refresh without accepting unknown or stale keys.
- Exercise Authentik and network outage during login, refresh, registration,
  and active proxy use; authenticated profiles fail closed while independent
  local/static profiles remain available.
- Verify multiple bridges sharing one issuer/client profile reuse the intended
  mobile account session, while different profiles cannot mix credentials.
- Verify saved connection migration does not leave orphaned account tokens or
  silently reuse a pairing credential under another account/profile.
- Verify account credentials are never placed in URL query parameters and are
  stripped before backend forwarding.