# Add The AWS Email Waitlist And Integrate The Form

Parent Task:
`tasks/20260930-homepage-getting-started-and-waitlist/000-main.md`

Depends On:
`tasks/20260930-homepage-getting-started-and-waitlist/019-publishable-homepage-ui-walkthrough.md`

Previously Paused By:
`tasks/20261024-production-staging-website-channels.md` — the channel blocker
is cleared. Backend and disabled-by-default frontend work may continue, while
final website integration still consumes task `019`'s accepted staging
homepage.

Deploy a small AWS service that accepts mobile-release waitlist email
submissions, stores minimal consent evidence safely, sends a confirmation
through Amazon SES, handles withdrawal and delivery suppression, and adds the
actual working form to the homepage mobile-download step.

## Requirements checklist

- [ ] The approved homepage integration slot becomes an accessible email form
      only after a real deployed endpoint and tested contract exist.
- [ ] The form collects only a normalized email address, required consent
      evidence, and a non-personal consent-text version; it does not collect
      names, company, free-form profile data, IP addresses, or user-agent data.
- [ ] A dedicated AWS HTTPS endpoint validates requests, rejects malformed,
      oversized, automated-honeypot, or throttled submissions, and handles
      duplicate addresses idempotently.
- [ ] Records are stored in a non-public encrypted DynamoDB table with
      least-privilege access and without raw email values in logs. Original
      signup records and the separate withdrawal/suppression list are retained
      until an authenticated operator explicitly removes them; no automatic
      expiry deletion or database TTL is enabled.
- [ ] Amazon SES sends a plain confirmation message identifying the purpose,
      privacy route, and withdrawal method without tracking pixels.
- [ ] A recipient can withdraw through an opaque token flow, and withdrawn,
      bounced, or complained addresses are excluded from active-list export.
      The existing 12-month/post-launch deadline automatically withdraws an
      entry without deleting or stripping the original record.
- [x] SES bounce and complaint notifications update suppression state or
      produce an equivalent bounded operator-visible outcome.
- [ ] Authenticated operator commands support exporting the active list and
      the separate withdrawn/suppressed list, and explicitly deleting one
      address or a reviewed set without exposing a public read/admin API.
- [ ] The public privacy policy explains the waitlist purpose, fields,
      processor/storage location, retention, withdrawal/deletion route, and
      contact path in approved language.
- [ ] No browser bundle, repository file, workflow log, Lambda log, API
      response, or public object contains an email-list export, AWS secret, raw
      confirmation/withdrawal token, or private AWS account configuration.
- [ ] AWS and website production deployment require explicit human approval
      and are followed by a real public-path signup, confirmation, storage,
      withdrawal, and production-page verification.
- [x] The initial service does not implement bulk campaigns, segmentation,
      custom tracking, a public admin UI, or unrelated customer-profile data.

## Approved scope and remaining human gates

- `015`/`018` have no remaining dependency that blocks this task. They retain
  ownership of homepage layout/product/proof work; final publication reviews
  the integrated site.
- The user approved execution on October 7, 2026 after reviewing this task's
  SES revision and implementation/worktree summary.
- On December 14 the user authorized a local commit, main merge, removal of
  the task worktree and staging-only deployment. The local merge and staging
  deployment are complete. The user subsequently confirmed production waitlist
  activation on the existing homepage. Pushing main was outside that approval.
- Production and public no-index staging channels are deployed separately.
  Endpoint activation must therefore be environment-scoped and may be
  reviewed on staging before production publication.
- Use `support@dynamicprogrammingsolutions.com` for sender and replies, and
  SES `us-west-2` (Oregon). Use Oregon for the whole waitlist stack.
- Approved consent version: `mobile-release-v1`; consent is unchecked and
  required. Signup activates the record immediately; the receipt is not
  double opt-in.
- User-corrected retention: the earlier of 12 months after signup or 30 days
  after the mobile launch announcement is an automatic **withdrawal**, never
  deletion. Keep the original signup/email/consent record and a separate
  withdrawal/suppression entry until explicit operator deletion. Recipient
  withdrawal, bounce and complaint also preserve the original record.
  Database TTL and automatic deletion are disabled.
- Successful receipts are not resent. Suppressed addresses cannot publicly
  reactivate. Known failed sends have a 24-hour retry cooldown; ambiguous
  acceptance requires intentional operator recovery.
- Maintain a public, self-contained handoff: no personal addresses,
  machine-specific paths, local profile names, private AWS identifiers,
  credentials, or references/content from other repositories.

Remaining checks after production waitlist publication:

1. **AGENT:** Verify the deployed service and complete the hosted concurrency
   check and approved tests. Keep all controlled recipient details private.
2. **AGENT + HUMAN:** Confirm inbox receipt and withdrawal. After the user
   withdraws, verify the retained signup, separate marker and active export
   exclusion privately.
3. **HUMAN JUDGMENT:** Review the actual receipt, consent/privacy text, form,
   and integrated website preview.
4. **HUMAN — MANDATORY:** Approve the broader homepage release separately.
5. **HUMAN — MANDATORY:** Authorize destructive record cleanup/purge or teardown
   after a bounded affected-data review.

## Completion readiness review — November 12, 2026

The branch is clean at merge commit `51c99b08`; local `main` at `88d1ce24`
is included. The preserved implementation is `608635b3`. The later user
correction changes retention/deletion as recorded above; approved sender,
region, consent and activation policies remain unchanged.

Read-only AWS checks on November 12 recorded the following state.

- production access and sending remain enabled in `us-west-2`;
- the domain and support address are verified for sending, with DKIM
  `SUCCESS`;
- the separate support identity still reports `VerificationStatus = FAILED`;
- the proposed stack was absent at that point. See the December deployment checkpoint below.

At this review the configuration-set test had not yet run. See the December
14 checkpoint for the subsequent authorization denial.

Repository findings to resolve before deployment:

- The parallel same-revision claim test has a recorded intermittent failure.
  Passing isolated reruns do not settle whether the cause is the product or
  the simulator. Preserve the one-winner assertion and obtain authoritative
  DynamoDB evidence before enabling real-user collection.
- `PreviewOrigin` currently accepts only localhost/loopback, so it rejects
  `https://staging.crystallattice.dev` despite the follow-up's staging plan.
- The receipt's withdrawal/privacy links use the backend `SiteUrl`, which
  currently defaults to production and is not exposed by the deployment
  script. Merely setting the staging frontend endpoint would send recipients
  to a disabled production withdrawal page.
- The standalone withdrawal page bypasses the common layout and therefore
  needs an explicit staging review for the channel's full no-index metadata,
  identity and analytics rules.
- GitHub environment endpoint variables are already separate. The workflow
  still publishes from `main`; a task-branch staging review needs the existing
  approved staging-only publisher or an explicitly approved earlier source
  integration. Do not silently widen deployment branch trust.
- Task `019` has no accepted final homepage recorded yet. Backend work can
  continue; final website integration consumes its H8 handoff and the
  compatibility task's accepted content checkpoint.

The continuation plan was approved on November 12, 2026. Historical policy and
implementation approvals remain recorded. AWS mutation, messages, staging
publication, source publication and production activation retain their
explicit gates.

## Live verification — December 14, 2026

**Sender verified and live suppression passed.** The mailbox owner completed
verification. Both SES APIs now report success for the individual support
identity and its domain in Oregon. The deployed signup API accepted fresh
bounce and complaint simulator requests. Both events produced separate
suppression records, preserved the originals and excluded the test addresses
from the active export. SES then accepted one controlled receipt at 14:29 UTC.

