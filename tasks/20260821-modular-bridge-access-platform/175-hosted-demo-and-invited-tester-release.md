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
- [ ] **P1** — The private initial demo can use invitation-gated Authentik
  username/password login before social providers are configured. Before a
  public iOS release offers Google, the same hosted flow offers and verifies
  working Apple login as an equivalent option.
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
- [ ] **P1** — Every supported bridge deployment method passes a real integration/E2E through its documented public entry point. Static validation alone is not acceptance. Remove only resources created exclusively for testing.
- [ ] **P1** — Global mobile bridge login uses browser Authorization Code + PKCE and a native callback before server selection.

- [ ] **P1** — The existing
  `crystal-bridge.dynamicprogrammingsolutions.com` deployment remains
  operational and unchanged while a separate demo bridge and Authentik
  deployment are installed on the Ireland server with independent remote
  directories, Compose project names, ports, secrets, volumes, backups, and
  Nginx/TLS virtual hosts.
- [ ] **P1** — The Ireland demo is published at the approved
  `bridgedemo.crystallattice.dev` and `authdemo.crystallattice.dev` HTTPS/WSS hostnames, with DNS,
  certificates, Nginx routing, health checks, OIDC discovery/JWKS, and bridge
  authentication descriptor verified externally before login acceptance.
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

The revised outcome and simplification were approved on November 12, 2026.
The implementation plan was approved on November 13, 2026. Deployment remains
separately gated by the deployment checkpoint below.

The deployment and mobile login decisions below replace the earlier EC2-only test and mobile device-flow proposals. External operations remain separately gated.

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

## Revised deployment request — November 13, 2026

The existing public bridge at
`crystal-bridge.dynamicprogrammingsolutions.com` must remain in place and must
not be reused, restarted, reconfigured, or have its Nginx site overwritten by
the demo deployment.

