# Hosted bridge administration and enrollment

Give bridge administrators a hosted Crystal Lattice page for inviting people,
reviewing registrations and managing bridge access. Authentik owns enrollment,
identity and email delivery. Implementation is in progress. The portal has not been deployed.

## Requirements checklist

- [ ] **BRG-028** — A restricted administrator can use the hosted portal as
  the primary entry point without local tooling or full Authentik privileges.
- [ ] **BRG-029** — Invite by email, manage single-use links and guide invited
  users from completed registration to their first bridge connection.
- [ ] **BRG-030** — When registration is open, confirm receipt, alert reviewers
  and keep access pending until approval. Support approval and decline.
- [ ] **BRG-031** — List users and manage bridge access independently of
  whole-account status and unrelated permissions.
- [ ] **BRG-032** — Configure and deliver the required email through Authentik.

Parent Task: tasks/20260821-modular-bridge-access-platform/000-main.md

Depends On: tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md
for its deployed Authentik, group policy, enrollment and deployment baseline.
That baseline is available. The portal can progress alongside provider setup.
Push delivery and physical Android acceptance are independent.

## Scope and decisions

On December 14, 2026 the owner chose the hosted portal as the goal of this
update. Include the hosted UI, administrator sign-in, invitation and review
workflows, completion pages and Authentik mail from the first delivery.
Deploy one additional web container alongside the existing identity services.
The local-only UI proposal is superseded. The original CLI notes below remain
available for a separate interface decision. They do not gate the portal.

On December 15, 2026 the owner selected Phoenix and React. The portal and
Crystal Lattice Web use the same frontend stack and remain independent.
The portal owns its package manifests, lockfiles, components and styling.
Copying and adapting individual components is acceptable. Visual parity is
optional. Work can begin independently of the web UI branch. Verify the
portal through its ordinary build and functional acceptance paths.

The [administration specification](../../bridge-admin/docs/development/specifications/administration/index.md) owns the portal. The bridge
package owns deployment, including the identity services' SMTP settings.
The [account specification](../../docs/development/specifications/bridge-account-authentication/index.md) covers end-user sign-in.