**Production is live** at `https://crystallattice.dev/#get-mobile`. The
privacy disclosure is at `https://crystallattice.dev/privacy/`. Staging
remains live against the same table. New receipts from both sites use production
links. Previously issued staging links continue to work on the staging host.

**Next human check** — confirm a real receipt and use its exact withdrawal
link. Opening the link alone leaves the signup active. Choose **Withdraw**
to test removal from the active list, then report the outcome without posting
the private URL. Repeated signups do not resend the receipt.

**Source publication** — on December 15 the user authorized pushing the
pending main commits, including the waitlist workflow and operator commands.
The push triggers Public CI and Deploy Static Sites. Check both workflow runs
against the pushed SHA, then verify the production and staging forms and
withdrawal pages. The original direct production deployment is recorded below.

## Deployment checkpoint — Oregon backend promoted to production

CloudFormation completed the corrected stack on December 4, 2026 at 07:44 UTC.
Read-only inspection on December 13 verified the stack's recorded change-set
ID fingerprint, all 23 resource statuses, the original template and every
staging parameter. `waitlist-staging-review-v2` is no longer available as a
pending change set. The December 14 update finished `UPDATE_COMPLETE`. Do not rerun creation.

From the main checkout, use `bash deploy/aws-waitlist/deploy.sh status`
for the current stack, site and pending reviews. For authorized routine code
updates run `bash deploy/aws-waitlist/deploy.sh update`. It exits without
AWS writes if the template already matches. With changes it asks for
`PREPARE` and then `EXECUTE` after review. After production authorization,
`./deploy/aws-waitlist/deploy.sh promote` switches the receipt site to production
and keeps staging as the second origin. It checks that the package is unchanged.
The landing site must be published separately. See the production promotion
section of `deploy/aws-waitlist/README.md` for sequencing and rollback.

For operator counts run `./deploy/aws-waitlist/operations.sh status`. Authorized
active and suppression exports use `export` and `export-suppressed` with the
same launcher. See the private operator section of that README for file
locations, overrides, and explicit deletion safeguards.

The deployed API accepts requests independently of website publication.
Both sites are published. Inbox review and destructive cleanup remain separate steps.

The December 14 recheck supersedes the earlier failed individual identity
status. The verified sender and domain both report successful DKIM. Production
access and sending remain enabled. No further sender changes are needed for
the tested path.

The following records the deployed scope and the remaining acceptance steps.

1. The reviewed package and change set were prepared and verified in Oregon.

2. The stack contains 23 CloudFormation resources: one table, two Lambda functions
   with separate roles/log groups, HTTP API with two routes/integration/stage,
   explicit waitlist SES configuration set/event destination, SNS
   topic/policy/subscription, invocation permissions, bounded asynchronous
   retries, one suppression processing/delivery alarm, and a daily EventBridge
   automatic-withdrawal rule with its scoped invocation permission.

   The deployed template sets 100 send reservations/day, gateway target 1 request/sec
   with burst 5, API concurrency 2, timeout 15 seconds, 14-day non-PII logs.
   The separate event-processing function has a 900-second ceiling so a
   paginated deadline sweep can process retained records; it sends no mail
   and has no deletion permission. The table has no TTL.
   All valid signup requests receive the same throttled response when the
   global budget is exhausted; withdrawal does not use that budget.
   Usage-based charges apply; these controls are not an account-wide spend cap.

3. **AGENT:** Use the authorized private recipient for the controlled receipt. Use
   SES mailbox-simulator addresses for deployed bounce/complaint evidence.
   The ceiling is 3,000 receipts over 30 days. Include email data and
   API Gateway, Lambda, DynamoDB, SNS and CloudWatch in usage estimates.
   Assume no free-tier credit or hard account-wide spending cap.

4. Verify the public HTTPS signup, stored state, actual receipt, recipient
   withdrawal, active-export exclusion, and simulator bounce/complaint paths.

5. The non-secret endpoint is configured separately in `staging-sites` and
   `production-sites`. Use the host in the actual received link for verification.
   Preserve the staging withdrawal origin while issued links still need it.

## Supporting facts and research

- A build without a configured public endpoint disables collection. The current
  live builds both use the same verified public endpoint.
- A landing-page push to `main` triggers the static-site deployment workflow.
  Local implementation and previews do not authorize publication.
- Read-only AWS inspection on October 6, 2026 found production sending enabled
  in `us-west-2`, the domain `dynamicprogrammingsolutions.com` verified,
  and the separate support-address identity and DKIM reporting failed
  verification. All three expected domain DKIM CNAMEs resolve correctly.
- Read-only inspection on November 5, 2026 supersedes the old DKIM concern:
  the domain and support identity now both report DKIM `SUCCESS`, the domain
  remains verified, and the support address remains verified for sending.
  The separate support email identity still reports `VerificationStatus =
  FAILED`; treat that as an identity-status inconsistency to observe during the
  controlled configuration-set send, not as evidence that current SES sending
  is broken.
- Existing sending has no explicit configuration set; no configuration sets
  or bounce/complaint SNS destinations were found in that region. Existing
  feedback forwarding is enabled.
- Domain verification supports ordinary sending; SES documents explicit
  email verification for advanced sending/configuration sets. Verify
  effective sender authentication rather than assuming the existing basic
  sender proves event publishing is ready.
- Do not recreate the identity/DNS, retry DKIM, or request production access.
  Current sending and DKIM are working; only propose shared SES changes if the
  controlled waitlist-specific send produces new evidence that requires them.
- API Gateway throttling is best effort. Add non-identifying aggregate
  sending limits, strict body validation, honeypot and conditional writes.
- The corrected model disables DynamoDB TTL. A deadline excludes an address
  from active sending/export and the scheduled worker persists withdrawal.
  Only explicit operator deletion removes signup/suppression records.

Public discovery commands (set `AWS_PROFILE` locally to an authorized profile):

```bash
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-account \
  --query '{ProductionAccessEnabled:ProductionAccessEnabled,SendingEnabled:SendingEnabled,SendQuota:SendQuota}'
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity dynamicprogrammingsolutions.com \
  --query '{VerificationStatus:VerificationStatus,VerifiedForSendingStatus:VerifiedForSendingStatus,DkimStatus:DkimAttributes.Status}'
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity support@dynamicprogrammingsolutions.com \
  --query '{VerificationStatus:VerificationStatus,VerifiedForSendingStatus:VerifiedForSendingStatus,DkimStatus:DkimAttributes.Status}'
```

Discover identity ARNs/stack outputs privately under deployment credentials.
Never paste complete responses or account identifiers into this task.

Primary references:

- https://docs.aws.amazon.com/ses/latest/dg/creating-identities.html
- https://docs.aws.amazon.com/ses/latest/dg/send-email-authentication-dkim.html
- https://docs.aws.amazon.com/ses/latest/dg/monitor-using-event-publishing.html
- https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html
- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-events-rule.html
- https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html
- https://aws.amazon.com/ses/pricing/

## Execution plan

Status: Approved

This continuation plan supersedes the pre-reconciliation execution order.
It retains the completed local foundation, with the user's correction to
operator-only deletion and separate withdrawal storage applied below.
Approval starts the remaining local work; AWS mutations, actual messages,
staging publication, source publication, production activation and destructive
cleanup retain their explicit checkpoints.

### Design and ownership

