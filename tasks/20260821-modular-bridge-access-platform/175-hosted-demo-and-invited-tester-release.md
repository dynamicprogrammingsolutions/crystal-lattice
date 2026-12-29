# Authenticated Bridge Login And Invited User Release

Deliver a deployable Authentik-backed bridge where terminal/server, desktop,
and mobile users can log in, discover currently connected servers belonging to
the same account, and connect with pairing either required or disabled.
Operator invitations and account disablement control access; demo challenges,
allowances, quotas, billing, and push delivery are outside this task.

## Requirements checklist

### Authentication discovery and client login

- [x] **P1** — A bridge exposes an unauthenticated, versioned public descriptor
  containing its effective authentication mode, public OIDC client settings,
  supported login flows, pairing policy, and capability version without
  exposing credentials or private provider configuration.
- [x] **P1** — The mobile application has a configured default bridge URL,
  permits additional bridge URLs, and can discover each bridge's authentication
  configuration before connecting to or selecting a Crystal server.
- [x] **P1** — Mobile has a default Authentik/OIDC login URL configurable in
  app settings. Global login, logout, account status, and account switch use
  a common top-right account menu and work before selecting a bridge or server.
  A different bridge login profile retains separate account state. Each
  authentication-enabled bridge offers sign-in from its connection entry and
  from Sessions. Both the saved card and the Sessions header expose Log in
  and New session as standard pinnable actions, including menu access when
  unpinned. The Connections section has no top-right login/logout actions.
- [x] **P1** — Server bridge sign-in survives ordinary access-token expiry by
  using the saved refresh credential while authorization remains valid. Login
  initiated from the Sessions screen completes and registers that server.
  When sign-in is required, use the standard application notification contract
  with an actionable login follow-up, including recovery after logout.
- [x] **P1** — A running Python server renews a valid session and recovers
  registration automatically. When it cannot renew or reach the service, it
  bounds requests to both Authentik and the bridge. Its terminal and logs
  explain whether it will retry or the operator needs to sign in, and report
  when the server is available again.
- [x] **P1** — The private initial demo can use invitation-gated Authentik
  username/password login before social providers are configured. Before a
  public iOS release offers Google, the same hosted flow offers and verifies
  working Apple login as an equivalent option.
- [x] **P1** — A terminal/server configured with only its bridge URL can
  discover the bridge's public authentication settings and complete interactive
  browser login or an appropriate headless/device flow.
- [x] **P1** — Desktop can initiate bridge-account login through a directly
  connected Crystal server using the same UI-owned loopback listener and
  system-browser pattern as Codex/Anthropic login. Desktop forwards the
  authorization callback to that server; server-side validation, token exchange
  and storage authenticate the server for bridge registration without copying
  its refresh credential into desktop storage. The login action is pinned by
  default in the Desktop Sessions header, and users can unpin it.

### Authenticated bridge behavior

- [x] **P1** — First bridge login and login after explicit logout or account
  switching permit another username and require fresh local-account credentials.
  A fresh sign-in returns directly to the app. Reusing an existing browser
  session requires **Continue as <account name>?**, even for the same account.
  Omit the generic permissions list for the bundled first-party login. Keep
  explicit approval for terminal device authorization and silent token refresh.
- [x] **P1** — The deployed authentication sign-in uses the repository's Crystal
  Lattice logo and title with usable light, dark and phone layouts.
- [x] **P1** — Server registration requires the credential selected by the
  effective bridge profile: a valid OIDC access token in authenticated mode or
  an operator-controlled static server token in login-disabled private mode.
- [x] **P1** — Authenticated server registrations are bound to the verified
  account subject, and an authenticated frontend discovers only currently
  connected servers registered under the same subject.
- [x] **P1** — The authenticated bridge supports deployment-level
  `required` and `disabled` pairing policies. Pairing-disabled operation is
  rejected unless account authentication is enabled.
- [x] **P1** — When pairing is disabled, selecting an owned server
  automatically issues the account-bound connection credential needed by the
  existing proxy path and never prompts for a six-digit code.
- [x] **P1** — When pairing is required, the existing six-digit
  request/confirm flow remains available and issues an account-bound pairing
  credential after successful confirmation.
- [x] **P1** — Pairing/connection resume and proxy access require current
  account authorization and matching account/server ownership; a saved pairing
  credential cannot cross accounts or bypass account expiry.
- [x] **P1** — Account access has no challenge, allowance, purchase, bridge
  usage quota, or application-level rate-limit policy in this milestone.
  Existing authentication-provider protections and pairing-attempt protection
  remain intact.

### Managed account and invitation refinement

- [x] **12.6a** — Both managed password flows accept a unique email or username
  on one page. Preserve MFA, recovery, social links and ownership. `akadmin`
  needs no mailbox. An ordinary account missing email must supply and verify
  it after authentication. Existing email requires no extra prompt.
- [x] **12.6b** — Administrators create a single-use invitation by email or
  assigned username. Show its private copyable link immediately. Creation
  sends no mail. Only an email invitation offers a separate **Send email**
  action, including after copying. Preserve the link and expiry across retries.
- [x] **12.6b** — All new registrations require a verified email. Preserve
  the invited username when supplied. Email invitations and open registration
  require no username selection. Preserve approval and membership boundaries.
- [ ] **12.7 registration follow-up** — Password registration collects display
  name on a separate page. The final credentials page contains only the verified
  email or assigned username, password and password confirmation. Safari and
  Chrome on iOS save/fill the correct login without inserting it as display name.
  Preserve verified enrollment, invitation ownership and access boundaries.

- [x] **12.6c** — Recover from expired registration links and interrupted
  provider enrollment without transferring an invitation or bypassing verification.
- [x] **12.6d** — A proven existing provider association permits switching
  accounts. Preserve first-link proof, ownership and account eligibility checks.
- [x] **12.6e** — Each client receives the result of its own login, including
  denial and cancellation. The native login window must never land on the portal.
- [x] **12.6f** — Keep saved connections when switching accounts. Suspend
  retries for other accounts and offer Switch account. Restore access on return.

### Invitation, compatibility, and deployment

