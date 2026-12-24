# Unified bridge website and account portal

Give visitors, account holders and bridge administrators one bridge address.
Extend the existing Phoenix and React portal in the same container. Preserve
the separate Authentik issuer and the working bridge clients.

## Requirements checklist

- [x] **P1** The bridge root offers service information, sign-in and getting
  started. `/register` uses Authentik enrollment and the existing approval
  process when open. Invitation-only mode still supports invited enrollment.
  Welcome, pending, review and email links reach the appropriate pages.
- [x] **P2** One portal login leads to `/portal` with the user's identity,
  bridge access status, copyable bridge address, setup guidance and sign-out.
  Authorized operators can switch to `/admin` without another sign-in. Keep
  invitations, requests and users functional with bookmarkable routes and
  enforce administrator authorization independently on the server.
- [x] **P3** Direct visits to the issuer root return to the bridge. Preserve
  explicit Authentik administration and recovery, existing client sign-in,
  discovery, enrollment, verification and provider callbacks.
- [x] **P4** Keep browser sessions and privileges isolated from connected
  servers while retaining current bridge addresses, transport authentication,
  application traffic and streaming for supported clients. Support the unified
  entry point on prepared Docker hosts and single-host EC2 via CloudFormation.

Parent Task: tasks/20260821-modular-bridge-access-platform/000-main.md

Depends On: tasks/20260821-modular-bridge-access-platform/177-hosted-bridge-administration.md

Use the delivered login and invitation updates from
`tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`
through 12.6b. Its remaining release checks are independent. The completed
administration delivery remains the baseline. This task owns the new public
product behavior and reusable deployment changes.

## Decisions confirmed December 21, 2026

1. Use a data-only HTTP relay on the shared origin. Keep transparent HTTP
   support on separate origins.
2. Allow active members, verified managed applicants and former members, and
   eligible operators to see their own status. Bridge and administrator
   permissions remain separate. See the approved decisions in the plan.

## Investigation · December 21, 2026

### The shared address

- The Phoenix endpoint mounts `/ws`, `Bridge.HttpRouter` handles
  `/bridge/v1/*` and `Bridge.Router` serves `/health`. The bridge has no page
  at `/`. The portal also has a `/health` endpoint. Keep bridge health public
  at its existing path and check portal readiness separately.
- `bridge-admin/backend/lib/bridge_admin/portal_controller.ex` uses secure,
  host-only, HttpOnly login and session cookies with path `/` and SameSite Lax.
  Browser origin ignores paths. See RFC 6454 §4, RFC 6265 §8.5 and the Fetch
  standard's credentials modes. A different path cannot separate privileges.
- `bridge-elixir/lib/bridge/http_router.ex` requires a connection token and
  checks identity and access before proxying. Visiting a proxy URL in a browser
  alone does not grant access. On an authorized request, `request_headers/1`
  and `response_headers/1` pass Cookie and Set-Cookie respectively. The Python
  v2 filters in `application/python/agent_terminal_app/bridge_client.py` also
  pass them. A connected server supplies status, headers and bytes. The browser
  would receive them on the portal origin. A trustworthy Python adapter alone
  cannot enforce the boundary for all connected servers.
- `packages/frontend-sdk/src/transport/httpBridgeTransport.ts` uses explicit
  bridge token headers, consumes status and parses JSON, text or binary using
  Content-Type. Its text classification includes XML and JavaScript. Keep
  application Authorization distinct from bridge credentials. The legacy
  WebSocket path carries framed messages. Handshake cookies have no role in
  bridge authorization.

### Local evidence and limits

On loopback HTTPS in fresh Chromium and WebKit contexts, a synthetic Secure
HttpOnly SameSite=Lax cookie set at `/portal` accompanied default fetches to
`/api/session`, `/health` and `/bridge/v1/proxy/...`. It was absent with
`credentials: 'omit'`. With a browser bundle of the production HTTP transport
and a bound browser fetch, both engines sent that cookie and both synthetic
bridge headers. Supplying the transport's fetch hook with omission preserved
both headers and JSON parsing without the cookie. The default unbound fetch
failed in both engines because the SDK calls it as an object method. Include
this in browser adapter work. These were local browser-to-fixture observations,
not integrated authorization, deployment or isolation tests. No real account,
credential or server was involved.

### Identity and deployment constraints