`deploy/aws-waitlist/` owns a CloudFormation template, Python handlers,
deployment/inspection/packaging commands, authenticated operations, tests and
README. The landing package owns maintained form wording, its small browser
client, withdrawal route, endpoint configuration and privacy text.

```text
homepage -> HTTPS HTTP API -> signup/withdrawal Lambda
                                -> private DynamoDB table
                                -> SES receipt + explicit configuration set
SES bounce/complaint -> SNS -> suppression Lambda -> same table
daily EventBridge rule -> same suppression Lambda -> separate withdrawal entries
authenticated operator -> status / private export / confirmed delete/purge
```

Use a generated API HTTPS hostname and one private on-demand table. No
custom API domain, VPC, WAF, CAPTCHA, custom KMS key, queue, bulk campaigns,
tracking or public administration. Use SDK role credentials, never copied
static access keys.

CloudFormation owns only new waitlist resources. Reference the existing SES
identity and select a waitlist-specific configuration set on each send.
Preserve shared identity defaults, feedback forwarding, account suppression,
quotas and DNS. Any necessary verification/DKIM change is separately reviewed.

Proposed rollout design:

- Keep one backend stack and one table with separate recipient and suppression
  item collections. Configure its
  initial `SiteUrl` for staging so controlled receipts link to the deployed
  staging privacy/withdrawal pages. Expose that existing template parameter
  through a validated deployment input; do not accept arbitrary return URLs
  in public signup requests.
- Explicitly allow the reviewed staging origin in API Gateway and Lambda
  validation. Preserve the production origin for the later promotion and keep
  localhost allowances opt-in. Do not use wildcard/reflected origins.
- Promote `SiteUrl` to production only at the production approval checkpoint.
  Preserve an allowed, functioning staging withdrawal route for already issued
  staging links until the corresponding controlled records are removed. Any
  unnecessary temporary origin can then be removed. Do not invalidate live
  withdrawal links merely to finish a CORS cleanup.
- Keep production's endpoint variable unset during staging review. Build
  production and staging separately and verify that enabling staging does not
  enable production.
- Prefer the existing `deploy/aws-static-sites/sync-staging.sh` for the approved
  task-branch review, so final branch integration can remain after staging
  acceptance. It targets only staging resources and needs its own publication
  authorization. Coordinate the exact artifact with task `019`, retain a
  rollback copy, and check that another `main` deployment has not overwritten
  the artifact under review.
- At final publication, consume only owner-accepted homepage, compatibility
  and visual inputs. Promote approved content/assets into production-owned
  sources without making production load the staging tree.

### Public API and state contract

- `POST /waitlist`: JSON `email`, `consent: true`, `consentVersion`, empty
  `website` honeypot. Generic 202 for accepted/duplicate/suppressed/bot
  submissions; 400 invalid input, 413 oversize, 415 unsupported content type,
  429 capacity limit, 503 unavailable storage/sending.
- `POST /waitlist/unsubscribe`: opaque token only; generic 202 without any
  recipient information. Opening a link performs no mutation.
- At most 2 KiB decoded body, no unknown keys, consistent ASCII email
  normalization with surrounding whitespace trimmed and case folded.
  Maximum 254 characters; do not fold provider aliases or accept unsupported
  internationalized/quoted mailbox forms silently.
- Responses never echo input, email, token, or distinguish recipient state.

Store normalized email/hash, consent version, signup/withdrawal-deadline
timestamps, token hash/lookup, and bounded confirmation state in the original
recipient item. Store withdrawal, automatic withdrawal, bounce and complaint
timestamps in a separate hash-keyed suppression item referencing the recipient.
Withdrawal does not mutate or remove the original signup/email/consent record.
Tokens contain at least 256 random bits. Hashes remain restricted data.
Non-identifying capacity/index records contain no readable recipient data.

Create recipients conditionally. Atomically claim sending and token lookup;
duplicates cannot rotate a successful token, extend the active window, or send twice.
Known SES rejection preserves bounded failed state and cooldown. Unknown
acceptance or failure after SES acceptance does not retry automatically.
Send claim/completion transactions check that no separate suppression item
exists. Suppression/withdrawal wins over late completion and stale events.

The receipt is plain text, from
`Crystal Lattice <support@dynamicprogrammingsolutions.com>`, with purpose,
privacy URL, withdrawal link, and the existing support contact. No tracking.

### Withdrawal, retention and operators

Use `/waitlist/withdraw/#<token>`; remove the fragment immediately, retain the
token in memory, and POST only on explicit **Withdraw**. Use a standalone
page without analytics/third-party resources and with no-referrer policy.

SNS invocation is restricted to the owned topic. Repeated/out-of-order
bounce/complaint events cannot recreate deleted records or reactivate anyone.
Preserve the original readable email/consent record on every suppression or
withdrawal. A separate suppression item records the cause/time without
duplicating the readable email. Active export and sending always check that
item and the automatic-withdrawal deadline.

Disable database TTL for all records. A daily EventBridge rule invokes the
existing suppression function to materialize overdue automatic withdrawals,
without sending or deleting anything. Deadline exclusion is immediate even
before that sweep; the persisted entry can follow within the daily interval.
The function uses paginated reads, bounded conditional retries and a
900-second ceiling to handle a launch-wide withdrawal. Existing error
monitoring/retry settings cover this path too. No third Lambda is added.

Operator commands require explicit profile/region and support counts, private
0600 active/suppressed exports outside the repository, confirmed single-address
deletion and an explicitly confirmed withdrawn-record purge. Deletion removes
the selected recipient, suppression and current token lookup atomically.
Read recipient input through a protected prompt,
not shell arguments. No default list output or routine resend command.

Retain the table on stack deletion, use bounded non-PII logs, and no routine
personal-data backups initially. Document deletion implications and recovery.

### Integration and ordered execution

1. **AGENT — settle send-claim concurrency.** Reproduce the recorded
   same-revision failure and inspect transaction/fixture behavior without
   logging recipients or tokens. Distinguish a product defect from simulator
   behavior. Keep concurrent attempts and the one-winner assertion. If the
   simulator is the cause, move decisive concurrent-storage evidence to the
   official isolated DynamoDB Local service rather than serializing the
   calls, adding a production process lock, or ignoring the failure. Preserve
   fast deterministic coverage and repeat the same condition against AWS
   DynamoDB after deployment, before receipt testing/real-user activation.

2. **AGENT — finish channel integration.** Add the explicit staging-origin
   allowance, validated `SiteUrl` deployment input and the staged link
   promotion described above. Verify the withdrawal route's complete staging
   no-index/identity/no-analytics behavior. Exercise the production component
   and browser adapter in both variants; the current local browser command
   defaults to production and is not staging evidence by itself.

3. **AGENT — refresh the merged-source evidence.** Run the complete backend
   suite, concurrency check, Ruff, client/content/analytics tests, both builds,
   production browser suite and active staging browser suite. Run opt-in
   source-preview checks only when their assets/behavior are affected and
   record them separately as not run otherwise. Rebuild the inline Lambda
   package, record a fresh hash/size, run `cfn-lint`, workflow parsing/security
   checks, shell checks and read-only regional template validation.
   Verify an unset endpoint leaves both variants disabled, staging-only
   configuration leaves production disabled, and neither artifact leaks
   credentials, recipient data, tokens or private AWS configuration.

