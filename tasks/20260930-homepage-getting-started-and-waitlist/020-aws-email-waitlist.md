# Add The AWS Email Waitlist And Integrate The Form

Parent Task:
`tasks/20260930-homepage-getting-started-and-waitlist/000-main.md`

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
      least-privilege access and without raw email values in logs.
- [ ] Amazon SES sends a plain confirmation message identifying the purpose,
      privacy route, and withdrawal method without tracking pixels.
- [ ] A recipient can withdraw through an opaque token flow, and withdrawn,
      bounced, or complained addresses are excluded from active-list export.
- [ ] SES bounce and complaint notifications update suppression state or
      produce an equivalent bounded operator-visible outcome.
- [ ] Authenticated operator commands support exporting the active list and
      deleting one address without exposing a public read/admin API.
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
- Work on a separate task branch based on `main`. Preserve concurrent changes.
  Integrate back into `main` only through a reviewed, authorized change.
- Use `support@dynamicprogrammingsolutions.com` for sender and replies, and
  SES `us-west-2` (Oregon). Use Oregon for the whole waitlist stack.
- Approved consent version: `mobile-release-v1`; consent is unchecked and
  required. Signup activates the record immediately; the receipt is not
  double opt-in.
- Approved retention: the earlier of 12 months after signup or 30 days after
  the mobile launch announcement. Withdrawal removes readable email
  immediately; retain restricted suppression hash/state only until expiry.
- Successful receipts are not resent. Suppressed addresses cannot publicly
  reactivate. Known failed sends have a 24-hour retry cooldown; ambiguous
  acceptance requires intentional operator recovery.
- Maintain a public, self-contained handoff: no personal addresses,
  machine-specific paths, local profile names, private AWS identifiers,
  credentials, or references/content from other repositories.

Remaining gates:

1. **HUMAN — MANDATORY:** Approve the concrete AWS deployment/resource/capacity
   summary and controlled test-email sending before any AWS mutation or mail.
2. **HUMAN — CONDITIONAL:** Complete support-address mailbox verification
   if explicit verification is required for configuration-set sending.
3. **HUMAN JUDGMENT:** Review the actual receipt, consent/privacy text, form,
   and integrated website preview.
4. **HUMAN — MANDATORY:** Approve commit/push and production website publication.
5. **HUMAN — MANDATORY:** Authorize destructive record cleanup/purge or teardown
   after a bounded affected-data review.

## Next approval: SES readiness and AWS deployment

Local implementation is complete. The proposed stack
`crystal-lattice-mobile-waitlist` does not exist in the inspected account.
No AWS resources, identities, DNS or messages have been changed/sent.

Proposed actions, only after explicit approval:

1. Request verification of the existing support address:

   ```bash
   aws --profile "$AWS_PROFILE" --region us-west-2 ses verify-email-identity \
     --email-address support@dynamicprogrammingsolutions.com
   ```

   **HUMAN — MANDATORY:** Open the received AWS verification link in that
   mailbox. Do not paste its token/link into this public task.

2. Request a DKIM verification retry for the existing domain:

   ```bash
   aws --profile "$AWS_PROFILE" --region us-west-2 ses verify-domain-dkim \
     --domain dynamicprogrammingsolutions.com
   ```

   **AGENT:** Keep the returned tokens private, compare them with the existing
   advertised records, and inspect provider verification status. This call
   can change verification state/advertised tokens. Do not change DNS or
   rotate signing keys automatically; if new DNS records are needed, stop
   and present that exact change for separate approval.

3. Once explicit sender verification and DKIM succeed, deploy the reviewed
   new stack with the approved profile:

   ```bash
   PYTHON=.venv/bin/python ALLOW_AWS_DEPLOY=1 \
     bash deploy/aws-waitlist/deploy.sh
   ```

   The script privately discovers the existing same-account sender ARN.
   It creates 21 CloudFormation resources: one table, two Lambda functions
   with separate roles/log groups, HTTP API with two routes/integration/stage,
   explicit waitlist SES configuration set/event destination, SNS
   topic/policy/subscription, invocation permissions, bounded asynchronous
   retries, and one suppression processing/delivery alarm.

   Proposed capacity: 100 send reservations/day, gateway target 1 request/sec
   with burst 5, API concurrency 2, timeout 15 seconds, 14-day non-PII logs.
   All valid signup requests receive the same throttled response when the
   global budget is exhausted; withdrawal does not use that budget.
   Usage-based charges apply; these controls are not an account-wide spend cap.