- `bridge-elixir/deploy/authentik/portal/blueprints/portal.yaml` restricts the
  confidential client to active, non-superuser operators. `BridgeAdmin.Identity`
  checks operator membership during code exchange. The controller checks again
  on session reads and actions. `operations.expr` independently checks the
  signed command and current operator inside the transaction. Preserve those
  action safeguards. `akadmin` has a distinct recovery flow and stays outside
  portal administration. The service identity can read only the operator group.
- `complete.expr` creates an active verified user in `bridge-pending` or
  `bridge-users`. A declined request loses pending membership. Revocation of
  bridge membership also leaves the identity active. `enrollment.yaml`,
  `complete.expr` and `operations.expr` generate completion, review and approval
  destinations from the portal origin. Existing invitation tokens point at
  Authentik. The old review route is `/?review=<opaque reference>`.
- The deployment specification currently requires a separate portal origin.
  `deploy/remote-docker/portal.sh` expects the operator to provide routing.
  Under `bridge-elixir/deploy/aws-ec2-single-host/`, `host.yaml` already routes
  bridge and identity through separate distributions and Nginx listeners.
  `portal.yaml` adds a third distribution plus secrets and permissions.
  `portal-host.sh` selects that host on the issuer listener. Updating the URL
  alone cannot change this routing. Preserve the existing stacks' secrets,
  independent update lifecycle and installations without a portal.

## Execution plan
Status: Approved

### Design and sequence

After confirmation, establish the relay boundary before placing browser
sessions on the bridge host. Keep HTTP authorization, WebSocket control,
transfers, health and streaming in the bridge. The edge sends only portal
routes, callback, its JSON API and static assets to the existing portal
container. Preserve API errors and reject unknown routes without a blanket
HTML fallback. The portal remains independent of relay authorization.

Extend the portal's confidential authorization-code flow with PKCE, state,
nonce, exact issuer and callback. Keep identity and current privileges
separate. Use an issuer-side self lookup scoped to the authenticated subject
for profile and access, with no general directory permission for portal users.
Never accept a subject from the browser. Preserve session rotation, CSRF,
origin checks, logout, live operator checks and signed commands. Keep the
bridge public client, user identifiers and provider callbacks stable.

Use the existing application for `/`, `/login`, `/register`, `/portal`,
`/admin`, `/admin/invitations`, `/admin/requests`, `/admin/users`, `/welcome`
and `/request-received`. Preserve validated review destinations through login.
The landing page reflects registration and session state. Closed enrollment
remains enforced at the issuer. Keep the current administration experience and
support direct navigation, back, reload and mobile layout. Redirect only the
bare issuer root to the configured site, without forwarding arbitrary query
parameters. Preserve protocol paths, `/if/admin/` and dedicated recovery.

Integrate the prepared-host edge and the single-host EC2 portal add-on using
the existing bridge origin. Preserve separate-origin upgrades, portal-free
paths and rollback. Validate the product first on disposable HTTPS using the
existing portal harness, then exercise the two real deployment paths under
separate authorization. No commercial account features, native app redesign,
package rename or change to the standalone bridge protocol is planned.

### Implementation decisions and open questions

- **Approved relay policy.** Enable a data-only relay policy for
  shared-origin deployments. Strip cookies at the edge for all relay paths,
  including upgrades. Enforce isolation again in the bridge, independent of
  client and connected server. Use an explicit response header allowlist,
  preserve JSON, text and binary parsing and streaming, serve active formats
  as inert data, prevent browser redirects and apply restrictive sandbox,
  no-sniff and no-store response policies. Keep valid application authorization.
  Add browser fetch credential omission as defense in depth. Check the actual
  response contract before changing any supported client semantics. Keep the
  current separate-origin deployment available for transparent HTTP use. If a
  supported client requires browser cookies, navigation or active documents,
  stop and revisit a distinct relay origin and client address compatibility.
- **Approved identity policy.** Use one confidential portal login for
  active bridge members, verified managed applicants and users with access
  removed, and eligible named operators. Show each person only their own status
  and setup information. Preserve membership requirements for relay access.
  Keep inactive, incomplete and service identities and Authentik superusers
  outside the portal. Limit privileged navigation and operations to current
  eligible operators. Keep existing role restrictions in effect during upgrades.

### Documentation