4. **HUMAN — approve the concrete AWS/test plan.** Present the fresh local
   resource diff, IAM scope, URL/origin settings, capacity, charges,
   deletion-protected/retained-table behavior, rollback and controlled
   recipient plan. Request any needed change-set preparation permission,
   create/inspect it, then obtain execution and actual-send authorization.
   Reuse the working support sender; no speculative SES/DNS repair.
   Agree distinct controlled addresses for staging and production, or authorize
   bounded removal of the staging test record before reusing its address.
   Do not bypass suppression/duplicate rules to make a later test pass.

5. **AGENT — provision and prove the hosted backend.** Deploy only the
   approved resources. Verify table encryption, IAM, route surface, CORS,
   limits, retained-table settings, logs and alarm configuration. Run the
   authoritative same-revision storage test with bounded synthetic records,
   then controlled public HTTPS signup and configuration-set receipt sending.
   Prove SES simulator bounce/complaint events traverse the configuration set,
   SNS and suppression Lambda into actual state/export exclusion.
   Also prove the actual EventBridge rule invokes the scheduled worker for a
   controlled due record: original retained, separate withdrawal persisted and
   active export excluded. A direct handler invocation is local supporting
   evidence, not proof of that AWS connection. Schedule this check around the
   real daily invocation; an accelerated test schedule needs explicit approval
   and restoration before public activation.
   Direct Lambda invocation or a simulated SES event alone is not proof.
   Pre-staging API/sender checks do not establish a usable received web link.

6. **AGENT + HUMAN — complete the real staging flow.** Consume task `019`'s
   accepted homepage and the compatibility handoff; do not redesign their
   content here. Integrate the real form and approved privacy text. After
   staging-publication authorization, configure the `staging-sites` endpoint
   and publish the reviewed staging artifact through the approved path.
   Use the production browser adapter on public staging to submit a fresh
   controlled address. Privately verify the same record, receive the actual
   receipt, follow its exact staging withdrawal URL, explicitly withdraw and
   prove active-export exclusion. Check keyboard/mobile/light/dark behavior,
   token removal/referrer/analytics boundaries, no-index controls and current
   downloads. Keep production disabled.
   **HUMAN JUDGMENT:** Approve the real receipt, consent/privacy wording and
   complete integrated staging page. Staging is public; no-index is not
   authentication or permission to expose test data.

7. **HUMAN + AGENT — promote and verify production.** Obtain explicit
   approval of the backend URL/CORS promotion, accepted production content cut,
   production endpoint variable, commit/merge/push and website publication.
   Preserve any still-needed staging withdrawal path. Integrate the approved
   branch into current `main`, use the existing environment-scoped workflow
   and monitor both jobs. Run the real production page -> public API -> stored
   record -> received receipt -> exact production withdrawal URL -> export
   exclusion flow with a fresh controlled recipient. Verify privacy,
   downloads and production/staging output/configuration separation. Coordinate
   the same publishing artifact with the compatibility task's live checks.

8. **AGENT + HUMAN — cleanup and close.** Preview bounded controlled-record
   counts and obtain deletion approval unless the exact cleanup scope was
   already authorized. Remove only those records and private test material;
   retain unrelated data. Remove obsolete temporary origins only after their
   receipt links are no longer needed. Verify counts/state after cleanup,
   document ordinary monitoring/retention/rollback operations, update requirement
   evidence and the parent/publication tracker, then append Completion Notes.
   Do not close with hosted tests or required human acceptance outstanding.

### Implementation decisions and open questions

- Approved: Oregon stack, existing support sender, immediate activation,
  `mobile-release-v1`, automatic withdrawal at the existing deadline with
  operator-only deletion and separate suppression storage, no public
  reactivation, no repeat successful receipt, 24-hour known-failure cooldown.
- Approved consent: “Email me when the Crystal Lattice mobile apps become
  publicly available. I can withdraw at any time.”
- Accepted response: “Thanks. If this address is eligible, we’ll email a
  receipt with a withdrawal link.”
- Resolve at deployment gate: actual daily/rate limits, Lambda concurrency,
  controlled recipient, and effective sender/configuration-set event
  publishing. The domain has working DKIM. The December 14 denial warrants
  reviewing the existing address verification separately.
- Policy changes such as double opt-in, public rejoin or campaigns require
  a separately approved scope change.
- Approved material rollout decisions:
  one backend stack with staging `SiteUrl` first and production promotion
  later; temporary retention of needed staging withdrawal/CORS support; and
  use of the existing staging-only publisher before final `main` integration.
- The cause of the recorded concurrency failure is unresolved. Simulator
  behavior is a hypothesis, not proof that the production transaction is
  correct. Resolve it using the production adapter and authoritative storage.
- Homepage/compatibility acceptance belongs to task `019` and the accepted
  compatibility checkpoint. Their missing handoff blocks final integrated
  publication, not independent backend fixes/validation.

### Documentation

- `deploy/aws-waitlist/README.md`: API/state schema, existing identity
  discovery, prerequisites, exact local checks/deployment/operations,
  capacity, suppression, retention, ambiguous-send recovery and safe teardown.
- Landing README/content-system: endpoint activation, production client,
  disabled default, withdrawal privacy and isolated test configuration.
- Draft the public privacy addition separately until real deployment; do not
  publish a claim that an undeployed service collects data.
- Keep account identifiers, real recipients, tokens, external repository
  references and machine-specific paths out of maintained files.
- Update the deployment guide for explicit `SiteUrl`, exact origin changes,
  change-set preparation/execution, staged receipt links, temporary-link
  retirement, current costs and the concurrency check. Update landing channel
  docs and actual public privacy sources in the reviewed integration change;
  retain the unpublished marker until behavior is deployed.

### Task checklist

- [x] **HUMAN JUDGMENT:** Approve plan, policies and isolated implementation.
- [x] **AGENT:** Restore approved plan and establish isolated workspace.
- [x] **AGENT:** Implement/test backend and private operations.
- [x] **AGENT:** Validate template/package and prepare AWS/capacity proposal.
- [x] **AGENT:** Implement/test disabled-by-default frontend integration.
- [x] **AGENT:** Update package docs and draft privacy wording.
- [x] **HUMAN JUDGMENT:** Approve this continuation plan and proposed rollout
      decisions; prior policy/implementation approvals remain recorded.
- [x] **HUMAN:** Correct retention: automatic withdrawal, preserved originals,
      separate withdrawal/suppression entries and operator-only deletion.
- [x] **AGENT:** Implement and verify the corrected storage, scheduled
      withdrawal, private exports/deletion and revised 23-resource template.
- [x] **AGENT:** Resolve concurrency and prove one-winner behavior through the
      production adapter with authoritative storage.
- [x] **AGENT:** Complete staging CORS, receipt URL and withdrawal-channel
      integration without enabling production.
- [x] **AGENT:** Refresh all affected post-merge tests, both variants, package,
      current template/security checks and deployment/cost proposal.
- [x] **HUMAN — MANDATORY:** Authorize preparation of the exact AWS change set.
- [x] **HUMAN — MANDATORY:** Authorize staging AWS changes and controlled test sending.
- [x] **HUMAN:** Confirm the initial reviewed execution and conditional live test commands.
- [x] **HUMAN:** Approve removal of the empty rolled-back stack record and preparation of a corrected change set.
- [x] **AGENT:** Remove the verified empty failed stack record and inspect the actual replacement.
- [x] **AGENT:** Verify completed deployment of the fingerprint-matched replacement in AWS.
- [x] **AGENT:** Simplify routine updates and check the deployed stack without replaying the old review.
- [x] **AGENT:** Recheck current SES production access, sending, and DKIM.
- [x] **AGENT:** Check deployed API preflights, negative requests, operator
      counts and the initial duplicate simulator submission. See failure below.