4. **HUMAN — MANDATORY:** Authorize controlled receipt tests. Proposed mailbox:
   the existing support address, or another privately supplied mailbox. Use
   SES mailbox-simulator addresses for deployed bounce/complaint evidence.

These approvals do not publish the website, authorize commit/push, change
shared identity defaults, or authorize unknown DNS changes. Final publication
still requires integrated-site/receipt/privacy review.

## Supporting facts and research

- The current homepage has a disabled mobile waitlist slot and tests proving
  it collects no email. The new form stays disabled without a verified public
  endpoint configured at build time.
- A landing-page push to `main` triggers the static-site deployment workflow.
  Local implementation and previews do not authorize publication.
- Read-only AWS inspection on October 6, 2026 found production sending enabled
  in `us-west-2`, the domain `dynamicprogrammingsolutions.com` verified,
  and the separate support-address identity and DKIM reporting failed
  verification. All three expected domain DKIM CNAMEs resolve correctly.
- Existing sending has no explicit configuration set; no configuration sets
  or bounce/complaint SNS destinations were found in that region. Existing
  feedback forwarding is enabled.
- Domain verification supports ordinary sending; SES documents explicit
  email verification for advanced sending/configuration sets. Verify
  effective sender authentication rather than assuming the existing basic
  sender proves event publishing is ready.
- Do not automatically recreate the identity/DNS or request production access.
  Recheck authorized account/identity state and investigate the DKIM mismatch.
- API Gateway throttling is best effort. Add non-identifying aggregate
  sending limits, strict body validation, honeypot and conditional writes.
- DynamoDB TTL is asynchronous. Exclude expired records immediately from
  sending/export and use an authorized purge for permanent-deletion deadlines.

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
- https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html

## Execution plan

Status: Approved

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

Store only normalized email/hash, active/suppressed status, consent version,
timestamps/expiry, token hash/lookup, and bounded confirmation state.
Tokens contain at least 256 random bits. Hashes remain restricted data.
Non-identifying capacity/index records contain no readable recipient data.

Create recipients conditionally. Atomically claim sending and token lookup;
duplicates cannot rotate a successful token, extend retention, or send twice.
Known SES rejection preserves bounded failed state and cooldown. Unknown
acceptance or failure after SES acceptance does not retry automatically.
Suppression/withdrawal wins over late send completion and stale events.

The receipt is plain text, from
`Crystal Lattice <support@dynamicprogrammingsolutions.com>`, with purpose,
privacy URL, withdrawal link, and the existing support contact. No tracking.

### Withdrawal, retention and operators

Use `/waitlist/withdraw/#<token>`; remove the fragment immediately, retain the
token in memory, and POST only on explicit **Withdraw**. Use a standalone
page without analytics/third-party resources and with no-referrer policy.

SNS invocation is restricted to the owned topic. Repeated/out-of-order
bounce/complaint events cannot recreate deleted records or reactivate anyone.
Remove readable email on suppression/withdrawal. Export only unexpired active
records. Enforce expiry in application logic independently of delayed TTL.

Operator commands require explicit profile/region and support counts, private
0600 export outside the repository, confirmed single-address deletion and
confirmed expiry purge. Read recipient input through a protected prompt,
not shell arguments. No default list output or routine resend command.

Retain the table on stack deletion, use bounded non-PII logs, and no routine
personal-data backups initially. Document deletion implications and recovery.

### Integration and ordered execution

1. Restore the reviewed plan and approval in the isolated branch; preserve
   all original requirements.