- [Product experience](../../bridge-admin/docs/development/specifications/administration/product-spec.md)
- [Frontend behavior](../../bridge-admin/docs/development/specifications/administration/frontend-behavior.md)
- [Technical design](../../bridge-admin/docs/development/specifications/administration/technical-spec.md)
- [Deployment and SMTP](../../bridge-elixir/docs/development/specifications/bridge-deployment/technical-spec.md#hosted-portal-and-authentik-email)
- [Requirements and status](../../bridge-admin/docs/development/specifications/administration/requirements.md)
- [Hosted acceptance](../../bridge-admin/docs/development/specifications/administration/testing-strategy.md)

## Current position

Steps 1–4 have local implementation and automated evidence. The owner
reviewed the local portal on December 15. Hosted qualification
and operator rollout remain open. See [the local release check](../../bridge-admin/docs/development/specifications/administration/testing-strategy.md#local-release-check)
and [the execution order](#implementation-order). On December 15 the owner
confirmed the initial implementation commit `5cdc4bd5d`. The preview now
includes the subsequent enrollment, email and administration layout changes.
Include these changes in the deployment revision before step 5.

## Open decisions by stage

**Approved decision · 1c.** Authentik's general invitation permission also
allowed an unrelated enrollment flow. On December 15 the owner approved a dedicated
Authentik flow, limited to a fixed set of portal commands, with a bound
operator and transaction, verified group and object scope and atomic writes.
Keep the existing membership reader read-only. Verify the design against
concurrent reviews, retries and attempts to select unrelated flows before
connecting the portal UI. This adds pinned-issuer integration code and
upgrade testing. A broader invitation grant violates the required isolation.

- **Steps 1–2.** Local operator bootstrap and isolated permissions are verified.
  The preview preserves the original invitation flow and confines portal actions
  to `crystal-bridge-join`. Review existing links before a hosted migration.
- **Steps 3–4.** Confirm the proposed seven-day invitation default, whether decline sends
  mail, and when a declined applicant can reapply. Decide whether direct
  account creation, password recovery, account-wide deactivation and a
  self-registration toggle belong on the first operator surface. Explicit
  approval and decline of pending registrations are already in scope.
- **Steps 5–6.** Choose the public portal address and deployment targets. The proposed layout
  serves `/` on a dedicated HTTPS origin and keeps `AuthentikUrl`, OIDC,
  bridge and Apple/Google callback addresses stable. Keep the existing
  Authentik admin site for superuser recovery and diagnosis.
- **Step 6.** Collect the approved sender, SMTP relay settings, private credentials and
  reviewer mailbox through operator configuration. Decide how to expose
  failures and reissue mail without retaining a second user directory.
- **Future direction.** Decide whether to retain a CLI for automation. The original CLI scope
  and AWS-specific discovery details are preserved below.

## Stack selection and sizing evidence

Phoenix supports the existing Elixir service development model and potential
future management features. React supports interactive review and directory
views. The compiled browser application and Phoenix API ship in one container.
FastAPI was also considered. The selection weighed future operations and
concurrency alongside the cost of another runtime on the host.

Local Linux ARM64 comparisons used two CPUs and three runs per framework.
With 50 synthetic user records held for 1.6 seconds per request, median
additional anonymous resident memory at 100 concurrent requests was 1.66 MiB
for Phoenix and 2.62 MiB for FastAPI. At 500 it was 8.85 and 13.37 MiB
respectively. Immediately after the 500-request batch, increases over the
pre-batch reading were 26.17 and 13.85 MiB. A separate minimal-service test
showed a larger idle footprint for Phoenix. These observations exclude real
OIDC, upstream calls and swap pressure. They cannot establish production
capacity. Measure the five-service deployment during load and recovery.

## Supporting facts and existing evidence

- `bridge-elixir/deploy/aws-ec2-single-host/single-host.env.example` currently
  exports `BRIDGE_STACK_NAME`, `AWS_REGION`, `ALLOW_AWS_DEPLOY` and
  `BRIDGE_SINGLE_HOST_INSTANCE_TYPE`. The user's private copy is normally
  `$HOME/.config/crystal-lattice/single-host-bridge.env`.
- `bridge-elixir/deploy/aws-ec2-single-host/host.yaml` publishes
  `AuthentikUrl` and `AdminApiTokenSecretArn` on the runtime stack
  `${BRIDGE_STACK_NAME}-single-host`. The latter identifies a Secrets Manager
  secret, not the token value.
- The existing `deploy.sh admin-token` action retrieves that secret and
  intentionally prints it. Ordinary CLI administration should retrieve the
  value into memory without relying on the operator to run/re-export this
  secret-revealing command.
- `bridge-elixir/deploy/tests/authentik-accounts.py` already exercises public
  user creation, password setting, invitation creation/enrollment, group
  approval and real PKCE grants. It is a disposable test fixture, not a
  production administration tool. Its synthetic-account group replacement
  and manifest cleanup must not become arbitrary real-user behavior.
- `packages/frontend-sdk/src/integration/__tests__/bridge.aws-auth.e2e.integration.test.ts`
  and `bridge-elixir/deploy/tests/hosted_auth_aws.py` provide the real AWS,
  Chromium, CLI and SDK boundary used by the current deployment acceptance.
- The managed bridge policy requires an active account with `bridge-users`
  membership. The invitation flow
  `crystal-bridge-invitation-enrollment` creates that membership.
  Ordinary bridge access does not confer Authentik administration privileges.
- Current access tokens last ten minutes. Removing membership/deactivating
  an account must retain the documented expiry-based revocation semantics;
  immediate disconnection cannot be promised.

- The successful Stage D owner enrollment invitation used an explicit 24-hour
  expiry. The pinned API accepts an `expires` timestamp and a slug-style
  `name`. Creation with a space-containing name or an `expiring` field was
  rejected during Stage D preparation.

### Verified Authentik constraints

- Authentik 2026.8.5 `authentik/stages/invitation/api.py` supports
  `POST /api/v3/stages/invitation/invitations/{uuid}/send_email/` with
  `email_addresses`. It builds the link from the request scheme, host and
  flow, queues email and returns 204. Use the public HTTPS identity origin.
  Configure outbound mail on both services and test delivery with a private
  mailbox or mail capture before real invites. No SMTP settings are passed
  by the current base Compose file.
- Its invitation stage deletes single-use invitations when the stage runs.
  The current blueprint runs that stage before credential entry and asks for
  an editable, unverified email. A safe design needs an intentional continue
  step before consumption, recipient validation, and an interrupted-enrollment
  recovery path. Exercise link preview, reuse, expiration, revocation, retries,
  email delivery failure, approval and denial with a real issuer and bridge.
- Authentik's [access requests](https://docs.goauthentik.io/add-secure-apps/access-requests/)
  are an Enterprise preview for time-limited grants. For the community
  deployment, pending group membership and explicit approval fit the existing
  access policy. Keep the pending group independent from `bridge-users`.
- Authentik documents the external-user landing error and the Brand's default
  application setting. Prefer explicit completion redirects for each standalone
  enrollment outcome. Do not send pending users into a protected application.
- References include [invitations](https://docs.goauthentik.io/users-sources/user/invitations/),
  [email API](https://api.goauthentik.io/reference/stages-invitation-invitations-send-email-create/),
  [redirect stage](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/redirect/)
  and [notification rules](https://docs.goauthentik.io/sys-mgmt/events/notifications).

## Retained CLI proposal

The original CLI outcomes below preserve earlier requirements and examples for
review. They apply to the CLI alone. Its no-extra-container constraint has no
bearing on the hosted portal. Decide the CLI entry point and any dedicated
registration commands separately if this direction proceeds.

- **CLI-001** — An operator can target the single-server AWS deployment
  using the existing sourced settings and configured AWS identity. The CLI
  discovers its Authentik address and retrieves its administration credential
  privately, without requiring the operator to copy the API token into the
  settings file.
- **CLI-002** — The CLI supports listing regular users and their access
  state, creating regular accounts, setting/resetting passwords, granting and
  revoking bridge access, and activating/deactivating an account. Bridge
  access and whole-account activation are distinct operations; membership
  changes preserve unrelated groups.
- **CLI-003** — The CLI supports listing invitations, creating an expiring
  single-use invitation and returning its enrollment link, and withdrawing
  an unused invitation. Invitation enrollment uses the existing managed flow
  and its bridge-access grant.
- **CLI-004** — The CLI uses Authentik's public HTTPS administration API
  with normal certificate verification. API credentials and passwords stay
  out of shell arguments, ordinary logs and public configuration. Enrollment
  links are revealed only as intentional operator output.
- **CLI-005** — Operators can use the CLI without opening the Authentik
  administration UI or adding another server/container. Existing manual user
  administration, deployment helpers, bridge login and policy enforcement
  remain usable. This is an operator tool, not a new bridge relay endpoint or
  an agent-visible administration action.

### CLI connection details

The CLI proposal uses the existing AWS deployment metadata.

1. The operator sources the settings file. Read `BRIDGE_STACK_NAME` and
   `AWS_REGION` from that environment. Use the normal AWS credential chain;
   the operator may select an already configured named profile with
   `AWS_PROFILE`. Adding a profile name to the file selects credentials,
   not permissions.
2. Call CloudFormation `DescribeStacks` for
   `${BRIDGE_STACK_NAME}-single-host`. Read `AuthentikUrl` and
   `AdminApiTokenSecretArn` from the returned outputs.
3. Call Secrets Manager `GetSecretValue` for that exact ARN and obtain the
   `SecretString` privately in the CLI process.
4. Call Authentik directly at its public HTTPS API base, currently
   `${AuthentikUrl}/api/v3/`, using `Authorization: Bearer <API token>`.
   Construct paths relative to the configured Authentik base address, rather
   than assuming that a future administrator portal URL is the API origin.
5. Resolve user IDs, the `bridge-users` group ID and invitation flow ID through
   the API, then invoke the requested administration operation.

The CLI does not need to connect through the bridge proxy, register a local
server, pair, SSH into EC2 or run SSM host commands. A normal user's bridge
OIDC access token is not the administration credential.

At the AWS boundary, the operator needs `cloudformation:DescribeStacks` for
the target stack and `secretsmanager:GetSecretValue` for its administration
secret. A customer-managed KMS key would additionally need the appropriate
decrypt permission; the current template uses the default secret encryption.
At the Authentik boundary, the token's principal needs the API permissions
for the requested operations. `ALLOW_AWS_DEPLOY=1` is an infrastructure-helper
gate, not an Authentik authorization grant.

The existing AWS CLI can be invoked with structured argument arrays, or an
AWS SDK can perform the lookups. Keep secret-bearing subprocess output out
of exception/log dumps. An implementation should account for the existing
deployment prerequisites before adding a new SDK dependency.

Relevant API surfaces already used or applicable to the managed deployment:

| Purpose | Public API surface |
|---|---|
| Find/create users | `/api/v3/core/users/` |
| Set a user's password | `/api/v3/core/users/{id}/set_password/` |
| Activate/deactivate an account | Update `is_active` on `/api/v3/core/users/{id}/` |
| Resolve bridge group and change membership | `/api/v3/core/groups/` and its membership actions |
| Resolve enrollment flow | `/api/v3/flows/instances/`, using the managed invitation slug |
| List/create/withdraw invitations | `/api/v3/stages/invitation/invitations/` and the selected invitation resource |

Confirm the membership-action and invitation schemas against the pinned
Authentik version before implementation. Prefer targeted membership actions
over replacing all of a user's groups.

Passwords should be read with a hidden prompt or a deliberate protected input
mechanism, rather than a `--password` value in shell history. Invitation
creation can return a link for operator sharing. Authentik email delivery
is part of the hosted portal regardless of the CLI decision.

Illustrative usage only:

```bash
source "$HOME/.config/crystal-lattice/single-host-bridge.env"
bridge-admin users list
bridge-admin users create alice --grant-access
bridge-admin users set-password alice
bridge-admin access grant alice
bridge-admin access revoke alice
bridge-admin users deactivate alice
bridge-admin invites create --expires 7d
bridge-admin invites list
bridge-admin invites revoke INVITATION_ID
```

A future CLI can consume the Elixir administration operations independently
of Phoenix controllers. Keep command parsing separate from those operations. If the
CLI proceeds, verify actual AWS lookup, the restricted API and resulting
bridge access in addition to the hosted browser acceptance.

## Execution plan
Status: Approved

Deliver the hosted administration portal alongside the managed Authentik
installation. Phoenix serves a Vite-built React frontend and same-origin JSON
operations. The backend owns administrator sessions and authority checks.
Authentik owns users, enrollment, group membership and mail. The portal
requires one additional container. Build for the target host off-host where
practical. Preserve the existing public issuer, provider callbacks, bridge
protocol, signing material and account identities.

### Implementation order

1. **Prove the Authentik workflows.** Use disposable Compose with the pinned
   server, worker, PostgreSQL, bridge and a test SMTP inbox. Exercise a
   restricted operator, a regular user and an unrelated identity. Establish
   the minimum permissions for invitation, review and group operations.
   Prove an explicit continue step before invite consumption, mailbox binding,
   interrupted enrollment recovery and the exact recipient of approval mail.
   Check competing decisions and replay through real flows. Resolve any
   permission or transaction limitation before depending on it in the portal.
2. **Build the portal in parallel with step 1.** Set up the Phoenix application,
   typed Authentik adapter and React/TypeScript frontend under `bridge-admin/`.
   Use Vite, Tailwind, shadcn/ui with Base UI and Lucide. Establish operator
   sign-in, session expiry, logout and CSRF protection. Package the compiled
   assets with the Elixir release and run it behind a disposable HTTPS origin.
   Complete the authorization integration using the verified step 1 boundaries.
3. **Deliver invitations end to end.** Start with one email field, expiry,
   send, copy, resend and revoke. Connect the actual invitation and verification
   mail to standalone enrollment, the branded welcome page and the configured
   bridge address. Run Playwright through the normal hosted UI and inbox.
   Verify the enrolled account can register a server and reach it via the SDK.
   This is the first usable review build. Offer a human preview here.
4. **Complete registration and access management.** Add open registration,
   pending confirmation, reviewer email, an authenticated review link,
   approval or decline, and applicant notification according to the agreed
   policy. Add Users with distinct account and bridge-access states. Exercise
   approval races, failed mail, retry, unrelated membership preservation and
   revocation through the token expiry boundary. Keep closed registration and
   ordinary application callbacks working throughout.
5. **Qualify deployment.** Exercise the selected infrastructure paths in
   isolation. Proposed order is single-host EC2 via CloudFormation followed by
   a prepared remote Compose host. Test fresh installation, portal updates,
   previous invitations, identity continuity, backup restore, rollback and
   cleanup. Measure memory during bursts and after responses, swap activity,
   pressure, bridge throughput and Authentik latency. Run the complete
   `bridge-admin-hosted-e2e` using the served release and real test inbox.
6. **Roll out and close.** Before a live change, agree the hostname, operator,
   authorized sender, SMTP secret location, recipient, migration and rollback.
   Obtain applicable deployment and email approvals. Verify HTTPS, real mail
   receipt and onboarding on the approved host. Record owner acceptance,
   sanitized evidence, guide updates and completion status in this task and
   its parent. Keep unverified cases open.

### Implementation decisions and open questions

The stack, independent frontend ownership, hosted delivery and Authentik mail
are settled. The earlier product questions still need decisions before their
respective steps. Recommended first scope is seven-day configurable invitations,
invitation-only by default, opt-in request review, bridge access controls and
Authentik-managed account recovery. Keep full account administration in
Authentik. Confirm decline notification and reapplication policy before step 4.
A dedicated portal origin preserves existing callbacks. Agree on session
persistence across portal restarts and the precise Authentik permissions after
the step 1 evidence. Escalate an unavailable restricted operation before
changing the security model.

The local CLI, billing, quotas and monitoring remain separate. Provider setup
can progress independently. Exercise configured social providers when available
and retain separate evidence for real provider acceptance. A disposable SMTP
inbox suffices for development. Live operations require their own authorization.

### Documentation

Update the portal and deployment specifications when decisions are verified.
Write the operator guide for initial setup, privileges, SMTP, updates, backup
and recovery. Document administrator and applicant workflows alongside the
existing Authentik manual. Preserve the distinction between ordinary portal
operations and privileged identity recovery. Publish supported behavior and
keep requirement evidence with each owner.

### Task checklist

- [x] **Approval · before implementation** — Owner approved implementation on December 15, 2026.
- [x] **1a** — Verify the object-scoped operator check and probe invitation permissions.
- [x] **1b** — Exercise isolated enrollment, mailbox verification and normal credential login.
- [x] **Decision · 1c** — Owner approved restricted Authentik flows for portal writes on December 15, 2026.
- [x] **1c** — Verify action scope, interrupted enrollment, competing decisions and decision mail.
- [x] **2a** — Exercise operator sign-in, session and logout through Phoenix and React.
- [x] **2b** — Verify the packaged release, provisioning and operator revocation.
- [x] **3** — Complete the invitation-to-connection browser and SDK check.
- [x] **Optional human preview · 3** — Owner tried the local flow and reported the confirmation label and email branding issues.
- [x] **4a** — Verify registration, competing reviews, access changes, closed registration and SMTP recovery locally.
- [x] **4b** — Verify revoked refresh grants and real access expiry.
- [x] **Local preview follow-up · 3–4** — Fix the verification label and mail branding, apply the approved administration layout and rerun the browser flow.
- [ ] **5** — Qualify deployment, capacity, migration, restore, rollback and cleanup.
- [ ] **Approval · 6** — Confirm the live deployment actions and designated mail recipients.
- [ ] **6** — Deploy to the approved host and verify receipt and onboarding.
- [ ] **Human acceptance · 6** — Review the hosted administration and applicant journeys.
- [ ] **6** — Finalize guides, requirement evidence, parent status and completion notes.

### Requirement verification

Use [hosted acceptance](../../bridge-admin/docs/development/specifications/administration/testing-strategy.md#hosted-workflow)
with separate browser contexts and real Authentik, SMTP capture, production
bridge client and SDK. The following observations decide each outcome.

| Requirement | Evidence |
|---|---|
| BRG-028 | A restricted operator signs in through the public origin and performs permitted actions. A regular user and a revoked operator cannot read or change protected records. |
| BRG-029 | The recipient receives the actual invitation, verifies their address, reaches the welcome page and opens their registered server. Exercise copy, resend, withdrawal, expiry, replay and interruption. |
| BRG-030 | The pending page and review inbox identify a saved request. Prove denial before approval and after decline, success after approval, safe competing reviews and enforcement when registration is closed. |
| BRG-031 | The Users view and real login agree on active and disabled access. Verify expiry of previous access and preservation of unrelated memberships and the account itself. |
| BRG-032 | Capture Authentik invitations, verification, reviewer alerts and approval messages. Observe recipient and URL correctness, failure recovery and receipt at a designated real mailbox before claiming live delivery. |

### Additional implementation verification

Run ExUnit, Vitest and Testing Library checks for the service and browser
boundaries. Verify the release, rollout and resource behavior through the
[deployment checks](../../bridge-elixir/docs/development/specifications/bridge-deployment/testing-strategy.md#five-service-capacity-and-isolation).

## Implementation Notes

December 15, 2026. The owner authorized implementation. Start with a
disposable local issuer, test mailbox and the portal release. Live deployment
and real email delivery retain their separate approval checkpoint.

### Steps 1a and 2a · December 15, 2026

The pinned Authentik 2026.8.5 API accepted an invitation for the managed flow
and an unrelated enrollment flow when the disposable service held global
`add_invitation`. Each returned 201. After revocation, creation returned 403.
Do not grant this permission to the portal. The narrowly scoped `view_group`
on `bridge-administrators` allows matching the operator's OIDC subject to
`users_obj[].uid` with `hashed_user_id`. General user and invitation lists
were denied. A test-only flow accepting a service-authenticated prompt and
returning a read-only result worked. Privileged writes through such a flow
would change the authorization model and require review.

Five ExUnit tests and four Vitest tests passed. A local Chromium run against
Phoenix, the actual React build and a disposable HTTPS issuer completed
operator sign-in and logout, rejected a missing CSRF proof and denied a
regular account. The single-instance in-memory session expires after an hour
or on restart. Login state is single-use with a five-minute limit. These are
initial implementation choices for the review build.

### Steps 1b and 2b · December 15, 2026

The compiled Phoenix/React image and opt-in Compose overlay passed the
[local release check](../../bridge-admin/docs/development/specifications/administration/testing-strategy.md#local-release-check)
with real Authentik, PostgreSQL, Chromium, a local TLS edge and Mailpit.
The fresh-install harness initially timed out. Dynamic proxy DNS, private
hexadecimal bootstrap inputs and dependency-ordered reconciliation now allow
fresh starts. Failed managed imports were observed before prerequisites were
ready. The retry logic lives in deployment bootstrap. Actual operator role
removal cleared the existing session on the next read. An issuer-created
single-use invitation survived a preview and failed on replay. The final
flow defers choosing credentials until after mailbox verification, protecting
the recipient from an earlier password set by someone with a forwarded link.
The account had no access before confirmation and signed in after completion.
The test used captured mail and removed its test containers, volume and network.

At this checkpoint the portal could not yet issue invitations, decide requests
or change user access. Two separate browser sessions submitted the same invitation and exactly one
reached the verification stage. This exercises the race through the browser,
without guaranteeing a particular database interleaving. Verify interrupted
recovery and issuer-side authority in 1c. The hosted portal, SDK acceptance, real SMTP and
production changes are outstanding. No live credentials entered the test.

### Authorization proposal before the step 1c decision

Keep Phoenix as the sole browser-facing portal. Authenticate the operator
through the existing confidential client. The service identity keeps only
object-level read access to `bridge-administrators`. Add an Authentik-owned
flow for each narrowly defined write, with a restricted authenticated caller,
a short-lived one-use transaction bound to the verified operator, recipient
and action, and a current membership check at execution. Fix the destination
flow, group and mail template at the issuer. Use an atomic decision and a
separate notification retry. Verify that a second caller, altered target,
expired or reused transaction and competing reviewers cannot change access.

This proposal required review because a managed expression would perform
privileged work inside Authentik. It adds integration with the pinned issuer
and requires repeating the permission checks on upgrades. The alternative
of giving Phoenix the general invitation permission failed the required
boundary in the disposable test. No production write or new grant was made.

### Step 1c approval · December 15, 2026

The owner approved the restricted flow design above. Proceed with issuer-side
authorization and portal integration. Retain the read-only membership token
and the separate checkpoint for live operations.

### Steps 1c and 3 · December 15, 2026

The restricted service and a separate action key sign single-use requests
bound to the operator, authenticated reader, action, arguments and expiry.
The issuer verifies all of them and rechecks direct current membership.
The reader received 403 on direct invitation creation. Replayed, expired,
wrong-caller, altered-address and unrelated-flow requests were denied.

The local portal created, copied, resent and revoked invitations through the
real issuer. Two browsers competing for one invitation reached verification
once. Reissue kept the reserved identity and rejected the previous verification.
Two reviewers racing approval and decline produced a single durable decision.
A real Authentik grant from portal enrollment registered the Python server,
exercised SDK discovery and proxying, and isolated a second authenticated
account. A declined applicant could not receive a bridge grant. Test mail
went only to disposable Mailpit. No public deployment has been changed.

### Step 4 · Local registration and access management

The preview defaults to seven-day invitations and accepts 1, 7, 14 or 30 days.
Open registration is a deployment setting, off by default. Local tests used
both settings. Decline closes the request without mail. Reapplication and
any change to these product defaults remain owner decisions. Invitation
acceptance and reviewed registration are separate issuer flows. Ordinary
user and operator sign-in still use their original clients. The Users view
manages regular external identities in `users/bridge` only.

`bridge-elixir/deploy/tests/portal_login.py` exercised signed commands, two
reviewers, mail recipient selection, a stopped SMTP relay, restart and retry,
operator revocation, provider grants, SDK isolation and closed direct URLs.
The initial access-removal regression failed because a valid Authentik refresh
token survived group removal. The disable command now revokes bridge refresh
grants for the selected user and removes outstanding authorization and device
codes for that provider. A rerun denied renewal and new login, maintained the
other account's renewal and honored the existing signed bearer before expiry.

### Step 5 preparation

The existing single-host helper archives committed bridge sources and serves
two public origins. Its current configuration does not provision this portal.
The local image build and portal overlay are available for the next release.
An initial real-rsync regression demonstrated that `deploy:bridge` could delete
an installed portal policy directory. The bridge-only sync now preserves that
directory and its Compose configuration. The regression passes against a
local SSH adapter. No claim of remote host deployment is made by this check.

The next deployment decision is the public origin and the target installation
paths. Recommended order remains a disposable single-host EC2 installation
using a separate portal origin, then an isolated prepared Compose host. Keep
the existing deployment untouched through those checks. Use private SMTP
capture for cloud automation and a separately approved recipient at rollout.

### Step 4b · Revocation and expiry evidence

The complete local Compose run with `PORTAL_WAIT_FOR_EXPIRY=1` exited 0.
After removal the selected user's refresh request failed with `invalid_grant`,
a different account renewed, and the disabled user could not start a fresh
bridge login. The original signed bearer listed servers before its expiry,
then received HTTP 401 with `invalid_access_token` after its real ten-minute
lifetime and 30-second clock allowance. This verifies portal removal on the
pinned release. Changes made directly in Authentik bypass the portal operation.
The test removed its containers, database volume and network.

For step 5, use the reviewed implementation revision. The existing remote
sync and EC2 source archive both read Git HEAD. Keep private provider
settings, bootstrap output and disposable preview data outside the archive.

### Local preview feedback · December 15, 2026

The owner found the enrollment flow usable and accepted the administration
layout as a draft. The local review exposed the temporary username on the
email confirmation screen and the default Authentik logo in messages.
New flows display the recipient address and use Crystal Lattice templates
with an embedded PNG. The disposable browser run covered both sign-up paths,
the four email types and the actual image bytes. Prior emails and in-progress
verification links retain the state captured at issuance.

The owner subsequently approved the [single-view layout](../../bridge-admin/docs/development/specifications/administration/frontend-behavior.md#entry-and-navigation).
The local portal now uses a persistent sidebar on desktop and a drawer on
phones. List, detail and invitation screens have a consistent left edge.
Only Users and Invitations lists offer Invite user. Sign-in still opens
Invitations unless a reviewer follows an emailed request link.

The packaged local Compose run passed including mail, concurrent reviews,
phone-width navigation and filtered Back, account changes, SDK discovery and
proxying. This rerun omitted the optional ten-minute expiry wait already
recorded under 4b. Chromium and WebKit checks used sample directory data at
320, 390, 810, 1270 and 1680 pixels. The existing preview received only the
updated portal container in this layout change. A separate Chrome check
verified sign-in, navigation and logout on that instance. Hosted acceptance
and physical-device review are separate from these local browser checks.