- [x] **AGENT:** Reproduce the scoped SES permission gap and test the local fix.
- [x] **HUMAN:** Request the scoped role and handler update and continued testing.
- [x] **AGENT:** Inspect and execute the reviewed UPDATE and test a fresh
      simulator signup. SES authorization still failed.
- [x] **HUMAN:** Complete individual sender verification in the shared support mailbox.
- [x] **AGENT:** Prove support-address sending with the waitlist configuration
      set and owned event destination.
- [ ] **AGENT:** Deploy and pass actual public service/suppression checks.
- [ ] **AGENT + HUMAN:** Verify received receipt and withdrawal.
- [x] **HUMAN:** Authorize the main merge, worktree removal and staging publication.
- [x] **AGENT:** Integrate the form, withdrawal and privacy disclosure into
      staging and verify the live browser-to-SES simulator path.
- [x] **AGENT:** Simplify private operator commands and verify the backend
      promotion path and local production website build without activation.
- [ ] **AGENT:** Reconcile the accepted final website inputs for production.
- [ ] **HUMAN JUDGMENT:** Review integrated form/privacy/site.
- [x] **HUMAN:** Confirm the direct production waitlist promotion and publication.
- [x] **AGENT:** Publish the production waitlist and verify the live simulator flow.
- [ ] **AGENT + HUMAN:** Verify the full production inbox and received-link flow.
- [x] **HUMAN:** Authorize the December 15 main push after the direct deployment.
- [ ] **AGENT + HUMAN:** Approve/remove test records and finish evidence.

### Requirement verification

- Production-client browser -> deployed HTTPS -> DynamoDB -> SES -> received
  receipt -> real withdrawal -> active-export exclusion is the decisive
  connection. Local deterministic/cloud-simulated checks support implementation
  but do not replace it. Hosted gates remain incomplete until enabled and run.
- Use controlled recipients supplied privately; disable screenshots/traces
  and keep raw mail/tokens outside repository and test logs.
- Inspect deployed IAM, table encryption/schema, API routes, logs, client
  assets/responses and analytics to verify collection/privacy boundaries.
- SES mailbox simulator must cross SES configuration set -> SNS -> deployed
  suppression handler -> actual stored state for bounce and complaint.
- Operator evidence covers 0600 external active/suppressed exports, deadline
  exclusion, preserved original records, separate suppression entries,
  authorized deletion/purge and no public read/admin operation.
- Verify TTL is absent and automatic withdrawal does not remove or alter the
  original signup/email/consent record, including well after the deadline.
  Prove both explicit withdrawal and the actual deployed daily schedule write
  the separate list. Only an approved operator deletion removes the selected
  recipient, suppression and current token lookup.
- Human review confirms wording, receipt and integrated presentation.
- Record exact commands/results and current requirement evidence during work.
- Concurrency: the same original recipient revision is claimed in parallel
  through `AwsStore.claim`; exactly one claim/token association succeeds.
  Obtain official-local-service evidence during repair and actual AWS
  evidence before activation. Also repeat concurrent/duplicate public HTTP
  submissions and prove at most one actual receipt; repeated isolated Moto
  passes alone are insufficient.
- Staging decisive invocation, with a protected fresh-recipient config:

  ```bash
  WAITLIST_PUBLIC_TEST=1 WAITLIST_PUBLIC_PHASE=signup \
  WAITLIST_SITE_URL=https://staging.crystallattice.dev \
  WAITLIST_PRIVATE_TEST_CONFIG="$WAITLIST_PRIVATE_CONFIG" \
  yarn --cwd landing_page test:waitlist:browser
  ```

  Inspect the actual received email and use its exact URL, then rerun the
  withdrawal phase against staging. Extend the hosted harness to validate the
  received-link host rather than reconstructing any host that happens to pass.
  Repeat both phases with `WAITLIST_SITE_URL=https://crystallattice.dev`
  after the separately approved production publication. Receipt-only SES
  acceptance or a locally reconstructed alternate URL is not decisive evidence.

### Additional implementation verification

- Malformed/unknown/oversized/incorrect-consent/honeypot requests cannot send.
- Cover concurrent claims, known and ambiguous SES failures, completion
  failure, immediate withdrawal, suppressed-send races and stale events.
- Explicit withdrawal action, transient token handling, analytics-free route,
  permitted-origin enforcement and bounded aggregate capacity.
- Current content/analytics/build checks and isolated phone/desktop keyboard
  tests; preserve unrelated previews and shared identity settings.
- Scan maintained changes for private/personal/cross-repository information.
- Before/after staging publication, compare the reviewed artifact with the
  hosted pages so a concurrent `main` deployment cannot silently replace the
  candidate under test. Reverify the CI-produced production artifact after
  final merge instead of assuming the staging upload proves production.

## Reconciliation follow-up

The implementation was preserved in commit `608635b3` and current `main` was
merged into the task branch on November 5, 2026. The merge retains the
production/staging website split and adds the disabled-by-default waitlist
configuration and client tests to both environment-scoped landing builds.

November 5 reconciliation handoff, superseded by the current deployment checkpoint and checklist:

- Investigate the intermittent
  `test_same_revision_can_be_claimed_only_once` result. The pre-reconciliation
  status audit produced one full-suite failure (`51 passed, 1 failed`) where
  both concurrent claims succeeded; five immediate isolated reruns and the
  reconciled full suite passed. Do not weaken this test because it protects
  the one-receipt send-claim boundary.
- Rerun the complete backend, client, browser, content, analytics, production
  and staging build suites after reconciliation. Rebuild the packaged Lambda
  source and revalidate the generated CloudFormation template in
  `us-west-2`; do not reuse the October package hash as current evidence.
- Reconcile the final form slot and privacy wording with task `019`'s accepted
  staging homepage. Keep production disabled until the real hosted contract
  and integrated staging review pass.
- Present the exact current CloudFormation change set, capacity controls,
  retained-table behavior, expected charges, and controlled-recipient plan for
  explicit approval. The stack was absent at reconciliation.
- Deploy only after that approval; then verify public signup, DynamoDB state,
  actual receipt, explicit withdrawal, export exclusion, IAM/log boundaries,
  and SES simulator bounce/complaint delivery through the owned configuration
  set, SNS topic, and suppression Lambda.
- Set `PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL` in `staging-sites` first and
  include `https://staging.crystallattice.dev` as the temporary reviewed
  preview origin. Remove any temporary preview allowance that is not needed
  after review.
- After human review of the real receipt, form, privacy text and staging
  presentation, obtain separate approval for the `production-sites` endpoint
  variable, branch integration into `main`, and production publication.
- Obtain bounded cleanup approval, remove controlled recipient records, and
  record final hosted evidence and any remaining operational follow-up.

## Implementation Notes

- October 7, 2026: Execution approved in the conversation. Established an
  isolated task branch from `main`; the checked-in task contained the older
  draft, so restored the reviewed decisions from the approved conversation
  without changing its requirements. Local work is authorized; AWS mutation,
  email sending, commit/push and publication still have explicit gates.
- October 8, 2026 (local time): Implemented the backend, private operations,
  inline-source packaging/template, deployment guards, form/client and
  analytics-free withdrawal route. Restored the approved plan in this branch
  because the checked-in file had reverted to the older draft. The main
  worktree and concurrent `015`/`018` product/layout changes were not modified.