The following is the historical deployment request. The detailed, current
order and inline approval points are in [Implementation order](#implementation-order):

1. verify and, where needed, correct the public CloudFormation deployment as a
   user following the documented guide;
2. run integration/E2E for every available deployment method; record each run and remove only test-owned resources;
3. deploy the separate production demo to the existing Ireland EC2 host at `bridgedemo.crystallattice.dev` and `authdemo.crystallattice.dev`;
4. verify both public hosts, then hand off desktop and physical-device acceptance using an invited local Authentik account;
5. enable Apple and Google after that acceptance and repeat real social-login checks.

Use the existing mobile provider browser/callback implementation for bridge Authorization Code + PKCE, adapting it for global use without a connected backend. Device authorization remains suitable for headless terminal/server login, not the selected mobile acceptance path.

## Resolved requirement decisions

- Mobile exposes one global `Log in` action that opens the Authentik-hosted
  source chooser. The selected hosted flow visibly offers Apple and Google.
- The initial revocation bound is access-token expiry. The deployment default
  is a configurable ten-minute access-token lifetime; authenticated
  connections reauthenticate or close at expiry. Immediate introspection or
  active revocation is deferred.

## Supporting facts and selected design

- At the pre-implementation baseline, the bridge admitted app/server sockets without account
  authentication, registered servers without a credential, and listed all active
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

### Implementation order

Steps 1–12 retain their approved numbering. Read the stage annotations here for
what is complete, what can run in parallel, and exactly where consent is needed.
The checklist below tracks status only. Earlier approvals and observations are
retained as history; they do not authorize remote actions.

**Stage A — Contract and shared implementation (baseline committed in `17b8cb2e`).**
Scope checkpoint complete: real E2E for every deployment method, production on
Ireland EC2, test-only cleanup and global mobile browser callback. After step 1,
OIDC verification and Authentik Compose/blueprints can proceed together. After
the pairing state machine is fixed, bridge enforcement and client UX can proceed
together; SDK and server credential work can use the same issuer fixtures.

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
   - **Parallel Authentik composition work (original approved plan):** supply
     reproducible Authentik, persistence and bridge composition, public/secret
     boundaries, health checks, backup/restore inputs and TLS edge guidance.
     Add the declarative provider/application, invitation enrollment, required
     group/policy, Apple source and Google source; never commit real provider
     credentials or tester records. Composition and templates are in the
     baseline; activating real social sources belongs to step 12.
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

**Stage B — Client login and deployment readiness (current).** Steps 6 and 7
share auth states and errors, but neither client owns the other's credentials.
Complete real local login verification alongside step 8, documentation and the
local part of step 10. No remote or provider-owner approval is needed for those
local activities. Draft user guidance can mark unverified behavior; publish
operator commands only after exercising the corresponding guide.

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
   - The global PKCE follow-up and native builds exist. Still run a real invited
     local Authentik login through each feasible production simulator/emulator
     path: callback, token exchange, registration, discovery and proxy. Record
     native results separately from issuer fixtures. Cover cancellation, wrong
     state, relaunch, refresh, logout/switch and additional bridge profiles.
   - **Human test after step 7 — physical iPhone on the LAN.** Run disposable
     Authentik and bridge services on the developer machine. Keep Compose on
     loopback behind a LAN-only HTTPS reverse proxy. Use bridge and issuer names
     resolvable on the phone, host and relevant containers; the issuer URL and
     TLS trust must agree across all three. Do not disable certificate checks.
     Register a test server under the invited local account, with pairing disabled.
     Give the tester the LAN bridge URL and a signed build containing the PKCE
     changes. Add the bridge without connecting to a server; complete global
     login in the system browser, switch apps once to copy the password, and
     return through the system session's app-URI callback,
     select the owned server and open a session without a six-digit code.
     Record the device/build and result, not credentials. This needs neither
     AWS nor social providers and does not replace step 12's public-domain test.
8. **CloudFormation user-path readiness**
   - Reconcile the EC2/Fargate templates and scripts with the implemented
     access profiles. Authenticated public endpoints require TLS. Exercise static-token pairing and OIDC on applicable profiles.
   - Add parameters/environment wiring and validation for authentication mode,
     pairing mode, static server token, and public OIDC settings without
     exposing secret values in outputs or ordinary logs.
   - Fix the guarded smoke path so a fresh user can follow the documented
     build → up → verify → down sequence without relying on hidden local state.
   - Validate every EC2/Fargate CloudFormation template and add script/template
     contract tests before creating AWS resources.
   - Update the root and bridge deployment guides with prerequisites, expected
     cost-bearing resources, outputs, tests, cleanup, and authenticated profile
     examples.
   - Rehearse the root and package guides from a clean candidate revision with
     no prior build state. Check combined EC2 as well as standalone EC2 and
     Fargate, header forwarding and account-specific cache behavior. Prepare
     rollback/recovery and verify test resource ownership.

**Stage C — Prove all deployment methods.** Local rows may run independently.
**Human checkpoint before remote tests:** present account/host, region, exact
build/up/test/down commands and effects, unique names, spend/time ceiling and
stop conditions. Request approval as soon as these are known; unrelated local
rows need not finish first. The owner may confirm multiple named operations in
one response, including conditional test-only teardown and Ireland read-only
inspection. Restate exact destructive commands and obtain clear confirmation.
If IDs, effects, commands or budget cannot yet be established or later change,
ask for the uncovered operation; don't repeat an unchanged approval. Approval
does not waive a failed prerequisite. Do not remove shared or ambiguous assets.

9. **Deployment method acceptance**
   - Inventory the maintained user guides before running. Cover standalone EC2/CloudFront, combined EC2 bridge/orchestrator, Fargate secure (including custom-domain and restart paths), Fargate public-task, local single-node/cluster Compose, Authentik Compose, and remote Docker. Record the command, public endpoint, result and cleanup for each; mark unrun methods outstanding.
   - For each, use a production client and backend for registration, discovery, pairing/authorization and a proxied request. Exercise hosted OIDC login on TLS-capable authenticated deployments, not merely a health check or static token. Use disposable non-sensitive fixtures only for the plain-WS test profile; do not send real credentials there.
   - Follow fresh documented commands on unique test resources; record failures, fix the guide or deployment and rerun. Inventory and clean up only positively identified test resources. Do not use the existing bridge for destructive tests.

   Start live AWS acceptance with standalone EC2/CloudFront. Record revision,
   invocation, endpoint, evidence and cleanup per row; fix the guide/product
   and rerun failures. The required rows are:

   | Deployment method | Required acceptance beyond the common registration → proxy check |
   |---|---|
   | Local single-node Compose | Compatibility profiles, static token, six-digit pairing and resume |
   | Clustered Compose | Cross-node registration/relay and large payloads |
   | Authentik Compose | Invited accounts, real login, pairing on/off, two-account isolation |
   | Generic remote Docker | From the operator guide on an approved isolated host; external HTTPS/WSS |
   | Standalone EC2 + CloudFront | Fresh build → origin → edge; authenticated HTTPS/WSS, headers/cache and controlled restart |
   | Combined EC2 bridge/orchestrator | Follow the combined guide and verify both advertised services, including the bridge data path |
   | Secure Fargate | Live generated endpoint, custom-domain route and stop/start continuity |
   | Public-task Fargate | Live temporary plain-WS path with non-sensitive fixtures only; never real user credentials |

   **Cleanup checkpoint:** use the approved resource inventory and teardown,
   including test-owned CodeBuild, ECR, S3 objects and test-exclusive empty
   buckets left by `down.sh`. If not covered, present exact IDs and commands
   for confirmation. Keep public demo infrastructure out of that inventory.

**Stage D — Isolated Ireland production demo.** Prepare local templates in
parallel with steps 8–9. Do not deploy until all required matrix rows pass.

10. **Ireland isolated demo deployment preparation**
    - Add a parameterized remote deployment path for the committed
      Authentik/bridge Compose profile. Use independent demo values such as
      `/home/irelandsrv/crystal-bridge-demo`,
      Compose project `crystalbridgedemo`, bridge bind port `4001`, Authentik
      bind port `9001`, and separate private secrets/volumes/backups.
    - Add a separate Nginx site template and root-owned apply script that stage,
      back up, install, validate, reload, and restore on failure without
      modifying the existing `crystal-bridge.dynamicprogrammingsolutions.com`
      site.
    - Prepare Route 53 changes for the approved demo/auth hostnames to the
      existing Ireland public IP. Inspect current DNS/Nginx/cert/container/port
      state read-only before presenting exact mutation commands.
    - Use AWS Systems Manager `AWS-RunShellScript` against Ireland instance
      `i-0d675c4913029c747` in `eu-west-1` for root Nginx/certificate
      operations; do not rely on passwordless SSH sudo.
    - **Inspection checkpoint:** confirm the actual instance, DNS, SSM, disk
      and memory capacity, ports, projects/volumes, Nginx sites, certificates
      and original bridge baseline read-only under explicit permission. Treat
      historical IPs, instance IDs and example ports as inputs to verify.
11. **Ireland deployment and production-domain verification**
    - **Production change checkpoint:** present the two DNS records, demo-only
      deployment, SSM root Nginx/certificate commands, validation, reload,
      backups, bounded rollback and external verification as one change set.
      Obtain explicit confirmation for the exact commands and effects.
    - After the required exact-command confirmation, create only the two new
      DNS records, deploy the isolated Compose project, and install/issue the
      two Nginx/TLS hosts.
    - Verify externally:
      - `https://authdemo.crystallattice.dev/-/health/live/`;
      - OIDC discovery, JWKS, device authorization, invitation flow, and
        ten-minute token settings;
      - `https://bridgedemo.crystallattice.dev/health`;
      - bridge capabilities/authentication descriptor and WSS upgrade;
      - account-authenticated server registration, owned-server discovery,
        pairing-disabled proxying, cross-account isolation, restart, log
        redaction, and backup/restore inputs.
    - Confirm the existing production bridge still reports its prior health,
      capabilities, DNS address, Nginx site, Compose project, and saved-pairing
      behavior.

**Stage E — Accept the public-domain login, enable social sources, release.**

12. **User login acceptance and staged social providers**
    - Create one invitation-gated local Authentik tester account or add one
      explicitly approved user to `bridge-users`.
    - **Product checkpoint (local account first):** hand off the production-domain terminal/server, desktop, and physical
      mobile PKCE callback walkthrough to the user.
    - Resolve any browser/callback UX defects before social-provider setup.
    - **Provider-owner checkpoint (after product acceptance):** configure Google and Apple
      together, verify the hosted chooser and callback registrations, and
      repeat iOS/Android login and revocation acceptance.
    - **Invitation-release checkpoint:** demonstrate restart and isolated backup
      restore, two-account isolation and disablement within ten minutes. Review
      secret redaction, relay visibility, support/recovery instructions and
      the specific cohort with the owner before sending invitations. Verify
      both social providers work and cannot bypass group membership.
    - Record results, any outstanding limitations, cleanup and approved
      invitations. Update requirement evidence, verified docs and the parent
      status; append Completion Notes only on completion. Push remains Task 176.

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
- **CloudFormation static and script contracts:** validate every EC2/Fargate
  template with AWS, run shell/static tests for argument/profile validation,
  assert auth/pairing parameters reach task/user-data environments, verify
  `NoEcho`/secret-output boundaries, and prove a fresh smoke path includes its
  required image build rather than relying on hidden state.
- **CloudFormation real user path:** from the documented EC2 guide, run
  CodeBuild → ECR → EC2 origin → CloudFront edge, then the guarded AWS bridge
  SDK E2E and secure smoke. Inspect stack/task/instance/log outputs for secrets,
  test stop/start or controlled restart, and verify cleanup from recorded
  resource IDs.
- **Ireland isolation:** before and after deployment, assert the existing
  bridge DNS, health, Nginx file hash, Compose project/container IDs, ports, and
  pairing behavior remain unchanged. Verify the demo uses different names,
  ports, volumes, secrets, certificates, and routes.
- **Ireland external authenticated E2E:** run the production SDK/Python path
  against the demo WSS/HTTPS host with two Authentik users, owned-server
  positive access, wrong-account negative access, pairing disabled and
  required, restart, token expiry, disablement, and log redaction.
- **Compatibility regression:** local-open plus pairing required;
  static-server-token plus pairing required; existing saved pairings;
  WebSocket/HTTP/hybrid explicit modes; direct/Bonjour connections; backend
  `Authorization` forwarding; bridge-disabled startup.

**Approved deployment topology and boundaries** (reference, not a second plan)

- **First — deployment matrix:** run the documented deployment methods and profiles listed in step 9. Static validation supplements, but cannot replace, real deployment evidence.

- **Second — Ireland private demo:** on the existing Ireland EC2 host, deploy
  one separate Compose project containing Authentik 2026.8.5, PostgreSQL, and
  the authenticated bridge. Bind only separate loopback ports and publish them
  through new Nginx/TLS sites. Preserve the existing production bridge.
- **Initial identity source:** use the committed invitation/local-user
  Authentik flow and `bridge-users` policy. Keep the social-source blueprint
  inactive until initial mobile callback acceptance.
- **Later — Apple/Google:** enable both sources together, enter
  owner-controlled credentials, and repeat hosted mobile acceptance.
- **External Authentik remains supported:** another operator may point the
  bridge to an existing issuer through the same descriptor/verifier contract.
- **Not selected:** a separate Crystal account/grant-service container,
  embedding Authentik state into the bridge, replacing the existing Ireland
  bridge, or using the CloudFormation test stack as the initial demo service.

### Implementation decisions and open questions

- Approved: global mobile login exists before server connection and is scoped
  to the selected bridge authentication profile.
- Approved: the bridge carries public Authentik/OIDC discovery information;
  clients do not require environment-specific issuer configuration.
- Approved: Apple and Google are both required before a public iOS release
  offers Google; they do not gate the private initial demo using local
  invitation credentials.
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
- Fact: the existing bridge resolves to Ireland public IP `34.241.86.46`; the
  known Ireland instance is `i-0d675c4913029c747` in `eu-west-1`.
- Fact: `crystallattice.dev` has Route 53 nameservers; the requested spelling
  `crystallatice.dev` currently has none. Neither demo hostname currently has
  an A record.
- Confirmed: use both `crystallattice.dev` demo names on the existing Ireland EC2 instance; all deployment methods require integration/E2E. Cleanup is test-only. Mobile uses browser Authorization Code + PKCE, not device polling.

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
- Update the root README and EC2/Fargate deployment guides so a fresh user can
  select an authentication profile, generate/protect required tokens, build,
  deploy, read outputs, run the documented smoke/E2E, estimate resources, and
  clean up without hidden local state.
- Add automated documentation/command checks that keep the root README,
  EC2/Fargate READMEs, scripts, parameters, outputs, and package scripts
  synchronized.
- Update the Authentik deployment guide with the two-host reverse-proxy model,
  invitation/local-user first acceptance, deferred social-source activation,
  backup/restore, token lifetime, and external verification commands.
- Keep concrete Ireland instance IDs, usernames, directories, secret files,
  DNS zone identifiers, and SSM command payloads in gitignored local
  deployment wrappers/runbooks. Public documentation describes the generic
  multi-instance remote-Docker/Nginx method instead.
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

Stage and step numbers refer to the [Implementation order](#implementation-order).
**Owner approval** records permission for a named action; **Human test** records
an observed result, not permission or an automated test pass. Multiple named
approvals may be given together when the exact commands, targets and effects
are known. Each test stays open until the tester confirms its outcome.

**Stage A — Contract and shared implementation**

- [x] **Owner approval · scope:** Confirm domains, deployment coverage, cleanup boundary and mobile login method (not permission to deploy).
- [x] **Step 1:** Resolve the provider-chooser and revocation-bound questions.
- [x] **Step 1:** Update the bridge-connectivity specification and stable requirements.
- [x] **Step 2:** Implement public authentication/pairing discovery and profile validation.
- [x] **Step 2:** Implement provider-neutral verification and Authentik OIDC/JWKS support.
- [x] **Step 2 · parallel Authentik work:** Add Authentik invitation/group/provider deployment and recovery assets.
- [x] **Step 3:** Bind registration, discovery, pairing/automatic authorization, resume,
  and proxy paths to account identity across all transports.
- [x] **Step 4:** Add SDK auth-session, credential-boundary, policy, migration, and error
  support.
- [x] **Step 5:** Add server/terminal bridge-auth plugin and authenticated `BridgeClient`.

**Stage B — Client login and deployment readiness**

- [x] **Step 6:** Add desktop-triggered server login without desktop refresh-token
  persistence.
- [x] **Step 7:** Add global mobile login, default/additional bridge accounts, secure
  device-flow storage, and pairing-aware connection UX.
- [x] **Step 7:** Implement global mobile bridge PKCE callback follow-up locally.
- [x] **Step 7:** Verify real local Authentik callback login. The LAN and public-domain human tests are tracked separately.
- [x] **Human test · after step 7, physical iPhone on local Wi-Fi:** Complete global login against the LAN Authentik/bridge, return to the signed app, and open an owned server session without a pairing code. Retest on the public domains in step 12.
- [ ] **Step 8:** Harden and test the EC2/Fargate CloudFormation authentication/profile
  parameters, fresh-user smoke path, secret boundary, and deployment docs.

**Stage C — Deployment acceptance**

- [ ] **Owner approval · step 9:** Authorize the named remote test deployments and E2Es after reviewing the account/hosts, commands, cost ceiling and run window.
- [ ] **Owner approval · step 9, cleanup:** Confirm the exact teardown commands and test-owned targets. This may be approved with the run; shared resources and the Ireland demo are excluded.
- [ ] **Step 9:** Complete the full real deployment-method matrix, public smoke/E2E,
  status/restart inspection, and explicitly approved test-only cleanup.

**Stage D — Ireland demo**

- [ ] **Step 10:** Add parameterized isolated Ireland Authentik/bridge deployment and
  root-safe DNS/Nginx/TLS/rollback tooling without touching the existing
  bridge.
- [ ] **Owner approval · step 10:** Authorize read-only Ireland inspection to verify the target and existing bridge baseline. This may be approved with step 9.
- [ ] **Owner approval · step 11:** After inspection, confirm the exact demo-only DNS, TLS, deployment, SSM/Nginx, verification and bounded rollback commands. Execute only after the required deployment tests pass.
- [ ] **Step 11:** Complete the separately approved Ireland deployment and external
  production-domain verification.

**Stage E — User acceptance and invited release**

- [ ] **Human test · step 12, terminal:** Use an invited local Authentik account to log in from a server configured only with the demo bridge URL; confirm it registers.
- [ ] **Human test · step 12, desktop:** Start login from the directly connected desktop and confirm that the local server registers under the same account without a separate terminal login.
- [ ] **Human test · step 12, physical iOS:** Before connecting to a server, log in to the demo bridge, return via callback, see only owned servers, connect without a pairing code, then log out and back in.
- [ ] **Human test · step 12, physical Android:** Repeat the same global login, callback, owned-server connection and logout/relogin on Android.
- [ ] **Owner approval · step 12, provider setup:** After local-account acceptance, approve both provider registrations, callbacks and activation; enter secrets through the private operator channel.
- [ ] **Step 12 · social providers:** Configure Apple and Google together.
- [ ] **Human test · step 12, social login on iOS:** On the signed build, confirm Apple and Google are both visible and complete a real login with each.
- [ ] **Human test · step 12, social login on Android:** Complete the hosted social-login flow on the physical device and confirm access is still limited to authorized users.
- [ ] **Owner approval · step 12, invited release:** Review isolation, revocation, recovery and support evidence; explicitly approve the named cohort before invitations are sent.

**Cross-stage closeout**

- [ ] **Stages A–E · verification:** Complete deterministic, local Authentik, native, compatibility, and
  hosted verification.
- [ ] **Stages A–E · final sign-off in step 12:** Complete all required human checkpoints and publish verified guidance.

### Requirement verification

- Authentication discovery requirements: an unconfigured production mobile
  build starts from its default bridge URL, reads the real public descriptor,
  offers global login before server selection, and keeps additional bridges
  independently addressable.
- Apple/Google requirement: actual hosted Authentik login on the signed/test
  iOS build visibly offers and completes both Apple and Google; Android
  completes the applicable real-provider flow. This is verified after the
  private invitation/local-user demo, not as its deployment prerequisite.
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
- CloudFormation requirement: a fresh documented secure EC2 build/up emits the
  expected CloudFront/instance outputs, passes health/capability/static-token
  registration/pairing/proxy E2E, exposes no secrets, and is removed using the
  explicitly approved test-only cleanup. Fargate and all other supported deployment paths pass real integration/E2E, with per-method evidence.
- Ireland isolation requirement: pre/post evidence proves the existing bridge
  DNS, public behavior, Nginx site, project, ports, and pairing state are
  unchanged while the new demo hosts use separate resources.
- Ireland demo requirement: the approved demo/auth hostnames provide valid
  HTTPS/WSS, Authentik invitation/device login, account-filtered servers,
  pairing-disabled connection, restart/recovery, and wrong-account rejection.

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

## Implementation Notes

- November 13, 2026: execution began after commit `743a0307` recorded the
  approved task restructuring. The maintained bridge-connectivity
  specification now owns the authentication descriptor, provider-neutral
  identity, pairing required/disabled behavior, credential separation,
  deployment target, stable BRG-018 through BRG-025 requirements, and
  risk-based testing strategy.
- The selected wire contract uses `GET /bridge/v1/authentication`,
  `X-Crystal-Bridge-Access-Token` for HTTP account authorization, channel join
  payloads for WebSocket account authorization, and
  `POST /bridge/v1/servers/authorize` for pairing-disabled server selection.
- The Elixir bridge now has validated `local_open`, `static_server_token`, and
  `oidc` profiles, strict asymmetric JWT/JWKS verification with real discovery
  coverage, account-bound registry/session/pairing state, HTTP/WebSocket
  subject isolation, automatic authorization, header stripping, and
  token-expiry channel shutdown.
- The frontend SDK now discovers the public descriptor, accepts async account
  token providers, supports automatic server authorization, sends account
  credentials through the dedicated boundary, and records public
  authentication-profile identity in saved bridge metadata.
- The first-party `bridge-auth-app` supplies terminal and desktop-delegated
  device authorization, private atomic refresh credentials, foreground status,
  refresh/logout, and the process-local provider consumed by `BridgeClient`.
- Mobile now exposes a global Home login before server connection, seeds a
  non-persisted default bridge choice, discovers Authentik from the bridge,
  opens the hosted Apple/Google chooser through device authorization, stores
  refresh credentials through iOS Keychain/Android Keystore-backed
  `react-native-keychain`, and skips pairing UI when disabled. Authorization
  Code + PKCE was not implemented in that baseline; it is now required for mobile acceptance.
- A pinned Authentik 2026.8.5 plus bridge Compose profile, secret boundaries,
  validation command, edge requirements, and backup/rollback guidance were
  added. A declarative blueprint creates the public provider/application,
  authorization-code/refresh/device grants, ten-minute access tokens,
  `bridge-users` access policy, and invitation enrollment with automatic group
  assignment. A local real Authentik 2026.8.5 deployment applied the blueprint
  successfully; an actual device-authorization request returned a device code,
  user code, complete verification URL, expiry, and polling interval, and the
  expected discovery/JWKS endpoints were present.
  Apple/Google owner credentials and hosted acceptance remain.
- A production-boundary deterministic E2E now crosses a real local OIDC
  discovery/JWKS server, Elixir bridge, Python `BridgeClient`/FastAPI server,
  and frontend SDK transport. It proves authenticated server registration,
  pairing-disabled owner proxy access, cross-account discovery isolation, and
  cross-account authorization rejection.
- Verification completed at the first human checkpoint:
  - bridge Elixir suite: 83 passed, 4 intentionally skipped legacy live-socket
    tests;
  - frontend SDK: 433 passed plus the authenticated production-boundary E2E;
  - application suite: 634 passed, 1 skipped, 122 deselected by the package's
    default marker policy;
  - mobile: TypeScript passed; 69 Jest suites and 374 tests passed; iOS
    `pod install` linked `react-native-keychain`;
  - bridge-auth plugin and focused Python bridge tests: 22 passed;
  - local Authentik Compose/blueprint/device-authorization inspection passed;
  - `docker compose config`, Ruff, Black, JSON validation, and
    `git diff --check` passed.
- Remaining work is human/provider gated: Apple and Google owner-console
  registrations and credentials, public Authentik/bridge domains and TLS,
  hosted deployment approval, signed physical iOS/Android login acceptance,
  real desktop login acceptance, revocation/backup/restore checks, and the
  invitation-release checkpoint.
- November 13, 2026: the user requested a revised deployment sequence:
  CloudFormation user-path acceptance first, then a separate Ireland demo
  deployment, then terminal/desktop/physical-device acceptance with local
  Authentik credentials, and Apple/Google setup afterward. The plan returned
  to Draft. Read-only DNS inspection found the existing bridge at
  `34.241.86.46`, no records for either demo hostname, no hosted zone for the
  requested `crystallatice.dev` spelling, and the established Route 53 zone
  for `crystallattice.dev`. No AWS, DNS, Ireland, Nginx, certificate, Docker,
  or hosted service state was changed.
- `17b8cb2e` committed the bridge baseline. The later local mobile changes
  replaced bridge device polling with S256 browser authorization code: iOS uses
  the existing native provider receiver; Android uses the system browser and an
  exact app callback. State and verifier remain ephemeral. TypeScript, 69 mobile
  suites / 382 tests, the iOS simulator callback-module build, Android Kotlin
  compilation and the local SDK/bridge/server auth E2E passed. These are not
  evidence of a real mobile Authentik login or signed physical-device acceptance.
- EC2 previously archived the bridge working directory, including possible local
  deployment state. The local EC2/Fargate change limits the build context to
  committed image inputs. `bash bridge-elixir/deploy/tests/image-context.sh`
  verified exclusion of a tracked fixture secret and untracked files. This
  is an archive test, not a live CloudFormation test. Provider and hosted checks
  remain open. The callback and packaging follow-ups are not in `17b8cb2e`.
- Step 7 LAN handoff: a disposable Authentik/bridge and loopback Python server
  are running in the ignored `.crystal/step7-lan/` workspace. A non-admin
  group-enabled user completed Authentik password authentication and a real
  S256 code exchange via the flow executor (not the iPhone UI). The production
  SDK discovered its owned server, authorized without a six-digit code, and
  proxied hello and session list/create. A forced-expired server credential
  refreshed with TLS verification using the lab CA; the plugin now honors
  `REQUESTS_CA_BUNDLE` for this case. Focused plugin tests: 2 passed. A signed
  device build was built and verified, not installed. Keep mobile callback and
  human iPhone checkboxes open until the actual device result is recorded.
- During the first iPhone trial, the tester saw a connection error after
  switching apps to copy the password. The second attempt showed an empty
  server list. The lab bridge reported zero active servers. Restarting the
  disposable server restored registration, and the production SDK again listed
  and created sessions over the bridge. The cause of the server disconnect
  is open. iOS bridge login now uses the system authentication session's
  app-URI callback, removing the loopback listener from that flow. Real
  Authentik accepted the app URI and exchanged a PKCE code. Eight focused JS
  tests and TypeScript passed, and the updated signed iPhone build verified.
  The physical retest still needs the app switch and a successful session open.
- The next iPhone trial exposed two behaviors. A browser SSO session survived
  local credential deletion, and a Phoenix channel closed at access-token
  expiry while the server's WebSocket stayed open. Interactive login now
  requests OIDC reauthentication. The server adapter reconnects and obtains
  a fresh token on server-channel close or error. Real Authentik requested
  credentials with an existing browser session, and the LAN server refreshed
  and registered again after its real access token expired. The mobile and
  server regression tests, bridge integration test and signed build passed.
  The updated physical-device walkthrough is pending.
- The iPhone tester confirmed server discovery and connection. On repeated
  logout/login cycles the issuer accepted `prompt=login` but immediately issued
  codes using the shared browser session. The earlier one-cycle test missed
  this. Global Bridge Login now explicitly opens authentication on the selected
  bridge. iOS requests a private system browser session for each interaction.
  Three consecutive local Authentik PKCE exchanges using separate cookie jars
  each required username and password. TypeScript and 25 focused tests passed,
  including two logout/login cycles from Home. The signed iPhone build verified.
  The owner subsequently confirmed repeated interactive sign-in works on the
  physical iPhone. This completes the Step 7 LAN acceptance. The hosted
  desktop, iOS and Android walkthrough remains scheduled for Step 12.