Update the portal product, technical, requirement and acceptance specifications
under `bridge-admin/docs/development/specifications/administration/` and the
operator and member guide in `bridge-admin/docs/index.md`. Reconcile the
origin and upgrade contract in the bridge deployment specification, prepared
Docker guide and single-host EC2 guide. Record only relay contract changes in
`docs/development/specifications/bridge-connectivity/` and identity changes in
`docs/development/specifications/bridge-account-authentication/`. Keep current
instructions aligned with released behavior and preserve prior evidence.

### Task checklist

- [x] **1 · Investigation.** Trace routing, credentials, identity policy and
  deployment paths. Check browser cookie behavior locally. Evidence above.
- [x] **1 · Owner decision.** Confirm the two choices and implementation plan.
- [x] **2 · Transport.** Implement and verify the approved boundary and browser
  adapter changes before exposing a shared authenticated origin.
- [x] **3 · Identity.** Implement portal sessions, own status and operator gates.
- [x] **4 · Pages.** Deliver public, account and administrator routes and links.
- [x] **5 · Routing.** Integrate issuer redirect, enrollment, recovery and both
  deployment profiles. Complete local integrated verification and documentation.
- [x] **6 · Operator approval.** Obtain authorization before creating disposable
  hosted resources. Agree cleanup and rollback for those resources.
- [x] **6 · Qualification.** Exercise both deployment methods, confirm cleanup
  and record evidence before handoff. No live cutover belongs to this task.

### Requirement verification

Extend `bridge-elixir/deploy/tests/portal_login.py` as the decisive
`unified-bridge-portal-e2e` check. Start with the local production images and
`PORTAL_SOCIAL_TESTS=1 python bridge-elixir/deploy/tests/portal_login.py`.
Carry the same paths into `hosted_portal_aws.py` and `prepared_portal.py`.
Use real TLS routing, production portal, Authentik, captured mail, bridge,
registered Python server and SDK `bridge.hosted-auth.e2e.integration.test.ts`.

- **P1, P3** Visit both roots. Exercise open and closed registration including
  direct issuer enforcement, both invitation types, mail destinations, review,
  approval, denial, recovery and client discovery. Follow actual browser links
  through completion and verify resulting access or denial through the SDK.
- **P2** Verify member and operator sessions, reload and back navigation,
  independent admin API enforcement, current role removal, logout and no
  privilege elevation through ordinary enrollment. Exercise approved account
  states after the decision. Include desktop and narrow browser viewports.
- **P4** Use a signed-in browser through the deployed edge and an authenticated
  production SDK request. Verify the receiving server's headers, browser
  cookie state and inert response handling. Independently drive a client that
  sends cookies to verify server enforcement. Confirm functional JSON, text,
  binary, application Authorization, streaming transfers, WS and HTTP login,
  ownership, health and pairing. Exercise portal-free and split-origin upgrades
  and rollback on disposable deployments. Record resource deletion evidence.

## Implementation Notes

December 21, 2026. The owner approved both recommendations and execution, including disposable AWS qualification and the hosted rollout. Confirm exact high-impact server changes before activation. Domain retirement remains a later checkpoint.

The shared relay profile uses `BRIDGE_SHARED_ORIGIN=true` and advertises
`relay_policy=data-only`. The SDK browser receiver and cookie regression tests
failed on the baseline and passed after the fixes. Bridge unit suite passed
80 tests with 4 skips. Updated an obsolete header-list assertion to match the
existing AWS AllViewer policy. Full TLS integration remains under step 5.

Local password release `unified-1` exited successfully on December 21. The
real Authentik and browser run covered account states, invitations, approval,
revocation, recovery, mail, closed registration, SDK ownership and logout.
The server resolves the ID token's signed portal lookup key against its subject
on each profile read. The issuer returns only self data. Browser commands
cannot supply the key. Full edge qualification remains in progress.

The full local social run used synthetic Google and Apple responses, real
issuer flows, SMTP capture, a signed-in Chromium page, the production browser
SDK and Python client. It verified that the application received Authorization
without cookies on both SDK and credentialed fetch requests, that HTML arrived
as plain text under a sandbox policy, and that the browser session stayed
active. The Node SDK ownership and transfer checks also passed. All disposable
Compose projects were removed. Additional checks passed for the SDK (438),
portal frontend (13), portal backend (8), deployment suite including Compose
(77), documentation (20), frontend build and strict site build. Verified
320, 390, 810 and 1270 pixel layouts with synthetic data in Chromium and
WebKit. Increased sidebar link contrast after reviewing the screenshots.