- Token lookup uses a strongly consistent auxiliary item in the same table
  rather than an eventually consistent GSI. Claim/index writes are atomic,
  preserving the approved opaque hashed-token contract while proving immediate
  withdrawal through the actual SDK adapter.
- Operators discover the current table/launch cutoff from the stack. Exports
  are 0600, outside any Git checkout, and exclude expired/suppressed entries.
  Aggregate counts make ambiguous receipts visible without addresses.
- Final local verification:
  - `.venv/bin/python -m pytest deploy/aws-waitlist/tests -q`: **52 passed**.
  - `.venv/bin/ruff check deploy/aws-waitlist`: passed.
  - `build.py`, regional `cfn-lint`, and read-only AWS
    `cloudformation validate-template`: passed; `CAPABILITY_IAM` expected.
    Packaged source SHA-256:
    `84447524eb3854caa3c790167c084096a711056d9418f0670935711bd09253e1`;
    generated template **41,340 bytes**, within the direct-upload limit.
  - `yarn --cwd landing_page test:content`: **8 passed**.
  - `yarn --cwd landing_page test:analytics`: **4 passed**.
  - `yarn --cwd landing_page test:waitlist`: **3 passed**.
  - `yarn --cwd landing_page test:waitlist:browser`: **10 passed** through
    production frontend/HTTP/Lambda/SDK components with simulated AWS. Widths
    320/390/768/1440, consent/keyboard/loading/duplicate/error/withdrawal
    boundaries covered. This is not deployed acceptance.
  - Final normal Astro build passed; built HTML inspection proves disabled
    collection, no local test endpoint, and no withdrawal analytics.
- Broader website regression did not finish cleanly: **26 passed, 1 failed**
  (unchanged carousel touch-swipe check), **11 optional source-preview checks
  not run**. The same touch check passed **3/3 isolated reruns**. No carousel
  code/test was changed or weakened; retain the intermittent full-suite
  concern for final integrated-site verification. An earlier foreground run
  was interrupted by the command timeout and is not counted as a pass.
- Rechecked sender readiness without mutation: production sending enabled,
  support identity still unverified, DKIM still failed. All three DNS targets
  match the API's actual `SigningHostedZone` and serve public keys. No DNS
  correction is justified by these reads; the exact retry/verification proposal
  above needs approval.
- November 5, 2026: A later read-only recheck superseded that old DKIM result.
  The domain and support identity report DKIM `SUCCESS`; the domain is verified
  and the support address is verified for sending. Its separate email identity
  still reports failed verification, so retain one controlled
  configuration-set send/event-path check, but do not plan a DKIM retry, DNS
  change, new identity, or production-access request.
- November 5, 2026: Preserved the complete prior implementation as
  `608635b3` (`Implement email waitlist`), then merged current `main`. The
  reconciliation keeps production/staging source and output isolation, adds
  environment-scoped waitlist endpoint variables and client tests to both
  landing jobs, and leaves both public channels disabled until their own
  endpoint variables are configured.
- Post-merge verification passed:
  - backend: **52 passed**; Ruff passed;
  - analytics: **4 passed**;
  - variant/content: **13 passed**;
  - waitlist client: **3 passed**;
  - waitlist production-client/local-HTTP browser path: **10 passed**;
  - focused production browser: **5 passed**;
  - active staging browser coverage: **28 passed**, with **68** intentional
    opt-in preview skips;
  - production and staging builds passed with the waitlist disabled;
  - GitHub Actions security validation, workflow parsing, shell syntax,
    package generation, `cfn-lint`, and regional CloudFormation template
    validation passed.
- The generated package remains 41,340 bytes with source SHA-256
  `84447524eb3854caa3c790167c084096a711056d9418f0670935711bd09253e1`.
  Regenerate and revalidate it again before the eventual AWS change set.
- Hosted signup/inbox/withdrawal, actual SES/SNS suppression and deployed
  IAM/log inspection are **not run**, not skipped successes. Privacy addition
  stays visibly unpublished in the deployment package. No commit, push,
  website publication, identity/DNS mutation or actual mail occurred.
- November 12, 2026: The user approved the continuation plan. Completed the
  remaining local fixes and checks on the task branch. This approval covers
  local work; AWS mutations, actual mail and publication remain gated.
- Reproduced invalid concurrent outcomes in Moto 5.2.3: 98/100 synchronized
  two-worker attempts returned no winner. Inspection showed independent
  snapshot/rollback operations against shared state. Moved the unchanged
  one-winner concurrency assertion to official DynamoDB Local 3.3.2, through
  the production adapter, with 20 rounds at two workers and 20 at eight workers
  (200 claim attempts). All 40 rounds had exactly one winning revision/token
  association and no losing token index. A sequential Moto regression still
  verifies stale rejection cannot roll back a completed winner. No production
  process lock or weaker concurrency assertion was added.
- Added validated staging/production receipt origins and explicit preview
  selection. Template/handler CORS accept the reviewed staging host; the
  initial stack defaults to staging. UPDATE preparation preserves existing
  retention/daily/route limits unless explicitly changed. Preparation and
  execution are separate actions; execution uses the reviewed change set
  without rebuilding it.
- The standalone withdrawal route now shares the staging banner and supplies
  the complete staging robots/Googlebot metadata without analytics/router.
  Hosted acceptance requires the full received `withdrawalUrl`, validates
  its actual published host/path, and opens it unchanged.
- Fresh verification on the reconciled source:
  - backend: **77 passed**, including the official-local-service integration
    cases and deployment CLI tests; no hosted AWS writes or emails;
  - Ruff, shell syntax, package build, `cfn-lint`, read-only regional
    CloudFormation template validation, and all five active workflow security
    checks passed;
  - content/variant: **13 passed**; analytics: **4 passed**; client/link
    validation: **4 passed**;
  - waitlist browser path: **10 passed in production and 10 in staging**;
    these use local HTTP and simulated AWS and are not hosted acceptance;
  - production browser: **5 passed**; active staging browser: **28 passed**;
    **68** opt-in/source-preview or other-variant cases were not run;
  - both normal builds passed disabled; staging-only endpoint configuration
    was built and inspected without changing/activating production. Final
    artifacts were restored with both channels disabled and no test endpoint.
- Current packaged source SHA-256:
  `79d098cfca8c089fa342c43cb9a1da4a2f912c1ef3213251e793ff0b6e647db0`;
  generated template **42,886 bytes**. The October/November 5 hash is historical
  only. No change set, resource deployment, actual email, DNS/identity change,
  commit, push or website publication has been performed by this continuation.
- November 13, 2026 — user-approved policy correction: automatic withdrawal
  replaces automatic deletion at the existing deadline. The user's instruction
  authorizes this local correction; AWS/site/source publication remains gated.
  All earlier expiry-and-removal implementation notes describe the superseded
  model and are not current retention instructions.
- Implemented separate `suppression#` items in the existing table, preserving
  the original normalized email, consent, signup time and receipt record.
  Explicit withdrawal and bounce/complaint handling add their own timestamps;
  repeated/out-of-order events preserve existing evidence. Claims and late
  completion use transaction conditions against this separate item.
- Removed table TTL and expiry fields. The existing 12-calendar-month or
  configured post-launch deadline now ends active eligibility without
  deletion. A daily EventBridge rule records automatic withdrawal through the
  existing suppression function; its permission is scoped to the owned rule.
  This adds two resources, for **23** total. The worker can scan with a
  900-second ceiling and cannot send or delete; public API timeout remains
  15 seconds and it cannot scan.
