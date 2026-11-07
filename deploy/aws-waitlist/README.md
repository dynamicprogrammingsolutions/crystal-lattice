# Crystal Lattice mobile release waitlist

This package implements an HTTPS email waitlist, encrypted DynamoDB storage,
an SES receipt/withdrawal flow, and bounce/complaint suppression.
**The production stack is not deployed.** The website stays disabled until a
verified endpoint is configured.

Use `us-west-2` (Oregon) and the existing
`support@dynamicprogrammingsolutions.com` sender. Lambda uses temporary
execution-role credentials. Shared identity defaults, DNS and static sender
keys are not imported.

## Local checks

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r deploy/aws-waitlist/requirements-dev.txt
.venv/bin/python -m pytest deploy/aws-waitlist/tests -q
.venv/bin/ruff check deploy/aws-waitlist
.venv/bin/python deploy/aws-waitlist/build.py
.venv/bin/cfn-lint deploy/aws-waitlist/.build/template.json --regions us-west-2
bash -n deploy/aws-waitlist/deploy.sh
yarn --cwd landing_page install --frozen-lockfile
yarn --cwd landing_page test:waitlist
yarn --cwd landing_page test:waitlist:browser
```

Backend tests exercise production DynamoDB transactions through Moto.
Browser tests render the production Astro component/client, cross local HTTP,
and use production Lambda/DynamoDB/SES adapters with simulated AWS. These are
local integration checks, not AWS or received-inbox evidence. Private fixture
inboxes are temporary, outside the repository, and cleaned up; no live mail.

`build.py` embeds the exact Python source once in a CloudFormation mapping;
both handlers receive inline `index.py`. The ignored generated template must
fit the 51,200-byte direct-upload limit. The builder prints source SHA-256
and bytes. Runtime boto3/botocore require no staging bucket or dependency layer.

## API

JSON only, maximum decoded body 2 KiB, no unknown keys. Responses never include
recipients/tokens. Present Origin must be approved; absent Origin is allowed
for ordinary server clients. CORS is not authentication.

`POST /waitlist`:

```json
{"email":"person@example.com","consent":true,"consentVersion":"mobile-release-v1","website":""}
```

Trim/lowercase ordinary ASCII email, at most 254 characters and 64 in the
local part. Quoted/internationalized mailbox syntax is unsupported; provider
aliases are not folded. Consent is unchecked/required and versioned.

| HTTP | Status | Meaning |
|---|---|---|
| 202 | `accepted` | Generic new/duplicate/suppressed/honeypot outcome |
| 400 | `invalid_request` | Schema, consent or supported address syntax |
| 413 | `invalid_request` | Oversized body |
| 415 | `invalid_request` | Unsupported content type |
| 429 | `capacity_reached` | Aggregate sending budget exhausted |
| 503 | `service_unavailable` | Storage or sending could not complete |

When the global sending budget is exhausted, valid signup requests receive
429 regardless of whether the address already exists; this prevents that
response from becoming an address-existence check. Withdrawal remains
independent of the signup sending budget.

`POST /waitlist/unsubscribe` accepts only a recipient-only `token`. Valid
syntax returns generic `202 {"status":"withdrawn"}` even if unknown/already
withdrawn. Invalid syntax returns 400. GET never changes state.

Signup activates immediately. The plain-text receipt is not double opt-in;
it contains purpose, privacy, support and withdrawal links. No campaigns,
tracking pixels or click analytics are implemented.

## Data, failures and retention

One private on-demand table contains:

- Recipient: normalized email/hash, status, consent version, timestamps/expiry,
  bounded confirmation state/revision, hashed withdrawal token.
- Token lookup: token hash, recipient key and expiry, committed atomically with
  the send claim and read strongly consistently. No raw token/readable email.
- Daily budget: UTC day, count and expiry; no IP/user-agent/recipient.

An atomic claim prevents parallel duplicate sending. Mail SDK retries are
disabled. Known rejection can retry after 24 hours; ambiguous acceptance or
failure after SES acceptance never resends automatically. Duplicates cannot
extend retention or rotate a successful token. Ambiguous-send recovery is an
intentional reviewed operator action; no routine resend command is provided.

Withdrawal/suppression immediately removes readable email, retaining
restricted hashes/state only until expiry. Complaint state wins over late
bounce/send completion; events cannot recreate deleted recipients. Raw tokens
travel only in recipient email and explicit withdrawal POST, never API
responses/logs.

Expiry is the earlier of 12 months after signup or 30 days after the approved
launch announcement. Set `LaunchDeleteAt` through a reviewed deployment when
launch is scheduled. API and operators use the same stack cutoff. Exclusion
is immediate; delayed TTL cleanup does not replace an authorized deadline purge.

## Deployment prerequisites and proposed limits

Approval of concrete AWS changes and controlled recipients is required.
Set `AWS_PROFILE` locally; privately discover identity/resource identifiers.

```bash
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-account \
  --query '{ProductionAccessEnabled:ProductionAccessEnabled,SendingEnabled:SendingEnabled,SendQuota:SendQuota}'
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity support@dynamicprogrammingsolutions.com \
  --query '{VerifiedForSendingStatus:VerifiedForSendingStatus,DkimStatus:DkimAttributes.Status}'
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity dynamicprogrammingsolutions.com \
  --query '{VerifiedForSendingStatus:VerifiedForSendingStatus,DkimStatus:DkimAttributes.Status}'