2. Implement backend, conditional state transitions, minimal template,
   private operations and deterministic tests using the production AWS adapter.
3. Implement the reusable production form/client and withdrawal page with
   configuration disabled by default. Tests may enable an isolated preview
   against local HTTP test infrastructure, clearly separate from AWS evidence.
4. Recheck SES/account/quota/IAM and prepare the exact deployment/capacity
   proposal. Validate code/template/package before asking for AWS approval.
5. Stop for AWS/test-recipient approval; then deploy only approved resources
   and any separately approved sender correction.
6. Exercise public HTTPS signup/storage/receipt/withdrawal and SES simulator
   bounce/complaint events. Receive human confirmation of the actual receipt.
7. Configure real endpoint only after that contract passes. Finalize privacy
   text and integrate with concurrent homepage changes.
8. Run production-client browser integration against deployed API plus
   responsive/keyboard/privacy/analytics checks.
9. Stop for integrated-site review and commit/push/publication approval.
10. Publish through the existing workflow, repeat real production acceptance,
    obtain cleanup approval, remove controlled records, and update evidence.

### Implementation decisions and open questions

- Approved: Oregon stack, existing support sender, immediate activation,
  `mobile-release-v1`, 12-month/launch-period retention, no public
  reactivation, no repeat successful receipt, 24-hour known-failure cooldown.
- Approved consent: “Email me when the Crystal Lattice mobile apps become
  publicly available. I can withdraw at any time.”
- Accepted response: “Thanks. If this address is eligible, we’ll email a
  receipt with a withdrawal link.”
- Resolve at deployment gate: actual daily/rate limits, Lambda concurrency,
  controlled recipient, effective sender/configuration-set verification and
  failed-DKIM mismatch. Do not invent a requirement for a new identity/account.
- Policy changes such as double opt-in, public rejoin or campaigns require
  a separately approved scope change.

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

### Task checklist

- [x] **HUMAN JUDGMENT:** Approve plan, policies and isolated implementation.
- [x] **AGENT:** Restore approved plan and establish isolated workspace.
- [x] **AGENT:** Implement/test backend and private operations.
- [x] **AGENT:** Validate template/package and prepare AWS/capacity proposal.
- [x] **AGENT:** Implement/test disabled-by-default frontend integration.
- [x] **AGENT:** Update package docs and draft privacy wording.
- [ ] **HUMAN — MANDATORY:** Approve AWS changes and controlled test sending.
- [ ] **AGENT + HUMAN if needed:** Resolve sender verification/DKIM.
- [ ] **AGENT:** Deploy and pass actual public service/suppression checks.
- [ ] **AGENT + HUMAN:** Verify received receipt and withdrawal.
- [ ] **AGENT:** Activate verified endpoint and reconcile final website.
- [ ] **HUMAN JUDGMENT:** Review integrated form/privacy/site.
- [ ] **HUMAN — MANDATORY:** Approve commit/push and production publication.
- [ ] **AGENT:** Publish and verify full production flow.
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
- Operator evidence covers 0600 external export, expired/suppressed exclusion,
  authorized deletion/purge and no public read/admin operation.
- Human review confirms wording, receipt and integrated presentation.
- Record exact commands/results and current requirement evidence during work.

### Additional implementation verification

- Malformed/unknown/oversized/incorrect-consent/honeypot requests cannot send.
- Cover concurrent claims, known and ambiguous SES failures, completion
  failure, immediate withdrawal, suppressed-send races and stale events.
- Explicit withdrawal action, transient token handling, analytics-free route,
  permitted-origin enforcement and bounded aggregate capacity.
- Current content/analytics/build checks and isolated phone/desktop keyboard
  tests; preserve unrelated previews and shared identity settings.
- Scan maintained changes for private/personal/cross-repository information.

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
- Hosted signup/inbox/withdrawal, actual SES/SNS suppression and deployed
  IAM/log inspection are **not run**, not skipped successes. Privacy addition
  stays visibly unpublished in the deployment package. No commit, push,
  website publication, identity/DNS mutation or actual mail occurred.