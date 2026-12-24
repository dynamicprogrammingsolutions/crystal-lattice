# Hosted bridge administration and enrollment

Give bridge administrators a hosted Crystal Lattice page for inviting people,
reviewing registrations and managing bridge access. Authentik owns enrollment,
identity and email delivery. The hosted portal is live. The owner accepted the invitation flow and confirmed access as the invited user.

## Requirements checklist

- [x] **BRG-028** — A restricted administrator can use the hosted portal as
  the primary entry point without local tooling or full Authentik privileges.
- [x] **BRG-029** — Invite by email, manage single-use links and guide invited
  users from completed registration to their first bridge connection.
- [x] **BRG-030** — When registration is open, confirm receipt, alert reviewers
  and keep access pending until approval. Support approval and decline.
- [x] **BRG-031** — List users and manage bridge access independently of
  whole-account status and unrelated permissions.
- [x] **BRG-032** — Configure and deliver the required email through Authentik.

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
reviewed the local portal on December 15. Step 5 passed on both disposable deployment
paths. The invitation-only portal is live as of December 16 at `https://admindemo.crystallattice.dev`.
The owner accepted the hosted administration and invitation experience on
December 18 and confirmed access as the invited user on December 20. See [the local release check](../../bridge-admin/docs/development/specifications/administration/testing-strategy.md#local-release-check)
and [the execution order](#implementation-order). On December 15 the owner
confirmed the initial implementation commit `5cdc4bd5d`. Step 5 started
with `ec2618c46`, including the approved layout and email fixes.

## Decisions by stage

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
- **Steps 3–4.** The accepted workflow defaults to seven days and invitation-only
  registration. Decline sends no email. Reapplication needs manual follow-up.
  The deployment controls registration and Authentik owns account-wide changes.
- **Steps 5–6.** The disposable deployments used separate HTTPS origins.
  The owner confirmed `admindemo.crystallattice.dev` on the existing
  demo host. Serve `/` there and keep `AuthentikUrl`, OIDC, bridge and Apple/Google
  callbacks stable. Keep the existing Authentik admin site for recovery and
  diagnosis. Confirm live operations separately.
- **Step 6.** Use Oregon SES (`us-west-2`) for the Ireland demo host. The owner
  supplied the operator, sender and invitation recipient through private settings.
  Oregon SMTP authentication passed. The owner reported success with the
  live portal workflow. Agent-initiated external delivery requires explicit approval.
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
- [x] **5a** — Build the release off-host and add a separate portal origin to a fresh single-host CloudFormation installation.
- [x] **5b** — Run the hosted browser, SDK, private mail and capacity checks on EC2.
- [x] **5c** — Verify prior invitations, upgrade, rollback, restore and cleanup.
- [x] **5d** — Verify the prepared Compose host path independently and finish the operator instructions.
- [x] **5e** — Run the consolidated AWS fixture with both real token expiry waits and verify teardown.
- [x] **6a** — Confirm the portal hostname, inspect the live installation read-only and prepare the x86_64 image off-host.
- [x] **6b** — Owner approved Oregon SMTP identity creation and the portal DNS record. Verify IAM scope, SMTP authentication and DNS propagation.
- [x] **Approval · 6c** — Owner confirmed the separate HTTP and HTTPS Nginx sites, certificate issuance and guarded reloads.
- [x] **6c** — Verify the live redirect, separate certificate, renewal configuration, uncached 503 and existing service health.
- [x] **Approval · 6d** — Owner confirmed backup, configuration, identity changes, operator grant and portal startup. The first invitation is reserved for the owner.
- [x] **6d** — Deploy to the approved host, verify the restricted reader and reach the login screen from the public portal.
- [x] **6e** — The owner confirmed live invitation and invited-user access. The disposable issuer tests verified both messages, welcome and first connection separately.
- [x] **Human acceptance · 6** — The owner reported the hosted workflow worked well on December 18.
- [x] **6** — Finalize guides, requirement evidence, parent status and completion notes.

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

### Step 5 · Isolated EC2 qualification

On December 15 the existing installer created a disposable single-host bridge
in `eu-west-1` using `t3.small`. A separate builder and portal stack reused
the host, role and ECR repository. CodeBuild built the committed portal and
CloudFront published its own endpoint. Only the test host was targeted.
The local preview remains independent. No live mailbox or demo host was used.

The first installation changes Authentik's mounts and worker configuration.
One overlapping PKCE attempt timed out during recreation of those services.
Exclude that run from the capacity comparison and allow a maintenance window
for first installation. Repeat measurements with the portal stopped and
running on the same host and swap configuration. The relay stayed up.

The staged run completed with verified teardown of `cl-oidc-e2e-94ca143dac`.
The [capacity evidence](../../bridge-elixir/docs/development/specifications/bridge-deployment/testing-strategy.md#five-service-capacity-and-isolation)
compares portal stopped and running at the same instance size and swap setting.
At peak, the five-service run retained 153 MiB available and its six directory
requests took 9.50–10.25 seconds. Do not extrapolate to production traffic.
No capacity change was made to the demo host.

The original issuer accepted a pre-upgrade invitation. The hosted release
verified branded mail through an SSM-only Mailpit inbox, approval, decline,
competing reviewers, replay protection, recovery from failed SMTP, ordinary
user denial, operator removal and Python server registration plus SDK proxying.
The separate database restore reproduced five original account IDs. Switching
back to `5cdc4bd5d` and forward to `ec2618c46` retained account identifiers,
portal secrets and an outstanding invitation link. The database and bridge
container IDs stayed fixed and all 63 bridge health probes succeeded. This
checks endpoint availability, not uninterrupted traffic on a single socket.

A fresh prepared Compose project on the same disposable host used its own
identity database and keys. The SSH user needed access to the Compose plugin.
The first two managed blueprints raced default setup. Ordered reapplication
recovered discovery. The SSH deployment now checks those prerequisites.
The prepared deployment passed enrollment, review, SDK, revocation and
reapplication with no replacement of the original four service containers.

The [consolidated run](../../bridge-admin/docs/development/specifications/administration/testing-strategy.md#hosted-workflow)
`cl-oidc-e2e-520d5ef301` passed the CloudFormation workflow including the
real bearer expiry, restore and release rollback. It failed during fresh SSH
setup at the base blueprint gate. Cleanup completed. The prepared host now
waits for the original managed imports and retries failed definitions in
order through the issuer task queue. The earlier direct management command
applied content without updating the tracked instance status.

The December 16 rerun `cl-oidc-e2e-a9ceff35f6` exited 0 from the documented
entry point with `PORTAL_WAIT_FOR_EXPIRY=1` and previous revision
`5cdc4bd5d05bac7a2eaeaa04cf280d5b7cf359dd`. Both test paths rejected a revoked
user’s original bearer at expiry plus skew, preserved the other user’s access
and passed browser enrollment, mail, reviewer and SDK checks. Database restore,
rollback and return to the approved layout passed with 61 successful bridge
health probes. The separate prepared Compose project reused the disposable
host, edge and images and created new identities and storage. Reapplying that
release kept all four base services and operator sign-in working. The SSH
client reported legacy key exchange on the disposable image. Cleanup was
verified for all three AWS runs. No live service or external mail was used.

The local portal integration, 35 deployment tests with the Docker credential
check enabled, AWS recording and image archive checks, 437 SDK tests, 20 docs
tests, strict site build, lint and format checks passed. The local fixture
now discovers Mailpit's Docker-assigned loopback port after start and restart.
The EC2 bridge update now uses `--no-deps` to avoid applying base-only settings
to the managed identity services. The task 5 deployment changes remain in the
working tree, separate from the approved `ec2618c46` application commit.

### Step 6 preparation · Pending approval

Use the prepared Docker host path for the existing demo. Keep the existing
issuer and public bridge addresses. Confirm the administrator username,
monitored reviewer mailbox, sender, relay, protected SMTP settings location,
recipient for the first test invitation and whether registration stays closed.
Recommend the reviewed seven-day invitation default, invitation-only access
at launch, no decline email and manual follow-up for declined applicants.

After authorization, inspect the existing project, profile overrides, issuer,
current invitations, DNS, Nginx routing, swap and service health. Prepare the
image off-host, capture a backup and retain the prior effective configuration.
Show the specific high-impact commands and Nginx changes for confirmation
before applying them. Schedule the identity service restart. Verify live
login, invitation delivery and onboarding only for approved recipients.
Check existing account access and server connectivity, then obtain operator
and applicant acceptance. Keep provider activation separate from this work.

### Live preflight · December 16, 2026

The owner confirmed the portal hostname and invitation-only launch with a
seven-day default. Only read-only remote inspection has taken place. The
existing bridge and issuer returned HTTP 200. Both login blueprints match
the tested revision. The running profile stores branding on the persistent
data mount. Preserve it and the private Compose overrides. There were no
unexpired invitations and no existing portal client or administrator group.

The `t3a.small` is in unlimited mode. The snapshot showed 379 MiB available,
2,042 MiB swap free, zero OOM kills and 5.2 GiB free disk space (92% used).
Port 4100 was unused. Keep the build off-host and check space before backups.
The local Linux amd64 release from `ec2618c46` passed isolated startup, health,
public configuration and web asset routing as UID 10001. Its private archive
is `.crystal/bridge-portal-release/portal-ec2618c46-amd64.tar.gz` in this
worktree. No image was transferred. The local emulation flag is absent from
the runtime image.

The proposed DNS record does not exist. The current certificate covers only
the bridge and issuer. Plan a separate portal virtual host and certificate
so neither existing hostname needs replacement. Route 53 CREATE input is
staged locally under `.crystal/bridge-portal-release/portal-dns.json`.
The blank private settings template is `~/.config/crystal-lattice/bridge-portal.env`.
No SMTP settings were present in the running worker. SES in `eu-west-1` is
sandboxed and its sole verified address already belongs to an Authentik
account. A new recipient and approved mail configuration are still required.
No DNS, TLS, Nginx, identity, user, mail or production runtime changes were made.

### Oregon SES selection · December 16, 2026

The owner selected SES in `us-west-2`. Keep EC2 and the existing deployment
in Ireland. The private portal settings now use `email-smtp.us-west-2.amazonaws.com`
on port 587 with STARTTLS. The Oregon account has production sending enabled.
Both sender and domain are verified, with successful DKIM. The Ireland host
negotiated TLS 1.3 and the relay offered authentication. No authentication
or delivery has taken place. There is one exact active regular operator match
with an email address. The proposed recipient is separate and unregistered.
Check the full non-superuser constraint during bootstrap.

The SMTP username and password are empty. A private one-time setup script and
sender-restricted IAM policy are staged under `.crystal/bridge-portal-release/`.
Approval for a new SMTP-only identity, credentials and the staged DNS CREATE
is pending. No IAM, DNS, Nginx or production service changes were made.

### Step 6b · DNS and mail authentication · December 16, 2026

The owner approved the two proposed operations. The Route 53 CREATE for
`admindemo.crystallattice.dev` reached `INSYNC`. All four authoritative servers
and the demo host returned `34.241.86.46` (TTL 300 for the authoritative A record).
The single IAM user `crystal-bridge-demo-smtp` has one active key, the approved
`SendBridgeMail` policy for the selected sender and Oregon, and no additional
policies or groups. Derived SMTP credentials were saved in the local private
`bridge-portal.env` (0600). Do not rerun creation. The Ireland host verified
TLS connectivity. Local login with the project CA bundle received SMTP 235
over verified TLS 1.3. The default local Python CA store failed verification.
Authentication alone does not establish sending permission or delivery.

The existing host configuration passed `nginx -t`. Both proposed site names
and the certificate lineage were unused. Local Docker tests with a temporary
certificate exercised ACME file serving, HTTP redirect, unavailable upstream
503 and a simulated upstream 200. Scripts in the private worktree directory
`.crystal/bridge-portal-release/nginx/` are staged for sequential approval.
No Nginx site or certificate has been installed. No mail has been sent.

### Step 6c · Live portal HTTPS · December 16, 2026

The owner confirmed the three staged operations. The two additional Nginx
sites and the dedicated `crystal-bridge-portal` certificate are installed.
All three SSM invocations succeeded. HTTP redirected `/health` to the exact
portal HTTPS path and the ACME challenge path bypassed redirection. The
portal certificate covers only `admindemo.crystallattice.dev` and expires
March 16, 2027. The Certbot timer is active, with a webroot renewal and a
validation/reload hook. Renewal itself has not been exercised. HTTPS at `/`
returned 503 with `Cache-Control: no-store`, expected until the container
starts. The existing bridge and issuer returned 200 before and after each
operation and their certificate fingerprints did not change. All four
existing containers remained healthy without restarting. Nginx reported the
same nonblocking protocol-options warning for a separate cloud site before
and after enabling the portal TLS site. Leave the unrelated site alone.

The local private rollout helper is `.crystal/bridge-portal-release/rollout.py`.
Only `validate-local` has run. The proposed sequence is `backup`, `configure`,
`identity`, `bootstrap`, `up`, with independent checks after each step.
Before proceeding obtain explicit approval for those commands and effects.
The helper never sends mail. The operator can perform first delivery from
the live UI after login. No portal container, operator grant, backup, SMTP
configuration transfer or invitation has been applied by this checkpoint.

### Step 6d · Live installation · December 16, 2026

All five confirmed operations completed for `ec2618c46`. The private pre-change
backup is `/home/irelandsrv/crystal-bridge-demo/before-portal-ec2618c46` on
the host. The dump catalog, archive integrity and checksums passed. No live
restore was attempted. The release image hash matched the local build.
The original environment values and Compose override were preserved. Do not
repeat first-time setup or bootstrap on this installation.

The first identity command stopped locally before SSH on macOS Bash 3.2
with an empty options array. The retry used explicit SSH options. The updated
portal helper now appends the destination and command before array expansion.
The default invocation regression failed before the fix. Both SSH option
cases and all 37 local deployment tests passed with the Compose gate enabled.
Docker Desktop was started locally for the Compose check.

The bridge returned 200 on 33 of 33 public samples during the issuer update.
Discovery returned 502 or 503 on nine samples between 15:11:51 and 15:12:35
UTC and recovered by 15:12:42. The bridge and PostgreSQL container IDs were
unchanged. All five managed blueprints applied. The isolated administrator
group has only the selected active non-superuser. The service reader saw that
one group and its own token metadata. User and invitation collections returned
403. SMTP credentials are confined to identity services. Registration remains
closed. All five containers were healthy at final inspection, with zero OOM
kills and roughly 2 GiB free swap.

The public home page, JavaScript, CSS, public configuration and health endpoint
returned 200. A fresh browser reached the Authentik account entry screen
through **Sign in**. The expected HTTPS callback was verified. No operator
session or real invitation was created by the agent. The owner should sign in
with the designated regular account, use **Invitations** → **Invite user**,
keep seven days and send to the intended unused address. Use a separate
browser profile for acceptance, email verification, welcome instructions
and connecting a server with the new account. Record results before closing.

### Step 6 · Owner review · December 18, 2026

The owner reported that the hosted workflow worked well in response to the
acceptance steps. No defect or repeat deployment was requested. Do not require
another run of the same journey. The report did not separately enumerate the
mailbox steps or the first connection. Keep the final evidence review distinct
from the social-provider tests in task 175. In particular, check expired
invitation handling separately from the verified access-token expiry tests.

## Completion Notes

December 20, 2026. The owner confirmed the live invitation flow and access
as the invited user. This completes the December 18 acceptance. No repeat
invitation or manual disablement check is needed.

- **BRG-028 and BRG-031** — Restricted operator login, denial for ordinary
  users, loss of role, membership changes and independent account state
  passed on disposable deployments. The SDK reached the invited user's server.
  Renewal was denied after removal and the bridge rejected the original
  access token after its lifetime and clock allowance.
- **BRG-029 and BRG-032** — The owner confirmed the live user journey.
  The hosted tests separately captured invitation and verification mail,
  verified the welcome page, replay protection, resend and interrupted
  enrollment. A local browser also submitted a delivered invitation after
  its issuer expiry on December 20. The issuer denied it before account
  creation. The fixture shortens the invitation through the Authentik API.
- **BRG-030** — The disposable open-registration deployment covered pending
  access, reviewer mail, competing decisions, approval, decline and applicant
  mail. The live rollout remains invitation-only.

See the [acceptance evidence](../../bridge-admin/docs/development/specifications/administration/requirements.md)
and steps 5–6 above for the deployment, recovery, cleanup and release checks.
Hosted administration replaced the proposed local CLI as the primary workflow.
Real provider sign-in and the broader invited release remain in
`tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`.