- [x] **P1** — The operator can invite a trusted user, grant bridge access
  through Authentik policy/group membership, and revoke future access by
  disabling the user or removing the required membership. See the [portal and issuer checks](#revocation-and-expiry-closeout).
- [x] **P1** — Authentik, its required persistence, and the authenticated bridge
  can be deployed reproducibly behind HTTPS/WSS without an additional Crystal
  account, ownership, entitlement, or grant-service process.
- [x] **P1 — Single-host deployment:** The primary EC2 installation guide
  deploys Authentik, PostgreSQL and the bridge together on one instance with
  a selectable instance type. The
  existing two-host deployment, its defaults and the owner's manual AWS setup
  remain intact. The single-host profile passes the real AWS authentication,
  client/SDK, reboot/recovery and cleanup integration flow.
- [x] **P1** — Every supported bridge deployment method passes a real integration/E2E through its documented public entry point. Static validation alone is not acceptance. Remove only resources created exclusively for testing.
- [x] **P1** — After standalone EC2 automated acceptance and before combined
  EC2 acceptance, the owner deploys from an undeployed state by following the
  maintained manual. Required prerequisites and authentication setup are
  explicit, and deployment usability issues are resolved and retested before
  proceeding. The manual covers the first administrator and bridge user,
  direct user creation, invitations, optional self-registration, approval of
  registered users and disabling access.
- [x] **P1** — Global mobile bridge login uses browser Authorization Code + PKCE and a native callback before server selection.

- [x] **P1** — The remote-host demo uses independent directories, Compose
  project identity, ports, secrets, volumes and backups. The previously deployed
  bridge may be retired under the owner's explicit authorization, with its
  configuration/state preserved for bounded rollback. Unrelated host services
  are outside this deployment's mutation scope.
- [x] **P1** — The demo is published at the approved
  `bridgedemo.crystallattice.dev` and `authdemo.crystallattice.dev` HTTPS/WSS
  hostnames, with DNS, certificates, Nginx routing, health checks, OIDC
  discovery/JWKS and bridge authentication descriptor verified externally
  before login acceptance.
- [x] **P1** — The reusable bridge deployment command is limited to syncing
  application files to a configured SSH target and building/redeploying the
  configured service with Docker Compose. Target, paths, Compose project/files
  and private environment references are parameters; replace the hardcoded
  `deploy:bridge` npm command. DNS/Nginx/TLS and host administration can be
  one-time setup, not a generalized deployment framework.
- [x] **P1** — Update the managed Authentik sign-in configuration through a
  reusable npm command with checkout-local settings on the prepared host.
- [x] **P1** — Deploy on the existing instance capacity without resizing it.
  Ensure adequate active, persistent swap and observe performance during build,
  startup and real login/proxy use. Retire the old hostname without an alias,
  updating first-party defaults and documenting existing connection URL changes.
- [x] **P1** — Authentication is replaceable at code and protocol boundaries:
  bridge enforcement and clients consume normalized public authentication
  descriptors and verified subjects rather than Authentik administration APIs.
- [x] **P1** — Local-open development and login-disabled static-server-token
  profiles remain explicit and operational without Authentik. Unsafe
  open-plus-no-pairing configuration fails validation.
- [x] **P1** — Access and refresh credentials are excluded from ordinary
  connection records, logs, diagnostics, URLs, public deployment output, and
  requests forwarded to the local backend.
- [x] **P1** — Mobile refresh credentials use platform secure storage; server
  refresh credentials use a private serialized credential store; desktop keeps
  only in-memory short-lived access obtained through the connected local server.
- [x] **P1** — Long-lived authenticated connections reauthenticate or close no
  later than the documented authorization bound.
- [x] **P1** — Public guidance accurately distinguishes HTTPS/WSS transport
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

## Approved identity refinement before step 12.5

The owner approved email-only local sign-in and the staged provider policy on
December 18 and simplified first linking on December 19. Existing issuer
subjects and ownership remain stable. An eligible ordinary account with a
unique, verified address may automatically link a matching verified personal
Gmail identity or a verified address shared by Apple. Workspace and other
Google addresses require additional proof. Private relay requires consent and
ownership proof. Privileged accounts use one password screen or a recent
password sign-in for that account in the same browser. Preserve MFA. Refuse ambiguous, disabled or conflicting identities. Notify
an existing account when a new provider is added. Enrollment and approval
remain independent of provider success. Apply this same contract to native iOS.

The December 20 refinement supersedes email-only identification for managed
password login and automatic mail on invitation creation. Continue the
completed portal work here. Preserve the original acceptance and completion
notes in `tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md`.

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

## Resolved requirement decisions

- On December 29, 2026 the owner selected comparison variant B: a separate
  display-name page followed by credentials only. All comparison variants worked
  in iPhone Safari, but iOS Chrome put the username into the display-name field
  in A and Alias. This replaces the earlier same-page reorder proposal.
  The owner approved execution of the narrowed follow-up on December 29, 2026.
  Hosted activation still requires the exact-command confirmation.
- Use direct merges through local worktrees; no pull request is requested.
  Personal workspace restarts remain outside the rollout. Preserve earlier
  completed stages and their evidence.
- On December 14, 2026 the owner accepted 12.2a, 12.2b and 12.4 on Desktop
  and iOS. Physical Android acceptance, including hosted social login, moved
  to `tasks/20260821-modular-bridge-access-platform/178-android-login-acceptance.md`.
  It is independent of 175 sign-off. Earlier notes retain the original scope.
- Prioritize provider activation and invitation UX in parallel with deployment
  repairs. The owner chose the hosted administration portal and Authentik
  email for `tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md`.
  The existing invited-access baseline remains independently usable.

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

### Postponed Desktop account experience

Owner-selected later direction, outside the current execution and release
requirements:

- Add a stable Accounts icon at the bottom-left of the desktop window, following
  the VS Code convention, with sign-in, identity/status, account switching,
  sign-out and access to account settings. Do not put this desktop account icon
  at the top-right.
- Add an Account pane in the existing Settings window for the default login
  profile. Keep bridge-specific account contexts distinct from the main
  account and expose contextual actions on the relevant bridge/server entries.
- Consider independent Desktop account login before connecting to a Python
  server, together with a convenient trusted local flow that also authenticates
  same-computer Python servers. Credential ownership, local authorization,
  multi-server behavior and sign-out effects require a later design.
- For this milestone retain Desktop's connected-server login flow, its
  default-pinned Sessions action, and the standard actionable notification.
  This postponement does not defer the mobile global account/settings work.

## Execution plan

Status: Approved

The owner approved execution on December 5, 2026 in the strict order
**12.1 → 12.3 → 12.2**, one step at a time. Each step must finish its automated
real-flow coverage, including Detox and XCTest, and receive owner verification
before the next step starts. The owner clarified the review boundary on
December 7, 2026. The owner has accepted 12.1 and 12.3. The owner also approved **12.1a**
before 12.2 so the
Desktop action can use the same server recovery states. The earlier approvals
and completed steps retain their status.
Prior approved stages, evidence and scoped operational approvals remain valid;
Desktop's broader Accounts surface stays postponed. No new live deployment is
part of these local implementation steps.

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

### Stage D deployment design — narrowed revision

Keep the reusable command close to the existing bridge process: sync the
application source to the configured SSH target, then run Docker Compose to
build/redeploy the bridge service. Replace the host-specific `deploy:bridge`
npm one-liner with this small parameterized script. Keep the existing
bridge-only deployment usable and select the authenticated deployment's
Compose/project/private environment paths through configuration.

Intended routine use:

```bash
npm run deploy:bridge
```

The npm entry point loads the ignored `.crystal/bridge-deploy.env` at the
repository root. Each checkout must configure its own SSH target before
connecting. The local settings identify the SSH target, source destination, Compose project,
Compose file/override and private environment file paths. Use ordinary SSH
configuration for access. The reusable script does not administer DNS, Nginx,
certificates, swap or AWS resources and does not add a plan/status/credential/
backup/rollback command suite. No release manager or required image-builder/
registry abstraction is needed.

Separate first-time preparation from ordinary redeployment:

- **Files and data:** use a dedicated synced source directory. Keep the private
  runtime environment, Authentik data, database volume and backups outside that
  directory or explicitly protected from synchronization. Use stable Compose
  project/data identities and loopback origin ports. Never run the old helper's
  source-directory deletion against identity data. This requires a safe source/
  state separation, not a versioned release-directory framework.
- **Initial application setup:** prepare the private secrets and host-specific
  Compose override once, using the existing pinned Authentik/bridge profile.
  Start PostgreSQL and Authentik server/worker, wait for the real HTTPS issuer
  discovery/blueprints, then bring up the bridge. Routine bridge redeployment
  builds only its service and avoids unnecessary database/identity restarts.
  Docker Compose build/up runs on the target as in the existing workflow;
  watch build-time resource use and serialize builds.
- **One-time edge setup:** keep concrete DNS changes and root Nginx/Certbot
  commands in a private operator runbook/payload. Use the already verified SSM
  root access for this host. Back up the affected site/configuration, provision
  the two DNS/TLS hosts, run `nginx -t`, reload and retain a manual restoration
  path. Reuse existing templates/documentation where useful; do not implement
  a generic root runner, DNS-provider adapter or certificate-management API.
  Set up certificate renewal/reload once with existing Certbot facilities.
- **Proxy behavior:** preserve HTTPS scheme/Host, WebSocket upgrade and bridge/
  application headers; disable buffering/caching and support large/streamed
  requests. Keep Authentik proxy trust correct and avoid invitation/OAuth query
  secrets in the new sites' ordinary logs.
- **Swap and observation:** keep the instance type/RAM unchanged. Initial plan:
  ensure at least 4 GiB total swap by adding a separate 2 GiB swapfile to the
  existing 2 GiB, after rechecking current swap/disk state. Preserve the active
  swapfile; do not disable it to resize it. Activate the additional file with
  private permissions and persist it once in the backed-up host configuration.
  Confirm free disk after swap, images and backups. Swap setup is an approved
  one-time additive host operation, not part of the reusable script.
  Swap is a resource strategy to observe, not a guarantee of responsiveness.
- **Monitoring:** record baseline and observe build, identity startup, login,
  refresh, normal and concurrent large-body proxy requests, scoped restart and
  a post-deployment observation period. Track available RAM/swap, swap-in/out,
  major faults, CPU/iowait, container memory/restarts, OOM counters and endpoint
  response times. Compare unrelated service health to its baseline. If observed
  performance is unacceptable, stop the rollout or use the prepared scoped
  rollback and report measurements; do not resize or stop unrelated workloads.
- **Rollback and retirement:** retain the old bridge image/configuration and
  private state for manual scoped rollback until the replacement passes.
  Retire the old bridge/container and hostname without adding an alias. Update
  the mobile first-party default bridge URL to the new public bridge and tell
  operators to update old saved/configured URLs. Existing servers must log in
  to the new authenticated service; do not silently rewrite saved accounts or
  treat anonymous pairings as authenticated ownership.

Read-only planning findings on December 3:

- The selected target is a shared x86_64 Ubuntu 24.04 host with roughly
  1,931 MiB RAM. Available memory varied between 440 and 530 MiB; about
  1.1 GiB of its 2 GiB swap was occupied. Root disk has approximately 11 GiB
  free. The existing bridge uses only about 20 MiB resident container memory.
  The dedicated 2 GiB single-host test is not shared-host performance evidence.
  The owner selects swap and observed performance for this host rather than
  increasing RAM; these measurements are a baseline, not a physical-RAM gate.
- Docker and the Compose plugin work; the standalone `docker-compose`
  executable does not exist. Nginx configuration validates; Certbot and its
  renewal timer exist. Proposed separate loopback ports are unused. The
  existing bridge is healthy, advertises HTTP/hybrid v1 and currently reports
  two registered servers and no active sessions.
- Both requested demo DNS records are absent in the operator's public zone.
  The target has an associated Elastic IP. SSM is online and the read-only
  root inspection succeeded. Keep actual IDs, names and command payloads
  outside public deployment configuration.
- Several unrelated running containers have restart policy `no`. A host
  stop/start for resizing would interrupt all workloads and would not
  automatically restore every previously running container. No resize or
  whole-host stop/start is planned under the owner's current instruction.
- The mobile global-login default in
  `mobile/crystal-lattice-control-rn/src/bridgeAuth/mobileBridgeAuth.ts` still
  targets the old public bridge. The owner selects hostname retirement, so
  first-party defaults must change and old saved URLs need explicit updating.

### Account sessions and login recovery — proposed Stage E revision

Use one server-owned bridge-auth session for terminal and Desktop-triggered
server login, and a distinct mobile-owned account service for mobile login.
The current access/refresh lifetimes remain ten minutes/thirty days. A valid
refresh credential is used automatically; access-token expiry alone must not
be presented as requiring the user to sign in again.

The server plugin owns the attempt, PKCE verifier/state, saved credentials,
refresh serialization and notification state. Desktop uses the existing
Codex/Anthropic UI-owned browser pattern: bind its one-shot loopback listener
before starting authorization, pass the selected redirect URI to the named
server, open the system browser, and forward the opaque callback URL to the
same connection and attempt. The server validates state, redirect, expiry and
single-use completion, exchanges the code with its retained PKCE verifier,
persists tokens, and registers with the bridge. Desktop does not exchange or
persist OAuth tokens. Preserve terminal device authorization and foreground
polling; it is not the default Desktop path.

The existing SDK controller and `session_browser_auth` declaration require
a real session ID and invoke session-specific action/callback endpoints.
Extend the shared orchestration with an explicit application/connection scope
for bridge login, reusing the native adapter, receiver, browser presentation,
attempt polling and status window. Add a validated application-scoped browser
declaration, proposed as `application_browser_auth`, whose start/status/cancel
and callback bindings use the existing application action API. The callback
binding names the exact plugin/action and receives the opaque URL plus attempt
identity; the server plugin validates both. Do not create a synthetic chat
session or route this operation through an arbitrary existing session. Keep
existing session declarations, callback applicability checks and provider
behavior compatible.

Use the existing [application notification protocol](../../plugins/docs/notifications-and-action-displays.md#application-notifications)
for **Bridge sign-in required**. The server calls `create_application_notification`
with a stable key for the login condition, `source.plugin` set to `bridge_auth`,
and `display.presentation` set to `banner`. The store deduplicates active records
by key and assigns their `id` and `revision`. Update that record with
`update_application_notification` while sign-in is pending and call
`resolve_application_notification` when it succeeds. Desktop already loads
`GET /application/notifications` and consumes lifecycle events for each open
connection, so the existing notification rail can show it with an empty Sessions list.

Put **Log in to bridge** in `display.actions` as a standard
[`invoke_ui_element` follow-up](../../plugins/docs/notifications-and-action-displays.md#follow-up-actions).
Its `id` and `label` identify the button. Its `plugin`, `element_id` and `ui_type`
identify the same declared browser-login control used by the Sessions header.
Desktop's `ChatPane` already handles this action kind for `session_browser_auth`.
For 12.2, wire the connection-level `DesktopGlobalDisplayLayer` follow-up handler
to resolve the proposed `application_browser_auth` target against the notification's
originating connection and start the same native listener as the pinned button.
An unavailable target follows the existing protocol's unavailable-action behavior.

Use the existing native
status window and its close/cancel behavior; switching Sessions or moving focus
to the browser does not tear down the receiver. Closing the active status window
or connection, cancel, logout, expiry and application shutdown retire the matching
attempt, and late callbacks cannot restore a deliberately cleared credential.
Reconnection reconciliation remains limited to that same server and attempt.

In Desktop's `SessionsPanel.tsx`, append `applicationActionKey('bridge_auth', 'bridge_login')`
to the Sessions header's existing `initialPinned` array. The header already uses
that key for the action when the connected server supplies it. The existing
per-connection pin preference takes precedence for anyone who customized the header.

Connect credential/status changes to bridge reconnection and registration.
Publish status at server startup and after relevant transitions through a
small application-layer integration. Use existing notification controllers
and banner hosts. Provider outages have distinct states; temporary network
errors must not silently erase a usable refresh credential. In particular,
a server absent from the bridge cannot publish a notification through that
same unavailable relay. Its server-auth recovery action is reachable through
a direct server connection. Mobile's independent global-account banner and
bridge login recovery are client-owned and must also work without a backend.

The proposed mobile default login setting is the full OIDC issuer:
`https://authdemo.crystallattice.dev/application/o/crystal-bridge/`.
Treat this as a login-server address; derive the authorization, token and
userinfo endpoints from issuer-validated discovery. Keep the public client ID
`crystal-bridge-public` as the default. Expose a public client-ID override in
advanced account settings for independently configured issuers. Client IDs
are public configuration; no client secret belongs in the app.

Separate issuer/account operations from bridge discovery in the mobile auth
manager. Global sign-in uses the configured login profile, never the active
or first saved bridge. Bridge discovery still supplies the bridge's own
profile. Reuse an account only for matching issuer/client and compatible
audience/scopes. A different issuer or client retains an independent secure
credential and account state; token providers and logout operations remain
bound to the intended profile. Preserve existing secure entries where the
profile still matches, and prevent an in-flight login started under old settings
from changing the newly selected account.

Use the existing top-right Home account slot for a signed-out Log in action or
a signed-in account menu with identity/status, account switch, Sign out and a
settings entry. Store public settings in the existing persisted settings layer,
with credentials in Keychain/Keystore. Remove login/logout from the Connections
section header. Add targeted account actions to each authentication-enabled
saved bridge/connection entry, including bridge endpoints with no server yet.
Offer bridge sign-in from Sessions using cached validated bridge metadata when
backend access is unavailable. A bridge-specific account must be visibly scoped
to that bridge and must not replace the global account menu's identity.

Mobile currently has no backend-independent notification subscription. Add a
small local producer/dispatcher using the existing banner and display action
shapes so global and bridge-required sign-in can show standard notifications
before connection. Keep its ownership and action routing distinct from remote
application notification IDs. Review the portable notification ownership
contract before changing shared types; avoid a second visual notification
system or routing local login through a missing backend.

Current platform scope is resolved: new independent global-account settings
and the top-right account menu are mobile changes. Desktop retains its
connected-server login and server-owned refresh credentials, with native
browser completion, default pin and notification recovery. Its future
bottom-left Accounts surface is recorded under
[Postponed Desktop account experience](#postponed-desktop-account-experience).

### Server renewal and repeated join failures (12.1a, approved)

**Incident evidence.** The owner reports losing the connection after a period
of normal use. In the December 7 local server log, the bridge returned the
recognized reason `authentication_required`; the median interval between the
last 30 such messages was about 2.2 seconds, including request time. An
earlier incident showed Authentik rejecting a revoked refresh credential while
three local servers used the same credential path. The current join reply
establishes that no access token reached the bridge. It does not identify why
the server could not supply one. Step 12.1 already verified renewal with a
valid grant and remains accepted.

**Credential lifecycle.** Trace a single renewal from saved credential through
token exchange, channel join and registration. The bridge-auth plugin owns
renewal and the reason a token is unavailable. Schedule renewal within the
existing pre-expiry margin while registered, including when the server is idle.
Keep the current channel usable until it closes; after Phoenix enforces its
normal identity expiry, promptly rejoin using the renewed token. Preserve the
existing token lifetimes, account checks and revocation boundary.

The existing locks cover one Python instance. Coordinate refresh, login and
logout across processes sharing the same credential file: re-read under
coordination, reuse a newer grant if another process renewed it, and prevent
a stale result from overwriting or invalidating a newer login. An explicit
grant denial retires that credential version. A timeout, provider outage or
failed discovery retains it. Status reads, background refreshes and joins
must share the retry decision so polling a status view cannot amplify traffic.

**Reconnect and operator feedback.** `BridgeClient.run()` currently sleeps
one second after each failure. `_join_credentials()` can return an empty
payload and `_join_channel()` logs a raw reply for a normal denial. Use the
effective bridge mode and a server-side credential result to decide the next
action before opening another socket. Preserve existing static-token and
permitted unauthenticated profiles, duplicate-ID handling and shutdown.

| Condition | Proposed behavior and terminal message |
|---|---|
| Valid grant with access nearing expiry | Renew once, persist rotation and re-register on channel expiry. Routine renewal stays quiet. |
| Bridge or provider temporarily unavailable | Preserve the grant and use capped exponential backoff with jitter. Start around 2 seconds and cap at 60 seconds. Report which service is unavailable and when the next retry is due. |
| OIDC login missing, expired beyond renewal, or explicitly revoked | Stop automatic token requests and empty joins for that grant. Report once: `Bridge sign-in required. Run crystal-lattice auth login bridge in this server's project directory.` Detect a fresh credential locally, including login from another CLI process, and resume promptly without restarting. |
| Bridge rejects a supplied access token | Re-read the current credential and allow one forced renewal for that rejected version. Continued rejection of a fresh token gets a bounded retry and an actionable issuer/client/audience diagnostic. Distinguish invalid static-token configuration and malformed protocol replies from OIDC sign-in failures. |
| Registration recovers | Clear the failure state and retry delay after successful registration. Emit one `Bridge reconnected` message. |

Coalesce repeated messages by failure state. In diagnostics retain the
operation, safe reason code and retry timing. Omit tokens, raw provider or
channel payloads, and tracebacks for expected denials. Make waits interruptible
by successful login, credential replacement and shutdown. Step 12.2 can later
present the same sign-in-required state through its standard notification.

### Approved 12.2a and 12.2b adjustments

**Status** Approved on December 11, 2026. The owner reported that 12.2 mostly
works. These adjustments precede 12.4 in the approved order. The earlier 12.2
automated result and the Step 7 physical-device observations remain recorded.

**12.2a — Bridge sign-in and browser confirmation (original approved scope, refined below).** First login and login
after explicit logout still permit another username and require fresh local
credentials. Recovery may reuse an active browser session. In every case,
Authentik must then show **Sign in as <account name>?** and wait for approval,
even when the account is unchanged. The applications complete the authorized
callback without a second account-change prompt. Background refresh is automatic.

The existing issuer/client profile history still chooses fresh identification
versus browser SSO. Callback state, single use, attempt ownership, expiry and
logout-race guards remain part of the server/mobile credential boundary. The
provider's always-required Consent stage is the common approval boundary for
browser and device flows. See the approved correction below for the design and
execution order.

**12.2a addition — Crystal Lattice identity.** Use the repository logo and
Crystal Lattice title on Authentik sign-in, with responsive light/dark styling.
Preserve the supported Brand settings and maintain the branding source in this
repository. Inspect and back up the existing deployed Brand settings, then
apply and verify the branding on the current deployment. The owner explicitly
preapproved this update on the Ireland host on December 11. No Nginx or DNS
replacement is needed. A destructive operation, if discovered to be necessary,
still requires its separate explicit confirmation.

#### Owner-approved correction — confirmation in the browser

The owner clarified that the confirmation belongs to Authentik and must appear
on every interactive login, even when the account is unchanged. The previously
implemented app-side different-account question in `30c22a96` does not satisfy
that outcome. Preserve its historical implementation and verification notes.
Execution of this correction was explicitly approved after the configuration
approach was explained.

Use a dedicated authorization flow owned by the Crystal Bridge blueprint, with
a native Consent stage in `always_require` mode. Bind a small expression policy
to give the screen a dynamic **Sign in as <account name>?** heading. The OAuth
provider references that flow for browser/PKCE and device authorization. The
first-login and explicit-logout identification/password flow remains separate;
a live browser session can skip passwords during recovery but cannot skip the
consent screen. Automatic refresh does not enter an interactive flow.

Replace the app-side confirmation actions, staged account-change grants and
mobile alert with normal completion after the provider's authorized callback.
Keep callback-state, attempt, expiry, logout-race and secure-store checks. Update
client authorization requests to request consent. Correct the Desktop receiver's
completion text to acknowledge the callback and send the user back to the app.

Implement configuration and client simplification together, then verify repeated
same-user consent, changed-user consent, cancellation before approval, and
background refresh against disposable Authentik. Update the CLI, browser fixture
and native UI drivers to explicitly approve the real browser stage. After local
verification, inspect and back up the deployed provider/blueprint configuration,
apply the same flow to the existing Authentik instance, and verify public browser
rendering. This is an update inside the existing Authentik deployment; it needs
no extra service, domain, image capacity or Nginx change. Keep 12.2b unstarted
until the owner's corrected 12.2a acceptance.

#### Owner-approved 12.2a refinement — confirm browser reuse only

Approved December 13, 2026 after the original browser flow and 12.2b automated
checks. This supersedes the every-login rule above. Keep the prior approvals
and results as historical evidence. This change precedes 12.4.

Use Authentik policies and the existing authorization flow. A fresh password
or configured Apple/Google sign-in for this exact PKCE request can finish
without a second question. Bind the evidence to the session, user and request,
consume it once, and show confirmation when unsure. A reused browser session
always asks **Continue as <account name>?**. Device authorization always
requires separate approval. Keep the existing account switch, cancellation,
access checks and silent refresh. Only simplify presentation of the standard
first-party scopes. Explain persistent access in the sign-in guidance.

Let Authentik decide when to prompt on updated clients. Preserve other issuers'
behavior and honor explicit consent requests from old clients. Verify fresh,
warm, canceled, mismatched and repeated logins on disposable Authentik before
updating the hosted configuration with backup and public checks. No extra
service or proxy changes. Retain the Apple/Google owner setup and acceptance
checkpoints and the outstanding 12.2b phone check.

**Reusable deployment refinement, December 14.** The owner requested a
repository command for the Authentik update. Use `npm run deploy:authentik`
with the existing `.crystal/bridge-deploy.env` and prepared Compose project.
Share the deployment entry point with `deploy:bridge`. Transfer only the two
committed managed blueprints, back up changed files outside the synced source,
verify Authentik applied both, and preserve local operator files. Isolate routine
bridge sync from the watched blueprint directory. This replaces the one-off
payload proposed for the hosted refinement. The live update remains a separate
checkpoint.

**12.2b — Mobile Connections and Sessions actions.** Move **Log in** and
**New session** into each connection card's existing `ActionsMenuBar`. Replace
the mobile Sessions header's injected `bridgeAccountControl` with an ordinary
pinnable login action in its existing bar. Sessions **New session** is already
in that bar. Use the same menu, pin controls and stored preferences for all of
these controls. Default pins keep New session and login prominent; preserve
existing customized/empty pin lists. An unpinned available action remains in
that surface's overflow menu.

Reuse bridge capability discovery and login state through one hook consumed by
the card, Sessions and the wizard's existing login control. Each login still
targets its own bridge/profile. Keep client-owned Sessions login available before
a backend or session cache exists. Other Sessions actions retain their backend
requirements. New session keeps the existing selected-connection behavior for
open and closed cards. Editing pins on another card kind retains unavailable
keys. The global account menu, setup wizard and Desktop Sessions bar retain
their current roles.

Verify normal and logged-out Sessions, OIDC/static eligibility, correct action
targeting, pin/unpin persistence and absent/customized/empty preferences through
real action bars. Use focused component/type checks first, then real backend
and native iOS/Detox coverage through the actual cards/menus. Update mobile
Connections and account guidance with the final supported behavior. Stop for
the owner after this step before advancing to 12.4.

### Implementation order

Steps 1–12 retain their approved numbering. This section gives the execution
sequence, parallel work, and checkpoints. The [Task checklist](#task-checklist)
tracks status. [Implementation Notes](#implementation-notes) preserve the
scope of earlier approvals and the evidence from completed work.

#### Stage A — Contract and shared implementation (baseline committed in `17b8cb2e`)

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

#### Stage B — Client login and deployment readiness

Steps 6 and 7 share auth states and errors, but neither client owns the other's
credentials.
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

#### Stage C — Prove all deployment methods (partially complete)

Local rows may run independently. The owner accepted 9.2 and advanced to
Stage D while 9.3–9.6 were outstanding. See the [deployment matrix run
results](#stage-c-deployment-matrix-run--december-4-2026) for the verification
already performed and the remaining failures.

The [standalone hosted OIDC approval](#supplemental-hosted-oidc-run-and-cleanup-approval)
covers that test's isolated provisioning, controlled restarts and test-owned
cleanup. The December 4 launch is separately recorded in the matrix run results.
Preserve the existing two-hour/projected USD 5 run bounds. The owner's
`crystal-bridge-*` manual deployment, shared source bucket and existing
Ireland services are outside the test lifecycle.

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

   Record revision, invocation, endpoint, evidence and cleanup per row. Fix
   the guide or product and rerun failed rows. The order below begins with the
   completed standalone EC2/CloudFront acceptance.

   **Execution order within step 9**

   - **9.1 — Standalone EC2 automated acceptance.** Use an E2E integration
     fixture to call the documented scripts from a fresh build/deployment,
     verify static-token pairing and hosted OIDC through the public
     endpoint, and exercise browser login, headers, account isolation and restart.
     The [first static-token run](#first-live-ec2-run-and-cleanup-approval)
     is one part of this acceptance.
   - **9.1a — Single-host Authentik/bridge acceptance (approved
     extension).** Commit the existing accepted two-host work first. Add and
     document a separate single-host deployment entry point with configurable
     instance type. Run the existing public browser, CLI and SDK authentication
     flow against a fresh 2 GiB host, prove that only one EC2 instance exists,
     check host/container memory and OOM counters before and after reboot,
     and remove all test-owned resources. Keep the two-host manual and
     checkpoints available independently. This is separate from step 9.3's
     bridge/orchestrator deployment.
   - **9.2 — Human checkpoint: standalone EC2 manual deployment.** After
     approved cleanup of the automated run, the owner starts with no deployed
     resources for this walkthrough and no saved deployment state or shell
     variables from earlier runs. Existing AWS credentials and installed
     prerequisites may remain, but the manual must name them. The owner
     follows the maintained standalone EC2 guide, including its linked
     Authentik setup, from build and deployment through login, owned-server
     connection and documented cleanup. Any chosen external issuer prerequisite
     must be explicit; an agent-prepared issuer, image, account, secret, domain
     or certificate cannot silently substitute for a documented setup step.
     Record the starting inventory and each resource created so cleanup
     remains restricted to this walkthrough.

     Evaluate the actual operator experience: command count and complexity,
     the number and length of environment variables, repeated values,
     discoverability of required settings, secret entry, outputs, progress,
     errors and recovery. Capture needed assistance and undocumented steps.
     Simplify scripts/configuration and the manual where this reveals
     friction, run affected automated checks, then have the owner repeat the
     affected steps. The owner explicitly accepts this checkpoint in the
     December 3 request and advances to Stage D. Review each subsequent
     deployment result in the [matrix run evidence](#stage-c-deployment-matrix-run--december-4-2026).
     The handoff manual must explain initial `akadmin` access, creating the
     first regular bridge user, invitation enrollment, enabling optional
     self-registration without automatically granting bridge access, group
     approval of registered users, and suspension/revocation. Use local
     passwords first; social-provider setup remains in step 12.
   - **9.3 — Combined EC2 automated acceptance.** Follow the combined guide
     and verify both services and the authenticated bridge connection.
   - **9.4 — Secure Fargate automated acceptance.** Verify the generated
     endpoint, hosted authentication, custom domain and stop/start recovery.
   - **9.5 — Public-task Fargate automated acceptance.** Verify compatibility
     with disposable data and no real credentials.
   - **9.6 — Finish the matrix.** Complete local Compose, Authentik Compose
     and isolated generic remote Docker rows. Independent local checks and
     deployment-tool preparation may run earlier. These rows remain required
     for full task completion, but the owner now allows Stage D before them.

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

#### Stage D — Simple remote Compose deployment (complete)

The owner authorized steps 10 and 11 and legacy-bridge retirement. The approved
deployment kept instance capacity unchanged, added swap, and observed actual
performance. The owner advanced Stage D before 9.3–9.6. Their status is tracked
under [Stage C](#stage-c--deployment-acceptance).

10. **Deployment command and one-time setup preparation**
    1. **10.1 — Read-only preflight (done).** SSH/SSM, DNS, Nginx/certificates,
       projects/ports, disk/swap and legacy service baseline are recorded in the
       [Stage D preparation evidence](#stage-d-preparation-evidence-and-exact-command-checkpoint).
       Recheck volatile resource values before the actual change.
    - **Plan checkpoint (complete):** the owner approved the narrowed plan. Decisions
      on current capacity, swap observation, hostname retirement and script
      scope are resolved; do not ask those choices again.
    2. **10.2 — Small sync/Compose command.** Parameterize the source upload,
       destination/project and Compose invocation; replace the hardcoded npm
       command. Preserve private state outside the synced tree and build the
       bridge before replacing it. Keep routine redeployment a single command.
    3. **10.3 — One-time runbook.** Prepare private DNS/Nginx/TLS and swap
       commands, private application configuration, database/data paths,
       backups/manual rollback and certificate renewal. Reuse the existing
       access/tooling. No generic host-administration framework is required.
    4. **10.4 — Focused qualification.** Test sync exclusions/path/Compose
       arguments and preservation of private state; validate actual Compose
       rendering and Nginx configuration. Reuse real browser/CLI/SDK acceptance
       for the deployed demo (`bridge.remote-auth.e2e` as the planned decisive
       check). Do not require a separate infrastructure-provisioning/ACME
       framework or a new ephemeral-host matrix as this step's prerequisite.
       Recording checks do not substitute for the real deployment/login path.
       Prepare the exact one-time/retirement commands for review.

11. **One-time setup, monitored deployment and retirement**
    - **Incremental execution:** proceed with the approved safe/additive
      operations, checking the result and host performance before the next.
      No whole-command-set review is required. Immediately before root Nginx
      changes, show the actual commands/config snippets and obtain confirmation.
      Later, immediately before old deployment/domain removal, show those
      commands/effects and obtain the separate destructive-action confirmation.
      No instance resize, whole-host restart or unrelated workload removal is
      authorized.
    1. **11.1 — Swap and baseline.** Recheck existing active/persistent swap
       and disk. If still 2 GiB total, add the planned separate 2 GiB file,
       verify activation/persistence and record the before/after state.
       Capture host/service performance; start monitoring before the build.
    2. **11.2 — One-time setup and application deployment.** Apply the approved
       two DNS records and scoped Nginx/TLS setup, initialize private runtime
       configuration/data, build with Compose and start the identity/bridge
       services. Use the same small sync/redeploy command for a subsequent
       bridge redeploy, proving the retained identity data survives.
    3. **11.3 — Public acceptance with performance observation.** Validate
       HTTPS health/discovery/JWKS/device endpoints, invitation policy and
       token lifetime; actual browser/terminal login, SDK owner-only discovery,
       wrong-account rejection, pairing-disabled proxying, large-body and
       concurrent requests, refresh and scoped project restart. Watch host and
       unrelated service health throughout and for approximately 30 minutes
       after startup/acceptance; record results. Use disposable test accounts
       and private artifacts, never a convenience reboot of the shared host.
    4. **11.4 — Retire old bridge and hostname.** After replacement acceptance,
       stop/remove only the confirmed legacy bridge resources and retire its
       endpoint. Keep rollback inputs protected. Update first-party default
       bridge configuration and document changing old saved/server URLs;
       verify global login reaches the new bridge without selecting a server.
       Do not create a compatibility alias.
    5. **11.5 — Handoff.** Verify secret/log redaction, protected backups,
       renewal and monitoring results, and unrelated service baselines. Provide
       the new URL and an invited local-account path for Stage E; desktop and
       physical-device acceptance remain explicit human checks in step 12.

#### Stage E — Accept the public-domain login, enable social sources, release

12. **Login recovery, global accounts, user acceptance and social providers**
    1. **12.1 — Server credential and registration lifecycle.** Reproduce the
       reported short-lived sign-in with a real issuer across access-token
       expiry. Reconcile status with refresh capability, serialize refresh,
       confirm registration recovers, and distinguish denial from temporary
       outage. Preserve the historical ten-minute revocation bound. Finish
       real Authentik/bridge expiry and restart evidence plus production UI
       Detox/XCTest checks, then hand the server update to the owner to verify
       registration and renewal before resuming 12.3.
    2. **12.3 — Mobile global and bridge-specific accounts.** Add persisted
       default login settings and issuer-based account operations. Integrate
       the top-right account menu, targeted bridge-row login and Sessions
       recovery, remove Connections header login, and verify isolation across
       settings/bridge changes. Resume after the owner verifies 12.1. Complete
       real-flow, Detox and XCTest verification and hand 12.3 to the owner to
       verify before starting 12.2.
       Desktop retains its current server-owned account boundary.
    3. **12.1a — Server renewal, reconnect and logging.** Reproduce the long-running and shared-credential paths,
       implement the recovery behavior above, then complete the automated and
       owner checkpoints below before proceeding to Desktop.
    4. **12.2 — Sessions login and standard notification.** Complete one
       server-owned browser authorization attempt through Desktop's native
       loopback listener and system browser, reusing the Codex/Anthropic
       machinery with application scope. Add the login action to the Desktop
       header's default list. Publish the standard application banner with an
       `invoke_ui_element` button, update it during login and resolve it on success.
       Preserve native window
       cancellation and receiver cleanup, navigation/focus survival, and
       protection from late or mismatched callbacks. Retain terminal device login.
       Exercise the pinned button and notification as the two login entry points in
       automated end-to-end tests, including Detox and XCTest, then obtain
       owner verification before continuing to 12.4.
       Approved follow-on order:
       - **12.2a** Implement and verify fresh sign-in, recovery and account
         switching. Pause for owner verification on Desktop and phone.
       - **12.2b** Integrate the two mobile card actions and Sessions login.
         Verify both bars, independent pins and action targets. Pause for the
         owner's phone check before 12.4.
       - **12.2a refinement** Apply the approved conditional confirmation
         flow, run automated checks, verify the reusable deployment command
         and update hosted Authentik. Verify the
         updated client behavior with the owner before 12.4.
    5. **12.4 — Local-account product checkpoint.** Once automated coverage
       passes, use [Build and test Desktop](#build-and-test-desktop) and the
       physical-mobile flow to accept expiry recovery, session-list sign-in,
       notification follow-up, and account UI/profile isolation. Preserve
       the already accepted phone connection result. The owner must resolve
       the Apple team agreement before a signed/notarized Desktop acceptance
       bundle can be produced; do not change signing keys to work around it.
    6. **12.5 — Email, linking, enrollment and provider activation.**
       In the managed portal deployment, remove visible usernames and verify
       email uniqueness and recovery first. Then apply the approved linking
       policy, integrate invitation and request flows, and verify both source
       configurations together in isolation. Keep local password access.
       Roll out to the live issuer only after the operational checkpoint.
       The owner can
       [prepare Apple and Google registrations](#prepare-apple-and-google-sign-in)
       alongside development. After local-account acceptance, approve the
       callbacks/activation and supply credentials privately. Enable both
       hosted sources together.
    7. **12.6 — Social-login product checkpoint.** Use a single managed
       email and password form alongside both providers. Preserve MFA and the
       recovery flow. Verify combined sign-in and first-link proof locally
       before deploying the identity profile. Use the existing iOS
       system browser session and hosted Authentik chooser (Option A). On the
       signed build complete both Apple and Google sign-in, verify the expected
       account's servers and check group-gated access. Native sign-in (Option C)
       is a later delivery in
       `tasks/20260821-modular-bridge-access-platform/179-native-ios-bridge-sign-in.md`.
       Physical Android acceptance is tracked in task 178.
       **12.6a — Common login.** Extend the managed identification stage and
       check both identifiers together, rejecting ambiguous identities. After
       password and MFA, collect a missing ordinary mailbox and prove control
       before saving it. Retain the separate superuser recovery path.

       **12.6b — Invitation delivery.** Let the restricted portal choose one
       target, issue a private link and open the detail page. Keep delivery
       separate. Authentik owns the fixed target, expiry, uniqueness, one-use
       redemption, mailbox proof and activation. Keep invite URLs out of lists,
       logs and navigation. Exercise browser, captured mail, provider and SDK
       flows using disposable services before coordinated deployment.

       **12.6c — Registration recovery.** Keep interrupted enrollment in its
       own flow. Offer resend or restart and restore the method chooser when
       appropriate. Include the local recovery change in the next deployment.

       **12.6d — Switch accounts.** Resolve the provider subject before
       deciding whether a browser account conflict matters. Recheck the
       association and eligibility under lock. A different browser session
       cannot authorize a new link. Preserve confirmation on browser reuse.

       **12.6e — Return to the initiating client.** Keep one managed sign-in
       flow. Bind the authorization request to the browser attempt, validate
       client and registered callback before returning code or error with
       state, and stay on Authentik for correctable input or unsafe targets.
       Validate the callback before classifying errors. Close native windows,
       offer actionable app feedback and readable terminal errors. The portal
       handles its own unsuccessful callback at home. No callback when an
       upstream browser is abandoned requires local cancellation or timeout.

       **12.6f — Saved servers.** Associate a connection with the authenticated
       issuer and account. Handle older records using bridge verification.
       Suspend conflicting connection and background reads without deleting
       the pairing or invalidating a valid login. Offer Switch account using
       normal notifications and retry on an account change. The bridge remains
       authoritative for access.

       **12.6g — Joint acceptance.** Run the regression below across issuer,
       clients and transport. Prepare the coordinated update, obtain explicit
       deployment confirmation, then check hosted callbacks and obtain physical
       iOS acceptance before release review. Preserve Android delegation.

    8. **12.7 — Release evidence and invitations.** Resume the deferred
       automated account-disablement check, demonstrate isolated backup restore,
       and review isolation, redaction, support/recovery and actual per-method
       deployment results before owner release approval. Task 177 owns hosted
       administration, invitation UX and mail. Push remains in task 176.

       **Registration follow-up — Approved December 29, 2026.** For password
       registration, collect display name on its own page after email verification
       and the method choice, before credentials. The last page contains only the
       read-only verified email or assigned username (`autocomplete="username"`),
       Password and Confirm password (`new-password`). Use an email input for
       verified email and a text input for an assigned username. Retain the
       validated display name in the enrollment session until final activation;
       derive identity from the verified reservation, never from the hint field.
       Keep password assignment and account activation in the existing final
       transaction. Password fallback after provider cancellation uses the same
       two-page path. Preserve the existing social enrollment form.

       Extend the existing disposable Authentik integration suite to prove this
       page transition, preserved display name and credentials form for email
       invitations, username invitations and open registration. Exercise password
       mismatch/retry, interrupted enrollment and provider-to-password recovery
       through its existing cases. Use the existing social-enabled/disabled runs
       rather than separate test projects for each assertion. No repeat AWS
       deployment matrix, application rebuild or local Safari comparison is
       needed for this identity-profile change.

       Reconcile with current main and develop while preserving unrelated edits.
       Commit the scoped correction and merge it into both branches through local
       worktrees. Do not promote develop's unrelated pending features as part of
       this fix. Push and verify CI. Review the current release guidance before
       deployment; this is a hosted identity-profile update, without packaged
       product version changes or publication. Prepare a database backup, show
       the exact activation command, and obtain the required live-change
       confirmation. Apply the reviewed profile and check hosted flows and
       service health. The owner's final checkpoint is Safari and Chrome on
       iPhone: save and reuse credentials with the right identifier and retain
       the entered display name. Then reconcile evidence and finish release
       sign-off. Existing personal workspace restarts are outside the rollout.

Stage C remediation and the isolated rerun proceed alongside Stage E. See
[December 14 run handoff](#stage-c-rerun--december-14-2026). Production changes
remain separately gated.

##### Build and test Desktop

From the repository root, build a signed, notarized review DMG:

```bash
npm run desktop:macos:build
```

If the CocoaPods dependencies need refreshing, run `npm run desktop:pod-install` first. The build prints the exact `open` command for the DMG. Quit the old app, install the new one from the DMG, and launch it. The build uses the current working tree and leaves publication as a separate step. [macOS release guide](../../desktop/crystal-lattice-control-desktop-rn/docs/development/macos-release.md)

Test these interactions:

1. Start a **logged-out local Crystal server** with `application.bridge_url` set to `wss://bridgedemo.crystallattice.dev/ws/websocket`. Start it with `crystal-lattice --server --console --enable-bridge` and connect Desktop to it directly.
2. In the **Sessions actions** menu, choose **Log in to bridge**. Use the system browser and return through the Desktop callback. The terminal device-code flow is separate. Complete sign-in with your regular account.
3. Back in Desktop, verify **Bridge login status** reports success. On your phone, verify the newly signed-in server appears under the same account and opens a session without a pairing prompt.
4. In Desktop, choose **Log out of bridge**, confirm the logged-out status and check that the server disappears from the phone’s bridge list. Sign in again from Desktop and confirm it returns.

##### Prepare Apple and Google sign-in

Authentik receives the provider callbacks for all Crystal Lattice clients.
Register the web login once per provider. Keep the final slash in each URL.
The phone and Desktop callbacks are handled separately by Authentik.

**Apple — register the web login and signing key**

1. In [Apple Developer](https://developer.apple.com/account/) select the team
   that owns the app. Open **Certificates, Identifiers & Profiles → Identifiers**.
   With **App IDs** selected, open `com.dynamicprogrammingsolutions.crystallatticecontrolrn`.
   Enable **Sign in with Apple → Configure** (or **Edit**), choose **Enable as
   a primary App ID**, save the dialog and save the App ID. If this is already
   the primary App ID, keep it. The **Server-to-Server Notification Endpoint**
   is for account changes. Enter the OAuth return URL under **Services IDs**
   in step 4. If that URL was entered in the notification field by mistake,
   remove only that value and save both the dialog and the App ID.
2. In **Identifiers** change the top-right filter from **App IDs** to
   **Services IDs**. Open the existing entry for this login if present and
   skip to step 4. Its **Identifier** is the web client ID Authentik needs.
3. If missing, click **+ → Services IDs → Continue**. For **Description** use
   `Crystal Lattice Demo Login`. For **Identifier** choose a unique value such
   as `dev.crystallattice.authdemo`. Click **Continue → Register**. Return to
   **Identifiers → Services IDs** and click the entry you just created.
4. Check **Sign in with Apple** and click **Configure** (or **Edit**). In
   **Web Authentication Configuration** select the following values. If an
   entry already has other websites, preserve those values.

   | Apple field | Demo value |
   |---|---|
   | Primary App ID | The entry ending in `com.dynamicprogrammingsolutions.crystallatticecontrolrn` |
   | Domains and Subdomains | `authdemo.crystallattice.dev` |
   | Return URLs | `https://authdemo.crystallattice.dev/source/oauth/callback/crystal-bridge-apple/` |

5. Click **Done → Continue → Save**. Reopen the Services ID, confirm the
   saved website and copy its **Identifier** as `BRIDGE_APPLE_SERVICES_ID`.
6. In **Certificates, Identifiers & Profiles → Keys**, click **+**. Enter a
   **Key Name** such as `Crystal Lattice Demo Login`. Select **Sign in with
   Apple**, click **Configure**, choose the primary App ID from step 1 and
   click **Save → Continue**. Review and confirm the registration. Click
   **Download** and store the `.p8` file securely outside the checkout.
   Apple allows only one download. Click **Done**.

   If you already have a **Sign in with Apple** key for the same primary App ID
   and its matching `.p8` file, reuse them and go directly to step 7.

7. In **Keys**, select the key by name. Copy the **Key ID** shown below the
   name as `BRIDGE_APPLE_KEY_ID`. Provide the operator with the private path
   to the matching `.p8` file. Authentik uses the full file contents, including
   line breaks, as `BRIDGE_APPLE_PRIVATE_KEY`.
8. Return to **Account → Membership details**. Copy the ten-character **Team ID**
   as `BRIDGE_APPLE_TEAM_ID`. The iOS project uses `73Q43R2PD4`. Confirm it
   matches the team that owns the Services ID and key. Authentik generates the
   signed client secret from these four inputs.

Apple references cover [App ID settings](https://developer.apple.com/help/account/identifiers/enable-app-capabilities/),
[web registration](https://developer.apple.com/help/account/capabilities/configure-sign-in-with-apple-for-the-web/)
and [signing keys](https://developer.apple.com/help/account/capabilities/create-a-sign-in-with-apple-private-key/).

**Google — choose the project in the console or with `gcloud`.**

Use a project dedicated to the demo or an existing project intended for this
login. The Google account in the browser must have access to the chosen
project. Use either column for each applicable step. The example project ID is a
suggestion. Replace it with an available ID before creating a project.

| Step | [Google Cloud console](https://console.cloud.google.com/) | Configured `gcloud` on macOS |
|---|---|---|
| Identify the account | Click the top-right avatar. | `gcloud auth list --filter=status:ACTIVE --format='value(account)'` |
| Find the project | Open the top project selector and search by name or ID. | `gcloud config get-value project` shows the CLI default. `gcloud projects list --format='table(projectId,name)'` lists projects. |
| Create one only if needed | Project selector → **New project**. Name it `Crystal Lattice Demo`, choose the organization/location if required, review the project ID and click **Create**. | Choose a globally unique ID, for example `PROJECT_ID=crystal-lattice-demo-123456`, then run `gcloud projects create "$PROJECT_ID" --name="Crystal Lattice Demo"`. Add `--organization=ID` or `--folder=ID` if required. |
| Open the chosen project | Select the project and go to **Google Auth Platform → Branding**. | Set `PROJECT_ID` to the actual project ID. Run `gcloud projects describe "$PROJECT_ID" --format='table(projectId,name,projectNumber)'`, then `open "https://console.cloud.google.com/auth/branding?project=$PROJECT_ID"`. This leaves the CLI default unchanged. |

**Google — finish in Google Auth Platform.** The console is required for
standard web OAuth client configuration. `gcloud iam oauth-clients` manages
workforce federation. The `gcloud iap oauth-clients` commands used a retired
IAP API. Neither retrieves this web client's ID and secret.

1. Open [Branding](https://console.cloud.google.com/auth/branding) and confirm
   the project selector. If prompted, click **Get started**. Enter
   `Crystal Lattice` for **App name**, select a monitored **User support email**
   and click **Next**. Choose **External** for invited users with personal
   Google accounts. Click **Next**, enter a developer contact email and click
   **Next**. Review the policy, accept if appropriate, then **Continue → Create**.
   If already configured, review **Branding** and **Audience** instead. A
   **Personal** project is limited to its creator and cannot switch to External.
2. Under **Branding → Authorized domains**, click **Add domain**, enter
   `crystallattice.dev` and save. This covers `authdemo.crystallattice.dev`.
   If Google requests ownership verification, have a project owner verify the
   root domain in Google Search Console using the supplied DNS TXT record.
3. Open [Audience](https://console.cloud.google.com/auth/audience). For a new
   demo keep **External → Testing**. Under **Test users → Add users**, enter
   the testers' Google addresses and save if you want to maintain a test list.
   Google exempts basic identity-only requests from the test-user restriction.
   Authentik `bridge-users` membership controls bridge access.
4. In [Data Access](https://console.cloud.google.com/auth/scopes) keep only
   basic identity scopes for this login. The pinned Google source requests
   email and profile. If entering scopes, use **Add or remove scopes**, select
   `userinfo.email` and `userinfo.profile` (also `openid` for OIDC if needed),
   then **Update → Save**. No Gmail or Drive permissions are needed.
5. In [Clients](https://console.cloud.google.com/auth/clients), open an existing
   dedicated **Web application** client or choose **Create client → Web application**.
   Use `Crystal Lattice Demo Authentik` as the display name. Leave **Authorized
   JavaScript origins** empty for this server-side flow. Leave **Use this client
   for an AI-powered agent** unchecked. This client signs in a person.
6. Under **Authorized redirect URIs → Add URI**, paste the following value.
   Keep any other required URIs when editing an existing client.

   ```text
   https://authdemo.crystallattice.dev/source/oauth/callback/crystal-bridge-google/
   ```

7. Click **Create** (or **Save** for an existing client). For a new client,
   **download the JSON immediately** or save the full client ID and secret
   privately before closing the dialog. The JSON fields `web.client_id` and
   `web.client_secret` supply `BRIDGE_GOOGLE_CLIENT_ID` and
   `BRIDGE_GOOGLE_CLIENT_SECRET`. The project ID and project number are
   separate identifiers. If the secret is masked and no saved copy exists,
   open **Clients → your client → Add secret** and save the new secret now.
   Keep any in-use secret enabled until its replacement works.

**Optional recovery of a previously stored Google JSON file.** This applies
only if someone explicitly stored the complete web-client JSON in Secret
Manager. Google does not place the OAuth download there automatically.

- Console — **Security → Secret Manager → your secret → Versions**. Select the
  intended version's **Actions → View secret value** and save the JSON privately.
- CLI — substitute the actual secret name and version below. The command
  writes to a new private directory without printing the secret.

```bash
private_dir=$(mktemp -d) &&
  gcloud secrets versions access VERSION --project="$PROJECT_ID" \
    --secret=SECRET_NAME --out-file="$private_dir/google-web-client.json"
```

Google references cover [project commands](https://docs.cloud.google.com/sdk/gcloud/reference/projects/create),
[console-only registration](https://developers.google.com/identity/protocols/oauth2/resources/best-practices#manual-creation-and-configuration-of-oauth-clients),
[audience](https://support.google.com/cloud/answer/15549945?hl=en),
[client secrets](https://support.google.com/cloud/answer/15549257?hl=en)
and [stored secret access](https://docs.cloud.google.com/secret-manager/docs/access-secret-version).

**Handoff for step 12.5.** Provide the Services ID, Team ID, Key ID and private
paths to the Apple key and Google web-client JSON. If the Google values were
saved separately, provide their private storage location instead. Keep
both files out of Git, chat and logs. Registration leaves both providers
inactive until the operator
[configures the Authentik sources](../../bridge-elixir/docs/authentik-deployment.md#social-login)
and approves activation. Confirm both real sign-ins on iOS in step 12.6.

##### Step 12.7 human acceptance

Use the updated hosted services and the existing signed iPhone app. Keep the
administrator signed in in a separate browser. Use a fresh private session
for each recipient, and open the verification link in that same session.
Use two disposable addresses that can receive mail. Aliases work if they
reach your inbox and each has a different address in Authentik.

**Reuse a test address only if needed**

- **Unused invitation.** On the bridge website, open **Administration →
  Invitations**, open the invitation and choose **Revoke** before creating a
  new one. To keep the same link, use **Copy link** or **Send email** instead.
- **Interrupted before email verification.** If the invitation has already
  been consumed, create a replacement for the same address or assigned
  username. Use the newest link. Leave the unverified reservation in place.
- **Enrolled tester.** **Disable bridge access** leaves the account and its
  address in use. Prefer a new address. To start over with the same address,
  sign the disposable tester out and stop any server using it. In Authentik
  open `/if/admin/` on the issuer as an administrator. Under **Directory →
  Users**, search for the full email and verify the external account under
  `users/bridge`. Select only that test account, choose **Delete** at the top
  right, review the affected objects and confirm **Delete**. This permanently
  removes the identity. Never delete an operator, a service account or a
  real user's account for this test. Re-enrollment creates a new identity.
  Sign in again on each client and register the server under that account.

**Email and username invitations**

1. Go to **Administration → Invitations → Invite user**. Choose **Email**,
   enter the first address and select **Create invitation**. Confirm that the
   link is available and no invitation email has been sent yet.
2. Select **Copy link**, then **Send email**. Compare the destination of the
   emailed button with the copied URL privately. Open one of them, select
   **Continue**, verify the fixed address, choose a password and enter a
   display name. Expect the welcome instructions and immediate bridge access.
   Reopening the link in a fresh private session must not enroll a second user.
3. Choose **Invite user → Username** with an unused username. Create and copy
   the invitation. There should be no send action. Open the link as the second
   tester. Confirm the username is assigned, supply the second address and
   verify it. Finish enrollment and sign in with the assigned username.
4. Check that both testers have access under **Users** and can reach their
   account pages without an approval request or an Authentik admin screen.

**Physical iPhone**

Use the existing signed app and the same trusted Wi-Fi as the Mac. The
operator prepared a temporary pairing-required bridge and a disposable
account. Keep Docker running. From the sign-in worktree root on the Mac,
open the prepared test folder in a terminal and reveal its public certificate.

```bash
cd .crystal/release-175/iphone
open -R BridgeTest.cer
```

AirDrop only `BridgeTest.cer` to the phone. Install the downloaded profile in
Settings, then open **General → About → Certificate Trust Settings** and enable
trust for **Crystal Lattice iPhone test Dec 27**. This certificate expires
December 30, 2026 at 14:55 UTC. Prepare a fresh fixture if the certificate
has expired or the Mac has changed addresses. Do not ignore TLS warnings.

In the same terminal, copy the temporary password and start the test server.

```bash
pbcopy < password
./server
```

1. Wait for **Registered server with bridge**. On the iPhone, allow local
   network access and select **New connection → Automatic Discovery →
   BridgeTest**. Open the session list and return to Home.
2. Select **New connection → Bridge Service → Add New Bridge**. Enter the
   temporary HTTPS bridge address supplied by the operator. Choose **Log in**
   for that bridge and enter `pair-test` with the copied password. Leave the
   global account settings alone. Select **Connect to Bridge** if needed.
3. Select **BridgeTest**. Enter the six digits printed on the Mac and open a
   session. Disconnect, then reopen the saved **bridge** connection. Expect
   no second code. The connection from Automatic Discovery is separate.
4. Stop the test server with **Ctrl+C**. Remove the temporary certificate
   profile under **Settings → General → VPN & Device Management** and clear
   the clipboard with `pbcopy </dev/null`. The operator can remove the
   isolated project after acceptance.

Report email invitation, username invitation, Bonjour and bridge pairing with
saved reconnect. Keep links, passwords, codes and raw logs private.

### Testing strategy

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
- **Native UI:** iOS and Android (physical acceptance in 178) global login before connection, callback or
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
- **Ireland isolation and retirement:** verify independent demo names, ports,
  volumes, secrets, certificates and routes. Compare unrelated service state
  before and after the approved legacy retirement. Use the recorded Stage D
  preflight and retirement evidence for the scope of each check.
- **Ireland external authenticated E2E:** run the production SDK/Python path
  against the demo WSS/HTTPS host with two Authentik users, owned-server
  positive access, wrong-account negative access, pairing disabled and
  required, restart, token expiry, disablement, and log redaction.
- **Compatibility regression:** local-open plus pairing required;
  static-server-token plus pairing required; existing saved pairings;
  WebSocket/HTTP/hybrid explicit modes; direct/Bonjour connections; backend
  `Authorization` forwarding; bridge-disabled startup.

### Implementation decisions and open questions

- **12.1a (approved):** Use a short first retry and a 60-second ceiling for
  transient faults. Reserve immediate wake-up for a new credential. This keeps
  recovery responsive without requiring frequent requests during a long
  outage. Prefer fixing this server behavior ahead of the Desktop login UX.
- Requested scope refinement: global mobile login uses its own default,
  user-configurable Authentik/OIDC URL, a top-right account menu, and account
  state independent of different bridge profiles. This promotes the formerly
  deferred global URL choice into this milestone. Bridge descriptors remain
  authoritative for bridge-specific login.
- Proposed URL interpretation: store a full OIDC issuer, with the demo issuer
  as the default, and an advanced public client-ID override. Review this
  settings contract before implementation.
- Owner-resolved Desktop scope: retain connected-server login and add the
  notification now. Postpone the conventional Desktop account surface, placing
  its Accounts icon at bottom-left following VS Code when that direction is
  resumed. Keep the current mobile account/settings scope.
- Owner-selected Desktop login: reuse the Codex/Anthropic UI-owned loopback
  listener and system browser, forwarding the authorization result to the
  server for validation, token exchange and storage. The Desktop action is
  pinned by default, respecting explicit user pin choices. Mobile keeps its
  native PKCE callback; terminal device authorization remains supported.
- Proposed application-scope extension: reuse the shared browser-auth
  controller/native adapter with an application-level declaration and callback
  binding through existing application action HTTP APIs. Bridge login must
  work without a chat session. Preserve session-scoped provider declarations
  and callbacks, and route notification invocation to the same native flow.
- Notification integration: use the existing server application notification
  API and display contracts; add the minimum client-owned dispatch for mobile
  login before a backend exists. Explicitly document any shared ownership
  contract extension before implementing it.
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
- Approved documentation choice: the owner requested the single-server EC2
  installation as the primary deployment option, with a complete guide like
  the earlier manual. Present it as the recommended personal/friends setup,
  not as optional. Retain the separate-server guide and existing deployment
  interfaces as alternatives; this changes documentation priority, not the
  owner's running infrastructure.
- Approved: active server discovery is account-filtered; offline inventory and
  durable claims are deferred.
- Decision: mobile uses the Authentik-hosted provider chooser.
- Decision: the initial revocation bound is the configurable access-token
  lifetime, defaulting to ten minutes.
- Confirmed: use both `crystallattice.dev` demo names on the existing Ireland EC2 instance; all deployment methods require integration/E2E. Cleanup is test-only. Mobile uses browser Authorization Code + PKCE, not device polling.
- Resolved Stage D resource decision: do not resize the instance or plan a
  whole-host stop/start. The owner chooses adequate swap plus monitored
  deployment for this low-user-count service. Initial one-time proposal is
  4 GiB total swap, adding 2 GiB separately if the baseline is unchanged;
  preserve existing active swap and observe real performance before drawing
  conclusions about capacity. Additional swap was authorized as safe additive
  work and is executed incrementally, not gated on whole-batch review.
- Resolved Stage D URL decision: retire the old hostname without an alias.
  Change the mobile first-party default to the new bridge and document manual
  saved/server-URL updates. Do not silently migrate account credentials or
  preserve obsolete anonymous authorization.
- Resolved Stage D tooling scope: generalize only file sync and Docker Compose
  redeployment. One-time Nginx/DNS/TLS/swap setup and manual rollback in a
  private runbook are acceptable. Drop the proposed generic root/DNS/TLS
  framework and deployment command suite.

- Approved 12.2a decision: if the active browser belongs to a
  different account during recovery, require explicit account confirmation
  before attaching the server or phone profile to the new account. Use the
  issuer and subject for this check where prior identity is known.

### Documentation

- For 12.2a/b, update the bridge authentication and frontend specs,
  terminal, Desktop and mobile account guides, mobile Connections action guidance,
  and the fixture instructions alongside the verified behavior.

- **12.1a:** Update the bridge-auth plugin README, the server's bridge
  troubleshooting instructions and the bridge account authentication
  specification with the verified retry rules, recognizable messages and
  sign-in command. Describe how to recover when the CLI and running server
  share a credential store.
- Keep public discovery, credential transport, matching subjects, pairing and
  expiry in [bridge connectivity](../../docs/development/specifications/bridge-connectivity/index.md). Maintain profile selection,
  callbacks, issuer behavior and renewal in [account authentication](../../docs/development/specifications/bridge-account-authentication/index.md).
  BRG-024A and BRG-024B together preserve the original BRG-024 outcome.
- Update bridge user/developer documentation for profiles, public descriptor,
  issuer/JWKS behavior, headers/join payloads, redaction, TLS, Authentik
  composition, invitations, recovery, and troubleshooting.
- Update the root README and EC2/Fargate deployment guides so a fresh user can
  select an authentication profile, generate/protect required tokens, build,
  deploy, read outputs, run the documented smoke/E2E, estimate resources, and
  clean up without hidden local state.
- Use step 9.2's owner walkthrough to improve the maintained standalone EC2
  manual and deployment commands. Keep repeated configuration and lengthy
  environment-variable setup to the minimum needed, make prerequisites
  explicit, and record owner acceptance after any required usability fixes.
- Maintain `bridge-elixir/docs/ec2-single-host.md` as the primary installation
  guide, `bridge-elixir/docs/ec2-bridge-with-user-login.md` as the separate-server
  alternative, and `bridge-elixir/docs/authentik-users.md` as the first-user, invitation,
  optional registration and access-approval guide. Link them from the package
  docs and deployment guides; keep the hosted acceptance status explicit.
- Keep Authentik setup in `bridge-elixir/docs/authentik-deployment.md`, with
  the deployment-directory README linking to it. Expose the deployment and
  user-management guides in the documentation site's Bridge navigation.
- Add automated documentation/command checks that keep the root README,
  EC2/Fargate READMEs, scripts, parameters, outputs, and package scripts
  synchronized.
- Update the Authentik deployment guide with the two-host reverse-proxy model,
  invitation/local-user first acceptance, deferred social-source activation,
  backup/restore, token lifetime, and external verification commands.
- Keep concrete target identity, directories, secret files, DNS zone identifiers
  and SSM payloads in private operator settings/runbooks. Update the existing
  remote-Docker guide/README for the small sync/Compose command, private state
  protection and one-time host prerequisites. Link existing Authentik/TLS/user
  setup guidance instead of creating a general infrastructure tool. Document
  hostname retirement, first-party defaults, swap/performance observation and
  manual backup/rollback. Keep concrete one-time server values private and
  retain CloudFormation as the primary new-server deployment path.
- Maintain topology, recovery, deployment tests and evidence with the
  [bridge deployment package](../../bridge-elixir/docs/development/specifications/bridge-deployment/index.md). Generic Docker hosts do not require
  CloudFormation outputs. The hosted administration portal belongs to
  `tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md`.
- Update frontend SDK documentation for auth providers, descriptor parsing,
  secure credential injection, pairing negotiation, and migration.
- Update terminal/server documentation for bridge URL discovery, login,
  status, logout, credential ownership, desktop delegation, and headless use.
- Update mobile user/developer documentation for the configurable login URL,
  global account menu, per-bridge Sessions/connection-row login, distinct account
  state, notification recovery and secure storage. Update Desktop/server docs
  for managed login completion and expiry/refresh recovery. Keep Apple/Google,
  additional bridges and pairing guidance aligned with verified behavior.
- Update the account authentication requirements and verification strategy
  for these account boundaries and recovery flows.
  Extend the existing browser-auth UI/controller specification and SDK/plugin
  authoring guidance for application scope, callback binding and notification
  invocation. Update the Desktop browser-auth guide
  for server bridge login; describe token exchange/storage as server-owned.
  Review the existing notification and action-display specifications for local
  pre-connection display ownership. Extend them only for a necessary portable
  contract; retain the existing record and follow-up formats.
- Keep target-only user text visibly marked `Not implemented` until verified;
  remove the marker only with implementation evidence.

Document account switching, callback outcomes and saved connection recovery
in the owning client and authentication guides and specifications.

### Task checklist

Stage and step numbers refer to the [Implementation order](#implementation-order).
Owner approval items record permission for a named action. Human and automated
checks record observed results at their respective boundaries. The checkpoints
in the implementation order govern any new actions outside the recorded scope.

#### Stage A — Contract and shared implementation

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

#### Stage B — Client login and deployment readiness

- [x] **Step 6:** Add desktop-triggered server login without desktop refresh-token
  persistence.
- [x] **Step 7:** Add global mobile login, default/additional bridge accounts, secure
  device-flow storage, and pairing-aware connection UX.
- [x] **Step 7:** Implement global mobile bridge PKCE callback follow-up locally.
- [x] **Step 7:** Verify real local Authentik callback login. The LAN and public-domain human tests are tracked separately.
- [x] **Human test · after step 7, physical iPhone on local Wi-Fi:** Complete global login against the LAN Authentik/bridge, return to the signed app, and open an owned server session without a pairing code. Retest on the public domains in step 12.
- [x] **Step 8:** Harden and test the EC2/Fargate CloudFormation authentication/profile
  parameters, fresh-user smoke path, secret boundary, and deployment docs.

#### Stage C — Deployment acceptance

- [x] **Owner approval · step 9.1, static-token run:** Proceed with the named
  `cl175-ec2-r1` deployment, controlled reboot and recorded test-only cleanup.
- [x] **Owner approval · step 9.1, hosted OIDC E2E:** Owner authorized the
  automated test on real AWS resources without further authorization for its
  isolated provisioning, controlled restart and test-owned cleanup lifecycle.
- [x] **Step 9.1 · harness investigation:** Inspect existing AWS bridge/cloud,
  hosted-auth, account-helper and real-CLI tests; identify fresh-build,
  browser-login, persisted-credential and full-cleanup gaps.
- [x] **Step 9.1 · automated hosted AWS suite:** Add the fresh Authentik/bridge
  fixture, real browser/CLI login and production SDK account-isolation checks.
- [x] **Step 9.1 · hosted AWS evidence:** Run the full suite against fresh
  resources, resolve failures and verify restart plus complete test cleanup.
- [x] **Step 9.1:** Complete standalone EC2 automated static-token and hosted
  OIDC acceptance, then clean up its test-only resources under approval.
- [x] **Step 9.1 · static-token live test:** Fresh AWS build/up, public
  registration/pairing/proxy, missing/wrong-token rejection, controlled EC2
  reboot, all four external-compatible SDK cases, and secret-output checks.
- [x] **Step 9.1 · static-token cleanup evidence:** Verify all named stacks,
  runtime and build resources, secrets and source bucket are removed.
- [x] **Step 9.1 · hosted-test preparation:** Add the candidate Authentik
  CloudFormation host and gated real-provider SDK acceptance. Validate
  invitation, direct creation, PKCE grants, refresh and account isolation on
  the LAN. The subsequent fresh AWS run is recorded under hosted AWS evidence.
- [x] **Step 9.1a · baseline commit:** Preserve current two-host work as
  `03a580c6` (`Verify hosted bridge login`), excluding unrelated changes.
- [x] **Step 9.1a · implementation:** Add the single-host entry point,
  templates and installation guide with configurable instance size.
- [x] **Step 9.1a · live acceptance:** Run the real AWS/browser/CLI/SDK test on
  one 2 GiB instance, record memory and reboot evidence, verify full cleanup.
- [x] **Step 9.2 · manual preparation:** Draft the fresh-deployment walkthrough,
  saved OIDC configuration example and first-user/invitation/registration/
  approval guide. Hosted acceptance remains a prerequisite to the human test.
- [x] **Human test · step 9.2, standalone EC2 deployment from the manual:**
  Owner starts undeployed with fresh deployment state, follows the documented
  authentication/deployment/connection/cleanup flow, and identifies setup friction.
- [x] **Decision · step 9.2, proxy fix verification:** Owner chose a clean
  Authentik reinstall from committed fixed sources instead of an in-place
  repair. No live repair was applied.
- [x] **Human test · step 9.2, clean reinstall after proxy fix:** Owner recreates
  Authentik, uses the newly printed issuer/password and verifies administrator
  login before continuing the deployment walkthrough.
- [x] **Human test · step 9.2, manual login:** Owner confirmed the login test
  succeeded after the `Crystal Bridge users` policy-denial discussion.
  The account and client used were not specified.
- [x] **Step 9.2 · usability fixes and human acceptance:** Owner explicitly
  accepts/checks 9.2 in the December 3 request. The revised guide and prior
  checks are recorded under [Requirement verification](#requirement-verification).
- [x] **Owner approval · steps 9.3–9.6, December 4 run:** Launch the prepared
  [deployment matrix runner](#stage-c-deployment-matrix-run--december-4-2026)
  with its isolated provisioning, restart, and test-only cleanup.
- [x] **Step 9.3–9.6 · December 14 remediation:** Owner requested the remaining
  fixes and background verification. Reproduce the build and discovery issues,
  validate the changes locally and start the [rerun](#stage-c-rerun--december-14-2026).
- [x] **Automated test · step 9.3:** Combined EC2 accepted through its public
  bridge and orchestrator endpoints. See the [run handoff](#background-run-handoff).
- [x] **Automated test · step 9.4, generated:** Public login, proxy and
  stop/start passed with a new VPC and Cloud Map namespace.
- [x] **Automated test · step 9.4, custom:** Dedicated retry passed public
  login, proxy and stop/start on the revised template. AWS cleanup verified.
- [x] **Automated test · step 9.5:** Both December runs passed all applicable
  public-task Fargate cases. The December 14 AWS cleanup was verified.
- [x] **Automated test · step 9.6, local:** Single-node, cluster and Authentik
  Compose passed with cleanup.
- [x] **Automated test · step 9.6, remote:** Isolated SSH/Compose, repeat
  deployment, issuer update, login, proxy and restart passed on December 20.
- [x] **Step 9:** Reviewed per-row outcomes, restart coverage and resource
  cleanup. See [December 20 evidence](#deployment-matrix-closeout).

#### Stage D — Simple remote Compose deployment

- [x] **Owner approval · steps 10/11:** Owner authorizes Stage D next while
  leaving 9.3–9.6 pending; general step authorization need not be requested again.
- [x] **Owner approval · step 11, retirement scope:** Owner authorizes removal
  of the existing bridge; exact destructive commands remain a separate check.
- [x] **Step 10.1 · inspection:** Complete read-only SSH/AWS/SSM, DNS, Nginx,
  certificates, Docker/ports, capacity and old bridge baseline inspection.
- [x] **Owner decision · step 10, resources:** Keep existing instance capacity;
  ensure enough swap and monitor actual deployment/use. No RAM increase.
- [x] **Owner decision · step 10, hostname:** Retire the old hostname; no alias.
- [x] **Owner decision · step 10, script scope:** Generalize only file sync
  and Docker Compose redeployment; one-time edge/host setup is acceptable.
- [x] **Owner plan checkpoint · step 10:** Owner explicitly approved the
  narrowed plan and instructed execution.
- [x] **Step 10.2:** Implement the small parameterized sync/Compose command,
  protect private state and replace hardcoded `deploy:bridge`.
- [x] **Step 10.3:** Prepare the one-time private swap/DNS/Nginx/TLS/application
  setup, renewal, backups and manual rollback commands.
- [x] **Step 10.4:** Complete focused script/Compose/config checks and prepare
  the real hosted acceptance path and exact operational change set.
- [x] **Step 10:** Complete narrowed deployment preparation.
- [x] **Owner execution policy · step 11:** Safe/additive operations are
  authorized incrementally; no whole-batch review. Check results before moving on.
- [x] **Step 11.1:** Verify/ensure active persistent swap and disk headroom;
  capture performance baseline and begin monitoring without resizing.
- [x] **Step 11.2 · additive DNS:** CREATE the two new A records only;
  the change reached INSYNC.
- [x] **Step 11.2 · source/config/build:** Upload committed source and private
  configuration into the new project; validate real Compose and build its image.
- [x] **Step 11.2 · identity startup:** New PostgreSQL/server/worker are healthy;
  local issuer/application/group/invitation readiness passed before the Nginx
  checkpoint.
- [x] **Owner approval · step 11.2, root Nginx:** Confirm the named HTTP/TLS
  site and renewal changes shown inline before installation.
- [x] **Step 11.2:** Complete one-time setup and deploy via sync/Compose;
  verify a routine redeploy preserves identity/database/private state.
- [x] **Step 11.3:** Pass real public browser/CLI/SDK/restart checks and
  record performance through the post-deploy observation window.
- [x] **Owner approval · step 11.4, retirement:** Confirm the named legacy
  stop/site-disable/renewal and DNS removal commands after public acceptance.
  See the [retirement evidence](#stage-d-verified-handoff--december-4-2026).
- [x] **Step 11.4:** Retire the old bridge/hostname, update first-party defaults
  and verify the new URL with no compatibility alias.
- [x] **Step 11.5 · recovery/renewal checks:** Protected server and off-host
  backups, database archive parse, redaction, fixture cleanup and renewal
  configuration are verified. No full restore/native acceptance is claimed.
- [x] **Step 11.5:** Verify protected recovery inputs and hand off Stage E.
- [x] **Step 11:** Complete monitored deployment and public-domain verification.

#### Stage E — User acceptance and invited release

- [x] **Step 12 · acceptance preparation:** One single-use, 24-hour owner
  enrollment invitation and migration instructions handed off. See the
  [handoff evidence](#stage-d-verified-handoff--december-4-2026).
- [x] **Human test · step 12, terminal:** Use an invited local Authentik account to log in from a server configured only with the demo bridge URL; confirm it registers.
- [x] **Owner plan approval · steps 12.1 → 12.3 → 12.2:** Execute one step
  at a time, each with automated E2E including Detox and XCTest. Approved
  December 5, 2026; the broader Desktop Accounts surface remains postponed.
- [x] **Step 12.1 · server session lifecycle:** Diagnose short-lived sign-in,
  refresh status/credentials, and retain or recover registration across expiry.
- [x] **Automated gate · step 12.1:** Real issuer/bridge token expiry, refresh,
  restart and transient recovery, plus Detox and XCTest against production UI.
- [x] **Owner verification · step 12.1:** On December 7 the owner confirmed
  server login and opening a session on the phone through the demo bridge
  after signing in on the phone. The running Python server renewed its
  credential past its original expiry.
- [x] **Step 12.3 · account settings and profile isolation:** Implement the
  configurable global login profile and separate per-bridge account state.
- [x] **Step 12.3 · mobile UI:** Add the common top-right account menu,
  bridge-row and Sessions login, and remove Connections header login actions.
- [x] **Automated gate · step 12.3:** Real issuer/profile isolation, production
  global/settings/bridge UI, Detox and XCTest.
- [x] **Owner verification · step 12.3:** Owner confirmed the mobile build
  works on December 7. See the [handoff](#step-123-mobile-account-handoff).
- [x] **Owner plan approval · step 12.1a:** On December 7 the owner approved
  the server recovery plan and its position before 12.2.
- [x] **Step 12.1a:** Reproduce loss and implement safe refresh, bounded
  reconnects, and actionable terminal and log messages.
- [x] **Automated gate · step 12.1a:** Verified renewal, grant rejection,
  outage backoff, request counts, CLI sign-in recovery and relay use. The
  12.1 iOS Detox and macOS XCTest regressions passed. See the
  [server recovery handoff](#step-121a-server-renewal-and-recovery).
- [x] **Owner verification · step 12.1a:** On December 10 the owner confirmed
  the corrected Desktop-initiated login worked on retest. See the
  [reported issue, fix and verification](#desktop-initiated-recovery-reported-at-the-121a-checkpoint).
- [x] **Step 12.2 · Sessions action and notification:** Complete login through
  either entry point using Desktop's native listener/system browser, server
  callback validation and exchange, and the application banner's
  `invoke_ui_element` follow-up. Include the
  login action in the Sessions header's default pins.
- [x] **Step 12.2 · application scope:** Reuse the shared browser
  orchestration without requiring a session.
- [x] **Automated gate · step 12.2:** Real native listener/browser/server
  callback flow, notification follow-up and default pin; Detox and XCTest.
  See the [12.2 implementation and verification](#step-122-desktop-browser-login-and-notification).
- [x] **Owner verification · step 12.2:** The owner reports the pinned Desktop
  login and notification flow work; the accepted 12.2a/b refinements are next.
- [x] **Owner approval · 12.2a/b:** Confirm the login and card-action
  adjustments, including recovery when the browser is signed in as someone else.
- [x] **Owner approval · 12.2a correction:** Move confirmation to Authentik
  and require it on every interactive login, including the same account.
- [x] **12.2a · implementation:** Configure always-required browser consent
  and remove the replaced app-side account-change prompt.
- [x] **12.2a · deployed flow:** Back up and update the existing Authentik
  provider/blueprint after local verification.
- [x] **Automated gate · 12.2a:** macOS XCTest and iOS XCTest/Detox passed
  against the real provider; browser/CLI, HTTP, component and type evidence
  is recorded below. Android physical/browser acceptance remains separately open.
- [x] **12.2a · branding:** Maintain and apply Crystal Lattice Authentik branding,
  verify public browser rendering and preserve a private rollback backup.
- [x] **Owner verification · 12.2a:** The owner accepted the browser
  confirmation. The review procedure covers repeat login as the same account
  and another account on Desktop and phone, waiting for browser approval and
  cancellation before completion. Individual manual cases were not itemized.
- [x] **12.2b · implementation:** Integrate connection card login/New session
  and Sessions login into their existing pinnable action bars.
- [x] **Automated gate · 12.2b:** Exercise real bars and menus, targeting,
  persisted pins and disconnected Sessions. See [12.2b evidence](#step-122b--connections-and-sessions-action-bar-correction).
- [x] **Owner verification · 12.2b:** On iOS, use **…** on the saved
  card and in Sessions to pin, unpin and invoke Log in and New session.
  Check the selected bridge account and session destination, then relaunch
  and confirm the two layouts are remembered independently.
- [x] **Owner approval · 12.2a refinement:** Confirm browser reuse only,
  simplify first-party account confirmation and retain device approval.
- [x] **12.2a refinement · implementation:** Update Authentik, clients and guides.
- [x] **Automated gate · 12.2a refinement:** Check fresh and reused sessions,
  device approval, safe fallback and iOS/macOS browser handoffs.
- [x] **12.2a refinement · reusable deployment:** Implement and exercise both
  npm targets and document the Authentik update before changing the host.
- [x] **Owner approval · hosted 12.2a refinement:** The owner confirmed the
  commit and `npm run deploy:authentik` for the two managed blueprints.
- [x] **Hosted update · 12.2a refinement:** Deployed `d874109ad` using
  `npm run deploy:authentik`. See [hosted evidence](#hosted-conditional-confirmation).
- [x] **Owner verification · 12.2a refinement:** On updated Desktop/server and
  iOS, verify fresh login, shared-session confirmation and account identity.
- [x] **Human setup · step 12.4, Apple agreement:** Team Account Holder accepts
  the pending agreement, then rebuild the signed Desktop acceptance bundle.
- [x] **Human test · step 12.4, desktop:** Complete
  [Build and test Desktop](#build-and-test-desktop), including server
  registration, logout, and sign-in again from the session list.
- [x] **Human test · step 12, physical iOS hosted connection:** Owner confirmed
  the phone connection through the new deployment works.
- [x] **Human test · step 12, physical iOS remaining variants:** Record the
  callback/ownership and logout/relogin variants separately where the owner
  has not reported them explicitly.
- [x] **Delegation · Android:** Physical local-account and social acceptance moved
  to `tasks/20260821-modular-bridge-access-platform/178-android-login-acceptance.md`.
- [x] **Human test · step 12.4, mobile account UX:** Accept settings persistence,
  top-right account menu, matching/separate bridge profiles, targeted row and
  Sessions login, and the standard notification follow-up on physical iOS.
- [x] **12.5a · local** — Email-only managed sign-in and registration, uniqueness and operator recovery.
- [x] **12.5b · local** — Secure account recognition, linking and notification.
- [x] **12.5c · local** — Social invitation acceptance and optional registration review.
- [x] **Step 12.5 · local chooser:** Verify both labels and the password
  fallback using a disposable issuer and dummy provider registrations.
- [x] **Owner approval · step 12.5, provider setup** — Owner confirmed the provider configuration, backup and activation on December 19. Credentials were supplied privately.
- [x] **Step 12.5 · social providers** — Both providers are live. See [activation evidence](#step-125-live-activation-december-19-2026).
- [x] **12.6 · local** — Simplify first linking and verify password reuse, mailbox proof and private relay consent.
- [x] **12.6 · single login page** — Both public flows render the email and password together, retain social options, reject incorrect or ambiguous credentials and preserve operator recovery in the local browser test.
- [x] **Owner approval · 12.6** — Backed up and deployed `d7e219dc3` on December 20. See [hosted verification](#step-126-hosted-verification).
- [x] **12.6a · implementation and automated verification** — Shared identification, missing mailbox, conflicts and recovery.
- [x] **12.6b · implementation and automated verification** — Both invitation types, explicit email, verified enrollment and operator guidance.
- [x] **12.6a–b · release preparation** — Committed `bf0c7417d`, tested the Linux amd64 image locally, verified the protected backup and staged the image on the application host.
- [x] **12.6a–b · deployment approval and hosted verification** — Deployed `bf0c7417d` and [verified the hosted release](#december-21-hosted-activation) on December 21. Authenticated invitation delivery was exercised locally with captured mail.
- [x] **12.6c** — Registration recovery and local verification, `9dc19194f`.
- [x] **12.6d** — Implement and verify switching and first-link isolation.
- [x] **12.6e** — Implement and verify issuer and client callback handling.
- [x] **12.6f** — Implement and verify account-aware connection recovery.
- [x] **12.6g · automation** — Integrated and native regression checks.
- [x] **12.6g · release preparation** — Commit `75385dc3a`, verify the AMD64 portal image, stage it and check the private backup.
- [x] **12.6g · owner approval** — Confirm the hosted deployment commands.
- [x] **12.6g · deployment** — Deploy and verify the combined update.
- [x] **12.6g · physical iOS** — Owner checks switching, cancellation and reconnection.
- [x] **Human test · step 12.6, social login on iOS:** On the signed build, verify both choices in the hosted chooser, complete both logins via `ASWebAuthenticationSession` and check server ownership and access.
- [x] **Automated test · step 12.7, account disablement:** Portal removal
  and whole-account deactivation denied new access and renewal. Both existing
  bearer tokens were rejected after expiry in the [local run](#revocation-and-expiry-closeout).
- [x] **12.7 · Evidence review.** Reconcile the deployment matrix, isolated
  database restore, account isolation and completed client acceptance.
- [x] **12.7 · Automated verification.** Exercise signing-key rotation and
  real authenticated channel expiry with rejected renewal.
- [x] **12.7 · Credential and compatibility review.** Check storage, logs,
  forwarding, saved connections, pairing and direct connection evidence.
- [x] **12.7 · Documentation.** Review public support and recovery guidance.
- [x] **12.7 · Hosted update.** Owner activated the bridge. Applied the issuer
  update and [verified the deployment](#step-127--hosted-deployment-and-phone-preparation).
- [x] **12.7 · Initial password form.** Added the identifier and verified enrollment. Safari saved a blank username at the owner checkpoint.
- [x] **12.7 · Reordered-form experiment.** Implemented and tested adjacent fields locally. Preserved as investigation evidence; superseded by the selected two-page flow.
- [x] **12.7 · Human test · Local iPhone comparison.** Owner confirmed Safari worked and Chrome misfilled Display name in A and Alias. Selected B with display name on its own page.
- [x] **12.7 · Registration follow-up implementation.** Separate display name from credentials, including provider cancellation/password fallback, and run existing integration coverage.
- [x] **12.7 · Registration follow-up merges.** Committed and pushed `de06b42f1` on main and merge `7991ab2a6` on develop. Public CI passed on both (runs `52574679028` and `52574680054`).
- [x] **12.7 · Required approval · identity deployment.** Owner confirmed the exact pinned npm command after backup and CI verification on December 29, 2026.
- [x] **12.7 · Publish the accepted correction.** Applied `de06b42f1`; verified profile hashes, deployed stages, issuer discovery, signing keys, portal routes and service health.
- [x] **12.7 · Release branches.** Pushed `2413798fe` to `develop` and `main`. Public CI passed on both.
- [x] **12.7 · Initial identity update.** Applied `2413798fe` and verified the hosted form.
- [ ] **12.7 · Human test · iPhone Safari and Chrome.** On the deployed two-page flow, enter display name, save the password with the correct identifier, sign in with AutoFill and verify that the display name was preserved.
- [x] **12.7 · Human test · invitations.** Follow the [acceptance instructions](#step-127-human-acceptance). Create an email invitation, copy the
  link before sending and confirm the message uses that link. Create a username
  invitation, copy the link and verify the recipient can enroll with a verified
  email address. Use separate fresh identities.
- [x] **12.7 · Human test · physical iOS.** Follow the [iPhone steps](#step-127-human-acceptance). Select the advertised server via
  Bonjour. On an isolated pairing-required bridge, sign in, enter the terminal
  code and reconnect using the saved connection. Keep the demo code-free.
- [ ] **Owner approval · step 12.7, invited release:** Review isolation, automated
  revocation, recovery and support evidence. Task 177 records the original
  hosted portal acceptance. Verify the new invitation flow separately here.

#### Cross-stage closeout

- [ ] **Stages A–E · verification:** Complete deterministic, local Authentik, native, compatibility, and
  hosted verification.
- [ ] **Stages A–E · final sign-off in step 12:** Complete all required human checkpoints and publish verified guidance.

### Requirement verification

- **Server renewal and retry suppression (12.1a):** Use the disposable real
  Authentik/Elixir fixture and normal Python CLI. Keep an idle server
  registered through at least two real access-token expirations and verify
  discovery and a proxied request after each. Run two Python servers with
  different server IDs sharing the same credential file across rotation.
  Revoke the grant in the fixture, let access expire, and count both token
  requests and WebSocket join attempts at their receiving boundaries. Once
  denial is recognized, both counts for the unchanged grant must stop
  increasing even with repeated status reads. Sign in through a separate CLI
  process and verify registration and proxy recovery without restarting.
  Separately interrupt and restore the issuer and the bridge. Count attempts
  during outage, verify recovery with the saved grant, and check one clear
  user-facing message per transition, including recovery. Use a controllable
  clock for precise jitter/cap, cancellation and repeated-rejection tests.
  Keep the existing static/unauthenticated and terminal, Detox and XCTest
  coverage as regressions. Use no production revocation or outage for testing.
- Manual deployment usability: record the owner's step 9.2 walkthrough from
  undeployed resources and fresh deployment state, the guide revision, any
  assistance required, resolved usability issues and explicit acceptance.
  Owner acceptance/checking of 9.2 is recorded in the December 3 request;
  do not infer completion of 9.3–9.6 from that acceptance.
- Authentication discovery requirements: an unconfigured production mobile
  build starts from its default bridge URL, reads the real public descriptor,
  offers global login before server selection, and keeps additional bridges
  independently addressable.
- Apple/Google requirement: actual hosted Authentik login on the signed/test
  iOS build visibly offers and completes both Apple and Google. Task 178
  covers the corresponding Android acceptance. This is verified after the
  private invitation/local-user demo, not as its deployment prerequisite.
- Terminal/desktop requirements: a server configured only with the bridge URL
  logs in and registers; the production desktop UI triggers login through that
  local server and the server reconnects authenticated without desktop storing
  its refresh credential.
- Step 12 server login and Desktop session-list regression: start with a
  logged-out server directly connected to the production Desktop UI. Invoke
  **Log in to bridge** from Sessions actions, verify that the notification
  exposes the follow-up action through the existing notification contract,
  and use it to complete sign-in. Observe the server remain registered across
  an access-token refresh with the account still authorized. Log out and
  repeat sign-in from the same menu. Use the owned-server discovery and session
  checks in [Build and test Desktop](#build-and-test-desktop) to confirm each
  sign-in registered the server under the intended account.
- Server login lifetime (12.1): use real Authentik with deliberately short
  access-token validity in disposable provider configuration. Start the server
  using its normal saved credential and verify registration/discovery/proxying
  through at least two actual expirations and a process restart. No manual
  refresh action, token injection, or forced-expired file substitutes for the
  decisive test. Assert concurrent refresh requests share one exchange, token
  rotation is saved, and temporary outages recover without asking for login.
- Sessions/notification login (12.2): start from the pinned **Log in to bridge**
  button with default Desktop preferences and drive the production UI action through
  the real HTTP API, application-scoped plugin flow, real Authentik and
  saved-credential bridge adapter. Exercise the actual macOS receiver and
  browser callback path, including an initially empty Sessions list. Complete
  authorization while away in the browser, then verify the real SDK lists and
  proxies to the registered server. After logout, read the active application
  notification through the public snapshot and select its **Log in to bridge**
  button in Desktop. Verify it prepares the same native receiver on the originating
  connection and the same notification ID resolves after sign-in, clearing the banner.
  Cover callback replay, wrong connection/attempt/state, occupied callback
  port, canceled/closed window, temporary disconnect and shutdown so late
  responses cannot resurrect an old attempt or credential. Assert the server
  exchanges/stores tokens and Desktop retains no refresh credential. Existing
  per-side mocks supplement this test rather than replace it.
- Pin preferences use the existing `usePersistentStringArray.test.ts` coverage
  for saved custom and empty pin lists. Shared browser controller changes must
  also pass existing Codex/Anthropic
  browser-auth consumers so application scope does not weaken session binding.
- Mobile account independence (12.3): a fresh app logs in using its default
  issuer with no saved bridge or connected backend. Restart and change settings;
  verify public settings and secure credentials stay associated with the
  selected profile and stale callbacks cannot sign in another profile. Test
  two bridges on the matching issuer/client and a third on another issuer.
  Use actual issuers in integration acceptance to prove separate login,
  discovery, token use, and logout isolation, including an incompatible client
  or audience under the same hostname.
- 12.2a: use two invited local accounts with distinguishable servers
  and a warm browser. Exercise a first sign-in while another account is already
  in the browser, then two consecutive explicit logout/login cycles with a real
  account change, and cancellation followed by retry. Exercise lost-grant
  recovery with the browser session live, then with it expired. Verify the
  credential prompt, resulting account and scoped server discovery/registration
  at each boundary. Check restart, legacy credentials, profile isolation, and
  ordinary refresh. Cover both Desktop entry points with unattended macOS XCTest,
  mobile global and bridge-specific login with Detox and the iOS browser XCTest,
  Android browser recovery in task 178, and CLI device
  verification with real Authentik and a persistent browser context.
  For the refinement, assert direct return after fresh sign-in, a named
  confirmation on each reused session, no standard permissions paragraph,
  unchanged token/profile use, mandatory device approval, and a prompt for
  missing, stale or mismatched evidence or policy error.
- 12.2b: use mobile Detox on the actual cards, Sessions header and overflow
  menus to check defaults, independent pin persistence after relaunch, OIDC
  versus static/open eligibility, login for the selected bridge and session
  creation on the selected server. Use XCTest to complete browser sign-in
  from the card and the disconnected Sessions menu. Cover customized and empty
  saved pin lists and a missing cache with production component tests.
- Account UX (12.3–12.4): native component/UI checks render production Home,
  settings, account menu, bridge entries and Sessions. Assert login works before
  backend access, no login control remains on the Connections header, and
  each entry/action targets its own profile. Verify standard notifications and
  usable follow-ups on iOS and in task 178 on Android. Keep native callback and
  Desktop session-list acceptance as the human checkpoint after automation.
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
- Narrow deployment-script requirement: verify actual SSH sync and Docker
  Compose redeployment, protected environment/data paths and unchanged project
  identity. `bridge.remote-auth.e2e` exercises the deployed real Authentik/
  browser/CLI/SDK registration-to-proxy path after one-time edge setup. No
  DNS/SSM/ACME framework is required to prove the simple script; recording
  command tests alone are not hosted authentication acceptance.
- Resource constraint: before/after inspection shows unchanged instance type,
  adequate active/persistent swap and disk, plus recorded RAM/swap/CPU/iowait,
  OOM/restart and response-time observations across build/startup, acceptance
  and the observation window. Diagnose actual failures without assuming a
  physical-RAM upgrade or treating swap allocation alone as performance proof.
- Legacy retirement/isolation requirement: the confirmed scoped retirement
  follows replacement acceptance; the old hostname is not an alias, first-party
  defaults reach the new bridge and manual saved-URL changes are documented.
  Manual rollback inputs remain available and unrelated workloads/configuration
  are preserved.
- Remote demo requirement: the approved demo/auth hostnames provide valid
  HTTPS/WSS, Authentik invitation/device login, account-filtered servers,
  pairing-disabled connection, restart/recovery, and wrong-account rejection.

- **12.6c–g** — Use real Authentik and the portal with disposable mail and
  simulated providers. Exercise expired links, interrupted registration,
  password A → linked Apple B, first-link refusal, cancellation, denial and
  invalid redirect/state. Verify client-specific destinations, no portal
  navigation during native login and no token exchange on errors. Exercise
  saved B servers while logged in as A, bounded requests and restoration
  using the production SDK and bridge. Include native XCTest and Detox,
  terminal callback and portal browser checks. Repeat the switch on signed
  iOS with hosted Apple and Google after deployment.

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

### Initial deployment requests, designs, and approvals — November 2026

The following records preserve the original scope, topology, test designs, and
exact approval commands. The [Implementation order](#implementation-order)
contains the operative sequence, including the later Stage D revision.

#### Revised deployment request — November 13, 2026 (historical)

The earlier request required that the existing public bridge at
`crystal-bridge.dynamicprogrammingsolutions.com` remain in place without
being reused, restarted, reconfigured, or having its Nginx site overwritten by
the demo deployment. The later
[Stage D retirement authorization](#stage-d-request-and-approval-history--december-34-2026)
superseded this preservation constraint.

The following is the historical deployment request. The detailed, current
order and inline approval points are in [Implementation order](#implementation-order):

1. verify and, where needed, correct the public CloudFormation deployment as a
   user following the documented guide;
2. run integration/E2E for every available deployment method; record each run and remove only test-owned resources;
3. deploy the separate production demo to the existing Ireland EC2 host at `bridgedemo.crystallattice.dev` and `authdemo.crystallattice.dev`;
4. verify both public hosts, then hand off desktop and physical-device acceptance using an invited local Authentik account;
5. enable Apple and Google after that acceptance and repeat real social-login checks.

Use the existing mobile provider browser/callback implementation for bridge Authorization Code + PKCE, adapting it for global use without a connected backend. Device authorization remains suitable for headless terminal/server login, not the selected mobile acceptance path.

#### Original approved deployment topology and boundaries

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

- **Ireland isolation:** before and after deployment, assert the existing
  bridge DNS, health, Nginx file hash, Compose project/container IDs, ports, and
  pairing behavior remain unchanged. Verify the demo uses different names,
  ports, volumes, secrets, certificates, and routes.

#### Standalone-host decisions before the completed acceptance runs

The inventory and pending approval wording here describe the state before
provisioning. The later scoped approvals and execution evidence follow.

- Decision — the owner will clean-install Authentik from the committed proxy
  fix to test the deployment workflow. The earlier in-place repair proposal
  below is retained for reference and is not selected for execution:
  the owner created `crystal-bridge-authentik` in `eu-west-1`, instance
  `i-09252e8129f9094a4`, public host `d38rpsc4dordao.cloudfront.net`.
  This is owner-managed manual-test infrastructure, outside automated
  `cl175-*` cleanup inventories. Read-only inspection is authorized; live
  configuration changes/container recreation require separate confirmation.
  The prepared `.crystal/task175-authentik-proxy-repair/repair.sh` verifies the
  reviewed Compose hash, backs up private configuration, adds the current
  CloudFront origin CIDRs, recreates only Authentik server/worker, and
  validates public HTTPS discovery/login URLs. It preserves the PostgreSQL
  service/data and restores configuration on failure. The exact SSM payload
  is `.crystal/task175-authentik-proxy-repair/parameters.json`.
  Proposed invocation, not executed:

  ```bash
  aws ssm send-command --region eu-west-1 \
    --instance-ids i-09252e8129f9094a4 \
    --document-name AWS-RunShellScript \
    --parameters file://.crystal/task175-authentik-proxy-repair/parameters.json
  ```

- Approved extension: the owner requested a commit of the existing work,
  followed by creating and integration-testing a combined Authentik/bridge
  deployment while keeping the current setup intact. Add an opt-in single-host
  profile; retain the two-host interfaces, defaults and running deployments.
  Start capacity acceptance on configurable `t3.small` (2 GiB), measure memory
  and OOM outcomes, and retain separate deployments as the advanced/existing-
  issuer option. No autoscaling is implied. The new test owns disposable AWS
  resources and their cleanup under the existing account/region/run bounds.
- Fact: the existing bridge resolves to Ireland public IP `34.241.86.46`; the
  known Ireland instance is `i-0d675c4913029c747` in `eu-west-1`.
- Fact: `crystallattice.dev` has Route 53 nameservers; the requested spelling
  `crystallatice.dev` currently has none. Neither demo hostname currently has
  an A record.
- Supplemental approval pending: use the candidate optional CloudFormation
  Authentik host for the standalone hosted OIDC run and fresh manual. It
  avoids an undeclared pre-existing identity host or custom-domain setup.
  The new resource names, costs, restarts and data-deleting cleanup are
  specified in the [supplemental hosted OIDC scope](#supplemental-hosted-oidc-run-and-cleanup-approval).
  The existing static-token approval did not cover them.

#### Hosted AWS E2E integration design

The acceptance mechanism will be an automated suite alongside the existing
SDK bridge E2Es, rather than an agent performing the guide manually.
Proposed entry point:
`npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:aws:auth`,
with `AWS_REGION=eu-west-1`. The script selects the exact integration file and
enables its AWS gate; unique names and isolated state are fixture-managed.

Existing reusable boundaries:

- `packages/frontend-sdk/src/integration/harness.ts` already calls real
  EC2/Fargate deployment scripts and starts real Python backends/CLI processes.
  Its bridge AWS path currently calls `up.sh` without a fresh image build,
  does not create Authentik, and tears down runtime stacks only.
- `bridge.hosted-auth.e2e.integration.test.ts` exercises real issuer tokens,
  production `HttpBridgeTransport`, Python registration and account isolation.
  Its inputs are an existing bridge and pre-obtained grants, so it is not
  deployment or browser-login acceptance.
- `bridge.cli.e2e.integration.test.ts` uses the real CLI entrypoint, but
  currently tests code pairing rather than account login.
- `bridge-elixir/deploy/tests/authentik-accounts.py` covers real public
  administrative, enrollment and PKCE endpoints through HTTP requests.
  It currently consumes invitations and completes login itself. Separate
  fixture provisioning from browser-driven enrollment/login, with credentials
  confined to private files, to reuse it without bypassing browser behavior.
- `bridge.auth.e2e.integration.test.ts` uses a local issuer and test-signed
  JWTs; retain this focused contract coverage without presenting it as
  hosted identity-provider acceptance.

The new fixture owns one fresh Authentik host, a freshly built/deployed bridge,
private account/browser/CLI state and the complete resource manifest. Register
cleanup before the first provisioning call so failed setup cannot bypass it.
Build the bridge image while the identity host provisions when dependencies
allow, then supply the returned issuer to the normal bridge deployment.
Use committed source inputs and no prior image, credential or deployment state.

Add a Playwright browser driver to the integration suite. It must load the
actual CloudFront-hosted Authentik UI with ordinary certificate validation,
log in as the bootstrapped administrator, create the first regular account,
exercise invitation enrollment and registration/approval, and fail on
mixed-content, failed API requests or page errors. Administrative API fixture
setup can complement these cases but cannot replace the browser login that
exposed the present defect.

Run the real terminal `auth login bridge` device flow, authorize it in the
browser, and start the real CLI server with the resulting persisted credential.
Reuse its isolated workspace/configuration and the supported
`application.bridge_auth.credentials_path`; do not inject a registration token
to stand in for terminal login. Obtain real browser PKCE grants for frontend
SDK clients, then verify owned-server discovery, pairing-disabled authorization,
a normal proxied backend request and rejection of the other account. Native
OS callback delivery and desktop/iOS UI acceptance remain separate human checks.

Use the same real AWS deployment for whole-instance reboot/recovery checks,
verifying boot identities, public endpoints, persisted accounts and real
credential refresh/reconnection. Provide provisioning and teardown timeouts
appropriate to CloudFront; the existing 15-minute AWS hook allowance is not a
sufficient bound for this combined lifecycle.

Cleanup must include runtime and Authentik stacks, generated secrets,
builder/logs, ECR images/repository, owned source objects and the dedicated
source bucket. Check the post-cleanup inventory and fail the suite on teardown
errors or remaining owned resources. Persist sanitized revision/command/
failure evidence and a cleanup manifest, keeping passwords, grants and
credential-bearing callback URLs out of ordinary logs.

First reproduce the current HTTPS/header failure through the test's public
path. Establish and implement the deployment fix, then rerun the complete
fresh-resource suite until it passes. A healthy process, template/CLI contract
success or manually patched existing host cannot substitute for that result.
Update maintained deployment instructions with the verified behavior before
the owner's fresh manual acceptance. Reuse the fixture through deployment
adapters for later TLS-capable EC2/Fargate rows; retain plain-WS public-task
coverage as compatibility testing without real account credentials.

#### Single-host Authentik/bridge extension design

This completed extension's original approved design is retained below. The
later documentation decision promotes its guide to the primary EC2 option;
"opt-in"/"alternative" wording in this historical design is not current user
guidance.

Status: Approved by the owner's request to create and integration-test it.

Add `bridge-elixir/deploy/aws-ec2-single-host/` as an independent opt-in
entry point. Reuse the committed Authentik Compose profile and the existing
CodeBuild image builder. One CloudFormation runtime stack owns one EC2
instance, Authentik persistence/secrets and separate generated Authentik and
bridge CloudFront endpoints. Each origin port has its own CloudFront-only
security group to accommodate the managed prefix list's rule weight.

The host boots the identity services first. An SSM association in the same
CloudFormation stack waits for cloud-init, writes the generated public issuer
to the private Compose environment, pulls the prebuilt bridge image and starts
the bridge. Depending on the generated Authentik hostname in this later
association avoids a circular EC2/CloudFront bootstrap dependency. Nginx sets
the HTTPS scheme on both local proxy hops and forwards WebSockets and opaque
bridge HTTP bodies. The old templates and entry points keep their behavior.

Expose build/up/status/admin-password/admin-token/down operations in the new
entry point, with `--instance-type` and isolated deployment state. Document
normal installation and cleanup in its owning deployment README; link it as
an alternative without replacing the existing two-host installation guide.

Extend the hosted AWS fixture with a single-host mode, reusing the existing
Vitest/browser/CLI/SDK consumer. Before reboot, obtain instance IDs from only
the owned stack and assert one distinct instance. Record host MemAvailable,
kernel OOM count, container memory peaks and container status before and after
reboot. Verify OOM-free operation alongside complete login/proxy acceptance;
do not call snapshots a continuous measurement of aggregate peak RAM.

Use account `874087778966`, `eu-west-1`, generated `cl-oidc-e2e-*` names, a
dedicated source bucket/repository, and the existing 90-minute active/two-hour
projected USD 5 run bounds. Cleanup includes the runtime/builder stacks,
secrets, distributions, instance/disks/network interfaces and image/source
artifacts. The user's manual stacks and Ireland resources remain excluded.

#### First live EC2 run and cleanup approval

Step 9 begins in account `874087778966`, region `eu-west-1`, with standalone EC2/CloudFront and static server-token pairing. Budget estimate under USD 2 for a two-hour test. Proposed spend ceiling USD 5. Stop creating resources at the first failed prerequisite, at 90 minutes of active testing or at a projected USD 5. Reserve the last 30 minutes for teardown and continue monitoring stack deletion through completion. A billing estimate is advisory. Capture stack events, runtime IDs, descriptor and test results without credentials. Hosted OIDC, combined EC2, Fargate and the Ireland deployment have separate acceptance rows.

Run from the repo root in Bash, using private, fresh local deployment state. Before creating anything, confirm the account, region and absence of all three named stacks, bucket, secret and repository. Record successful creations in order. A permission error or an existing name stops this run. For a partial deployment, clean up only resources confirmed as created by this invocation.

```bash
set -euo pipefail
export AWS_REGION=eu-west-1 ALLOW_AWS_DEPLOY=1 BRIDGE_AWS_PURPOSE=task175-test
S=cl175-ec2-r1
B=cl175-ec2-r1-874087778966-eu-west-1
D=bridge-elixir/deploy/aws-ec2
export BRIDGE_SOURCE_BUCKET="$B" BRIDGE_AUTH_MODE=static_server_token BRIDGE_PAIRING_MODE=required
export BRIDGE_AWS_EC2_STATE_DIR="$(mktemp -d)"
aws s3api create-bucket --bucket "$B" --create-bucket-configuration LocationConstraint=eu-west-1
export BRIDGE_E2E_SERVER_TOKEN="$(openssl rand -hex 32)"
BRIDGE_SERVER_TOKEN_SECRET_ARN=$(printf %s "$BRIDGE_E2E_SERVER_TOKEN" | aws secretsmanager create-secret --name "$S/server" --secret-string file:///dev/stdin --query ARN --output text)
export BRIDGE_SERVER_TOKEN_SECRET_ARN
"$D/build.sh" --stack-name "$S" --region "$AWS_REGION"
result=$("$D/up.sh" --stack-name "$S" --region "$AWS_REGION" --json)
BRIDGE_E2E_URL=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["bridgeWebSocketUrl"])' <<<"$result")
instance=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["instanceId"])' <<<"$result")
export BRIDGE_E2E_URL BRIDGE_E2E_MODE=external
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge -- -t 'supports HTTP-only large JSON'
aws ec2 reboot-instances --instance-ids "$instance"
# Wait for the test instance to boot and its CloudFront /health to recover, then repeat.
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge -- -t 'supports HTTP-only large JSON'
```

Teardown removes the test runtime, edge, builder/log group, its image repository, the single source object, its dedicated empty bucket and its generated registration secret. Verify the IDs and ownership against this run immediately before deletion and inspect the inventory again afterward.

```bash
"$D/down.sh" --stack-name "$S" --region "$AWS_REGION"
aws cloudformation delete-stack --stack-name "$S-builder"
aws cloudformation wait stack-delete-complete --stack-name "$S-builder"
aws ecr delete-repository --repository-name "$S/bridge" --force
aws s3api delete-object --bucket "$B" --key "$S/bridge-source.tar.gz"
aws s3api delete-bucket --bucket "$B"
aws secretsmanager delete-secret --secret-id "$BRIDGE_SERVER_TOKEN_SECRET_ARN" --force-delete-without-recovery
```

This runbook covers the first automated static-token run in step 9.1.
Complete its hosted OIDC checks before handing off step 9.2. The human
walkthrough uses the maintained deployment manual and fresh test-owned
resources; it does not depend on these temporary shell variables or state.
Agree its resource names, costs and exact cleanup operations before it starts.

#### Supplemental hosted OIDC run and cleanup approval

Status: Real AWS E2E execution is now owner-authorized without another approval
checkpoint for this test. Retain the shell recipe below as the earlier
operational reference; the automated fixture above owns future acceptance.
The first run's exact approval covered only
the static-token stack. The fresh manual additionally needs an identity
provider: bridge CloudFormation did not provision one. A candidate helper
now deploys the committed Authentik Compose services on a separate dedicated
EC2 host, with generated secrets and a generated HTTPS CloudFront hostname.
It preserves the selected single-host Compose design for the later Ireland
demo. It is not deployed or live-accepted yet.

Proposed supplemental run: account `874087778966`, region `eu-west-1`, name
`cl175-oidc-r1`, dedicated source bucket
`cl175-oidc-r1-874087778966-eu-west-1`. The four named stacks are
`cl175-oidc-r1-authentik`, `cl175-oidc-r1-builder`,
`cl175-oidc-r1-origin`, and `cl175-oidc-r1-edge`; the ECR repository is
`cl175-oidc-r1/bridge`. The Authentik host defaults to `t3.medium`; the bridge
uses `t3.micro`. Both use generated CloudFront endpoints, separate VPCs and
CloudFront-only origin ingress. The Authentik stack creates four private
Secrets Manager values and a 24 GB root disk containing disposable users/data.
No custom DNS, production host, social provider or existing identity instance
is used.

Authorize a separate two-hour run with a projected USD 5 ceiling; this is a
test budget, not a billing guarantee. Stop new operations on the first failed
prerequisite, at 90 minutes of active testing or at the projected ceiling,
then complete approved teardown. Verify the account and all names are unused
before creation. Record successful creations and physical resource IDs,
including the stack-generated secrets. If a partial operation fails, delete
only positively identified resources created by this invocation.

Run the following from the repository root in Bash. Runtime instance IDs are
obtained only from these named test stacks; record/compare boot identities
through read-only SSM before and after the approved reboot. Public health
recovery alone is not evidence that a reboot occurred.

```bash
set -euo pipefail
umask 077
export AWS_REGION=eu-west-1 ALLOW_AWS_DEPLOY=1 BRIDGE_AWS_PURPOSE=task175-test
S=cl175-oidc-r1
B=cl175-oidc-r1-874087778966-eu-west-1
D=bridge-elixir/deploy/aws-ec2
A=bridge-elixir/deploy/authentik/aws/deploy.sh
run_dir=$(mktemp -d)
export BRIDGE_SOURCE_BUCKET="$B" BRIDGE_AWS_EC2_STATE_DIR="$run_dir/state"
aws s3api create-bucket --bucket "$B" --create-bucket-configuration LocationConstraint=eu-west-1
"$A" up --stack-name "$S" --region "$AWS_REGION"
auth_url=$(aws cloudformation describe-stacks --stack-name "$S-authentik" --query "Stacks[0].Outputs[?OutputKey=='AuthentikUrl'].OutputValue | [0]" --output text)
export BRIDGE_OIDC_ISSUER=$(aws cloudformation describe-stacks --stack-name "$S-authentik" --query "Stacks[0].Outputs[?OutputKey=='OidcIssuer'].OutputValue | [0]" --output text)
export BRIDGE_AUTH_MODE=oidc BRIDGE_PAIRING_MODE=disabled
export BRIDGE_OIDC_CLIENT_ID=crystal-bridge-public BRIDGE_OIDC_AUDIENCE=crystal-bridge-public
"$D/build.sh" --stack-name "$S" --region "$AWS_REGION"
result=$("$D/up.sh" --stack-name "$S" --region "$AWS_REGION" --json)
export BRIDGE_E2E_URL=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["bridgeWebSocketUrl"])' <<<"$result")
bridge_instance=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["instanceId"])' <<<"$result")
auth_instance=$(aws cloudformation describe-stacks --stack-name "$S-authentik" --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue | [0]" --output text)
"$A" admin-token --stack-name "$S" --region "$AWS_REGION" > "$run_dir/admin-token"
python3 bridge-elixir/deploy/tests/authentik-accounts.py prepare --url "$auth_url" --admin-token-file "$run_dir/admin-token" --directory "$run_dir/accounts"
export BRIDGE_HOSTED_AUTH_TOKEN_FILE="$run_dir/accounts/tokens.json"
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:hosted-auth
aws ec2 reboot-instances --instance-ids "$bridge_instance" "$auth_instance"
aws ec2 wait instance-status-ok --instance-ids "$bridge_instance" "$auth_instance"
wait_health() {
  for attempt in $(seq 1 90); do
    if curl --connect-timeout 5 --max-time 10 -fsS "$1" >/dev/null; then return 0; fi
    sleep 10
  done
  return 1
}
wait_health "$auth_url/-/health/live/"
bridge_base="${BRIDGE_E2E_URL/wss:/https:}"
bridge_base="${bridge_base%/ws/websocket}"
wait_health "$bridge_base/health"
python3 bridge-elixir/deploy/tests/authentik-accounts.py refresh --url "$auth_url" --admin-token-file "$run_dir/admin-token" --directory "$run_dir/accounts"
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:hosted-auth
```

Acceptance crosses the actual hosted invitation/enrollment and PKCE endpoints,
then the production Python bridge adapter and SDK transport. It covers
one-use invitations, direct user creation, optional self-registration denied
before membership approval and accepted after it, real two-account grants,
owned-server discovery/proxying without pairing, and wrong-account rejection.
The helper's optional registration flow is disposable and does not change the
default authentication flow. Check descriptor/discovery, forwarded headers,
caching, secret redaction, issuer persistence and fresh registration after
the recorded instance restarts. On failure, fix the guide/product and rerun
within the approved limits rather than weakening checks.

**Approved teardown must include deletion of the disposable Authentik
database, users, root disk and all four generated secrets**, in addition to
the bridge runtime and its secrets, CodeBuild/log group, ECR image repository,
the two source objects and dedicated empty bucket. Inventory tags, source
object keys and physical IDs immediately before deletion. Leave no test host
running for the owner's manual test; that checkpoint starts undeployed.

```bash
python3 bridge-elixir/deploy/tests/authentik-accounts.py cleanup --url "$auth_url" --admin-token-file "$run_dir/admin-token" --directory "$run_dir/accounts"
"$D/down.sh" --stack-name "$S" --region "$AWS_REGION"
"$A" down --stack-name "$S" --region "$AWS_REGION"
aws cloudformation delete-stack --stack-name "$S-builder"
aws cloudformation wait stack-delete-complete --stack-name "$S-builder"
aws ecr delete-repository --repository-name "$S/bridge" --force
aws s3api delete-object --bucket "$B" --key "$S/bridge-source.tar.gz"
aws s3api delete-object --bucket "$B" --key "$S/authentik-source.tar.gz"
aws s3api delete-bucket --bucket "$B"
```

After teardown, verify all four stacks are deleted and no run-owned instance,
distribution, secret, CodeBuild project/log group, repository or source
bucket remains. Remove private local administrator/token files; retain only
sanitized results and the ownership inventory.

### Implementation and verification through the single-host EC2 extension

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

- Step 8 verified all 11 deployment templates using AWS `validate-template` in `eu-west-1`. `cfn-lint` reported zero errors and seven warnings (three optional ARN defaults, three redundant substitutions, one unused stack-name parameter). A fresh sparse checkout with the candidate deployment changes passed the image archive and shell contract tests. The recording CLI exercised both EC2 build/up/verify/down paths and Fargate credential restrictions and saved-profile restart. A real local Elixir container, Python server and SDK passed external-mode registration, six-digit pairing and HTTP-only JSON/binary proxying with a disposable static token. Live stack behavior and hosted OIDC remain in Step 9.

- Step 9.1, December 1, 2026: real AWS standalone static-token acceptance
  passed in account `874087778966`, `eu-west-1`, using image inputs from
  `5bc15e66` and the candidate deployment scripts. The fresh
  `cl175-ec2-r1` CodeBuild/ECR build and origin/edge `up.sh` completed. The
  public CloudFront path passed Python registration, six-digit pairing and
  JSON/binary proxying. Missing and incorrect registration tokens were
  rejected. A controlled reboot of `i-081f2cb142f0a7d3a` was verified by a
  changed boot ID plus healthy origin/public endpoints. All four
  external-compatible SDK cases then passed; the suite's self-managed
  bridge-restart case was intentionally not run in external mode and is not
  counted as coverage. This run's separate EC2 reboot is the restart evidence.
  Raw registration credentials were absent from build/deploy/test output,
  CloudFormation output and instance user data; signing parameters were masked.
- Static-token cleanup is verified: `cl175-ec2-r1-origin`, `-edge` and
  `-builder` report `DELETE_COMPLETE`, the instance is terminated, and
  post-cleanup inventory found no run-owned CloudFront distribution,
  registration/runtime secrets (including planned deletions), repository,
  source bucket, CodeBuild project or log group. No Ireland host or
  production DNS was accessed. The local private registration token was removed.
- CloudFront's control-plane provisioning took about 35 minutes in this run
  after distribution creation, although public health and proxying worked
  earlier. The manual now explains that responding endpoints do not replace
  successful `up.sh` completion and provides a separate status command.
- Fresh hosted-login preparation exposed a missing operator prerequisite:
  the bridge CloudFormation path did not install its identity provider.
  Added a candidate optional `deploy/authentik/aws/` helper/template running
  the existing committed Compose services on a dedicated EC2 host with
  generated CloudFront HTTPS and Secrets Manager values. AWS
  `validate-template`, `cfn-lint`, bootstrap Bash/Python parsing and the
  recording-CLI lifecycle/secret-output contracts passed. No instance from
  this new template has been created. The supplemental named AWS run,
  restarts and data-deleting cleanup above await owner approval; hosted
  OIDC and the owner manual checkpoint remain incomplete. The candidate helper
  covers fresh installation/restart; existing-host profile/image upgrades
  are not implemented or claimed by the manual.
- The new real-provider fixture and gated SDK test were enabled and passed
  over verified LAN HTTPS against the existing Authentik/bridge. Public HTTP
  flow/API checks proved invitation enrollment and single-use rejection,
  direct user creation, separate self-registration denied bridge authorization
  before group approval and allowed after approval, two real PKCE grants,
  refresh-token rotation, Python registration, owned-server SDK discovery/
  proxying and wrong-account rejection. The denial page is Authentik's normal
  HTTP-200 permission-denied page; the fixture explicitly recognizes it
  instead of treating arbitrary missing redirects as a successful denial.
  These are real issuer/backend/SDK checks on the LAN, not AWS deployment or
  native/browser UI acceptance. All disposable accounts, invitations and
  separate registration flows/stages were removed; the default login and
  existing Step 7 users were preserved.
- The scoped new SDK integration consumer and its real harness imports
  type-check successfully. Whole-package TypeScript checking still fails in
  unchanged test mocks, including `restBackend.idempotency.test.ts`; it is not
  reported as passing. Walkthrough/user-guide links and Compose configuration
  were checked. The manual and user guide cover bootstrap administrator,
  first user, invitations, optional registration, group approval and
  suspension. The new CloudFormation recipe is explicitly marked as awaiting
  live acceptance.

- User-documentation review: the package README now starts with audience/
  deployment choices and a single-node Compose v2 example. Native Elixir
  setup and test ownership remain in development docs; protocol modes and
  account/connection headers live in the protocol reference, whose obsolete
  legacy-default claim was corrected. The EC2 walkthrough now describes
  deployment, user login, maintenance/troubleshooting and optional removal,
  without task IDs, Ireland-specific resources or human-acceptance reporting.
  The acceptance procedure remains in step 9.2 above.
- Authentik setup now lives in
  `bridge-elixir/docs/authentik-deployment.md` so package publication includes
  it; `deploy/authentik/README.md` is a compatibility entry point. The site
  navigation exposes the bridge overview, quickstart, EC2 guide, Authentik
  setup, user management, protocol and development pages. Source links/
  anchors and actual package-doc preparation were checked; all 17 existing
  preparation tests passed. Compose v2 option/configuration checks passed.
  The guides also explain existing project-profile URL precedence and
  validate real Compose settings without printing secrets. AWS-hosted OIDC
  remains explicitly preview/unverified; the supplemental approval and
  subsequent human deployment acceptance have not been completed.

- Owner manual deployment investigation: created commit `8f943cf4` before
  inspection as requested, containing this session's bridge deployment,
  documentation and test changes while leaving unrelated work unstaged.
  The owner's env has the correct HTTPS issuer. Public discovery nevertheless
  advertised an HTTP issuer and endpoints, and the HTML embedded
  `api.base = http://d38rpsc4dordao.cloudfront.net/`. This causes mixed-content
  browser fetch failures. CloudFront correctly sends `X-Forwarded-Proto:
  https`; read-only SSM confirmed that Authentik trusts only its default
  private networks and ignores the public CloudFront peer's forwarded headers.
  The origin security group allows port 9000 only from managed prefix list
  `pl-4fa04526`. No live configuration or database was changed.
- Proxy fix prepared locally: Compose forwards the trusted-proxy setting,
  and new host deployment supplies the current CloudFront origin networks
  plus the existing private defaults. Public readiness now validates both
  issuer endpoints and the login-page API URL. All eight regression checks
  and the deployment shell contracts passed; AWS template validation/lint
  passed. The new readiness checks also reject the actual broken live
  responses. Docker's daemon is stopped locally, so a fresh container runtime
  test has not run. Compose rendering was tested without the daemon.
  The repair payload passed isolated success, rollback and unexpected-
  customization tests; no credentials appeared in its output. It remains
  unapplied, awaiting the owner's exact remote-change approval. Future
  source-bundle deployment needs the proxy fix committed, because the helpers
  archive committed inputs.

- Owner selected a clean Authentik reinstall to validate the documented
  workflow and requested the proxy fix commit before retrying. The previous
  in-place repair remains unapplied and is no longer the planned action.
  The owner will perform teardown/redeployment; no remote deletion, creation
  or configuration change is authorized by this commit request.

- Subsequent owner direction: replace the proposed agent-operated walkthrough
  rehearsal with a real AWS E2E integration test using the established
  deployment harness pattern. The owner explicitly authorized running that
  test on real AWS resources without another authorization request. Research
  confirmed reusable deployment, hosted-token and CLI boundaries, but no
  existing suite combines fresh Authentik provisioning, browser login,
  terminal account login and complete AWS artifact cleanup. The implementation
  design and scoped authorization are recorded above; no new deployment or
  live configuration mutation occurred during this planning investigation.

- December 3, 2026, step 9.1: on the manually reinstalled host the HTTPS
  viewer request reached the origin without `X-Forwarded-Proto`; a loopback
  request carrying the header produced HTTPS discovery. The trusted network
  change alone did not fix the edge path. The candidate AWS template uses a
  host-local Nginx hop to set the scheme for its HTTPS-only distribution.
- Initial E2E resources `cl-oidc-e2e-847a20028d`, account `874087778966`,
  `eu-west-1`: both public deployments/provisioning and a fresh CodeBuild image
  completed. The local provisioning process disappeared before collecting
  Vitest. Recovered that specific fixture after checking stack and repository
  ownership. One real Vitest case passed in 143.78 seconds including browser
  administration, enrollment/approval, PKCE, persisted CLI device login,
  SDK owner-only proxy access, both boot ID changes and post-reboot refresh.
  This is partial-run recovery evidence. Track an uninterrupted complete run
  separately. Native desktop/physical iOS and the owner's manual checkpoint
  remain pending.

- December 3, 2026, step 9.1 complete. The recovered fixture was removed and
  its cleanup inventory verified before the final clean run. Ran
  `AWS_REGION=eu-west-1 PYTHON="$PWD/.venv/bin/python" npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:aws:auth`.
  The uninterrupted final run `cl-oidc-e2e-11874dbef5` in account
  `874087778966` started with unused names and an empty local deployment
  directory. The Authentik bundle and CodeBuild bridge image used committed
  sources at `b90d54eb`; the deployment used the working-tree Authentik
  template (SHA-256 `7a7d2ae708aa984e1a0e4f9244106511868feb09ba79de509f0b4754321ffd4d`).
  Chromium loaded the published admin UI, signed in as akadmin, enrolled the
  first regular user by invitation, completed real browser PKCE grants, and
  observed registration denial before approval. Disposable invitation creation,
  direct account creation and group changes used the public administrator API.
  Terminal device login used the configured bridge's published issuer. A real
  CLI server registered from the same private workspace and saved credential,
  with no command-line bridge URL or token override. The owner's SDK could
  discover, authorize and proxy to it; another account could neither discover
  nor authorize it. Both EC2 boot IDs changed, the grants refreshed and the
  same CLI server passed the SDK checks again. Vitest collected one case,
  passing in 171.85 seconds. The provisioning/test/cleanup command exited 0.
- Final inventory: both runs' eight CloudFormation stacks reached
  `DELETE_COMPLETE`. For the final run the fixture verified the EC2 instances
  terminated, distributions and generated secrets disappeared, and builder
  project/log group, ECR repository and dedicated source bucket were removed.
  An independent check confirmed the recorded root volumes and interfaces on
  both hosts disappeared. No manual deployment, Ireland host or domain was
  modified. Updated the guide and removed obsolete preview statements. The
  owner now owns step 9.2, starting from an undeployed state.
- Supporting verification: five proxy/Compose regressions, the EC2/combined/
  Fargate/Auth deployment command contracts, CloudFormation validation and
  lint, 434 SDK unit tests, scoped type checking of both hosted-auth consumers
  and the CLI test, and 17 documentation preparation tests passed.

- Owner feedback during step 9.2: keep the EC2 page as an installation
  manual rather than an acceptance checklist. Renamed it to
  `bridge-elixir/docs/ec2-bridge-with-user-login.md`, titled “Deploy a bridge
  with user login on EC2.” Retained concrete first-user creation and
  membership steps; removed object-verification and user-access checklists,
  and linked the user-management manual for invitations and registration.
  Updated package entry points, deployment references and site navigation.

- December 3, 2026, step 9.2 human evidence: the owner confirmed that the
  login test succeeded after the Authentik policy-binding denial and the
  group-membership/browser-session guidance. Record the identity-host
  reinstall and manual login as successful. The account, client and exact
  corrective action were not specified. Full manual deployment/connection/
  cleanup acceptance and the separately planned desktop/physical-device
  checks remain pending confirmation of those outcomes.

- December 3, 2026, deployment-sizing investigation: the owner clarified
  that personal use and a small group of friends are the primary audience,
  with selectable instance types and a separate configuration for scaling.
  `deploy/authentik/compose.yml` already defines the bridge, Authentik
  server/worker and PostgreSQL in one project. The two-host AWS arrangement
  is a property of the current helpers, not an OIDC or runtime constraint.
  Both helpers already accept `--instance-type`; the Authentik helper sets
  its own `t3.medium` default before parsing that flag. Their EC2 templates
  contain fixed instances, not autoscaling resources.
- Upstream Authentik Docker Compose guidance specifies at least two CPU
  cores and 2 GB RAM. `t3.micro`, `t3.small` and `t3.medium` all have two
  vCPUs, with 1, 2 and 4 GiB respectively. Existing hosted acceptance proves
  operation with 4 GiB for Authentik and 1 GiB for the bridge; it does not
  establish the smallest viable combined host. A 2 GiB combined host is a
  candidate for measurement, not an already-qualified default.
- AWS Price List API query on December 3, 2026: Linux/shared/On-Demand in
  `eu-west-1`, prices effective November 1, 2026, returned USD 0.0114/hour
  for `t3.micro`, 0.0228 for `t3.small` and 0.0456 for `t3.medium`. At
  730 hours these are USD 8.32, 16.64 and 33.29 for EC2 compute only. Other
  AWS charges remain separate. No instance was resized or provisioned for
  this investigation. The proposed topology/default change is recorded
  among implementation decisions for a subsequent owner decision.

- Single-host extension: committed the existing two-host baseline as
  `03a580c6`, excluding unrelated provider/mobile work. Added a separate
  `aws-ec2-single-host` entry point, selectable instance type, two CloudFront
  endpoints on one EC2 host, and CloudFormation-owned SSM bridge bootstrap.
  The existing deployment helpers/templates and manual stack are untouched.
- First single-host attempt `cl-oidc-e2e-8225b1b1c4` reached CloudFormation
  success and four healthy containers on `t3.small`, but failed before the
  browser suite when public issuer discovery returned HTTP 404. Added the
  public discovery readiness wait already present in the separate Authentik
  helper, plus a script regression that starts with discovery unavailable.
  This is failed startup acceptance, not a passed E2E. The run's full cleanup,
  including its recorded root disk and network interface, was verified.
  A diagnostic snapshot before teardown showed 1,909 MiB total, 463 MiB
  available and zero kernel OOM kills; this does not establish peak capacity.
- Fresh retry uses `cl-oidc-e2e-d133b2a94a`, account `874087778966`,
  `eu-west-1`, with the same projected USD 5/two-hour bounds. The shared
  public browser/CLI/SDK case now also exercises a 2 MiB upload, eight concurrent
  downloads, per-container memory peaks and the existing hosted-auth consumer.
  Completion remains pending the successful test and cleanup result.

- Single-host extension complete: the fresh retry `cl-oidc-e2e-d133b2a94a`
  passed the full public-path browser/CLI/SDK E2E in 196.60 seconds and the
  original hosted-auth consumer in 2.16 seconds. The command
  `AWS_REGION=eu-west-1 PYTHON="$PWD/.venv/bin/python" npm --workspace @crystal-lattice/frontend-sdk run integration:bridge:aws:single-host`
  exited 0 after verified teardown. Exactly one runtime EC2 instance,
  `i-077faceb906c06f83` (`t3.small`), ran the four services. Source images
  and Compose used committed inputs at `03a580c6`; the new profile's
  CloudFormation template and helper came from the working tree.
- Capacity evidence for the combined 2 GiB instance: initial available host
  memory was 555,036,672 bytes; before reboot after browser logins and the
  2 MiB/eight-download workload it was 452,612,096 bytes (about 432 MiB).
  After reboot/reconnection and the repeated payload workload it was
  742,739,968 bytes (about 708 MiB). Kernel OOM counters were zero and all
  containers were running with no recorded OOM kill at every checkpoint.
  Per-container cgroup peaks before reboot were bridge 88,719,360 bytes,
  worker 405,790,720, Authentik server 571,547,648 and PostgreSQL 201,924,608.
  These individual peaks are not simultaneous aggregate memory usage. This
  qualifies this workload on `t3.small`, not `t3.micro` or arbitrary larger load.
- Cleanup evidence: the successful run's fixture checked runtime/builder
  stack deletion, generated secrets, two distributions, SSM association,
  terminated instance, its recorded root disk and network interface, builder
  project/log group, ECR repository and dedicated source bucket. Independent
  checks confirmed both attempts' four stacks reached `DELETE_COMPLETE` and
  both repositories/buckets were absent. The failed run's root disk/interface
  were also independently confirmed absent. The owner's manual deployment
  and Ireland resources were not modified.
- Supporting verification: CloudFormation validation and lint, the existing
  deployment script contracts extended for the new entry point (including
  unavailable issuer discovery and non-default instance type), five existing
  proxy/Compose regressions, 434 SDK tests, scoped type checks for hosted/CLI
  consumers, Python lint and 17 documentation preparation tests passed.
  Added the optional installation guide, discoverability, and BRG-026 plus
  deployment/testing specification updates. The existing two-host deployment
  helpers/templates, defaults and installation guide are unchanged from the
  baseline commit. No additional human acceptance is claimed by this E2E.

- Tested single-host runtime template SHA-256: `34b5ce28a5d2aca345143b62ab02cc263bc3b8821177c79b72fb2ecff9387e53`. The new profile/tests are left uncommitted for review; the requested pre-change baseline commit is `03a580c6`.

- Owner requested the single-server EC2 guide as the primary installation
  manual. Expanded `bridge-elixir/docs/ec2-single-host.md` with deployment
  settings, concrete first-user creation/password/group steps, local server
  and mobile login, maintenance and removal. Updated the package README,
  quickstart, documentation index, deployment references and site navigation
  so the main EC2 entry points lead there. The former guide remains a clearly
  labelled separate-server alternative. Removed optional-profile wording
  from the current deployment and testing specifications and updated BRG-026.
  This is a documentation change; no deployment or runtime defaults were altered.

### Stage D request and approval history — December 3–4, 2026

The owner explicitly accepts/checks step 9.2, keeps 9.3–9.6 unchecked, and
requests Stage D next. Steps 10 and 11 and retirement of the existing bridge
are authorized in scope. This changes ordering and the earlier legacy-bridge
preservation constraint; it does not mark the remaining deployment matrix
passed or authorize unrelated service changes.

The owner subsequently narrows the plan: do not increase instance capacity;
ensure enough swap, deploy and watch actual performance. The old hostname need
not be retained. Keep the reusable script limited to syncing files and
redeploying with Docker Compose, similar to the existing bridge workflow.
One-time DNS/Nginx/TLS setup is acceptable; do not generalize host administration.

Investigate and present the revised execution plan before implementation.
Keep actual host access and deployment values in private operator configuration,
not a server-named reusable deployment script. The owner subsequently clarified incremental execution: perform already approved
safe/additive operations in small observed chunks. Ask immediately before
potentially destructive actions: legacy deployment/domain removal and root
Nginx configuration installation/replacement. Show the commands and important
configuration inline; do not make a whole-batch review a prerequisite. General
step-10/11 authorization is already supplied.

- Stage D approval state before the exact-command checkpoints: steps 10 and 11 and legacy removal are
  authorized in scope. The owner approved this narrowed plan; precise
  destructive/high-impact command confirmation is still required by the
  sensitive-server instructions as clarified by the owner: safe additions
  proceed incrementally, while root Nginx changes and deployment/domain removal
  get immediate inline command/configuration confirmation.

### Stage D planning update — December 3, 2026

The owner explicitly instructed checking 9.2, leaving 9.3–9.6 unchecked,
starting Stage D, authorizing steps 10/11 and allowing legacy-bridge removal.
The current plan returns to Draft only for this material Stage D revision;
previously approved/completed work and notes remain recorded.

Read-only inspection used the authorized SSH target and AWS identity plus
an SSM `AWS-RunShellScript` payload containing only system/container/proxy
metadata reads. It confirmed the capacity, live-service, DNS, Elastic IP and
root-access facts recorded above. Public legacy health/capabilities passed
normal curl and project-Python certificate validation. The system Python's
stdlib CA lookup failed separately; no certificate validation was disabled.
No DNS record, Nginx file, certificate, container, instance size or live
application configuration was changed. The SSM inspection job itself is an
administrative command record, not a deployment.

The prior approved Stage D excerpt is preserved below for historical context;
it is superseded by the generic design/order above, not an additional active
sequence or a reinstated preservation/matrix gate:

> **Stage D — Isolated Ireland production demo.** Prepare local templates in
> parallel with steps 8–9. Do not deploy until all required matrix rows pass.
>
> 10. **Ireland isolated demo deployment preparation**
>     - Add a parameterized remote deployment path for the committed
>       Authentik/bridge Compose profile. Use independent demo values such as
>       `/home/irelandsrv/crystal-bridge-demo`,
>       Compose project `crystalbridgedemo`, bridge bind port `4001`, Authentik
>       bind port `9001`, and separate private secrets/volumes/backups.
>     - Add a separate Nginx site template and root-owned apply script that stage,
>       back up, install, validate, reload, and restore on failure without
>       modifying the existing `crystal-bridge.dynamicprogrammingsolutions.com`
>       site.
>     - Prepare Route 53 changes for the approved demo/auth hostnames to the
>       existing Ireland public IP. Inspect current DNS/Nginx/cert/container/port
>       state read-only before presenting exact mutation commands.
>     - Use AWS Systems Manager `AWS-RunShellScript` against Ireland instance
>       `i-0d675c4913029c747` in `eu-west-1` for root Nginx/certificate
>       operations; do not rely on passwordless SSH sudo.
>     - **Inspection checkpoint:** confirm the actual instance, DNS, SSM, disk
>       and memory capacity, ports, projects/volumes, Nginx sites, certificates
>       and original bridge baseline read-only under explicit permission. Treat
>       historical IPs, instance IDs and example ports as inputs to verify.
> 11. **Ireland deployment and production-domain verification**
>     - **Production change checkpoint:** present the two DNS records, demo-only
>       deployment, SSM root Nginx/certificate commands, validation, reload,
>       backups, bounded rollback and external verification as one change set.
>       Obtain explicit confirmation for the exact commands and effects.
>     - After the required exact-command confirmation, create only the two new
>       DNS records, deploy the isolated Compose project, and install/issue the
>       two Nginx/TLS hosts.
>     - Verify externally:
>       - `https://authdemo.crystallattice.dev/-/health/live/`;
>       - OIDC discovery, JWKS, device authorization, invitation flow, and
>         ten-minute token settings;
>       - `https://bridgedemo.crystallattice.dev/health`;
>       - bridge capabilities/authentication descriptor and WSS upgrade;
>       - account-authenticated server registration, owned-server discovery,
>         pairing-disabled proxying, cross-account isolation, restart, log
>         redaction, and backup/restore inputs.
>     - Confirm the existing production bridge still reports its prior health,
>       capabilities, DNS address, Nginx site, Compose project, and saved-pairing
>       behavior.

### Stage D scope correction — December 3, 2026

The owner rejects the previous Draft's resize prerequisite, hostname alias
and generalized host-administration design. Keep the existing instance, ensure
enough swap, deploy and watch performance. Retire the old hostname. The only
reusable deployment automation is source sync plus Docker Compose redeployment;
Nginx/DNS/TLS and other host preparation may be one-time operations.

The active design/order/checklist above now reflect that narrower request.
The initial swap proposal is an additional separate 2 GiB file if the existing
2 GiB baseline is unchanged, with persistence and disk checks; no swap or other
remote state has been changed in this planning revision. The prior approved
Stage D history and completed implementation evidence are retained. The plan
remains Draft for review, with the supplied scope/resource/hostname decisions
recorded as resolved rather than pending choices.

- Stage D execution resumed after the owner explicitly approved the narrowed
  plan. Scope/resource/hostname choices are resolved; concrete remote changes
  still wait for the required exact-command confirmation.

### Stage D preparation evidence and exact-command checkpoint

After the owner approved the narrowed plan, implementation of 10.2–10.4
completed locally. No production application, DNS, Nginx, certificate, swap
or instance setting has been changed. Steps 11.1–11.5 remain unexecuted.

- The public npm command now calls the generic remote-Docker deployer. Its
  prepared-project mode syncs committed source into an owned source-only
  directory, keeps private Compose files outside it, validates configuration,
  builds before replacement and recreates only bridge with no dependency
  restart. It rejects unknown arguments instead of deploying accidentally.
- Six filesystem/script regressions use real temporary Git repositories and
  rsync, a local SSH-command adapter, and recorded Docker/HTTP boundaries.
  They prove stale-source removal/private-state retention, failed-build
  behavior, ownership/private-path checks and unknown-argument rejection.
  They are local script evidence, not actual SSH/hosted deployment E2E.
- The mobile default now targets the new bridge. All 26 selected App bridge,
  mobile auth and callback component tests pass, including fresh global login
  before server selection. This does not claim signed-device acceptance.
- Combined script/proxy/docs preparation checks: 28 passed (6 sync/Compose,
  5 Authentik proxy and 17 docs preparation). ShellCheck, scoped strict SDK
  TypeScript checking, Ruff and diff checks pass. The real local Compose
  client renders the base and private override with four services, separate
  loopback ports and writable identity mounts outside the synced source.
- Candidate Nginx configuration passes target `nginx -t` using a seekable
  memory file and the existing certificate paths solely for pre-issuance
  syntax checking. The first stdin-only attempt parsed syntax but failed
  because Nginx reread the exhausted stream; it was corrected. Neither check
  installed/reloaded configuration or validated a not-yet-issued certificate.
- `integration:bridge:remote-auth` is implemented/type-checked and reuses real
  hosted admin/enrollment/PKCE, terminal login/persisted-credential CLI and
  production SDK isolation/large-body checks. It runs a reviewed project-only
  restart and refresh, then removes only its disposable Authentik fixtures.
  The actual hosted run is not run pending deployment. An unsupported Vitest
  `list` invocation accidentally reached its missing-config guard without
  network calls and was stopped; use the documented `run` script, not `list`,
  with this installed Vitest version. Do not count that attempt as acceptance.
- User/developer docs and BRG-027 record prepared-mode preview status and
  pending hosted evidence. No broad host-administration framework was added.

Private, ignored review artifacts are under `.crystal/bridge-demo-deploy/`:
`REVIEW.md`, target/runtime settings, private Compose override, DNS changes,
root phase shell files and matching SSM payload JSON, setup/acceptance/backup/
observation/retirement/rollback invocations. Secrets are generated once and
kept mode 0600 under a 0700 directory; they are not in ordinary output or SSM
payloads. Before proceeding, obtain exact-command confirmation of the reviewed
batch as required by the sensitive-server instructions. General step-10/11
and legacy-retirement permission must not be requested again.

The batch retains current RAM/instance type, adds a separate 2 GiB swapfile
if needed, creates only the two demo DNS/TLS sites, starts the independent
project, exercises normal redeployment and real hosted acceptance, records
approximately 30 minutes of post-deployment performance, and only then retires
the old container/hostname. The stopped legacy container/image/source and
certificate remain as bounded rollback inputs; no alias is created. Backups
include private configuration/media and a parse-checked PostgreSQL dump;
parse-checking does not prove a full database restore. Rollback retains all
identity data and extra swap and never forces swapoff or resizes/reboots the
shared host. Full Stage E native/social acceptance and 9.3–9.6 remain pending.

### Incremental execution clarification — December 4, 2026

The owner rejects reviewing/running the whole prepared command batch. Perform
approved safe additions incrementally and observe each outcome. Additional
confirmation is needed just before potentially destructive work: removing the
legacy deployment/domain and installing/replacing Nginx configuration with
root. Show the relevant commands and important snippets in the user-facing
message, not only file links. This clarification supersedes earlier batch-review
wording; scope and the narrowed plan remain approved.

The private one-shot apply wrapper is disabled. Runtime preparation is split
from Nginx setup so swap/backups/new directories can proceed without touching
live edge configuration. Root Nginx and final removal remain separate pending
checkpoints. Existing instance size, unrelated services and active swap are
preserved.

- December 4 incremental execution: fresh read-only baseline confirmed the
  original instance size and healthy legacy bridge. The safe runtime-only
  phase added a separate 2 GiB swapfile (approximately 4 GiB total, about
  2.8 GiB initially free), persisted it without disabling original swap, and
  created private backups/new project directories. Existing Nginx validation
  passed and no edge configuration was installed/reloaded. Root disk had
  approximately 8.6 GiB free afterward. Source/private configuration upload
  and real remote Compose validation succeeded; bridge image build is running
  with read-only performance observation. The legacy bridge remains running.

- December 4 safe phase completed: the bridge image built successfully under
  performance observation. Only the new demo A records were created and are
  INSYNC; the legacy A record is untouched. The three new identity/database
  containers started in the independent project. Initial migrations/bootstrap
  temporarily reported unhealthy and one local readiness request timed out;
  they subsequently became healthy without restart or configuration changes.
  Local discovery and managed application/group/invitation API checks pass.
  The application inventory check uses `superuser_full_list=true` because
  ordinary app listing applies access policy even to the administrator.
- No OOM kills occurred during preparation. Around 2 GiB swap remains free;
  the old bridge stayed healthy (observed local response times about 4–20 ms).
  Its Nginx configuration checksum remains unchanged and no new active Nginx
  site has been installed. The new bridge image is ready, but public TLS login
  and the full hosted E2E are not yet run. Preparation metrics are retained
  privately; resume observation for public activation and acceptance.
- Next checkpoint is only root Nginx installation/replacement, with commands
  and important snippets shown inline as requested. Do not ask for removal
  confirmation until the new deployment passes; do not resurrect the disabled
  one-shot apply batch.

- December 4: owner explicitly confirmed the Nginx-only HTTP bootstrap,
  certificate/HTTPS activation and renewal-hook commands shown inline. This
  does not authorize legacy deployment/domain removal; that checkpoint stays
  pending until the new deployment and observation pass.

### Public activation and hosted acceptance — December 4, 2026

- The owner confirmed the inline Nginx-only commands. HTTP bootstrap validation
  and reload passed; Certbot issued the two-name certificate, expiring March 4,
  2027; final HTTPS validation/reload and scoped renewal-hook installation
  passed. The old bridge's site checksum remains unchanged. Nginx reported a
  nonfatal protocol-options warning on an existing cloud virtual host; public
  routes and the existing bridge continued working. No unrelated site was
  edited and no whole-host restart occurred.
- Authentik public health, HTTPS issuer/discovery/endpoints and JWKS pass normal
  certificate validation. The new bridge starts healthy, advertises OIDC with
  pairing disabled and the intended public client. The actual documented
  `npm run deploy:bridge` path completed real SSH/rsync/Compose redeployment
  against it; identity state/private files persist outside the synced source.
- Gated `integration:bridge:remote-auth` collected and passed its one actual
  test in 207.122 seconds, exiting zero. It exercised real browser admin and
  invitation enrollment, direct creation/registration approval, PKCE grants,
  real terminal device login, saved-credential CLI registration, production
  SDK owner-only discovery/proxying, 2 MiB upload/concurrent downloads, scoped
  project restart and token refresh. This is hosted application acceptance,
  not native OS callback/UI acceptance or automated infrastructure provisioning.
- Independent API checks confirm cleanup of the three disposable users, one
  invitation, one registration flow and its write stage. Known bootstrap and
  current fixture credential values have zero exact matches in the new bridge/
  identity Docker logs. New Nginx access logs contain zero credential-query
  matches. No real user account, existing deployment or domain was removed.
- The first backup command returned successfully but artifact inspection
  exposed that Docker exec consumed the remaining Bash stdin: configuration
  and the database dump existed, but the file archive was missing. The dump
  now reads stdin from /dev/null. A second run completed the dump parse check,
  configuration copy and identity-files archive; all four files are nonempty
  and mode 0600 under the protected backup directory. Full database restore is
  not claimed. The incomplete first snapshot is retained privately as such.
- Existing Certbot renewal timer is active; the selected webroot renewal
  configuration and conditional reload hook are verified. The legacy
  certificate SAN contains only the legacy hostname, so disabling its renewal
  later will not affect another hostname. Its key/certificate and stopped
  container/image/source remain intended rollback inputs.
- Post-acceptance performance observation is in progress. Do not mark 11.3
  complete or retire the old deployment before the observation result and
  separate inline destructive-operation confirmation. All 9.3–9.6 checkboxes
  remain pending, as do the native/social/provider-owner checkpoints.

### Observation complete; legacy retirement awaits confirmation

- The first long-running local collector ended without its summary; its raw
  samples were retained. Two shorter successful bounded runs completed the
  evidence rather than counting the interrupted command as a passing check.
  The combined dataset has 60 samples and 31.84 minutes of measured intervals
  across 41.98 elapsed minutes, including a 608-second logging gap. The gap is
  explicit; this is sampled operational observation, not continuous uptime or
  aggregate-memory profiling. Cumulative OOM/restart/start-time checks also
  cover the interval.
- No health/probe failures or OOM kills were recorded. Minimum available RAM
  was 243 MiB; minimum free swap 1,977 MiB. Maximum sampled public health times
  were 1.526 s (Auth), 0.880 s (new bridge), 1.084 s (legacy). Every sample has
  all four new services healthy, no OOM state, and unchanged restart/start
  identity; unrelated running workloads retain their start identities.
- EC2 remains running as t3a.small with the original Elastic IP. The legacy
  site checksum and DNS A record remain unchanged, and it still reports two
  active registrations. The new bridge is healthy with no remaining fixture
  registrations. Public docs/specifications now record the real prepared-mode
  deployment and automated hosted evidence rather than preview status.
- Protected server backups are complete and mode-checked; an additional
  private off-host copy of database, configuration and identity files is
  format-checked locally. The first partial server snapshot is explicitly
  flagged INCOMPLETE, not removed. Credentials were not printed or passed
  through SSM payloads.
- The legacy Nginx file's map variable has no references outside that file,
  and the legacy certificate covers only its own hostname. Retirement can
  target only its container, enabled-site symlink, renewal configuration and
  exact DNS A record. Existing source/image/certificate and the stopped
  container remain bounded rollback inputs; no alias is planned.
- Ask the owner immediately before that destructive retirement, showing the
  actual root commands and full DNS DELETE data inline. Do not execute it
  under the earlier Nginx-only confirmation. After confirmation and verification,
  finish 11.4/11.5 and hand off regular-user desktop/device acceptance in 12.
  Steps 9.3–9.6 and all remaining native/social/release gates stay unchecked.

- December 4: owner explicitly confirmed the inline legacy-only retirement
  commands. Fresh preflight confirms new bridge/Auth health, unchanged exact
  legacy DNS data and the guarded root payload before execution.

### Stage D verified handoff — December 4, 2026

- The owner explicitly confirmed the inline legacy-only destructive commands.
  Fresh preflight matched the exact A record and guarded root payload. The
  legacy container is stopped, its enabled Nginx site is removed and its
  renewal configuration is backed up/disabled. Nginx validates and reloads;
  the original source/image/certificate and stopped container remain available
  for bounded rollback. No compatibility alias is configured.
- The exact legacy A record DELETE reached INSYNC and Route 53 returns no
  record for that hostname. The new bridge and identity HTTPS health and
  authentication descriptor pass after retirement. All four new services are
  healthy; the other 19 running containers preserve their start identities.
  Kernel OOM count remains zero, instance type/RAM is unchanged, and roughly
  2 GiB swap remains free. No unrelated service or domain was removed.
- Steps 11.4/11.5/11 and Stage D are complete. Native terminal/desktop/device
  human acceptance is next, then social-provider ownership/configuration and
  invited-release gates. Steps 9.3–9.6 remain unchecked and required later.
- One owner-only acceptance invitation is created for the managed enrollment
  flow, single-use with explicit 24-hour expiry, and saved mode 0600 as
  `.crystal/bridge-demo-deploy/owner-invitation.txt`. No URL/token appears in
  this task or ordinary output and no email was sent. The owner chooses their
  own regular credentials on redemption and receives `bridge-users` through
  the managed flow. Do not treat this as approval to send cohort invitations.
- Pinned API schema facts for later administration work: invitation `name` is
  slug-validated; use `expires` for an explicit timestamp. The legacy `expiring`
  field is absent from the creation schema. Preliminary schema/name validation
  attempts were rejected before creation; the successful invitation uses only
  supported fields. The user manual now gives a valid example name.
- Handoff: open the private invitation in a private browser window. Configure
  the local server with the new bridge WebSocket URL and update any old project
  profile override. Desktop can initiate login through that local server.
  On the current mobile build, add the new bridge explicitly, log into the
  same regular account before selecting a server, and confirm owned-server
  connection and logout/relogin. Current source defaults to the new hostname;
  existing saved URLs are not rewritten automatically. Keep actual human
  checkboxes incomplete until the owner reports acceptance.

- December 4 owner feedback after the desktop/iOS acceptance handoff: "It works
  well." Record this as positive human confirmation of the deployed login flow.
  The message does not enumerate device-specific variants or logout/relogin,
  so do not infer Android/social or every granular scenario from it. The owner
  next asks how routine deployment works from the current repository; explain
  the private target settings, committed-source boundary, SSH/Compose bridge-only
  redeploy and separate one-time host/identity administration.

- Routine deployment now loads `.crystal/bridge-deploy.env` from the checkout
  automatically through `npm run deploy:bridge`. The generic settings example
  and user guide describe setup. The current checkout has an ignored local
  file for the deployed bridge. Local npm/SSH-adapter regression tests verify
  automatic loading and that absent settings or a missing target stop the
  command before connecting, even with an inherited SSH target. No live
  redeploy was made for this configuration-loading change.

### Stage E hosted phone acceptance and handoff — December 4, 2026

- The owner explicitly confirmed the phone connection on the public deployment.
  This covers the hosted phone connection. Desktop acceptance and other
  device variants are tracked in the Stage E checklist.
- The desktop acceptance instructions and Apple/Google registration details
  were supplied during the handoff. Their procedures are part of step 12 in
  the [Implementation order](#implementation-order).
- The owner explicitly assigns account-disablement verification to automated
  integration/E2E and defers it from the immediate work. Continue to distinguish
  the existing ten-minute access-token lifetime from the unused enrollment
  invitation expiry. The test invite used 24 hours. Invitation operator workflow
  and a longer configurable lifetime belong in the admin CLI follow-up.

### Stage C deployment matrix run — December 4, 2026

- Prepared a private detached runner at `.crystal/bridge-matrix/run.py`. It
  pins a Git checkout, records per-row status and logs, and checks ownership
  before tearing down unique disposable AWS resources.
- Validation of the temporary runner passed against actual local single-node
  Compose (including restart/resume and static-token six-digit pairing), the
  documented HAProxy cluster (including backend on node 1/client on node 2,
  large-body proxy and resume), and Authentik Compose (real browser enrollment,
  terminal login, pairing disabled/required and account isolation). Cluster
  initially collided with a fixed local port; the fixture now publishes its
  three listeners on temporary loopback ports and the rerun passed. Local
  disposable containers, networks, database volumes and build tags were
  verified removed before the AWS run.
- On the owner's request, launched the detached runner with
  `.venv/bin/python .crystal/bridge-matrix/run.py --background`.
  Run `cl-oidc-e2e-4febece506` used commit `259f584c` in
  `us-east-1`. The private run directory is
  `.crystal/bridge-matrix/run-20261204-141255Z-c97a5e/`, with `status.json`,
  `run.log`, and `exit-code`. The run finished with exit code `1` after two
  AWS rows failed.

| Step | Run result | Evidence or remaining work |
|---|---|---|
| 9.3 Combined EC2 | Failed before deployment | The orchestrator CodeBuild job failed in `prepare_cloud_runtime_build_context.py`. Diagnose the build failure and rerun the documented combined deployment and public E2E. |
| 9.4 Secure Fargate, generated endpoint | Failed on stop/start | The initial deploy and authenticated proxy checks reached the restart hook. Origin recreation failed when CloudFormation could not find the Cloud Map namespace for `DiscoveryService`. Diagnose and rerun recovery on the generated endpoint. |
| 9.4 Secure Fargate, custom domain | Passed | Authentik browser/terminal login, SDK proxy access and account isolation, and stop/start recovery on the disposable HTTPS/WSS hostname. |
| 9.5 Public-task Fargate | Passed | All four applicable compatibility cases passed with disposable fixtures. The external-mode restart test was skipped. |
| 9.6 Local single-node and cluster Compose | Passed | Single-node including static-token pairing and resume. Cluster included proxying across the two nodes. |
| 9.6 Local Authentik Compose | Passed | Real enrollment and terminal/SDK login, account isolation, and both pairing policies. |
| 9.6 Generic remote Docker | Prior Stage D evidence | Stage D verified actual SSH/Compose redeployment and public Authentik/SDK acceptance. The matrix runner did not redeploy the demo. Resolve the isolated-host acceptance row against its stated scope. |

The disposable Authentik fixture passed. The runner verified AWS teardown,
and independent CloudFormation history showed `DELETE_COMPLETE` for all 11
stack records. The test DNS alias, source artifacts, repositories, and local
Compose resources were handled by the runner's scoped cleanup. The failed
rows remain open. The 9.3–9.6 completion marks are preserved from the owner's
Stage D handoff. This table records the subsequent automated results.

### Stage E server login and Desktop session-list report

The owner reports that server-side bridge login stays active only briefly.
The duration and cause have yet to be verified. Once the server is logged out,
sign-in from the Desktop session list fails. The owner requests a notification
with an actionable follow-up using the notification contract already available
in the mobile app. The fix is tracked in step 12.

### Stage E login recovery and account UX investigation — December 4, 2026

- Committed the preceding task reorganization as `27fb35bf` (`Organize bridge
  release task stages`) before this investigation, including task 177's
  invitation decision/facts placement. Unrelated terminal work was excluded.
- The owner requests diagnosis/fix of short server login, Sessions-triggered
  login and a standard actionable notification, plus configurable global
  Authentik login and conventional mobile account placement/profile isolation.
  The proposed Stage E revision is Draft for review, leaving prior completed
  stages and evidence intact. This investigation changes no runtime or live
  identity-provider configuration.
- Verified blueprint configuration: access-token validity is ten minutes,
  refresh-token validity thirty days. The plugin refreshes on token-provider
  access, but `_credential_status` checks only access expiry. A temporary
  isolated diagnostic proved `check_status` reports `expired` without making
  a refresh request, although the token-provider path successfully refreshed
  the same synthetic saved credential. This establishes a status defect, not
  the complete cause of the owner's observed registration loss.
- Verified Sessions action gap: `bridge_login` is an ordinary application
  action without a completion/polling declaration; the CLI binding carries
  the foreground contract. `login_start` itself starts no worker, and the
  device-code exchange currently occurs only inside `check_status`. The
  generic application action runner performs one call and renders the result.
  Notifications and Sessions must share a real completion lifecycle.
- Verified mobile account coupling: `accountBridgeUrl` chooses the active bridge,
  typed bridge URL or first saved bridge, then the default bridge. Account keys
  already use issuer/client, but login takes a bridge URL and the Home
  Connections header owns login/logout controls. The Home header has an
  unused `home-account-slot`. Existing notification hosts are backend-scoped;
  pre-connection account recovery needs an explicit local dispatch path.
- Verification: the five existing Python bridge-client authentication tests
  passed, including mocked channel-close/reconnect with a refreshed token.
  The combined plugin/client pytest invocation failed during collection
  because this virtual environment lacks the `bridge_auth_app` package; it
  is not counted as a pass and no dependency was installed during planning.
  The plugin diagnostic loaded its source explicitly into a temporary local
  process and used only a temporary credential file. Real expiry/refresh and
  native UI regression evidence remain execution work.
- Apple build blocker: the reported HTTP 403 names a required agreement. Apple
  Developer Account Help assigns program-agreement acceptance to the team
  Account Holder, who can review the Developer account agreement banner and
  App Store Connect Business/Agreements. The exact pending agreement and team
  cannot be determined from the error alone. No signing configuration,
  certificate or Apple account state was changed.

### Stage E owner refinement: Desktop browser login and postponed account menu — December 5, 2026

- The owner accepts retaining the current connected-server Desktop flow with
  an actionable standard notification. The broader Desktop account experience
  is postponed; its eventual Accounts icon belongs at bottom-left following
  VS Code. This resolves the prior Desktop-versus-mobile scope question.
- The owner selects the existing Codex/Anthropic browser pattern for Desktop
  bridge login: a Desktop-owned listener and the system browser return the
  authorization result to the originating Python server. This supersedes the
  previous Draft proposal to use server-managed device-code polling as the
  primary Desktop path. Terminal device authorization remains supported.
- Investigation confirmed that the native macOS adapter already supports
  one-shot prepare/present/consume/close and that the shared controller preserves
  exact connection/session binding and reconnect reconciliation. Its current
  start/status/cancel and callback routes require a session, so bridge login
  needs an explicit application-scoped extension rather than a synthetic or
  arbitrary chat session.
- The repository's Authentik blueprint already declares authorization-code
  and refresh grants plus strict `http://localhost:1455/auth/callback` and
  `http://localhost:1457/auth/callback` redirects. Reuse those declared listener
  choices; verify the effective descriptor/provider in the local integration
  fixture before hosted acceptance. No live provider change was made.
- “Pass credentials to the server” is implemented by forwarding the opaque
  callback URL with its temporary authorization code/state. The server retains
  PKCE material and performs validation, token exchange and secure persistence.
  Desktop does not collect the password or store refresh credentials.
- The owner also requests the server bridge-login action be pinned by default.
  Existing Sessions header defaults are hardcoded to Settings/Refresh/New
  session; shared pin persistence already distinguishes untouched defaults from
  explicit user choices. The original proposal called for plugin-declared
  pin metadata. Subsequent code inspection confirmed the existing header
  defaults already accept the bridge action key; the current 12.2 plan uses
  that one-line addition.
- Updated the current design, ordered step 12.2, requirements, checklist and
  verification while preserving earlier evidence and operator instructions.
  This refinement changes the task plan only; native/application scope,
  notification integration and default pin remain implementation work.

### Stage E execution order approved — December 5, 2026

The owner directs **12.1 → 12.3 → 12.2**, one at a time, with automated E2E,
Detox and XCTest for each. The revision is Approved and 12.1 is in progress.
Keep 12.3 and 12.2 unstarted until the preceding step's verification passes.

Step 12.1 execution tasks:

- [x] Reproduce stale/short login through real local Authentik and the registered
  Python server; record the actual failing boundary before changing it.
- [x] Fix saved-credential status/refresh, concurrent renewal and failure
  classification without changing token lifetimes or the login UX.
- [x] Verify ordinary expiry, refresh persistence, restart and outage recovery
  through the production registration/discovery/proxy path.
- [x] Run Detox and XCTest against real backends and production action/status
  components; record the real-flow boundary and native results explicitly.
- [x] Update affected current docs/specification evidence and close only 12.1.

### Step 12.1 reproduction and implementation — December 5, 2026

- A fresh local deployment of the maintained Authentik/PostgreSQL/bridge Compose
  profile and normal Chromium-approved terminal device login reproduced the
  false expiry state. With the bridge stopped and the actual access token
  expired, the public server status action returned `expired` /
  `reauthentication_required` despite a valid refresh grant. No credential file
  was modified to manufacture expiry. Saved-token registration itself already
  reconnects on channel expiry; this evidence identifies a misleading account
  state rather than proving the user's grant was actually revoked.
- Five regression assertions failed before the fix: status did not renew,
  temporary provider failure looked like logout, proactive renewal discarded
  usable access, 30-second grants refreshed on every read, and logout could be
  undone by in-flight refresh. Fourteen focused plugin/Python bridge tests now
  pass. Provider errors are redacted and distinguished from refresh denial;
  renewal and logout share serialization, and short grants use a smaller
  proactive margin. Deployed ten-minute/thirty-day defaults are unchanged.
- The real fixture then passed expired-credential status renewal, recovered
  account-filtered registration after the bridge outage, and process restart
  using the same persisted grant. Fixture resource names/ports are isolated.
- Added shared real-flow infrastructure under `test/fixture/bridge-auth/`, an
  iOS Detox test and a macOS XCTest driver/test using production connection
  setup, Sessions action and action-result presentation. They cover actual
  expiry, bridge/provider outage, recovery and restart, followed by production
  SDK discovery/authorization/proxy verification. Native evidence is pending.
- The simulator Release build succeeded. First XCTest execution reached the
  production Connections menu but failed because its native menu was queried
  as a button; the test selector was corrected to `menuItems`. This run is not
  counted as successful. The iOS run uses a dedicated test simulator, without
  replacing the owner's booted simulator or installed Desktop application.
- Current verification setup: `/tmp/crystal-bridge-auth-121-baseline-2` is the
  private disposable fixture, and temporary `/tmp/bridge-auth-121-*` logs hold
  build/test output. These local operational paths are diagnostic evidence,
  not deployment configuration. No AWS or live-demo operation was performed.

### Step 12.1 automated gate complete — December 6, 2026

- **Detox:** `detox:test:bridge-auth:ios` passed (one test, 199.4 seconds total)
  on the dedicated iPhone 16e simulator. The production connection wizard,
  Sessions status action and result UI verified real 30-second access expiry,
  bridge outage, provider outage with a retained login, recovery, and process
  restart. Production `HttpBridgeTransport` discovery, authorization and proxy
  checks passed after recovery. No fabricated server access token or forced
  credential-file expiry was used.
- **XCTest:** `test:macos-ui:bridge-auth` passed (one native test, 130.6 seconds;
  host suite 182.3 seconds). The packaged Release app uses an isolated bundle
  identifier, production connection editor/row, Sessions action and native
  result window. It verified the same real expiry/outage/recovery/restart path,
  followed by successful production SDK proxy verification. This is native
  UI plus real backend/identity/bridge E2E, not a deterministic native harness.
- **Focused checks:** 14 plugin/bridge-client pytest tests, strict TypeScript
  checking of the shared fixture and native driver, Ruff and diff checks pass.
  The plugin README, bridge authentication specification and BRG-023 evidence
  now describe the verified credential lifecycle. The aggregate requirement
  stays incomplete because new browser initiation and notification work belong
  to 12.2.
- Test infrastructure findings: ordinary Debug Desktop startup selects Metro;
  the E2E uses packaged Release. The XCTest runner is sandboxed and cannot
  operate Docker. A separate key-protected host-side loopback fixture controller
  orchestrates only its recorded disposable deployment; application actions
  continue through normal production APIs. This leaves production entitlements
  intact. iOS tests wait for normal modal transitions before tapping. Earlier
  failed setup/selector/orchestration runs are not counted as passes.
- Reproducible commands are in `test/fixture/bridge-auth/README.md`. Temporary
  logs are `/tmp/bridge-auth-121-detox-4.log` and
  `/tmp/bridge-auth-121-xctest-release-5.log`. No commit or live deployment was
  made. Step 12.1 is complete; 12.3 is next and 12.2 remains unstarted.

### Step 12.3 implementation started — December 6, 2026

12.1 passed its gate before this step started. Mobile now has a candidate
issuer-based account manager, public persisted issuer/client settings, a
Home-header account menu, per-bridge login entry points and local standard-banner
recovery. The global action no longer chooses the active/first saved bridge.
Existing manager/App bridge component coverage passed (25 tests) and the mobile
TypeScript check passed during wiring. New profile-isolation tests and real
native browser coverage are in progress; 12.3 remains incomplete.

Use iOS XCTest for complete Authentik browser authorization and profile-isolation
acceptance, and Detox for production settings/account/bridge entry points and
canceled-login recovery. This mobile-only change needs a mobile XCTest target;
Desktop's postponed independent account UI remains out of scope. Use a disposable
HTTPS identity fixture and trust its generated CA only in the dedicated test
simulator and fixture processes, retaining normal TLS verification. The local
bridge frontend may retain its documented loopback HTTP development profile.
No live/demo identity configuration or owner certificate is changed.

### Step 12.3 verification status — December 7, 2026

- The mobile implementation now includes persisted issuer/client settings,
  the top-right account menu, bridge-specific login in connection entries
  and Sessions, and client-owned standard login banners. Credential routing
  checks issuer/client and compatible audience/scopes. Logout and native
  credential writes are serialized per profile.
- Five focused mobile Jest suites passed with 34 tests. The subsequent
  eight-test profile suite passed with the added in-flight credential-write
  regression. Mobile TypeScript and diff checks pass.
- The disposable HTTPS fixture has two issuer origins and two servers
  registered through normal CLI login. The latest iOS XCTest completed the
  primary global Authentik sign-in, verified its account identity, entered
  the separate bridge address and reached its real provider password stage.
  The browser did not complete that second authorization within the test
  deadline. The overall XCTest run failed. Detox has exercised settings
  persistence and the global issuer launch, but its complete 12.3 test has
  not yet passed.
- Step 12.3 remains open for both native gates, separate-account discovery
  and logout-isolation evidence, and fixture cleanup. Step 12.2 has not
  started. The fixture and working changes are local and uncommitted.

### Owner review checkpoint and local join rejection — December 7, 2026

- The owner clarified that each stage step requires their verification after
  its automated gate. Pause 12.3 at the 12.1 handoff and preserve its existing
  working changes. No rollback or live deployment was requested.
- Local server logs report `bridge_channel_join_failed:authentication_required`.
  The bridge answered the WebSocket join but the request supplied no access
  token. The home configuration targets the demo bridge and includes the auth
  plugin. Its saved access token had expired and a refresh credential is still
  present. The logs do not establish why renewal did not yield an access token.
- The 12.1 runtime fix is in the Python bridge-auth plugin. The committed
  `bridge-elixir` tree has no differences from `259f584c` and the current
  uncommitted bridge-side edit only changes a browser test helper. The
  configured npm deploy archives committed Elixir source. Redeployment would
  not deliver the Python fix; recover with server-side sign-in and restart
  the Python server from the source checkout for the 12.1 check.

- **12.1 owner handoff, December 7:** After the owner stopped the three
  retrying clients and the EC2 credit setting changed to Unlimited, the owner
  confirmed login works. The running local server uses the source checkout's
  bridge-auth plugin. The credential issued at 10:59:08 UTC had its first
  access-token expiry at 11:09:08 UTC. Leave the owner checkbox open until
  the owner can reach the server through the bridge after that boundary
  without signing in again.

- **12.1 renewal and phone feedback, December 7:** The owner reported that
  the phone prompted for its own login after the outage and that the expiry
  UX worked well. The same local Python server process was still running at
  11:22 UTC. Its stored credential showed a new issue time of 11:19:14 UTC
  and expiry of 11:29:14 UTC, beyond the original 11:09:08 UTC expiry.
  No additional expiry wait or mobile app update is needed for this check.
  The owner subsequently confirmed opening a session through the bridge from
  the phone and authorized proceeding with 12.3.

### Step 12.3 mobile account handoff

The owner accepted 12.1, committed separately as `3d47fb17`. Step 12.3 is
implemented and its automated gate passed on December 7, 2026. The owner
subsequently accepted the mobile build. Step 12.2 has not started.

- iOS Detox passed (70.9 s) on a fresh simulator. It saved and reopened the
  issuer setting, opened real global authorization without a connection, and
  used the login-required banner to reach the separate bridge's issuer.
- iOS XCTest passed (251.9 s) using the production system browser, native
  callback, Keychain, real Authentik and three local Elixir bridges. The
  global user discovered its server on the primary bridge and accessed the
  directory of a second bridge sharing the same issuer/client without another
  sign-in. A third bridge used a separate issuer and user. Global sign-out
  left its connection usable. XCTest found the row and Sessions login
  controls and created a real session after logout. The host runner verified
  the secondary server's session count increased. The combined suite exited
  successfully, including the final SDK proxy check.
- Android Detox passed on API 35 (56.3 s). It exercised persisted settings,
  discovery and login from the standard banner through the platform's
  browser handoff. Full password entry and callback completion were
  verified by iOS XCTest.
- All 35 focused mobile tests and 76 shared UI tests passed, with mobile
  and native-driver TypeScript checks. The browser test uses the keyboard
  Return action on the password form. The connection wizard can scroll its
  controls into view, and banner follow-ups expose stable native identifiers.
  The fixture guide documents repeatable [iOS and Android commands](../../test/fixture/bridge-auth/README.md#mobile-account-profiles).

**Physical iPhone check.** The signed Release device build uses the installed
app's bundle ID. Its development provisioning profile includes the paired
iPhone. From the repository root, install it over the existing copy:

```bash
xcrun devicectl device install app --device "Zoltan Laszlo’s iPhone" \
  mobile/crystal-lattice-control-rn/ios/build/Build/Products/Release-iphoneos/CrystalLattice.app
```

1. Open Home's top-right account menu before opening a server. Verify it
   shows the current account and issuer, or sign in there if needed.
2. Open **Account settings**. Check the full issuer and public client ID,
   save, close, and reopen. The demo default is
   `https://authdemo.crystallattice.dev/application/o/crystal-bridge/`.
3. Use your saved bridge entry and Sessions to find their contextual login
   actions and open an existing session. The Connections header offers
   **New connection**. If testing signed-out recovery, use **Log in** in the
   banner and reconnect. If another issuer is available to you, sign in
   there and check that Home still shows the original account.

No hosted deployment or signing-provider change is needed for this review.


### Step 12.1a server renewal and recovery

The Python server and credential plugin now coordinate rotation across
processes, renew an idle login, and distinguish a lost grant from an outage.
In the disposable two-server test, Phoenix observed two channel expirations
per server and Authentik received two shared renewals. After Authentik revoked
the grant, repeated status reads caused zero additional token requests or
joins. A separate CLI login restored discovery and `/api/hello` through both
running processes. With status polled during 19-second outage windows, the
fixture reverse proxy counted two additional bridge attempts and three
additional Authentik token attempts after the first failure. Proxying recovered
automatically after restoring each service. The harness and repeatable commands
are in `test/fixture/bridge-auth/README.md`.

Verification passed with 50 focused Python tests, focused Ruff and Pyright,
iOS Detox (272 seconds) and macOS XCTest (204 seconds for the host suite).
The disposable deployments and test simulators were removed.

**Owner checkpoint.** Restart the Python server from this checkout with its
normal configuration (`npm run server:dev` for the development server). Leave
it idle across at least one ten-minute demo access-token expiry, then open an
existing session through the bridge from the phone. If it asks for sign-in,
leave the server running and use `crystal-lattice auth login bridge` from a
second terminal in the same project with the same configuration. Look for one
`Bridge reconnected` message and open the session again. Forced revocation and
outage recovery were exercised on disposable services. No demo disruption,
phone reinstall or bridge redeployment is needed.


#### Desktop-initiated recovery reported at the 12.1a checkpoint

The owner saw **Bridge sign-in required**, completed verification from Desktop,
and still could not connect after a Python server restart. The local store had
a pending-login marker and no credential. The earlier acceptance test used the
CLI, whose status polling performed the device grant exchange. Desktop opened
the verification URL but did not make those calls.

The Python server now owns polling through approval and persists the resulting
credential when the action window closes. On loss of its renewable login it
closes the old channel, waits for the saved credential and registers again.
The Desktop display offers **Open login** with a complete verification URL;
providers requiring manual entry also get **Copy code**. CLI clients can
still read the provider's user code in the structured action response.

Verification passed with 51 focused Python tests and native macOS XCTest.
XCTest invoked the real Desktop logout and login actions, verified **Open
login** and the absence of **Copy code**, closed the window, and authorized
the verification URL in Chromium. The production SDK proxied a request before
any further status action and again after a Python server restart. iOS Detox
also passed its expiry, outage and restart regression. The simulator test now
verifies the manual port before connecting; initial runs were timing out in
startup or submitting port 8080 instead of the fixture port.

**Owner retest:** Restart the development server from this checkout, connect
Desktop directly to it, and start a fresh **Log in to bridge** attempt. Choose
**Open login**, finish in the browser, and watch for **Bridge reconnected**.
Open a session from the phone. The existing Desktop and phone apps can be used.
The owner confirmed the retest worked on December 10, 2026, completing 12.1a.
Step 12.2 is next in the implementation order.


### Step 12.2 Desktop browser login and notification

The Sessions header and the server's application banner both target the
`bridge_auth` plugin's `application_browser_auth` declaration. Desktop binds
its native receiver before authorization. The Python server owns the verifier,
validates the callback, saves the grant and resolves the notification. Terminal
and older clients can still use the device flow.

The disposable `check-browser-login` test completed two successive logout and
sign-in cycles with real Authentik and Chromium. Each cycle used the public
notification snapshot and action declaration, a real localhost redirect, server
code exchange and a proxied request. The test verifies a distinct notification ID
for each logout and resolution of that same ID after login. It caught an earlier
lookup that included resolved records and suppressed the second banner.

Verification also passed for 57 focused Python tests, 30 shared browser-auth SDK
tests, 22 Desktop component tests and five Desktop/HTTP integration tests. These
include a rendered banner invoking the native adapter with no chat session, a
pinned Sessions button targeting the connected server, and the existing provider
login consumers. The final iOS Release build and Detox bridge expiry, outage
and restart regression passed. The disposable fixture, including its private
credentials, all Compose containers, networks and volumes, and the isolated
iOS simulator were removed. Focused SDK TypeScript, Desktop TypeScript,
Python type checks and focused Ruff passed. Broad SDK type checking still
reports test-typing errors, and the full Python server file has existing
route redeclarations and an optional action-ID type error. The packaged macOS
XCTest build succeeded. Execution stopped before UI
assertions because macOS reported a locked console and XCTest could not activate
the test app. With the Mac unlocked, rerun from the repository root:

```bash
npm --prefix desktop/crystal-lattice-control-desktop-rn run test:macos-ui:bridge-auth
```

The December 11 native run starting at 10:30 CET reached the first logout.
The server returned the active notification and the pinned header button was
visible. XCTest timed out waiting for the banner button before either browser
login began. Home had no connection notification rail. The HTTP regression
now renders the production Home view with empty collections, receives the
server's banner and invokes its login button. It reproduced the missing
button before the fix and passed after Home mounted the shared rail above
its scrollable content.

The corrected packaged XCTest completed both entry points unattended in Safari.
XCTest obtained the regular account from the disposable fixture, verified the
browser's origin, filled the visible Authentik fields, and followed the callback
through the Mac listener to the Python server. The test waited for registration,
proxied through the bridge, checked that each banner resolved, and verified
access again after server restart. The server did not require a chat session.
The Home and notification suites passed 11 Desktop component tests and four
real HTTP integration tests for the correction. Desktop TypeScript also passed.

The ordinary `test:macos-ui:bridge-auth` command also passed from a fresh
local deployment without human input in 411.7 seconds (193.8 seconds inside
XCTest). The run opened Safari, entered the disposable password on the fixture
origin, exercised both entry points and cleaned up its Compose resources.
The Xcode result is `Test-CrystalLatticeControlDesktopRN-macOS-2026.12.11_11-14-20-+0100.xcresult`
under Desktop's `build/bridge-auth-session/Logs/Test/`.

For owner acceptance, build Desktop using [Build and test Desktop](#build-and-test-desktop),
restart the local Python server with `npm run server:dev`, and connect Desktop
directly. Sign out and complete one login from the Sessions header and a second
from the banner. Keep the status window open while signing in. Check that the
banner clears and the phone opens a session through the re-registered server.
The 12.2 automated gate is complete. Owner verification is the next checkpoint.


### Step 12.2a fresh sign-in, recovery and Crystal Lattice identity

Execution approved in this conversation, including confirmation before recovering
as another account and the Authentik branding change on the existing host.
12.2b remains approved but unstarted until the owner's 12.2a verification.

The server stores successful-login identity separately from an access grant, in
its private shared credential-store boundary. The phone stores equivalent
profile history in Keychain. Explicit logout clears history; grant rejection
preserves it. The Authentik adapter reads the public Brand's user-switch flow,
then resumes the original PKCE or device-verification URL through its relative
`next` parameter. Recovery uses ordinary authorization and a shared system
browser session. Other OIDC issuers receive `prompt=login` for fresh sign-in.

The new `crystal-lattice-login.yaml` blueprint selects the bridge's account-switch
flow and brands sign-in. It reuses the configured default identification,
password/source policy, MFA and login stages. The public bridge descriptor and
issuer/client profile boundaries are unchanged. Older deployments must include
the new blueprint and media assets when updating their deployment source.
Both AWS identity source archives now include these runtime inputs.

Different-account recovery stages the new grant in attempt memory. Desktop uses
a standard application notification and `run_action` follow-ups; terminal uses
its existing foreground continuation protocol. The phone asks through a native
confirmation dialog. Cancellation, logout, replacement and expiry prevent the
staged grant being committed. A discovered socket defect also needed correction:
a quick logout/login could leave the server socket registered as the old account.
The credential watcher now reacts to local file replacement and rejoins with the
accepted token. This was reproduced and checked through real account discovery
and proxying.

The disposable real-Authentik test completed consecutive explicit logout/login
cycles across two users, SSO recovery without credentials, different-account
recovery with both cancel and accept, and recovery after clearing browser cookies.
The test uses actual browser forms, PKCE callbacks, issuer revocation, public
application actions and bridge proxying. No hosted account was created for these
tests. Native and remaining verification results are recorded as they complete.

Branding was applied to the deployed instance after a private snapshot under
`/data/backups/crystal-lattice-branding/`. The additive sign-in blueprint passed
validation on the deployed `2026.8.5` and was applied without a service restart.
It is synced to the current deployment's blueprint directory. Browser checks
verified the logo and title, the absence of the Authentik footer, light/dark
variants and a 390px phone layout. Review images are local generated artifacts
under `artifacts/bridge-login-12-2a/`.

The packaged macOS build succeeded. Its latest UI run could not activate the test
app because the Mac console was locked; it did not run the new UI scenarios.
The iOS shared browser now has the standard first-use domain-consent prompt.
The Detox fixture is being updated to accept that actual system prompt before
checking the issuer request. Keep the 12.2a automated gate and owner checkpoint
open until these checks finish.


Focused verification: 66 Python bridge-auth, client and settings tests passed;
23 mobile account tests passed; mobile TypeScript and focused Python type checks
passed. The isolated recording-AWS lifecycle contract passed for both EC2 paths,
Fargate policy and identity-host lifecycle, and now inspects the actual generated
identity archives for all runtime brand assets and the sign-in blueprint. This
was a local contract test, not a live CloudFormation deployment.


The expanded real test also completed the normal CLI device flow through a PTY,
including explicit logout against a warm browser and both answers to the
account-change continuation. This exposed and fixed an attempt-state error when
a headless CLI tried to publish a Desktop-only confirmation notification.
Browser attempts use that notification; device attempts use their normal
foreground display and continuation. The test allows ordinary refresh rotation
while checking that the issuer subject stays unchanged until acceptance.
The final complete browser/CLI run exited successfully.

Five Desktop/HTTP integration tests passed. The iOS account build subsequently
encountered an embedding-script `fork: Resource temporarily unavailable` under
host load. There were no remaining account-test simulators to stop. The runner
now accepts `ACCOUNT_XCODE_JOBS`; retrying with `ACCOUNT_XCODE_JOBS=1` reduces this
run's build concurrency without changing system limits or other workloads.


Final 12.2a verification recorded on December 12:

- 67 focused Python bridge-auth, client and settings tests passed, including
  account confirmation, concurrent cancellation and dismissed-notification cleanup.
- 23 mobile account tests, mobile TypeScript and focused Python type checks passed.
- Five Desktop/HTTP integration tests passed.
- The complete iOS native account XCTest passed with actual sign-in, two repeated
  explicit logout/login cycles, provider-side refresh-grant removal, process
  restart, shared-browser SSO recovery without credential entry, independent
  bridge profiles and session creation. The XCTest case took 445.0 seconds; its
  complete runner took 805.0 seconds. Result:
  `mobile/crystal-lattice-control-rn/ios/build/Logs/Test/Test-CrystalLatticeAccountUITests-2026.12.12_09-07-39-+0100.xcresult`.
- The separate iOS Detox entry/notification test and its XCTest system-consent
  helper passed through the real issuer paths. The complete runner took
  437.2 seconds. iOS's system-interruption handler stays installed until the
  authentication surface is available; the test waits for the account label
  to show successful recovery before opening its menu.
- The fixture uses Authentik's public refresh-token API's nested `user.pk`
  identity, collects all matching pages, and then revokes the owner's grants.
  Server CLI restoration reuses the existing workspace so deterministic agents
  and server configuration remain intact. These are fixture operations through
  real administrative and product APIs, without injecting a phone credential.
- AWS archive/lifecycle contracts passed locally with a recording AWS CLI;
  there was no new live CloudFormation deployment for this step.
- The hosted Authentik public Brand reports `Crystal Lattice` and
  `crystal-bridge-authentication`; the public bridge health remains healthy.
- The completed HTTPS fixture, its private credentials, containers, volumes,
  networks, bridge images and dedicated iOS simulators were removed. Failed-run
  fixture directories were removed only after checking their project labels.

The macOS packaged build passed, but its new 12.2a UI test did not run its login
scenarios because it could not foreground the app. A final console inspection
still reported `CGSSessionScreenIsLocked: true`. Leave that automated checkbox
open. With the Mac unlocked, run:

```bash
npm --prefix desktop/crystal-lattice-control-desktop-rn run test:macos-ui:bridge-auth
```

The planned Android browser scenario was not rerun in this step; the callback
adapter is unchanged and the shared login policy has unit and real Chromium
coverage. Keep the Android device/browser verification listed in the plan.
After the remaining automated checks, stop for the owner's 12.2a verification
before starting the already-approved 12.2b card-action changes. The iPhone needs
an updated native build for shared-browser authentication. The accepted 12.2
Desktop bundle can consume the new server declarations after the Python server
restarts. No bridge-service image update is required for these login-policy
changes. The remaining macOS, Android and owner-verification checkpoints stay open.


### Superseded 12.2a app-confirmation plan

Preserved for the earlier approval and implementation in `30c22a96`. The owner
clarified that confirmation belongs in the browser for every interactive login;
the current execution plan and requirements above take precedence.

**12.2a — Bridge sign-in and account switching.** A first sign-in to a local
profile and the first sign-in after explicit logout or **Switch account** must
let the user enter another username and require a password for a local
Authentik account, even with an active issuer browser session. For a profile
that previously signed in and subsequently lost its grant without user logout,
refresh first. When interactive recovery is necessary, allow the existing
browser session to sign the user in. An expired browser session uses the normal
issuer login. Apple/Google, when enabled, own their authentication challenge.

Use the existing profile boundary on mobile and the shared credential store
for the configured server used by Desktop and CLI. Record successful sign-in
history separately from an access token's presence, within that same storage
boundary. A valid older credential establishes previous success. With no
reliable history, ask for a fresh sign-in once. Explicit logout resets that
history, grant rejection preserves it, and canceling or failing a fresh attempt
leaves the next attempt fresh. Apply the result through every bridge-login
entry point, including notifications. Recheck ownership before persisting a
callback so a concurrent logout or newer attempt wins. A proposed account
switch on Desktop uses the existing **Log out of bridge → Log in to bridge**
actions. Mobile's existing **Switch account** uses the same fresh path.

Prove the provider behavior on the disposable pinned Authentik build first.
Start with a shared browser session and `prompt=login` for fresh authorization
and an ordinary request for recovery. The [Step 7 iPhone result](#implementation-and-verification-through-the-single-host-ec2-extension)
recorded silent acceptance on repeated fresh requests. The pinned provider's
`authorize.py` checks a browser-session login-event marker and accepts a limited
set of prompt values. Its device verification endpoint uses a separate flow.
If the ordinary fresh request cannot pass repeated account changes, exercise a
bridge-specific Authentik identification/password flow that resumes the original
PKCE or device verification request. Keep browser SSO usable afterward. On iOS,
a private first login cannot establish the shared browser cookie used for later
recovery. Exercise the shared-session path on iOS and Android. Preserve terminal
headless approval and its device confirmation. If provider configuration must
change, document the minimum operator change for existing deployments before
hosted rollout. Provider references are `authentik/providers/oauth2/views/authorize.py`
and `device_init.py` in `version/2026.8.5`.

### Browser-confirmation correction — execution

The owner approved replacing the different-account-only app question with
always-required Authentik browser confirmation. The core blueprint now owns a
provider authorization flow, native Consent stage in `always_require` mode and
a heading policy based on the authenticated user's name. Browser clients request
consent; device verification uses the same provider flow. The replacement removes
app-side staged-grant confirmation actions/alerts while retaining credential
history, refresh and callback safety.

A real disposable Authentik/Chromium/CLI run passed repeated fresh login, three
consecutive same-account SSO approvals, changed-account approval, cancellation
without a callback, expired browser recovery and device flow browser approval.
The applications no longer require a second confirmation after that approval.
Native tests are being updated/run before the owner checkpoint.

The first desktop native attempt failed before reaching browser login because
the worker reconciled the deployed blueprint's ten-minute access lifetime over
a test-only API override. The fixture now copies the actual blueprints into its
private deployment and configures its thirty-second lifetime there, making that
setting consistent with the same worker reconciliation used in deployment.
Production defaults remain unchanged. The rerun uses a fresh fixture and does
not bypass the expiry wait or report the timed-out run as success.


### Browser confirmation — deployment and verification evidence

The provider update is live on `authdemo.crystallattice.dev`. The backup is
`/data/backups/crystal-lattice-browser-consent/20261212T160755260271Z` in the
Authentik server container. Validation/application ran against the pinned
`2026.8.5`; the post-apply check confirmed that `authorization_flow_id` was the
only changed existing OAuth-provider field and property mappings were unchanged.
The provider now references `crystal-bridge-authorization`, with
`crystal-bridge-browser-consent` in `always_require` mode. The managed core
blueprint is synced to the deployed source. No container, domain, edge setting,
instance capacity or production token lifetime was changed.

The title policy's error result includes the mandatory stage instead of
omitting it. A real fault-injection test raised an exception in that policy and
still required browser approval without a client `prompt=consent` hint.
Three repeated same-user requests without that hint also each stopped at the
confirmation page. The real browser/CLI suite passed account changes, closing
before approval, existing browser SSO and expired browser reauthentication.
The legacy HTTPS API grant consumer passed two real consent challenges after
following Authentik's ordinary shell/CSRF cookie and `X-authentik-csrf` protocol.

The complete iOS account XCTest and Detox runner passed, including explicit
browser approvals after passwords, during recovery, and repeated sign-in with a
valid existing grant. The regular unit/component, HTTP and type checks are kept
with their actual collection/results; native desktop rerun evidence follows.

Native desktop automation required handling Safari's credential-save panel.
On this Touch Bar Mac its AX buttons can refer to non-clickable Touch Bar
controls. The test driver recognizes only the visible password-save panel and
clicks **Not Now**, without changing password preferences or retaining the
helper's screenshots. Text-field selection excludes offscreen autofill inputs
and verifies the visible username before submitting it.

Rapid repeated login also exposed a status-window lifecycle race. If React
batches closing a completed status window and starting the next attempt, the
idle effect may never run; a late close event could then cancel the new login.
The provider now retires the old window identity at `start` and opens a distinct
native key. Both normal and batched-reopen regression tests fail for the former
behavior and pass with the fix. Each status view closes its own active key.

A second receiver regression preserves the one-shot callback across incidental
favicon requests. The production localhost receiver returns 204 for a validated
favicon request without closing or emitting a callback, then accepts exactly
one real callback. Its two native receiver/status-window tests passed, including
that socket-level regression and the non-secret callback acknowledgement.

The live configuration can be tested using currently installed clients; current
source removes the older additional app-side account-change prompt. The source
correction is not committed yet. Commit it before the next repo-driven deployment,
because those deployment scripts archive committed source and could otherwise
restore the previous implicit-consent configuration. Keep 12.2b unstarted until
the owner's corrected 12.2a verification.


### Browser confirmation — final native results

The full production macOS UI path passed in
`Test-CrystalLatticeControlDesktopRN-macOS-2026.12.12_20-14-49-+0100.xcresult`
under `desktop/crystal-lattice-control-desktop-rn/build/bridge-auth-session/Logs/Test/`.
The native case took 284.5 seconds and the complete runner 334.1 seconds.
It covered the default-pinned and notification login entry points, password
entry after explicit logout, mandatory browser approval, repeated same-account
SSO approvals, saved-grant recovery, real access expiry, bridge/provider outage,
and Python-server restart with SDK discovery/proxy verification.

The full iOS XCTest/Detox runner passed in 1,264.5 seconds; the iOS native case
took 641.9 seconds. Result:
`mobile/crystal-lattice-control-rn/ios/build/Logs/Test/Test-CrystalLatticeAccountUITests-2026.12.12_18-11-10-+0100.xcresult`.
It explicitly pressed the browser's confirmation button after credentials,
during SSO recovery and twice with a valid existing grant, then verified separate
profiles and session creation. The Detox handoff test also passed (120.2 seconds).

The repeated desktop sequence exposed missing socket address reuse: after two
callbacks, both fixed ports could be unavailable in TCP `TIME_WAIT`, so another
login failed before reaching Authentik. The native listener now uses
`SO_REUSEADDR`, while `SO_REUSEPORT` stays disabled. A native regression launches
the actual adapter three times in succession and requires the same port after
successful callbacks. Dispatch cancellation owns the descriptor until its
cancellation handler finishes. Safe failure diagnostics contain the error code
or bind errno, never callback URLs, codes, PKCE values or tokens.

The initial failed runs remain failed and are not counted as coverage. The final
macOS case runs all interactive approval checks while the browser is known to be
logged in, then retains all prior outage/expiry/restart assertions. The native
receiver regressions separately exercise favicon handling, same-port rebinding
and native status-window cancellation.

The existing HTTPS API grant consumer passed two real consent challenges using
the supported CSRF-protected executor protocol. Scoped Python checks passed 67
tests; mobile account unit tests passed 23 tests; Desktop component and HTTP
results and final cleanup are recorded with their completed commands. The
old app-side confirmation design is superseded, not an accepted alternate flow.

The next checkpoint is the owner's corrected 12.2a test on Desktop and the
physical phone: same-account login must stop at **Sign in as <account name>?**
before the browser returns; try another enabled account and cancel-before-approval
as additional variants. The deployed Authentik configuration is already updated.
New local server/app code removes the obsolete second app-side question and
includes the callback/window fixes. Keep 12.2b unstarted until that verification.
Android browser/physical acceptance was not rerun and remains open in the plan.


Final cleanup and supporting checks for this correction:

- The final receiver/status-window native suite passed all three tests with the
  completed implementation, including ignored favicon traffic and immediate
  reuse of the same declared port across three successful callbacks.
- 24 Desktop component tests passed, including both normal and batched rapid
  reopen regressions. Desktop TypeScript passed. Five real HTTP integration
  tests passed with the owning production adapters. An initial invocation with
  an incorrect `.tsx` filename was a collection failure and is not counted.
- 67 focused Python tests and 23 mobile account tests passed. Mobile TypeScript,
  focused Python type checks, Ruff and the scoped whitespace check passed.
- The final deployed-provider inspection confirmed the selected flow,
  `always_require`, the heading policy attached to the consent binding and its
  stage-preserving error behavior. The provider's ten-minute access lifetime
  is unchanged. Public bridge health remained healthy.
- Both completed local Compose projects were stopped and their containers,
  volumes, networks, images and private credential directories removed. No
  dedicated account-test iOS simulator remains. Extra exported desktop recording
  copies were removed after diagnosis; only clean fixture previews are retained.

Owner review previews are under `artifacts/browser-consent/confirmation-phone.png`
and `artifacts/browser-consent/confirmation-desktop.png`; these are actual local
provider pages for the test account, not app-created confirmation dialogs.
The current target is implemented and deployed. Leave the owner-verification
checkbox and the separate Android acceptance items open. Do not start 12.2b
until the owner verifies the browser-confirmation change.

### Step 12.2b — Connections and Sessions action-bar correction

The owner accepted the browser confirmation and identified a second standalone
login control beside the mobile Sessions header. The approved card correction
now covers that header too. Sessions New session already used the bar. Desktop
Sessions, the global account menu and the wizard keep their roles.

The shared bar now renders New session and eligible bridge login on each saved
card. Login uses the person icon to distinguish it from Open. Compact buttons
keep their connection-specific accessibility labels. The existing card pin
store is shared across cards. Each Sessions header keeps its own choices by
connection. Existing pin lists, including empty lists, take precedence over
defaults. The client can initiate login from the selected bridge's Sessions
header or menu without a server backend or cached sessions.

Verification on December 13, 2026 used disposable local services.

- The combined `npm --prefix mobile/crystal-lattice-control-rn run test:ios-ui:accounts`
  run passed in 945.6 seconds. XCTest approved the separate issuer's account
  in the real browser from the card and the disconnected Sessions menu after
  global sign-out. The main case passed in 664.4 seconds. Its result bundle is
  `mobile/crystal-lattice-control-rn/ios/build/Logs/Test/Test-CrystalLatticeAccountUITests-2026.12.13_12-42-47-+0100.xcresult`.
- Both Detox phases passed. The second reused the XCTest installation,
  changed the two card pins, verified the independently saved Sessions pin,
  relaunched, invoked New session from the closed card's menu and checked
  that menu login reached the secondary issuer. The host verified the new
  session count on the selected backend through the production HTTP adapter.
- `e2e/bridgeConnection.e2e.test.ts` passed on iOS against both `local_open`
  and `static_server_token` bridges and on Android against `local_open`.
  It checked that the card omitted login in both the bar and menu, paired
  using a real code and created sessions before and after relaunch. Android
  browser sign-in was not rerun and remains a separate acceptance item.
- 70 mobile tests, 76 shared component tests and all six Sessions HTTP
  integration tests passed. Mobile TypeScript and scoped whitespace checks
  passed. The HTTP suite uses a mocked bar. The real bar checks above use
  production UI. A stale HTTP notification fixture now explicitly requests
  the follow-up button it exercises and checks the action and notification IDs.
  The existing Sessions component suite still logs a VirtualizedList `act`
  warning during an otherwise successful run.
- The first native attempt was interrupted by a Mac restart. Subsequent
  failed attempts exposed test-driver timing around keyboard scrolling and
  modal dismissal. The successful retries waited for the visible controls
  and performed the actual taps. No failed attempt is counted as coverage.
  The local authentication and bridge projects, private fixture data and
  dedicated iOS simulators were removed. The read-only Android emulator exited.

The next checkpoint is the owner's 12.2b phone check with an updated mobile
build. Leave 12.4 pending until that check.

### Step 12.2a refinement — conditional account confirmation

Work continues on `task/20261213-bridge-sign-in` from `595cd978`. The original
browser/CLI policy suite passed against a disposable deployment before changes.

December 13–14, 2026. Updated the two managed Authentik blueprints, optional
source template, server and mobile authorization requests, browser and native
tests, guides and bridge specifications. The new tests failed against the
previous forced `prompt=consent` requests before the client changes. Desktop
uses the Python server's authorization URL. A mobile rebuild and updated
server plugin are needed. Old clients explicitly requesting consent keep it.

The login-stage policy records a one-use marker for 60 seconds. A new login
event for that user and matching S256 request must be present to skip approval.
The authorization stage keeps `always_require` and `failure_result: true`.
Standard profile/email/offline scopes remain intact. A reused browser session
shows **Continue as …?** and its address or username. **Not you?** reuses the
original validated PKCE request after fresh identification. Terminal device
login always asks **Authorize this device as …?**.

Verification used local disposable Authentik 2026.8.5 and real client paths.

- Chromium and the Python API/CLI covered direct return, repeated logout,
  expired cookies, shared-session recovery, repeated same-account approval,
  identity changes, email display, missing permissions list, cancellation,
  **Not you?**, old clients, replay, state change, a 62-second delay, a policy
  exception and device approval. A separate browser grant check issued access
  and refresh tokens for a member and denied a non-member. Discovery and
  proxying used the registered server. The first fixture startup encountered
  a missing user-switch flow. It now waits for the separately reconciled Brand.
- iOS XCTest and both Detox phases passed in the full 1,507-second account run.
  The initial build failed to spawn Clang during process pressure. A single-job
  prebuild and the rerun succeeded. XCTest evidence is in
  `mobile/crystal-lattice-control-rn/ios/build/Logs/Test/Test-CrystalLatticeAccountUITests-2026.12.13_22-15-08-+0100.xcresult`.
- After an interrupted prebuild, the isolated macOS Release build and Safari
  XCTest passed, including both login entry points, SSO, expiry, outage,
  restart and SDK proxying. The 571-second runner produced
  `desktop/crystal-lattice-control-desktop-rn/build/bridge-auth-session/Logs/Test/Test-CrystalLatticeControlDesktopRN-macOS-2026.12.14_06-38-12-+0100.xcresult`.
- 22 plugin, 37 mobile and 7 Desktop tests passed. Both app TypeScript checks,
  both Swift test type checks, scoped Ruff and whitespace checks passed.
- Rehearsed the two-file upgrade from `595cd978` with the original 10-minute
  access and 30-day refresh settings. The worker picked up the files without
  restarting. Repeated imports initially failed on a duplicate binding.
  Lookup now uses the parent policy binding ID. All three blueprints imported
  twice with stable binding counts, including the optional source template
  with disposable placeholders under rollback. No real Apple or Google login,
  Android browser or owner physical-device acceptance is claimed. Disposable
  stacks and credentials were removed. Ignored phone and desktop screenshots
  are in `artifacts/sign-in/`.

Read-only hosted inspection found both active file hashes matched `595cd978`,
the prior heading policy and user-switch flow were active, and all four
services were healthy. Production still has the previous behavior. Back up the
two active YAML files outside the watched directory, check the old and new
hashes, replace each file atomically and verify the worker's applied policies,
Brand, issuer and bridge health after confirmation. Keep 12.4 pending.


### Step 12.2a refinement — reusable Authentik update

December 14, 2026. `npm run deploy:authentik` uses the existing `deploy.sh`
entry point and ignored `.crystal/bridge-deploy.env`. It targets the running
Compose project, checks ownership and mounts, backs up the two managed YAML
files beside the synced source, replaces each atomically and checks the applied
hashes and public issuer. Routine `deploy:bridge` now preserves the watched
blueprint directory after the initial sync. The original command overwrote it
in the new regression test. The Authentik command uses committed files and
refuses uncommitted changes or remote versions absent from local Git history.
The local deployment settings were prepared in the new worktree. No
host-specific values were added to tracked deployment files.

The npm regression suite passed 22 cases through its local SSH adapter with
recorded Docker and HTTP boundaries. A separate disposable Compose project
used a temporary Git checkout, the same SSH adapter approach, real PostgreSQL,
Authentik 2026.8.5 server and worker, the bridge, public HTTP routes on loopback
and Chromium. A run from the previous blueprints and a repeat produced one
verified backup, unchanged container IDs/start times, successful application
of both current policies and a working fresh browser login with a refresh grant.
The test stack, volumes, local image and credentials were removed. The remote
SSH path for this new target and live deployment remain unverified. Use the
committed command after owner approval instead of the temporary upload script.

December 14, 2026. The owner confirmed committing this refinement and deploying
with `npm run deploy:authentik`. A read-only check matched the project marker
and both baseline YAML hashes from `595cd978`. All four containers were healthy.
All 27 deployment tests and ShellCheck passed again before the update.

### Hosted conditional confirmation

On December 14, 2026, `npm run deploy:authentik` deployed both managed YAML
files from `d874109ad` to `authdemo.crystallattice.dev` over SSH. The two
prior files are in `/home/irelandsrv/crystal-bridge-demo/authentik-blueprints.Pqe2OOiH`.
Their SHA-256 hashes matched `595cd978`. The target tar utility ignored two
macOS provenance headers. Both deployed hashes matched the new commit and
Authentik confirmed successful application of both blueprints.

Read-only checks confirmed both login-stage bindings, the authorization
binding, the expression hashes and the configured switch flow. Access and
refresh lifetimes remain ten minutes and thirty days. All four containers
retained their IDs and start times and stayed healthy. The bridge advertised
the expected HTTPS issuer. Discovery, signing keys and the public Brand passed
verification. Chromium rendered the hosted identification form and submit
button at phone width without entering credentials. No bridge rebuild, social
provider activation or client installation was performed.

The signed-in owner checks remain open. Use the updated Python server plugin
with the existing Desktop app and an updated mobile build. Old clients still
request explicit consent after entering credentials. The separate 12.2b phone
check and 12.4 acceptance remain pending.

### Specification ownership update — December 14, 2026

The approved split supersedes the earlier direction to keep deployment and
account login in one connectivity specification. The transport contract retains
protocol authorization. Separate specifications now own login, deployment and
hosted administration. See the [ownership map](../../docs/development/specifications/bridge-connectivity/requirements.md#related-requirement-owners).
Earlier implementation evidence retains its original requirement references.
The original BRG-024 combined the following scope and baseline evidence.
The current outcome and verification states live with BRG-024A and BRG-024B.

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-024 | The repository supplies a reproducible Authentik-backed bridge deployment with invitation/group access, Apple and Google sources, HTTPS/WSS, backup/restore, key rotation, and a documented configurable ten-minute default revocation bound without an additional Crystal account/grant-service process. | In progress | Local Authentik automated inspection; provider/hosted checkpoints pending | Documented | AWS secure EC2, combined EC2 and Fargate profile wiring validated through template and script contracts. Pinned Compose profile; successful blueprint application; provider/application, group policy, invitation flow, discovery/JWKS API inspection, and successful real device-authorization initiation; social-source template; backup/rollback guidance; Crystal Lattice branding and an additive fresh-account flow installed and publicly verified on the demo. Real Apple/Google, HTTPS/WSS hosted deployment, recovery, and human checkpoints pending. |

### Owner acceptance and Android handoff — December 14, 2026

The owner reported all of 12.2a/b and 12.4 complete except Android. This
closes the preceding hosted check on Desktop and iOS, including identity,
menu, notification, browser and reconnection behavior. Physical Android
remains unverified and is delegated to task 178 along with Codex and Anthropic.
The separate terminal-only check in step 12 remains open pending explicit
evidence. Real Apple/Google activation
and signed iOS acceptance still await provider setup. No social credentials
or production changes were part of the December 14 deployment matrix work.

### Stage C rerun — December 14, 2026

The owner authorized 9.3–9.6 fixes and background testing, including isolated
AWS deployment and removal of test-only resources. Keep the demo out of scope.

- **9.3** The December 4 CodeBuild phase metadata identified the context
  preparation command. Its deleted log group cannot prove the original Python
  exception. Clean builds from both `259f584c` and `d9ca500e7` reproduced a
  missing `structlog` import through `agent_app.config`. CodeBuild now selects
  Python 3.11 and installs `core/python` in a build-only venv. The new
  `cloud-orchestrator/deploy/aws-ec2/tests/build_context.sh` reproduced the
  failure and passed after the fix against the real upload archive.
- **9.4** Deleted-stack events showed the same namespace ID before deletion
  and after recreation, followed by `DiscoveryService` reporting it missing.
  CloudTrail shows two distinct VPCs and creation requests using the same
  DNS name. Derive the namespace and task lookup from the origin VPC ID.
  `bash bridge-elixir/deploy/tests/aws-access.sh` failed before and passed
  after. AWS `validate-template` and `cfn-lint` passed both changed templates
  with one existing optional secret ARN warning from the linter.
- **9.5–9.6** The December 4 public-task compatibility pass excluded a restart
  case in external mode. The local Compose tests covered single-node resume,
  cross-node transfer and both Authentik pairing modes. Repeat these rows.
  Track isolated SSH/Compose separately from the deployed demo.

- **New issue on December 14.** The first issuer stack rolled back because
  the automatic subnet landed in `us-east-1e`, which had no `t3.medium` or
  `t3.small` offering. The single-host and separate Authentik installers now
  select an offered zone for new stacks. Existing stacks retain their explicit
  zone or their original omitted property to avoid database host replacement.
  Both templates passed `cfn-lint` and AWS validation. The recording CLI test
  failed before the change and passed after, including unavailable, previous
  and legacy zones. All 27 deployment pytest cases passed. The replacement
  separate Authentik deployment reached public discovery and login readiness.
  A fresh single-host install with this new zone selection has not been rerun.

#### Background run handoff

Use branch `task/20261213-bridge-sign-in` in
`/Users/ferenci84/Dev/Mine/ai-agent-platform-worktrees/20261213-bridge-sign-in`.
Private files below are relative to its ignored `.crystal/bridge-matrix/`.
Every job has a detached checkout of `d9ca500e7`. Images use committed source.
Deployment edits are overlaid and recorded in `templates.patch` with SHA-256
hashes in `templates.json`. The temporary SDK runner extends timeouts for
CloudFormation restart and adds local Compose cases. AWS jobs use `us-east-1`
and random `hosted-auth-e2e` resources, with private receipts and automatic
ownership-checked cleanup. Never use the main checkout's deployment settings.

| UTC run directory | Run ID and launcher | Scope and evidence |
|---|---|---|
| `run-20261214-172242Z-81446b` | `cl-oidc-e2e-811bdf83e7` · `run.py` | First issuer failed placement. 9.3/9.4 did not start. 9.5 passed all four external compatibility cases. External mode skips restart. AWS cleanup verified. The local phase blocked on Docker Desktop credentials, was stopped and cleaned up. Exit 1 supersedes stale running state. |
| `run-20261214-173143Z-8260c8` | `cl-oidc-e2e-47226be98e` · `authenticated.py` | Replacement 9.3 and 9.4, generated and disposable custom hostname. Combined EC2 build, orchestrator health and protected control endpoint, browser/terminal/SDK isolation, proxy and bridge restart passed. Generated-endpoint Fargate passed the same hosted flow across stop/start, changing `ns-4dp2tehd2uiuqhu7` to `ns-wamkglsgc4pyobuv`. The 90-minute shared budget left only 770 seconds for custom recovery. It timed out and entered cleanup. Exit 1. Independent teardown verification is recorded below. |
| `remote-20261214-173143Z-e3ae14` | `cl-oidc-e2e-a84345edf9` · `remote.py` | SSH succeeded. Bootstrap could not run Compose as the deploy user due to private plugin parent directories. Exit 1 and AWS cleanup verified. |
| `remote-20261214-173945Z-0af597` | `cl-oidc-e2e-8245371db3` · `retry_remote.py` | Compose and issuer ready. Initial `deploy:bridge` over SSH/SSM timed out without a build result. Exit 1 and AWS cleanup verified. |
| `run-20261214-173945Z-1d101f` | `cl-oidc-e2e-46e4974dae` · `local.py` | 9.6 local Compose only, isolated Docker client settings. Single-node including restart, static-token pairing, cluster transfer and Authentik with both pairing modes passed. Exit 0, project resources removed. |
| `remote-20261214-185559Z-5180bf` | `cl-oidc-e2e-925f65a74b` · `ssh_remote.py` | Initial bridge deployment failed with SSH exit 255. Identity containers were restarting with code 137. Cause unconfirmed. Exit 1 and AWS cleanup verified. |
| `run-20261214-190206Z-879f30` | `cl-oidc-e2e-ea4f820a34` · `custom.py` | 9.4 custom login, restart and SDK proxy passed. Cloud Map changed from `ns-gxgglctommigtkz3` to `ns-cevzb7552xzmusx7`. Exit 0 and AWS cleanup verified. |

All December 14 launchers have exited. The `47226be98e` job's instance
termination waiter timed out before the DNS cleanup step. An independent
read-only inventory confirmed all 11 stack records `DELETE_COMPLETE` and
no remaining matching instances, volumes, interfaces, VPCs, build projects,
repositories, buckets, distributions, certificates, logs or secrets. The one
remaining ACM validation CNAME matched the receipt and was absent from the
pre-run baseline. Removed only that record and confirmed propagation and
absence of matching DNS records. See `cleanup-verified.json` in that run.
The failed exit code and stale `cleanup-aws` state remain as historical data.
Do not repeat that cleanup.

On December 14 the outstanding row was 9.6 remote. The last disposable host had no
swap at inspection. Capture kernel and build memory evidence during the next
isolated run before attributing exit 137 to memory pressure. Verify the
existing four-service path independently of proposed portal capacity checks.

From the worktree root, inspect all jobs without reading secrets.

```bash
m=.crystal/bridge-matrix
for run in "$m"/{run,remote}-20261214-*; do
  echo "$run"
  cat "$run/status.json"
  if test -f "$run/exit-code"; then cat "$run/exit-code"; else ps -p "$(cat "$run/pid")" -o pid,etime,stat; fi
done
```

The launchers have pointers `authenticated-latest`, `remote-latest`,
`custom-latest` and `local-latest`. Review `run.log` privately and `builder-tail.json` if
CodeBuild fails. Allow 90 minutes of AWS commands for authenticated tests,
40 minutes for the SSH run and 45 minutes for local Compose, plus teardown.
For SSH the private bootstrap provisions only the host, TLS and Docker from
the EC2 template, with an ephemeral key and pinned host identity over SSM.
The intended check runs `npm run deploy:bridge` twice and `npm run deploy:authentik`
against the same project before `integration:bridge:remote-auth`. The last SSH
run stopped during its first bridge deployment.
Local Docker uses `DOCKER_HOST` from `docker context inspect` and an empty
client config in `$m/docker`, with symlinks for Compose and Buildx.

Before closeout reconcile every applicable row, successful replacement exit
codes, `aws_cleanup` verified and local project removal. For interrupted AWS
jobs check the process and private `aws-receipt.json` first. Only for a stopped
job with a matching receipt, set `run` to the exact absolute directory and
`launcher` to the matching filename from the table, then run
`.venv/bin/python "$m/$launcher" --cleanup "$run"`. Check `cleanup-exit-code`.
Never rerun an active job or expose credentials, enrollment links or logs.

### Step 12.5 provider preparation — December 14, 2026

The owner prioritizes this step and hosted administration alongside the
remaining deployment tests. The owner reports the Apple inputs are prepared.
Google registration and provider activation remain open. See [registration details](#prepare-apple-and-google-sign-in).
The owner supplies Apple Services ID, Team ID, Key ID and private `.p8` and
Google web client ID and secret through a private channel, then approves
activation. Keep the existing public issuer and registered callbacks stable.
No production identity changes, emails or genuine provider logins were made.

The pinned Authentik 2026.8.5 source and a disposable Chromium test showed
that importing just the source example creates no chooser buttons. Both login
flows use `default-authentication-identification`. Select the two sources
there without dropping existing entries. Authentik prepends “Continue with”
to the source name. The initial test showed the prefix twice. With plain
`Apple` and `Google` source names, both flows rendered each expected button
exactly once and local password login succeeded. The private check applied
the example twice, selected the sources through the public Authentik API and
repeated selection without duplicates. The repeatable test below then passed
using the normal Compose worker import and browser UI. Both checks exited 0
and removed their local containers, networks and volumes.

```bash
.venv/bin/python bridge-elixir/deploy/tests/social_chooser.py
```

For activation, ensure both containers receive all six private settings and
that the optional blueprint is explicitly installed. `deploy:authentik` only
updates the two managed login files. Confirm the account/group outcome for
new social identities. Avoid email-only account linking. Keep 12.5 activation
and 12.6 real signed iOS login open until the respective checks pass.

### Provider registration inputs · December 15, 2026

The owner authorized Apple and Google registration work. The configured
Google web-client ID and secret match the downloaded registration JSON and
the web client includes the expected demo callback. The configured Apple key
has the expected filename and team setting and passed a local signing check.
These checks cannot confirm Apple's remote Services ID association. Both
registrations already have local credentials. No duplicate provider apps were
created. The configured key's directory is owner-only. Keep that key distinct
from the other Apple key.

The opt-in `social.yml` overlay and `enable_social.py` preserve both login
flows and existing source selections. A disposable Authentik browser test
applied selection twice and passed with dummy provider values. Local Compose
rendering preserved the configured multiline key and both registrations in
both identity services. No credential values were printed or persisted in
source. Production activation and real provider logins remain unverified.
Use the [social deployment instructions](../../bridge-elixir/docs/authentik-deployment.md#enable-both-sources-in-authentik)
with the actual prepared host's existing Compose arguments after approval.

### Step 12.5 · Provider readiness check · December 18, 2026

The two public identification flows still showed local sign-in only. OIDC
discovery returned the configured issuer. The local Apple signing check passed
and the Google web registration matched both configured values and the demo
callback. Apple's remote Services ID association remains unverified.

A disposable run combined the portal and social Compose profiles using dummy
provider values. Both buttons appeared on both screens, password login passed
and the two base and three portal blueprints reported successful imports.
The temporary project was removed. This did not exercise a provider callback.

The social blueprint currently selects default source enrollment. A previously
unlinked provider can produce a separate identity. Confirm source enrollment
and linking behavior for the invitation-only demo before activating both
providers. Preserve the existing portal settings and mounts on future issuer
updates. No hosted provider or account settings were changed.

### Email and source matching review · December 18, 2026

The hosted test uses Option A. The native follow-up has its own handoff.
Email can be the only user-facing local identifier while existing internal
usernames and the issuer subject remain stable. The shared identification
stage also serves administrative login. Preserve operator recovery. Both portal
registration paths still prompt for a username and `complete.expr` reads it.
The managed invitation flow, mail templates and client account labels also
reference usernames. Check existing missing and duplicate addresses before
changing identification. Recheck verification whenever the saved address changes.

The pinned Authentik 2026.8.5 `SourceMatcher.get_action` first looks up the
provider identifier. Its email-link mode then uses the first exact matching
record and does not itself verify mailbox ownership or uniqueness. The current
source selector requires identifier matching. The social source example uses
default source enrollment, distinct from the portal's invitation and approval
flows. Neither an unlinked identity nor an email match grants bridge access.
No linking policy, host configuration or provider registration changed in this review.

### Step 12.5a · Managed email login · December 18, 2026

The owner approved the sequence and first-link rules. The managed profile
now keeps usernames internal, preserves existing subjects and reserves a
separate MFA-protected superuser recovery entry. The original login field
regression failed on the previous issuer configuration. The disposable
browser run passed email-only identification, administrator recovery,
verified invitation and registration, review, password sign-in, PKCE grants,
SDK server access and revocation. No production changes have been made.

### Steps 12.5a–c · Local qualification and activation handoff · December 19, 2026

The owner approved managed email-only sign-in and the risk-based linking
policy. Option A is the signed-device checkpoint. Native iOS remains separate in
`tasks/20260821-modular-bridge-access-platform/179-native-ios-bridge-sign-in.md`.
The current base issuer and pre-portal invitation profile retain their legacy
behavior. The managed profile adds an email identification stage to each
public login flow. Editing Authentik's own identification stage in place was
unstable during cold bootstrap. A separate managed stage and a guard after
password verification passed duplicate and fallback checks. Existing IDs and
username values stay in place. The bootstrap superuser can recover through
`/if/flow/crystal-operator-recovery/?next=/if/admin/` with password and MFA.

The pinned Authentik 2026.8.5 source manager's authenticated branch can link
before the enrollment flow. The managed profile uses the `data.user_settings`
entry point to install a scoped callback handler for the two managed sources.
Recheck this version-specific integration on every issuer upgrade. The app
and bridge still use Authentik OIDC. The first new link to a privileged
account requires its password. Existing users without a current verification
stamp need extra proof. An invitation or request always verifies the intended
mailbox before offering a sign-in method. This keeps the invited address
independent of private relay and provider address changes. New social users
have no local password. Pending or disabled access cannot be restored by a
new provider link.

The final disposable runs with and without `PORTAL_SOCIAL_TESTS=1` exited 0
and cleaned up. The full command from the worktree is
`BRIDGE_ADMIN_IMAGE=cl-portal:preview-layout PORTAL_SOCIAL_TESTS=1 .venv/bin/python bridge-elixir/deploy/tests/portal_login.py`.
The local image is the approved portal layout. The test substitutes upstream
provider responses with one-use synthetic codes and a locally signed Apple
ID token, retaining real Authentik exchange, storage, policy and the public
OAuth callback. Both providers returned the same subject as password login
and renewed it. The refreshed Apple grant passed Python server registration,
SDK discovery, proxying and owner isolation. Other checks included consent,
wrong issuer and audience, relay, conflicting provider subjects, administrator
proof, notification capture, registration approval, closed registration,
revocation and password fallback. No real Apple or Google login is claimed.
The 48 deployment tests with the Docker gate, 20 site tests, strict build,
437 SDK tests, recording-CLI tests, shell and Python checks passed. Compose
configuration validated both social mounts and synthetic provider credential
isolation. No new cloud deployment was run for this refinement.

The live demo still runs `ec2618c46`. No live change or external mail was
initiated for this refinement. The deployment helper archives a committed
revision. The owner must request a commit and confirm the live actions.
The private worktree helper `.crystal/bridge-portal-release/social-release.py`
passed `validate-local` only. Run its `backup`, `settings`, then `identity`
steps separately after confirmation. The first validates target and email
readiness, checks for conflicting mounts and saves the private configuration,
PostgreSQL and identity data. The second exclusively creates `bridge-social.env`
beside the remote runtime file with mode 0600. The third applies the reviewed
profile using `bridge-elixir/deploy/remote-docker/portal.sh identity`, recreates
only the two Authentik services and selects both providers. Keep registration
closed. Check portal and bridge health, issuer discovery, source selection and
fallback before handoff. Never print tokens, private keys or rendered settings.
The owner then verifies both real sign-ins and the same servers on a signed
iPhone. No automatic mail should be sent by the deployment itself. User-driven
first links may send a verification code and a security alert.

### Step 12.5 live activation December 19, 2026

The owner confirmed the commit and all three operations. Release `23ef884f9`
was installed on the prepared demo issuer. The member mailbox and duplicate
checks passed. The protected remote `before-social-20261219` backup contains
the prior `ec2618c46` configuration, profile, identity mounts and database.
The dump catalog, archive integrity and checksums passed. The protected
`bridge-social.env` matched the six private inputs. No credential values are
recorded here. Do not repeat initial setup or create a second provider.

Only the Authentik server and worker were recreated. Bridge and portal health
returned 200 for all 33 samples each. Issuer discovery had seven 502/503
samples from 16:24:52 through 16:25:25 UTC and recovered by 16:25:33 UTC.
All five containers were healthy, with unchanged bridge, database and portal
IDs. Registration remained closed, Oregon SMTP was preserved, and only the
two issuer processes received the provider settings. All six managed imports
reported success. The selected operator remained eligible.

In fresh Chromium sessions at 393 px, both the bridge and portal flows showed
email identification and one enabled button for each provider. From the
bridge flow, each button opened its real provider's account-entry page with
the expected client and return URL. No credentials were submitted, consent
granted or provider account linked during these checks.

**Next checkpoint · 12.6.** On the current signed iOS build, sign out of the
bridge, start a fresh login for each provider and open the same registered
server. Use the existing account's address. A first link to an operator account
requires the current account password and any applicable MFA. Apple private
relay also needs explicit consent. Check the security email and repeat login
with the linked provider. Record the device, build and results without
identifiers, secrets or callback query strings. Keep this checkpoint open
until both real sign-ins and server access are confirmed.

### Step 12.6 Google first-link report · December 19, 2026

The owner reported a generic response error after the password prompt,
then success on retry. Read-only inspection confirmed a successful Google
callback at 18:55:56 UTC. The Authentik web worker serving the password
stage timed out at 18:56:32 UTC. Nginx recorded 503 on the social-flow POST
at 18:56:33. There was no login-failed event. The retry created one Google
connection at 18:58:14, followed by authentication, notification and a
successful token exchange. The linked account is a portal administrator.
A subsequent Google sign-in completed without another local password prompt.
The signed-device, server-ownership and Apple checks remain open.

The three worker timeouts at 17:05, 18:13 and 18:56 UTC coincided with the
three highest root-volume read and write operation counts in the 151-minute
sample. Only the last involved social login. No kernel OOM kill or instance
EBS limit event was recorded. The issuer had substantial cumulative swap
activity. Paging is a plausible contributor. The samples cannot prove the
cause of a specific worker stall. No production changes were made.

### Step 12.6 · Shorter first link · December 19, 2026

The owner approved removing the extra link screen. The local profile now
uses one Authentik password challenge for privileged users, showing the
provider, email and standard **Continue** action. A completed password login
in the same session less than five minutes ago can satisfy the check for a
verified provider. The event, subject, email, password age and active session
are checked again before saving. Keep MFA, private relay consent and proof,
mailbox codes and security notifications. Eligible verified shared Apple
addresses now use the same automatic path as verified personal Gmail.

The local integration run with `PORTAL_SOCIAL_TESTS=1` exited 0 and removed
its disposable resources. The hosted chooser test covered invalid then
correct password, recent login, a new browser resolving the saved Apple
subject alone and a new connection still requiring a password in another
browser. It also covered both grants, refresh and SDK discovery, isolation
and proxy access. External providers were simulated. Reviewed the password
screen at 393 and 1280 px. The 61 deployment tests with Compose enabled,
20 docs tests, strict build, Ruff, Black and diff checks passed. An early
fixture attempted the callback from the dashboard and failed state validation.
The final test starts a new login at the hosted chooser. A diagnostic run
returned 500 on the invalid-audience test. The clean production profile
returned the expected 403 for both invalid Apple issuer and audience.

Two read-only host samples at 22:21 and 22:41 UTC covered 60 and 120 seconds
across 19 containers. Weighted averages for the five demo services were
9.36% of one core, 487 MiB working memory and 935 MiB swap. The issuer web
server held 492 MiB in swap, the worker used 239 MiB working memory. These
measurements were outside the timeout window. They cannot establish its cause.
No capacity or timeout changes were made.

Live demo remains at `23ef884f9`. The next operator checkpoint is to commit,
back up the current identity profile and database, then apply `portal.sh identity`
only. Retain the existing provider configuration and portal image. Verify
container IDs, issuer health, both provider buttons and existing connections.
The existing Google link can test repeat login. Use a previously unlinked
provider for first-link acceptance without removing a working connection.

### Steps 9.6, 12.6 and 12.7 · December 20, 2026

The owner approved a combined password page with shorter linking and parallel
verification before deployment. Both flows use the existing password stage
inline. The original password binding recognizes the authenticated backend.
The browser regression failed on the previous two-page form, then passed on
both flows. Desktop and phone-width screenshots of the disposable issuer
showed both fields and both social choices. The remote profile installer
now preserves the social Compose overlay beside the release override so an
operator can reopen the same project after staging cleanup.

The owner confirmed the live invitation journey and invited-user access in
`tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md`.
Keep the signed iOS checkpoint separate from those results.

The isolated SSH run uses `.crystal/bridge-matrix/matrix_dec20.py` and
`remote-20261220-142704Z-cf36b9` under that directory. It uses committed
`23ef884f9` for the four-service profile and a disposable host with 4 GiB
swap. Read `status.json`, `exit-code` and the filtered `run.log` there.
The local portal run uses `PORTAL_SOCIAL_TESTS=1 PORTAL_WAIT_FOR_EXPIRY=1`
with `.crystal/bridge-portal-release/run-local` and `login-dec20-2` as the
run name. Its log and exit file use that prefix. Require a zero exit and
verified teardown before recording a pass.

#### Deployment matrix closeout

- **9.1–9.2** retain the standalone CloudFront, single-host automated and
  owner installation results above. **9.3–9.5** retain the [December 14
  per-row evidence](#background-run-handoff). Combined EC2 and both secure
  Fargate variants passed through restart. The custom variant required the
  separate successful retry. The public plain-WS external profile ran its
  four applicable cases. Its local-only restart case did not run there.
  Earlier aggregate failures remain recorded. Their replacement results and
  teardown records, including independent cleanup verification, were reviewed.
- **9.6** local single-node, cluster and Authentik pairing variants passed
  on December 14. On December 20 the new `cl-oidc-e2e-37fd72609d` test
  deployed through SSH over SSM to a dedicated EC2 host behind
  `https://d1zyu5vgi0i98i.cloudfront.net`. It ran `npm run deploy:bridge`
  twice and `npm run deploy:authentik` once. The existing database and issuer
  container IDs and private file digests stayed unchanged. Authentik checked
  both blueprints. The SDK's `npm run integration:bridge:remote-auth` passed
  one test with browser accounts, terminal login, server registration,
  isolation, proxy, bridge-only restart and refreshed access. The first
  build used 769 MiB swap with zero kernel kills. The earlier exit 137
  remains unexplained. The new job exited 0 with `aws_cleanup` verified.
  Removed its temporary checkout and test credentials, retaining run evidence.

#### Revocation and expiry closeout

`login-dec20-2` exited 0 with both gates enabled. The disposable Compose
project, network and database volume were removed. The browser exercised
real Authentik with simulated upstream provider responses. It verified
recent password reuse and isolation, Apple shared email and relay consent,
mailbox proof, Google linking, both PKCE grants, the same subject and refresh.
The Python server and production SDK confirmed discovery, isolation and proxy.

A reviewer removed one approved user's access via the portal. The account
remained active, the existing bearer still worked, and renewal and a fresh
grant failed. Another user refreshed successfully. Deactivating that user
in Authentik while retaining group membership then blocked password login
and renewal. Both prior access tokens returned HTTP 401 `invalid_access_token`
on `/bridge/v1/servers` after their actual lifetimes and skew. Direct edits
to group membership alone do not revoke issued refresh grants. Use the portal
for removal. No live accounts were disabled.

The first run revealed that an expired invitation can remain in the issuer
inventory. The SMTP retry check now matches the emailed token for its
recipient. Expired invitation denial, SMTP retry and onboarding passed together.
The new form and release overlay regressions failed against the earlier code.
All 62 deployment tests passed with `RUN_PORTAL_COMPOSE_TESTS=1`.
Next gate remains approval to back up and apply the identity revision, then
physical iOS verification. The invitation acceptance does not establish which
terminal command or configuration the owner used.

### Step 12.6 hosted verification

December 20, 2026 at 20:23 UTC. The owner authorized the upgrade and the
previously reviewed identity deployment. Verified the protected backup,
then applied `d7e219dc3` to the two issuer containers. The portal, bridge
and database retained their post-upgrade container IDs and start times.
The live policy, callback code and sign-in blueprint matched the commit
in both issuer containers. The provider settings and account counts were
unchanged. The active Compose project reopened with both release overlays.

Private and public health checks passed. The portal and both public login
flows rendered the combined email/password form and both provider choices
in a fresh browser without submitting credentials. Registrations recovered.
The only observed issuer HTTP 5xx responses during deployment were startup
health probes. No worker timeouts occurred in the initial observation window.
Sustained behavior still needs observation. A previous Apple callback reached
password authentication, but a worker timeout interrupted the flow before
the link was saved. Retest Apple first linking and existing Google sign-in
on the signed iOS build, then verify access to the expected servers.

### Steps 12.6a–b · December 20, 2026

The owner approved both refinements with a common **Create invitation**
action. Email delivery is always optional for the administrator. Recipient
verification remains mandatory. Work proceeds locally before hosted activation.

#### Local verification · December 21, 2026

The new form and operator UI are implemented locally. The issuer and portal
both require `delivery: link` for creation. A mixed-version pairing must
reject creation rather than implicitly emailing a recipient. Directory and
history contain no invitation URL. The creation response opens the single
invitation detail with a selectable link. A later **Send email** rechecks the
recipient and validity. Username links must be shared privately, since the
recipient supplies their own address.

- **12.6a** — Both public forms accepted username and email. In the disposable
  issuer, an empty bootstrap environment value still left a placeholder.
  The corrected fixture clears it through the admin API and asserts it stays
  empty before and after `akadmin` login. Recovery, duplicate addresses,
  a cross-account username/email collision, missing mailbox, incorrect code
  and successful verification were exercised. The ten-minute code runs after
  password and configured MFA and cannot replace an existing address.
- **12.6b** — Created links without automatic delivery, copied and sent the
  same email link, checked retry, expiry, revocation and concurrent use.
  A username recipient verified a mailbox and signed in with either identifier.
  Google enrollment with an assigned username preserved that name. Issuer
  checks refused duplicate usernames and mail requests for username links.
  Existing email invitation and request workflows passed with the real portal,
  Authentik, PostgreSQL, captured SMTP, Python server and SDK.
- Both `bridge-elixir/deploy/tests/portal_login.py` runs exited 0 and removed
  their disposable Compose projects (`alias-3` with `PORTAL_SOCIAL_TESTS=1`
  and `alias-password` with it disabled). Upstream Apple and Google responses
  were simulated. The runs checked renewal denial without repeating the
  separate real-expiry wait. Layout checks used synthetic directory data in
  Chromium and WebKit at 320, 390, 810 and 1270 pixels. Inspected form and
  details screenshots. Passed 9 frontend, 7 backend, 74 deployment and 20 site
  tests, the production UI build and the strict documentation build.

At local qualification the hosted environment used `d7e219dc3`. The rollout plan was to include the
new `portal/blueprints/mailbox.expr` with the other issuer changes in the
release. Build the matching portal image, back up the existing identity data,
apply the profile and update the portal together. Verify the public form and
both invitation options. No live mail or real provider acceptance was performed
for this refinement. Signed iOS acceptance remains open.

#### December 21 release preparation

The operator requested commit and deployment. The release is `bf0c7417d`.
The Mac build used `+JMsingle true` in the builder only and restored normal
read permissions on the archived public sources before the final build. An
initial smoke test exposed an unreadable `runtime.exs` in an earlier build.
The rebuilt image started as the portal user and passed health, public config,
page and asset checks with synthetic settings. The remote image configuration
digest matched. The protected pre-change archive and live file checks passed.
At preflight the live identity revision was `d7e219dc3`.

The private operator helper passed preflight. The owner then confirmed the
three live operations below.

#### December 21 hosted activation

On December 21, 2026 at 12:16 UTC, `bf0c7417d` was active on the issuer and
portal. Applied `identity`, `portal` and `record-image` separately. Verified
the protected backup before activation. All nine updated issuer files matched
the checkout. Verified both host image references, the running image and web
bundle, unchanged credentials and the original bridge and database containers.

All five services were healthy and public and private endpoint probes returned
HTTP 200. Registration stayed closed. Both discovery documents identified the
expected issuers. Both authentication flows advertised email and username
with password. A fresh browser accepted `akadmin` as input and the portal
redirect reached the combined form with Apple and Google. Account, provider
link and server registration counts were unchanged. No post-activation worker
timeouts or HTTP 5xx responses were observed in the initial check.

The public bundle contained the invitation creation, copy, username and email
actions. No live credentials were submitted, invitations created or email
sent. The signed iOS login and ownership check remains open.

### Steps 12.6c–g · December 22, 2026

The owner approved this sequence through local qualification, with hosted
confirmation next. Registration recovery `9dc19194f` passed 55 focused tests
and both local portal suites with and without social sources. Deployment is
pending. The prior revision reproduced the reported error with disposable
accounts. Password A remained in the browser, Apple B hit the first-link
conflict guard and Go back followed generic invalidation to the website.
The hosted trace showed separate website and mobile Google authorizations
and repeated rejected pairing resumes. The exact live refusal branch was
not logged. Keep provider identifiers and login payloads out of diagnostics.

**12.6d.** The default source planner also refuses a different browser user.
After MFA, lock and recheck the existing association and active eligible user,
then end the previous Authentik session before planning normal login. Local
Chromium with Authentik and synthetic upstream profiles verified the switch
from password A to the existing Apple B subject, password proof for new
links and rejection of a second Google subject with the same address.

**12.6e–f in progress.** The Apple JS challenge can bypass the source redirect
route. Both variants need the initiating request. Local Authentik verified
mobile and desktop cancellation, replay rejection and unregistered URI refusal.
The portal first-link refusal returned home and a subsequent Apple switch
succeeded. The plugin suite passed 25 tests, the portal backend passed 10,
and the SDK passed 439. The separate real bridge and Python SDK integration
check proved another subject cannot resume the saved pairing and its owner
can reconnect with the same credential. The mobile UI test exercised the
Switch account banner and preserved a legacy pairing. The full qualification
run is pending. Use Homebrew OpenSSL 3 first on PATH for the iOS TLS fixture.

**12.6f and joint checks.** A device stores the issuer/client profile and
subject only after successful connection. A legacy pairing rejected by the
bridge is suspended for that subject. The mobile UI and SDK each retained
the same pairing on return. A foreground transport shares one in-flight
validation. Background status reads previously omitted the access token.
The full local social run passed with the rebuilt Phoenix image, real issuer,
portal, bridge, Python server and SDK. The first run exposed an obsolete
expectation of Authentik's generic denial page. The current check requires
`/?login=failed` and an anonymous portal session. A clean retry timed out
before the portal blueprint was reconciled. The next clean run succeeded.
The first native build succeeded but Detox exceeded four minutes. Allow
two system consent checks of up to two minutes each plus app interactions.

**12.6e and 12.6g · Local qualification complete.** The final disposable
portal run with the rebuilt application passed. It exercised the Apple JS
challenge, original state, denial and cancellation during additional proof,
portal return with no session, expired mail, invitation and registration,
Apple and Google grants, refresh, account isolation and disablement. Apple
and Google were simulated upstream. Real Authentik, PostgreSQL, Chromium,
mail capture, Python, bridge and SDK participated. Two cold starts had
blueprint timeouts before successful clean runs. No change to deployment
readiness thresholds. The native suites exercise real client and issuer
handoffs with fixture accounts. Live social acceptance remains separate.

- 55 deployment and policy tests, 25 plugin tests (including terminal
  device denial through polling), 10 portal backend tests, 58 focused
  mobile tests and 440 SDK tests passed. The SDK integration case passed
  separately. Mobile type checking, scoped Ruff and strict docs build passed.
  The full SDK type check still reports 58 diagnostics, identical to the
  baseline `9dc19194f` with the same compiler and shared test fixtures.
- `npm --prefix desktop/crystal-lattice-control-desktop-rn run test:macos-ui:bridge-auth`
  passed with Safari, including recovery after expiry, outage and restart.
  Result `Test-CrystalLatticeControlDesktopRN-macOS-2026.12.23_00-30-20-+0100.xcresult`.
- `npm --prefix mobile/crystal-lattice-control-rn run test:ios-ui:accounts`
  passed both Detox phases and the iOS simulator XCTest. The earlier XCTest
  raced a dismissed WebView. Waiting for nonexistence avoided querying its
  hittability after dismissal. Result
  `Test-CrystalLatticeAccountUITests-2026.12.23_00-48-43-+0100.xcresult`.
  No disposable project containers, volumes or account simulators remain.
- The image build warned about existing Plug 1.20.6 and Req 0.5.18
  advisories, including a high-severity Req decompression issue. No package
  upgrades in this change. Review those separately before general release.

**Next checkpoint.** Commit only the account recovery work on approval.
Stage the matching portal image, back up the active configuration and issuer,
then apply the managed identity profile and portal with the two existing
`portal.sh` modes after explicit confirmation. Preserve the running relay,
database and registration setting. Verify the release before owner testing.
Use a new iOS build and updated server plugin and Desktop for the new client
behavior. Keep real deployment details in private operations records.

### Step 12.6g · Release staging · December 23, 2026

The owner authorized commit and deployment. The release includes registration
recovery `9dc19194f` and account switching `75385dc3a`. The local AMD64 build
used the prior build-only Erlang emulation setting after the initial builder
failed. Startup, health, public configuration, landing page, invitation creation
and delivery controls passed local checks. The staged image configuration
digest matched the local artifact. Archive integrity, the database dump catalog
and backup checksums passed. All five services remained healthy on the previous
release. Activation still requires confirmation of the service and configuration
changes. Pin `BRIDGE_ADMIN_REVISION` to the full `75385dc3a` commit. Retain the
registration setting, relay and database. Verify both issuer and portal before
physical acceptance. The private operations guide identifies the backup.

### Step 12.6g · Hosted activation · December 23, 2026

The owner confirmed all three operations. After checking the existing backup,
active revision and image, applied `75385dc3a` with `portal.sh identity`,
updated the two private image references and ran `portal.sh up`. Both issuer
processes matched the committed identity code and verification template.
The portal runs the staged AMD64 image. Existing portal sessions ended.
Registration remained open. The relay and PostgreSQL container IDs were
unchanged. All five services were healthy and public and private health,
discovery and portal checks passed. Both issuer discovery documents advertised
the correct issuer. The chooser offered Apple and Google.

Fresh hosted test attempts used the issuer-generated Apple challenge and a
simulated cancellation. The native request returned `access_denied` and the
original state to the mobile callback. The portal request returned to its own
callback and home with `login=failed` and no authenticated portal session.
No external provider account was used during deployment verification.

### Step 12.6g · Physical iPhone acceptance · December 25, 2026

The owner confirmed successful acceptance on the signed iPhone build from
`75385dc3a` after outbound connectivity to the providers was restored. This
closes the hosted Apple and Google sign-in and account recovery checkpoints
for steps 12.6 and 12.6g.

### Step 12 · Standalone terminal acceptance · December 25, 2026

The owner confirmed that the standalone terminal test passed. In a fresh
workspace with only the demo bridge URL configured, an invited user completed
`auth login bridge` and device approval, checked the saved login with
`auth status bridge`, and started the server with `--server --enable-bridge`.
The server registered without Desktop or mobile initiating sign-in. Step 12.7
invited-release approval remains open.

### Step 12.7 · Release evidence review · December 26, 2026

Merged `origin/develop` through `4fdc59cef` by fast-forward. Existing local
changes were preserved. The following evidence belongs to this release review.

- BRG-018 and BRG-020 cover descriptor fields, policy validation, OIDC and
  static registration, active ownership and isolation through HTTP and
  channels. The [connectivity requirements](../../docs/development/specifications/bridge-connectivity/requirements.md)
  link the contract to the SDK and service checks. The account flow uses
  discovery and verified subjects without an Authentik admin dependency or
  additional quota, purchase or challenge service.
- Configured/default and additional login profiles were exercised in the
  [native checks](#browser-confirmation--final-native-results). The physical
  iPhone accepted code-free access. The [deployment runs](#deployment-matrix-closeout)
  cover local-open, static-token, both OIDC pairing policies and cleanup.
  Physical six-digit entry remains distinct from those runs.
- `tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md` records the successful
  December 16 disposable EC2 run `cl-oidc-e2e-a9ceff35f6`. The hosted test's
  `verify_restore` restored the archive into a separate PostgreSQL database
  and compared five original account IDs. The release rollback and return
  preserved account identity, portal secrets and an outstanding invitation.
  This covers isolated database recovery. It did not restore the live demo.
- [Revocation and expiry](#revocation-and-expiry-closeout) covers HTTP denial
  after expiry. Open-channel termination requires separate evidence. The
  original hosted invitation acceptance predates the separate **Create**,
  **Copy** and **Send** actions and the username-only option.

### Step 12.7 · Authorization and compatibility checks · December 26, 2026

- `test/fixture/bridge-auth/authorization.py` used the pinned Authentik,
  a fresh PostgreSQL volume, real Chromium grants and the Compose bridge.
  The bridge accepted replacement and rollback keys without restarting,
  rejected still-unexpired tokens after their signing key was removed from
  the refreshed key set and rejected renewal after grant revocation. Both
  app and registered-server channels closed at expiry. Rejoining on each
  socket failed, the registration disappeared and a separate authorized
  Python server remained visible. These are local results with a 30-second
  lifetime and zero skew. The pinned issuer publishes one signing key.
  The Elixir discovery test exercised an overlapping two-key issuer separately.
- The first deployment logged the current access token on Phoenix joins.
  Tests reproduced this, unfiltered bridge headers in full and chunked legacy
  requests, logging of pairing codes and session IDs, and a partial join token
  in Python WebSocket debug frames. Changed parameter filtering, request-header
  handling and logging. Keep the terminal pairing banner for the server owner.
  Redeployment of the bridge and restart of updated Python clients are separate
  from these local checks. Treat earlier logs as sensitive.
- The mobile manager stores grants with Keychain by issuer and client. The
  server plugin replaces its mode 0600 credential file under a file lock.
  Desktop forwards the browser callback and receives status. The SDK account
  test denied cross-account resume, preserved the saved pairing and restored
  owner access. iOS Detox passed six-digit pairing, saved-session reconnect
  and direct HTTP setup in the Release simulator build. The Bonjour Docker
  fixture mounted the wrong directory and assumed a fixed port. Two isolated
  containers now install the actual CLI and discover and call its advertised
  HTTP endpoint. Physical Bonjour selection and authenticated six-digit entry
  remain distinct from these results.

### Step 12.7 · Credential fixes and verification · December 26, 2026

The branch subsequently fast-forwarded to `origin/develop` at `d2cdbb8d5`.
The two extra commits concerned installer releases and their checks. No
merge conflicts occurred. Edits already in the worktree were retained.

The expanded log check found the rejected refresh token in an Authentik
2026.8.5 warning after revocation. No active refresh token was found in the
sampled logs. The managed issuer now filters structured token fields while
keeping the error reason. The base Compose file mounts the filter under
`/data/user_settings.py`. The portal imports it alongside the callback
middleware. Both deployment paths package it with their identity release,
including installations whose earlier base profile lacks this file.
The final disposable run required a visible filtered denial, checked the
actual grant values against Compose, device-login and Python server logs,
and passed. The log checks apply to the tested revision. Keep the credential
requirement open until the hosted instance also runs the fixes.

| Boundary | Evidence |
| --- | --- |
| Bridge | 84 Elixir tests passed. Four pre-existing placeholder or disabled WebSocket tests were skipped. New channel coverage exercises required pairing, owner resume, wrong-account denial and legacy header filtering. |
| Server and SDK | 149 Python tests passed with the hosted demo probe deselected. The separate Docker Bonjour test passed. 440 SDK tests, the authenticated SDK integration and all five bridge E2E cases passed. |
| Mobile | 72 component tests and both iOS simulator Detox flows passed. The first combined run timed out during a saved-endpoint assertion and an SDK backend startup. Separate reruns passed without relaxing assertions. The abandoned test backend was stopped. |
| Portal | Real local Authentik, PostgreSQL, Chromium, captured mail, Python server, bridge and SDK passed with simulated upstream social responses. Verified email and assigned username invitations, explicit delivery, verification, replay/expiry denial, SMTP retry, isolation, removal, deactivation and log checks. No external mail was sent. |
| Deployment | 90 deployment tests with Docker Compose checks enabled and the recording AWS script passed against a disposable Git snapshot containing the edits. This verified packaging and command contracts. The earlier live AWS results are separate. |
| Documentation | Updated the quickstart, protocol, account management, EC2 and identity deployment guides. Removed unsupported terminal logout instructions. Reviewed TLS visibility, credential ownership, access removal, recovery and key replacement. All 20 documentation tests and the strict site build passed. |

The hosted deployment and personal devices were unchanged. Do not copy raw
logs for review. Review the running version and log retention privately before
inviting testers. Reuse the installed iPhone app. The earlier LAN issuer's
certificate and CA expired in December. Prepare a separate trusted endpoint
for authenticated code pairing so the demo pairing policy stays unchanged.

### Step 12.7 · Hosted deployment and phone preparation

On December 27, 2026 the owner activated the tested AMD64 bridge image from
`38df2fe1a` and removed old test accounts. Verified the image and the existing
rollback backup. Took and checked a fresh PostgreSQL backup after user removal.
Deployed the matching `portal.sh identity` release. The portal application,
PostgreSQL and running relay were unchanged during issuer activation. Kept
registration open and hosted pairing disabled. The prior 90 deployment tests
included unrelated edits. The isolated committed revision passed 83 deployment
tests and the recorded AWS checks.

Both issuer services loaded the expected files. All five services were healthy.
Public and private endpoints passed. A fresh browser reached the password form
and Apple and Google buttons. Both issuer processes reached the providers and
negotiated Oregon SES STARTTLS. No test email was sent. The initial HTTP 500
and 503 responses were confined to startup. The follow-up sample included a
successful token exchange, six redacted bridge joins and no matching unmasked
token fields or HTTP 5xx responses. No live grant was revoked for testing.

Prepared the [physical iPhone test](#step-127-human-acceptance) separately.
The Mac completed disposable CLI device login, browser PKCE login, Bonjour
lookup, direct HTTP, OIDC six-digit pairing, saved resume and a proxied request.
The isolated bridge and issuer remain available. The server was stopped so
the tester can see the code in their terminal. Actual phone interactions and
live invitation delivery remain for the owner. No personal server was stopped.

### Step 12.7 · Owner acceptance on December 27, 2026

The owner confirmed that the hosted email and assigned-username invitations,
physical iPhone Bonjour discovery, authenticated six-digit pairing and saved
reconnection worked. The isolated test server was stopped. Its five Compose
containers, database volume and network were removed and their absence verified.

**Safari password saving.** During acceptance, Safari saved the display name
as the login identifier. The owner included this correction in step 12.7 and
removed personal workspace restarts from the rollout.

### Step 12.7 · Password saving and release promotion

The password prompt now renders the verified email or assigned username beside
the two password fields. The label is **Sign in as** and the input is read-only
with `autocomplete="username"`. The disposable social-enabled suite passed
all three enrollment paths through Authentik, including validation of the
rendered form, actual account creation and subsequent password sign-in. Portal
deployment tests passed with the Docker Compose gate enabled (13 tests).
The owner's Safari Passwords check remains open until the hosted update.

Closed the credential-handling requirement against the December 26 regression
evidence and December 27 hosted deployment and log sampling recorded above.

The password-only integration run also passed from an isolated release snapshot.
Both disposable projects were removed. The fix is commit `501cc33c9`, promoted
to `develop` and `main` at `2413798fe`. Public CI passed all four jobs on each
branch (develop run `52178649325`, main run `52179250887`). The authenticated
portal and relay release comparison identified only the enrollment blueprint
for deployment. The hosted database backup and previous revision were verified
before requesting confirmation to activate the identity release.

Activated `2413798fe` using the hosted identity release command. Both issuer
containers became healthy. The relay, portal and database retained their
container IDs. Checked the active enrollment blueprint on both the invitation
and open-registration flows. The hosted prompt generated the expected read-only
username AutoFill field for a verified email and an assigned username using
in-memory test identities. Both public issuers and key sets, portal session
endpoint, admin sign-in and registration redirects passed. Actual password
saving and subsequent AutoFill in Safari await the owner’s check. Use a normal
Safari window with password saving enabled and a fresh invitation, choose a
display name different from the login, save Safari’s generated password, then
sign out and use it to sign back in to the bridge portal.

### Step 12.7 · Safari comparison · December 28, 2026

The owner reported that Safari saved a generated password without an identifier
on `2413798fe`. The display name still separated the read-only identifier from
the password. The revised blueprint gives the password flow its own Display name
prompt, orders the identifier immediately before Password, and uses an email or
text input according to the invitation. The verified reservation still controls
the new account. No change was made to the social enrollment form.

Both disposable Authentik runs passed using a clean snapshot with the revised
blueprint and browser test. The tests checked the input types, address or alias,
DOM order, keyboard focus immediately before Password, enrollment and sign-in.
A separate local WebKit comparison using sanitized rendered forms passed the
navigation and focus checks. This comparison checks the saved identifier with
ordinary Safari and Apple Passwords. It does not create accounts or check a
password against a server. Start with the reordered fields, then try credentials
alone and an editable identifier only if necessary. The local result and the
later hosted Safari test remain open. No revised deployment has been made.

### Step 12.7 · Safari comparison on iPhone

On December 29 the owner reported that none of the Mac comparison forms
triggered generation or saving. That result cannot distinguish the proposed
field arrangements. All variants used a shadow root and canceled native
submission. The original hosted page did trigger saving with a blank username.

For iPhone, first try the plain HTML control with an editable email, native
submission and a redirect. It removes all form data before transmission. If
Safari recognizes it, compare A (reordered Authentik markup), then D (same
ordering with native HTML and submission) if A fails. WebKit exercised the
navigation and both control forms sent empty requests. No Apple Passwords
result has been confirmed for these tests. If even the control fails, move
the next comparison to a trusted test hostname before judging field order.

### Step 12.7 · Selected registration follow-up on December 29, 2026

The owner confirmed that the iPhone Safari comparison worked for all variants.
Chrome on iOS filled Display name with the username in A and Alias. Selected B
therefore keeps the final credentials form free of the display-name field, with
profile information collected on a preceding page. The prior same-page changes
are local experiments; do not deploy them as the selected correction. The owner
requested a short implementation/merge/deployment sequence and direct local
worktree merges. The draft above records that follow-up. Previous hosted
revision `2413798fe` and all earlier acceptance remain unchanged.

### Step 12.7 · Two-page registration implementation · December 29, 2026

The approved flow now asks for Display name on a dedicated profile page, then
shows only the read-only verified identifier and two new-password inputs.
Password completion takes the retained display name from the server-side flow
plan; identity, eligibility and activation still come from the verified
reservation and final transaction. Provider cancellation/password fallback
includes the same profile step. Social enrollment keeps its existing form.

Both disposable Authentik suites passed. The password-only run exercised fresh
setup. The social-enabled run first installed the deployed `2413798fe`
enrollment blueprint, then applied the revised blueprint through Authentik's
production importer before exercising the suite. Evidence includes all three
registration paths, preserved names, mismatch/retry, interrupted enrollment,
social cancellation/password fallback, Apple/Google enrollment, subsequent
password login and authenticated access isolation. The Compose credential
boundary checks passed with their gate enabled (13 tests). The deployment
command/configuration changes passed 35 focused tests against their staged
commit; ShellCheck and workflow validation also passed.

The new root `npm run deploy:authentik -- --sha <commit>` loads user configuration
and updates the selected base or portal-enabled identity profile. This change
needs no CLI/Manage release, mobile/desktop rebuild or bridge runtime update.
Commit/merge and CI verification precede the separately confirmed hosted
activation. The real Safari/Chrome save-and-AutoFill check remains open.

### Step 12.7 · Ready for hosted activation

Code commits `65aaacd55` (deployment entry points) and `de06b42f1` (separate
registration pages) are on main. Develop includes them through merge
`7991ab2a6`. Public CI passed all four jobs for both pushed revisions:
main run `52574679028` and develop run `52574680054`. The merged commands
resolved the same user-level configuration from both public worktrees.
Hosted preflight and the protected backup passed. No identity settings have
been activated yet. Next, obtain confirmation for
`npm run deploy:authentik -- --sha de06b42f12b917ad1aa9bdef0a4013b6c94e3ff3`,
then deploy, inspect the hosted pages and request the remaining Safari/Chrome
acceptance. Keep the existing portal image for this identity-only update.

### Step 12.7 · Hosted registration update · December 29, 2026

After owner confirmation, ran
`npm run deploy:authentik -- --sha de06b42f12b917ad1aa9bdef0a4013b6c94e3ff3`.
The base blueprints were unchanged; the managed enrollment/provider profile
was applied successfully. Both Authentik services were recreated and became
healthy. Before/after IDs confirm that the bridge, portal and PostgreSQL
containers and images stayed unchanged.

The active revision and SHA-256 digests of enrollment, completion policy and
provider-recovery code match the reviewed commit. Read-only hosted checks
confirmed the separate profile page, the credentials-only fields, both flow
binding orders, email/assigned-username hints, and enabled Apple/Google sources.
Public health, portal metadata, OIDC discovery and signing keys passed, as did
the anonymous portal/login/registration routes. These checks do not claim a
Safari Passwords result; the owner's browser acceptance remains open.

For that acceptance, start fresh registration or use a new invitation. Choose
password, enter a distinctive display name on the profile page, and confirm the
next page contains only Sign in as, Password and Confirm password. Generate and
save a password, then use AutoFill on sign-in and verify the saved identifier
and retained display name. Check iPhone Safari and Chrome with fresh accounts
or invitations as needed. If open registration requires approval, approve the
request before testing bridge access. No app reinstallation is required.