```

November 5 preflight: production sending is enabled; the domain is verified;
and both the domain and support identity report DKIM `SUCCESS`. The support
address is verified for sending even though the separate email identity still
reports failed verification. Current SES sending is working. The deployment
script checks the effective `VerifiedForSendingStatus` plus domain DKIM and
does not request verification, production access, DNS changes, or a DKIM
retry. The controlled deployed test must still prove support-address sending
with the waitlist configuration set and owned event destination.

New resources: one table, two Lambda functions/roles/log groups, HTTP API/two
routes/integration/stage, SES configuration set/event destination, SNS
topic/policy/subscription, scoped invocation permissions, bounded retries and
suppression processing/delivery alarm. The configuration set is selected only by waitlist
sends, never assigned as a shared identity default.

Proposed initial settings:

- 100 send reservations per UTC day, transactionally bounded;
- best-effort gateway target 1 request/second, burst 5;
- API Lambda concurrency 2, timeout 15 seconds;
- logs retained 14 days with no recipient/body/token logging.

AWS API Gateway/Lambda/DynamoDB/SES/SNS/CloudWatch charges are usage based.
The sending budget permits at most 3,000 receipts over 30 days and is not an
account-wide spending cap; repeated requests still consume API/read capacity.
No fixed server, VPC, WAF, custom KMS key or routine backup is added. Review
actual account quotas/billing before approving deployment.

After approval, the script discovers the sender identity ARN using the
selected account privately:

```bash
PYTHON=.venv/bin/python ALLOW_AWS_DEPLOY=1 \
  bash deploy/aws-waitlist/deploy.sh
```

Reviewed optional inputs: `WAITLIST_STACK_NAME`, `WAITLIST_DAILY_SEND_LIMIT`,
`WAITLIST_PREVIEW_ORIGIN`, `WAITLIST_LAUNCH_DELETE_AT`. Use
`https://staging.crystallattice.dev` as the temporary reviewed preview origin
when enabling the deployed API on staging, then remove or narrow any preview
allowance that is no longer needed.
The script packages/validates and deploys with `CAPABILITY_IAM`; it does not
verify identities, request production access or modify DNS.
An optional `WAITLIST_SENDER_IDENTITY_ARN` override must reference the approved
support address/domain in that same account; cross-account delegation is
outside this release.

## Private operator commands

Operators read the table and retention cutoff from the deployed stack:

```bash
.venv/bin/python deploy/aws-waitlist/operations.py \
  --profile "$AWS_PROFILE" --stack crystal-lattice-mobile-waitlist status
.venv/bin/python deploy/aws-waitlist/operations.py \
  --profile "$AWS_PROFILE" --stack crystal-lattice-mobile-waitlist export \
  --output "$WAITLIST_PRIVATE_EXPORT"
.venv/bin/python deploy/aws-waitlist/operations.py \
  --profile "$AWS_PROFILE" --stack crystal-lattice-mobile-waitlist delete
.venv/bin/python deploy/aws-waitlist/operations.py \
  --profile "$AWS_PROFILE" --stack crystal-lattice-mobile-waitlist purge-expired
```

Export requires a new path outside the repository, creates mode 0600, and
excludes expired/suppressed records. Protect/delete it after authorized use;
never attach it to chat, repository, workflows or public storage. Delete
prompts invisibly for the address and requires `DELETE`; purge previews counts
and requires `PURGE`. Obtain affected-data approval first. Stale revisions
cannot be deleted blindly; purge verifies remaining expired records.

Operator permissions: table Get/Scan/Delete and underlying transaction
actions, CloudFormation DescribeStacks and CloudWatch DescribeAlarms.
The API role cannot Scan; suppression cannot send mail. `status` prints only
aggregate recipient/receipt-state counts and suppression alarm state, so
ambiguous receipts remain operator-visible without exposing addresses.
Investigate alarms promptly
using private access without dumping event/exception contents.

## Hosted acceptance and activation

Approve actual sending and a fresh controlled recipient. Create mode-0600
JSON config outside the repository with `profile`, `stack`, `email`. Run:

```bash
WAITLIST_PUBLIC_TEST=1 WAITLIST_PUBLIC_PHASE=signup \
WAITLIST_SITE_URL=https://crystallattice.dev \
WAITLIST_PRIVATE_TEST_CONFIG="$WAITLIST_PRIVATE_CONFIG" \
yarn --cwd landing_page test:waitlist:browser
```

Use an approved configured preview before production publication. Inspect the
received plain receipt, authentication and absence of tracking. Add its token
privately as `withdrawalToken`, then rerun with
`WAITLIST_PUBLIC_PHASE=withdrawal`.

The hosted checks use a bounded reporter, no screenshots/video/traces,
temporary private output outside the repository, and only inspect the chosen
record. Prelaunch previews do not prove the received link works on the
production website; repeat that actual link flow after publication.
A mocked backend does not prove deployment. Hosted checks have not run
while the deployment/send gate is pending.

Also exercise SES mailbox-simulator bounce/complaint through the real
configuration set -> SNS -> deployed handler -> stored state, inspect deployed
IAM/schema/logs, verify private operator behavior, and remove approved test
records. Configure `PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL` only after the
public contract passes. Finalize privacy text and obtain integrated-site
review plus commit/push/publication approval. Repeat production acceptance.

## Rollback and retirement

Removing the public endpoint variable disables the form on the next approved
site deployment. An emergency API Lambda concurrency pause requires an
authorized AWS change; disabling the form alone does not close the endpoint.
Keep suppression active while sending is paused.

The table is retained on stack deletion and deletion-protected. No automatic
destructive teardown or routine backup/PITR. Retirement needs approved purge
of recipients, token lookup and suppression hashes, verification of removal,
then explicit table-deletion approval. Retaining a table does not complete
a deletion request.