- Added a separate private suppression export and replaced expiry purge with
  explicitly confirmed `purge-withdrawn`. Only operator deletion removes
  original/suppression/current-token records. Updated the deployment parameter
  to `LaunchWithdrawAt`, the guide, browser evidence and unpublished privacy
  draft. The original deployment never occurred, so no deployed data or schema
  migration is needed.
- Correction verification: **83 backend tests passed**, including official
  DynamoDB Local claims/suppression tests; **10 browser tests passed on each
  variant** and **4 client tests passed**. Tests preserve exact original
  records, separate timestamps, deadline exclusion before the daily sweep,
  idempotent scheduled processing, old links after deadlines, private exports,
  operator-confirmation boundaries and associated-record removal. Ruff,
  shell syntax, build, `cfn-lint`, read-only regional template validation and
  workflow security checks passed. Both normal site builds were restored
  disabled with no local test endpoint.
- Current package after the correction: **47,033 bytes**, source SHA-256
  `f523ba7e639781ff523c6e82bb7da1d958ee8a82695bd5c01f37d103dd14a659`.
  Actual AWS scheduled invocation, hosted mail/suppression and real public
  acceptance remain **not run**. No AWS mutation, actual mail, commit, push
  or publication occurred.
- November 19, 2026: created and inspected `waitlist-staging-review` in Oregon.
  `CREATE_COMPLETE` / `AVAILABLE`; 23 Add, zero Modify or Remove. Both logical
  IDs and resource types, IAM capability, staging origin, empty preview origin,
  100/day, route rate 1/burst 5 and unscheduled launch withdrawal matched.
  Full generated template SHA-256 `09ae2435b8bbe15236d01822b88011b1167ac3a9a79d19300ac187a82a239477`;
  immutable change-set ID fingerprint `6962e7d09e064b918afa675999e18d1ad0a924fe6b33792cbad85279fbf8ea9f`.
  Verify that identifier before execution. No application resource, test
  record or message created. Keep controlled mailbox details private.
- November 19, 2026: executed the fingerprint-verified first change set.
  CloudFormation reported `HttpApi CREATE_FAILED` (invalid API name) and
  `ROLLBACK_COMPLETE`. Remaining resource entries were `DELETE_COMPLETE`,
  except `Table DELETE_SKIPPED` under its retain policy. DynamoDB returned
  `ResourceNotFoundException` for the recorded physical table ID; an independent
  table-name inventory found no matches and a stack-tag inventory returned
  no resources. There were no stack outputs. No test send was attempted.
- Added the missing `HttpApi.Name` (the stack-name reference); this is the only
  difference in the generated template. Added a regression against the AWS SDK
  `CreateApi` required-input model; it failed before the fix and passed after.
  **84 backend tests passed**, Ruff, cfn-lint and read-only regional template
  validation passed. Corrected template: 47,096 bytes, SHA-256
  `1a6d60f6ce84b04e56dda396f7db3e52b799d8f11e1d6802ad1bf6463a499bd3`.
  The Lambda source is unchanged. No cleanup, replacement execution, test
  records, mail, website publication, commit or push followed the rollback.
- November 19, 2026, 15:33 UTC: after the authorized recovery, compared AWS's
  prepared v2 template and each logical ID/type to the 23-resource local
  template (SHA-256 `1a6d60f6ce84b04e56dda396f7db3e52b799d8f11e1d6802ad1bf6463a499bd3`).
  Confirmed staging only, no additional origin, the existing same-account
  sender, 100/day, rate 1/burst 5, no scheduled launch cutoff and no table TTL.
  The replacement was not executed. No signup, simulator request, email,
  website publication or recipient deletion occurred during recovery.
- December 13, 2026: reproduced `ChangeSetNotFound` on the November review.
  The stack event records completion on December 4 at 07:44 UTC. Its
  `ChangeSetId` SHA-256 matches the reviewed v2 fingerprint
  `906313fc1dd6921df50492aa409a327bd1cc57eda3cb91e240a68873d9cfc520`.
  `CREATE_COMPLETE` on all 23 resources, matching resource types, original
  template and seven parameters. No pending change sets. No new deployment
  was needed. The API has the two intended routes, staging origin, active
  handlers and 14-day log retention. DynamoDB reports encryption and deletion
  protection enabled and TTL disabled. The SES destination targets the owned
  SNS topic, the schedule is enabled and the alarm reported OK. These are
  configuration checks, not end-to-end sending or withdrawal results.
- Added `status` and interactive `update` to the deployment driver with
  explicit one-off commands retained. Ran both short commands against the
  deployed stack with execution disabled by closed input. The identical
  template exited without AWS writes. The local AWS CLI recorder covers
  pending review, approval, cancellation, stale reviews, parameter preservation
  and execution by immutable ID. All 99 backend tests passed, including the
  deployment driver cases. Ruff, shell syntax, ShellCheck, `git diff --check`
  and the maintained-file privacy check passed. The generated AWS package
  digest remains unchanged. No AWS update, message or website publication
  was made during this deployment diagnosis.
- December 13, 2026 — live backend verification. The approved recipient and
  both SES simulator addresses were initially absent. The API's staging
  preflights returned 204 on both POST routes. The gateway limits were 1/sec
  with burst 5 and API concurrency 2. SES sending, the owned configuration set
  and the support address were enabled for sending. EventBridge reported three
  invocations over the preceding 72 hours with no failed-invocation data.
  This does not establish automatic withdrawal of an overdue record.
- Two synchronized HTTPS signup requests to the bounce simulator returned
  202 and 503. Confirmed one original, one linked hashed token, two budget
  reservations, revision 2 and `confirmationState=ambiguous`. No suppression
  item or associated send/bounce/SNS metric was observed in the test window.
  The active export included this single test recipient and the suppression
  export was empty. Verified mode 0600 outside Git and removed both local
  exports. No live entries were deleted. No controlled inbox or complaint
  submission followed this result. A public duplicate request pair does not
  establish the separate same-revision storage test.
- Unapproved origin returned 403. Invalid email, missing consent and malformed
  withdrawal returned 400. Honeypot and unknown well-formed withdrawal token
  returned generic 202. Storage and budget were unchanged. The production
  client also returned `invalid_request` for both live negative requests.
  No address or raw token pattern appeared in the sampled handler logs. The
  staging homepage returned 200 with no active form. The withdrawal route
  returned 403. No website publication or production promotion occurred.
- IAM simulation using the deployed API role allowed the support identity and
  implicitly denied the waitlist configuration set. Simulation of the packaged
  local grant allowed both specific resources while an unrelated configuration
  set and a different sender were denied. No original authorization error is
  available in the private logs. No changes were made to AWS permissions.
- Three regression cases failed on the old package. The local template now
  scopes sending to the identity and the exact stack-owned configuration set.
  Explicit access denials use the known failure cooldown and emit only a fixed
  diagnostic. Existing ambiguous records remain untouched. All 102 backend
  tests passed, including DynamoDB Local. Ruff, cfn-lint and read-only regional
  template validation passed. Local template 47,661 bytes, SHA-256
  `7500561af979eb670630513b4a0a99218b13b0a61fa964885bf1bba6b007410d`.
  No UPDATE was prepared or executed. The deployed package remains the
  December 4 version. IAM simulation does not establish actual mail delivery.