The hosted suite is running from a disposable local checkout because the
production installers archive a Git revision. Its runtime inputs were compared
byte for byte with this worktree. The user's branch history is unchanged.

The first AWS portal build stopped during Docker startup. Teardown succeeded
but removed the detailed logs before diagnosis. The next run uses the public
ECR mirror for the portal's Docker Official Images and captures failed build
summaries before teardown. Its bridge and portal builds passed. The exact
cause of the first failure is unconfirmed.

The second hosted run proved relay access with and without the portal under
load, then hit an obsolete dashboard expectation for a pre-portal invitation.
Cleanup passed. Shared installations now check the exact landing page and
subsequent grant for legacy enrollment. Standalone installations retain the
issuer dashboard check. Added the legacy case to local integration too.

The updated local password suite passed including legacy enrollment, real grant
and browser relay isolation. The subsequent CloudFormation run reached the
shared site, verified both operational states under load, browser authorization,
registration, receipt and review links, and rollback and re-upgrade. All 32
rollback and 30 upgrade health probes passed. The prepared-host phase runs
on a separate fresh Compose project and database.

## Completion Notes

December 21, 2026. Completed the reusable implementation and deployment
qualification. Public product behavior and installer documentation accompany
the changes. The hosted operator's activation and acceptance remain separate.

- **P1–P3** Passed real Authentik and browser flows locally and through both
  AWS installations. Covered open and closed registration, invitation and
  review links, the prior invitation redirect, role changes, session and
  account states. Local checks covered recovery, both invitation types and
  simulated Apple and Google sources. No live mail or real social login was
  used. The managed profile still defaults to closed registration.
- **P4** The third AWS run completed successfully on single-host CloudFormation
  and the prepared-host SSH path. Both passed cookie and header isolation from
  Chromium through the SDK and registered Python client, owner-only discovery,
  transfer and real expiry checks. CloudFormation exercised the base installation
  before adding the portal, verified five identities after isolated database
  restore, and passed all 62 health probes across rollback and re-upgrade.
  The SSH release reapplied with stable service IDs. All three AWS runs verified
  deletion of their disposable resources. The SSH client warned about the
  test host's legacy key exchange. A separate local three-origin Compose
  upgrade also passed operator sign-in before and after the profile and image
  update and preserved the original bridge address. The unit suite includes
  binary upload and pairing coverage. Four unrelated gated Elixir checks were
  skipped. See the implementation evidence above for suite counts and limits.
- The first failed AWS build's exact cause remains unknown. The successful
  hosted build used the public ECR mirror. Under simultaneous transfers and
  logins, six portal requests succeeded in about ten seconds each on the
  disposable 2 GiB instance. This measures a short burst only.

## Post-completion follow-up

### December 21, 2026 · Portal sign-out and member pages

The owner reported silent sign-in immediately after explicit logout and
approved the sign-in correction and three-page member workspace. The prior
test stopped at the signed-out session response. A same-browser regression
reproduced the unintended restoration against the previous portal image.

- [x] Require fresh authentication on first visit and after sign-out. Reuse
  the managed user-switch flow and prompt for the named account on recovery.
  The 30-day browser flag records only prior portal login. It grants no access.
  The portal-specific policy shares the existing Authentik consent stage and
  fresh-login marker, so the public bridge client configuration is unchanged.
- [x] Use the administration shell and phone drawer for Overview, Getting
  started and Account. Display deployment-specific setup and copy actions,
  verified method labels and administrator navigation based on current role.
- [x] Update the member guide and portal specifications. The local Compose
  suite passed in Chromium with the real issuer, including warm first login,
  logout and immediate sign-in as another user, named confirmation on loss of
  just the portal session cookie, **Not you?**, returning to a saved route,
  phone-width navigation and Apple-only membership. Social upstreams were
  simulated. A separate disposable upgrade retained the previous base
  blueprints and passed operator login, switching, logout and recovery.

Passed 16 frontend, 9 portal backend and 77 deployment tests, plus 80 bridge
tests with 4 skips, strict site build and local Linux amd64 smoke test.
Checked layouts at four widths in Chromium and WebKit. The earlier real AWS
qualification covers the previous release. This follow-up was verified locally.