- December 14, 2026: prepared and executed the authorized staging update via
  `./deploy/aws-waitlist/deploy.sh update`. The reviewed change-set ID
  fingerprint was `e1cc02025691c4c59c1ee938c84eecb08b9169c8138352f9209fa332e0808ce8`.
  The stored template matched the December 13 local correction. Seven proposed
  modifications included four dependent references. The only resources with
  `UPDATE_COMPLETE` were the API role and both Lambda functions. All 23
  resources were healthy, all seven parameters were preserved, and no pending
  change set remained. Confirmed the live SES destination, SNS subscription,
  schedule target and staging origin. Deployed-role simulation allowed the
  exact address and configuration set and denied an unrelated configuration set.
- At 06:11 UTC a fresh labeled bounce simulator signup returned HTTP 503.
  The deployed log recorded one fixed authorization-denied message. The new
  `failed` record had the expected 24-hour cooldown. The previous `ambiguous`
  record stayed unchanged. Active export contained just these two simulator
  records and the suppression export was empty. Verified mode 0600 and removed
  the temporary local exports. No live data was deleted. No recipient or token
  pattern matched the sampled logs. No complaint or personal inbox submission
  was made. Both SES API versions reported a verified domain and failed
  individual support verification. No role-scoped SendEmail event was available
  to identify the specific denied resource. Domain ARN simulation would allow
  the support address under the existing From condition, but that is not proof
  of successful configuration-set sending. No further grant was made.
- Six negative and neutral public HTTPS tests passed without changing records
  or budget. The shipped frontend adapter returned the expected invalid-request
  result on both routes. The separate staging browser suite passed all ten
  tests with simulated AWS and email. A phone-sized browser also submitted the
  manual local preview successfully and verified the form reset. Normal staging
  output was rebuilt disabled. Hosted staging still returned 200 without a form
  and 403 on the withdrawal page. No staging or production site was published.
- December 14, 2026, 14:28 UTC — after the operator verified the mailbox,
  both SES APIs reported success for the support address and domain. DKIM
  succeeded for both. The reviewed UPDATE was still deployed. Fresh public
  bounce and complaint simulator signups each returned 202 and stored `sent`.
  The respective suppression markers appeared 9 and 3 seconds after signup.
  Each duplicate returned generic acceptance without changing the original,
  token, send state or marker. The private active export contained only the
  two earlier simulator attempts. The suppression export contained the new
  bounced and complained entries. Both temporary files had mode 0600 and were
  removed. The prior failed and ambiguous records were unchanged.
- At 14:29:21 UTC the authorized controlled signup returned 202 and recorded
  `sent`, active status, the expected consent and deadline, and a linked
  hashed token. The alarm was OK. Neither an authorization denial nor an
  address or raw token pattern appeared in the sampled handler logs. The
  inbox and real-link withdrawal remain unconfirmed. The public staging
  homepage had no configured form and the withdrawal page returned 403.
  No further deployment, live deletion or publication occurred.
- December 14, 2026 — committed the tested waitlist work at `21e057913`,
  merged into local main at `17df38a8c` and integrated staging at `540e54e28`.
  The user moved the local merge ahead of staging review. The task worktree
  was removed after confirming it was clean and merged. The branch remains.
  No push was made because the main workflow also publishes production.
- The active form now has matching release copy, an endpoint-dependent privacy
  supplement and disabled controls until the submit handler is attached.
  Local checks passed: 102 backend, 13 content, 4 analytics, 4 client, 12
  waitlist browser tests per variant, 5 production browser tests and 28 active
  staging browser tests. The 68 other-variant and opt-in cases were not run in
  the staging suite. The previous staging artifact and the candidate both
  snapped back on a near-half-width swipe. The browser test now swipes 75%
  of the card width and waits for resize handling before keyboard input. Both
  interactions passed three repetitions. Workflow security checks passed.
- Verified the staging-only bucket and distribution, saved a private rollback
  snapshot, set the API variable only in `staging-sites`, then uploaded six
  new and five changed objects with conditional writes. Kept the previous
  hashed stylesheet for cached HTML. After staging invalidation, all six HTML
  pages, robots and five new assets matched local bytes. Staging homepage
  SHA-256 `a175ded4c98d1d95c93076b8cd5164b2ad92ce22f0aa106c8b534d666f612ab4`.
  No repository-wide or production endpoint variable, production publication,
  or backend setting change was made.
- Live Chromium checks at 390 and 1440 pixels verified the staging banner,
  no-index directives, no analytics, consent validation, policy and withdrawal
  route. A random unrecognized token was cleared from the URL before action
  and returned generic 202 on explicit submission. No personal signup was
  withdrawn. A mobile-sized browser submitted one fresh SES bounce simulator
  signup using the actual staging form. It received 202, reset and showed
  success. The backend stored `sent` and recorded the bounce eight seconds
  later. Active-list eligibility ended with the original intact. Prior
  recipients were unchanged and the alarm was OK. A real received-link
  withdrawal, final human review and production approval are still open.
- December 14, 2026 — added `operations.sh` and shared profile, region and
  stack selection with deployment. Verified read-only live status and tested
  private output, suppression filtering, overrides and deletion safeguards
  with synthetic data. No live recipient export or deletion was requested.
- Tested the `promote` command with an AWS CLI recorder and the deployed
  stack with input closed before preparation. The deployed package matched.
  The existing authenticated principal passed IAM simulation for change-set
  preparation and execution, landing object write and cache invalidation.
  Production and repository-wide waitlist variables remain unset. The
  production candidate used the existing staging API and production analytics
  configuration. At 390 and 1440 pixels Chromium verified the form, privacy
  navigation, withdrawal and analytics isolation with network calls intercepted.
  A separate disabled build restored the default output. Production comparison
  identified six HTML pages and five generated assets for publication, with
  no deletion needed. Recheck that comparison before publishing. No change
  set, live site update, push, test message or production activation occurred.
- December 14, 2026 — the user confirmed production activation of the waitlist
  on the existing homepage. The build matched the reviewed candidate byte for
  byte. Saved a private rollback copy of all 26 original landing objects.
  Uploaded and verified the withdrawal page, privacy policy and five assets
  before switching receipt origins. The `promote` change set fingerprint was
  `6b26f958fd7c0de2cbad08c12ca0a029689783c033d554ee6dafd24d4590791b`.
  CloudFormation reported UPDATE_COMPLETE with only SiteUrl and PreviewOrigin
  changed. Confirmed both allowed origins and denial of an unrelated origin on
  both routes. The database, endpoint, permissions and remaining parameters
  stayed unchanged. A repeated promotion check exited without changes.
- Set the verified API origin in `production-sites` only. Kept the staging
  variable and published the remaining four pages with the homepage last.
  Invalidated only the landing distribution. All 11 changed files matched the
  live bytes. Homepage SHA-256
  `cbc9866cc8af1f67f4ab0d4b643c6cede34d61fb62c1ba942d3c332d0bd4b2b2`.
  No objects were deleted. No documentation site deployment or source push.
- Production Chromium checks at 390 and 1440 pixels passed for layout,
  consent, desktop download link, privacy and withdrawal links on both hosts.
  An unknown random token was cleared from the URL, was not automatically
  submitted, and received generic 202 only after an explicit click. The mobile
  production form sent a single fresh SES simulator signup and cleared its
  inputs. Recorded `sent`, then a separate bounce marker after eight seconds.
  The original stayed intact and the active-list eligibility check excluded it.
  The alarm was OK. No denial or address/token pattern appeared in the sampled
  logs. No new personal email was sent or real signup withdrawn. A simulator
  event does not establish receipt in a personal inbox or actual withdrawal.
