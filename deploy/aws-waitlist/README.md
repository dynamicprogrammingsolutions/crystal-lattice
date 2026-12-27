# Crystal Lattice mobile release waitlist

This package implements an HTTPS email waitlist, encrypted DynamoDB storage,
an SES receipt/withdrawal flow, and bounce/complaint suppression.
The [production form](https://crystallattice.dev/#get-mobile) and the
[staging form](https://staging.crystallattice.dev/#get-mobile) share the
Oregon backend and recipient list. Receipts from either form link to
production. Both websites accept previously issued withdrawal links. Keep
both routes available while people may still need those links. See the
[privacy review](privacy-draft.md) for disclosure and follow-up checks.

Use `us-west-2` (Oregon) and the existing
`support@dynamicprogrammingsolutions.com` sender. Lambda uses temporary
execution-role credentials. Shared identity defaults, DNS and static sender
keys are not imported.

## Private operator commands

Run from the repository root on a trusted Mac or Linux machine with AWS
credentials for the waitlist account. The commands below read the shared
Oregon stack. They do not send mail or modify records in AWS.

| Command | Result |
| --- | --- |
| `./deploy/aws-waitlist/operations.sh status` | Counts by recipient and receipt state, plus the suppression alarm. No file is created. |
| `./deploy/aws-waitlist/operations.sh export` | Active addresses, one per line in `active-<UTC timestamp>.txt`, with no header. |
| `./deploy/aws-waitlist/operations.sh export-suppressed` | Withdrawn, bounced and complained addresses in `suppressed-<UTC timestamp>.jsonl`. Each line contains `email`, `status` and available `events` as Unix timestamps in seconds. |

**Where the files go.** Each export creates a new file under
`~/.crystal-lattice-waitlist/` and prints the count and generated path as
JSON. For example, `active-20261214T163000123456Z.txt` is an active export.
On macOS, use `open ~/.crystal-lattice-waitlist` to open the folder in Finder.
The folder is created on the first export. It must belong to you, have mode
`0700` and be a real directory. Files use mode `0600`. The command refuses
existing files, symbolic link targets and locations inside Git checkouts.
The exports contain readable addresses. Keep them out of shared or synced
folders, tickets and logs, and remove them after authorized use.

**How to interpret counts.** Receipt counts are a breakdown of the active
count. An active signup can have a failed or uncertain receipt. The active
export excludes suppressed addresses and anyone past the participation
deadline, even before the daily worker records the withdrawal. A suppressed
export can therefore have an empty `events` object for an overdue entry.
Staging and production share the same data. Exclude controlled test records,
including any unsuppressed SES simulator attempts, from any announcement.
Export again just before use because an old file cannot reflect later withdrawals.

### Setup and overrides

The launcher uses `PYTHON` when specified. Otherwise it selects the first
Python 3.10+ with `boto3` from the repository `.venv`, the package `.venv`,
then `python3` on `PATH`. It never installs dependencies on its own. If you
only need the operator commands, a one-time setup is sufficient.

```bash
python3 -m venv deploy/aws-waitlist/.venv
deploy/aws-waitlist/.venv/bin/python -m pip install 'boto3>=1.35,<2'
```

The operator and deployment commands share defaults in `operator_settings.py`.
The AWS profile selects the account. The region is `us-west-2`. The command
looks up the chosen stack directly and reads its table name, configuration set,
alarm name and automatic withdrawal cutoff. It does not enumerate stacks.

| Setting | Highest priority | Environment | Default |
| --- | --- | --- | --- |
| AWS profile | `--profile` | `AWS_PROFILE` | `default` |
| CloudFormation stack | `--stack` | `WAITLIST_STACK_NAME` | `crystal-lattice-mobile-waitlist` |

Put profile and stack flags before the action. To choose another destination,
put `--output` after the export action. The parent must already exist. With an
explicit destination the original count-only JSON output is preserved.

```bash
./deploy/aws-waitlist/operations.sh --profile "$AWS_PROFILE" --stack "$WAITLIST_STACK_NAME" status
./deploy/aws-waitlist/operations.sh export --output "$WAITLIST_PRIVATE_EXPORT"
./deploy/aws-waitlist/operations.sh export-suppressed --output "$WAITLIST_PRIVATE_SUPPRESSION_EXPORT"
```

Set the variables in these examples to your authorized target and new private
filenames first. Existing invocations of `operations.py` still work. For
read-only operators grant `cloudformation:DescribeStacks`, `dynamodb:Scan`
and `dynamodb:GetItem` on the intended resources. Status also needs
`cloudwatch:DescribeAlarms`. No SES send or database delete access is needed.

### Permanent removal

These actions still require **both** `--profile` and `--stack` explicitly,
even when the corresponding environment variables are set. Obtain approval
for the affected records first. The operator also needs DynamoDB deletion
permissions. Deleting a recipient removes the original, suppression marker
and current token lookup together, including the block on later rejoining.

```bash
./deploy/aws-waitlist/operations.sh --profile "$AWS_PROFILE" --stack "$WAITLIST_STACK_NAME" delete
./deploy/aws-waitlist/operations.sh --profile "$AWS_PROFILE" --stack "$WAITLIST_STACK_NAME" purge-withdrawn
```

`delete` privately prompts for one address and requires `DELETE`.
`purge-withdrawn` previews a count and requires `PURGE`. It covers **all**
non-active records including bounces, complaints and automatic withdrawals.
Use individual deletion for bounded test cleanup. Neither command runs on a timer.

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
bash -n deploy/aws-waitlist/operations.sh
yarn --cwd landing_page install --frozen-lockfile
yarn --cwd landing_page test:waitlist
yarn --cwd landing_page test:waitlist:browser
CRYSTAL_LATTICE_SITE_VARIANT=staging yarn --cwd landing_page test:waitlist:browser
```

Fast backend tests use Moto. The concurrent same-revision claim test uses
AWS's official DynamoDB Local 3.3.2 through the production adapter, with
synchronized two/eight-worker calls and winning/losing token-index checks.
Moto's concurrent transaction snapshot/rollback behavior was observed to
produce invalid outcomes and is not used as concurrency evidence.

The native test automatically starts an isolated in-memory Docker container,
binds only to loopback and removes the owned container afterward. Docker must
use a local Unix socket. Alternatively set
`WAITLIST_DYNAMODB_LOCAL_ENDPOINT=http://127.0.0.1:8000` for an existing local
service; only uniquely created test tables are deleted. Remote endpoints are
rejected and fake local credentials are supplied explicitly. Full backend
tests fail rather than silently skip if native storage is unavailable. Use
`-m 'not integration'` only for a deliberately narrower fast run.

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

One private on-demand table contains separate item collections:

- Original recipient: normalized email/hash, consent version, signup timestamps,
  automatic-withdrawal deadline, bounded confirmation state/revision and hashed
  withdrawal token. Withdrawal does not alter this original record.
- Withdrawal/suppression list: a separate hash-keyed item referencing the
  recipient, with first withdrawal, automatic-withdrawal, bounce and complaint
  timestamps. It does not duplicate the readable email.
- Token lookup: token hash and recipient key, committed atomically with
  the send claim and read strongly consistently. No raw token/readable email.
- Daily budget: UTC day and count; no IP/user-agent/recipient.

An atomic claim prevents parallel duplicate sending. Mail SDK retries are
disabled. Known rejection can retry after 24 hours; ambiguous acceptance or
failure after SES acceptance never resends automatically. Duplicates cannot
extend the active period or rotate a successful token. Ambiguous-send recovery is an
intentional reviewed operator action; no routine resend command is provided.

An explicit SES access denial is a known rejection. The corrected handler
logs only `SES receipt authorization denied` and applies the same cooldown.
A timeout or unknown result stays ambiguous. The active export represents
consent, so it can include a test address whose receipt was never confirmed.
Review controlled records before using any export for a real announcement.

Withdrawal/suppression immediately excludes the address from sending/active
export and records it in the separate list. The original email, consent and
signup data stay intact until an operator explicitly deletes them. Transaction
conditions check the separate list before claiming/completing mail. Complaint
state wins over later events; events cannot recreate deleted recipients. Raw tokens
travel only in recipient email and explicit withdrawal POST, never API
responses/logs.

Automatic withdrawal is the earlier of 12 calendar months after signup or
30 days after the approved launch announcement. Set `LaunchWithdrawAt` through
a reviewed deployment when launch is scheduled. API, operators and the
scheduled handler use that same cutoff. Sending/active-export exclusion takes
effect at the deadline even before the separate entry is persisted.

A daily EventBridge rule invokes the existing suppression function to record
overdue withdrawals. The list entry may follow the deadline within that daily
interval; it does not extend eligibility. Pagination and idempotent updates
allow retries to resume without rewriting signup records. The worker has a
900-second ceiling for a launch-wide sweep and no deletion or email permission.
The API remains limited to 15 seconds and cannot scan the table.

There is **no database TTL or automatic deletion**. Original signup records and
withdrawal/suppression entries remain until an authorized operator decides to
remove them. Time-based withdrawal does not remove the email or invalidate the
recipient's withdrawal link. A successful-receipt token never rotates;
lookup rotation after a definite failed send is technical index maintenance.

## Routine deployment

Run from the repository root with the AWS CLI and the Python environment from
Local checks. The command uses `AWS_PROFILE` or the default profile, region
`us-west-2` and stack `crystal-lattice-mobile-waitlist`. `PYTHON` and
`WAITLIST_STACK_NAME` remain optional overrides.

```bash
bash deploy/aws-waitlist/deploy.sh status
```

This reads the stack state, receipt site and pending change-set count. If an
old command reports `ChangeSetNotFound`, check the stack first. A completed
stack can have no pending change sets. Do not retry an old create command.

For routine code or template changes, use the same command each time.

```bash
bash deploy/aws-waitlist/deploy.sh update
```

The command compares the local package, including both handlers, with the
original template on the existing stack. A match exits without an AWS write.
This comparison does not scan for manual changes to individual resources.
For a changed template, review the target and type `PREPARE` to create the
change set. Inspect the resource changes and type `EXECUTE` to apply the
verified ID and wait for completion. Return or end of input stops at either
prompt. Rerunning `update` can resume one matching routine change set. It
stops on unrelated proposals, different templates or changed parameters.

Routine updates preserve every deployed parameter, including the sender,
website, preview origin, withdrawal cutoff and limits. They never create a
stack, promote the website, or send test mail. Use `promote` for the
staging-to-production origin change or the explicit procedure below for
initial creation and other parameter changes.

## Production promotion

Production is active. The following procedure documents the transition from
staging. Running `promote` again with the same template and production origin
leaves the stack unchanged.

The staging and production sites use a single backend. Review the staging
form, [privacy disclosure](privacy-draft.md) and an actual received withdrawal
link before requesting production approval. Check the original signup,
separate withdrawal record and active-list exclusion. Prepare a production
website build with the same API endpoint as staging and production analytics.
Check the release contents and retain a private rollback copy before publishing.

```bash
./deploy/aws-waitlist/deploy.sh status
./deploy/aws-waitlist/deploy.sh promote
```

`promote` only updates the backend. It requires the deployed and local
templates to match. It selects `https://crystallattice.dev` for new receipt
and privacy links and keeps `https://staging.crystallattice.dev` as an
additional browser origin so existing withdrawal links keep working.
The table, sender, throttles, daily limit and withdrawal cutoff stay unchanged.
Use `PREPARE` to request the change set. Review the actual AWS changes before
`EXECUTE`. Press Return to stop. Run the same command to resume a matching
promotion. An already promoted backend needs no change.

Coordinate the website release with the backend change. Once the backend
switches, even new staging signups receive production links. Make the
production withdrawal page and its assets available before switching receipt
links. Keep the staging route available for previously issued links. Set
`PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL` only in the `production-sites` GitHub
environment to the verified stack `ApiUrl` and publish the reviewed production
landing artifact. The main push workflow also publishes docs and staging.
Do not use it for an isolated landing-only rollout. Verify the new signup,
receipt, privacy and withdrawal paths through the public host. A successful
stack update alone does not publish or verify the website.

If rollout is interrupted, keep both withdrawal pages functional. The one-off
UPDATE procedure can restore staging as the receipt origin and keep production
as the additional origin for any links already issued. Disable new signups
separately from withdrawal when such links still exist.

## Deployment prerequisites and limits

Approval of concrete AWS changes and controlled recipients is required.
Set `AWS_PROFILE` locally; privately discover identity/resource identifiers.

```bash
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-account \
  --query '{ProductionAccessEnabled:ProductionAccessEnabled,SendingEnabled:SendingEnabled,SendQuota:SendQuota}'
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity support@dynamicprogrammingsolutions.com \
  --query '{VerificationStatus:VerificationStatus,VerifiedForSendingStatus:VerifiedForSendingStatus,DkimStatus:DkimAttributes.Status}'
aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity dynamicprogrammingsolutions.com \
  --query '{VerificationStatus:VerificationStatus,VerifiedForSendingStatus:VerifiedForSendingStatus,DkimStatus:DkimAttributes.Status}'
```

The deployment preflight checks production access, sending status, effective
`VerifiedForSendingStatus` and domain DKIM. These checks passed even though
SES reported `VerificationStatus=FAILED` for the individual support identity.
Inspect `VerificationStatus` separately before testing advanced sending with a
configuration set. See [SES identity verification](https://docs.aws.amazon.com/ses/latest/dg/creating-identities.html).
The deployment command never changes shared identities or requests verification.
Obtain approval before requesting a verification message to the shared inbox.
After the mailbox owner follows the Oregon verification link, confirm the
individual status and repeat the controlled simulator test through the API.

The API role needs `ses:SendEmail` on the selected sender identity and the
stack's receipt configuration set with the exact `ses:FromAddress` condition.
Verify both resources using IAM simulation, then verify the public signup
through the deployed role. For a fresh bounce test after an ambiguous result,
use a new SES simulator label. Keep the prior record until approved cleanup.

The 23 resources include one table, two Lambda functions/roles/log groups, HTTP API/two
routes/integration/stage, SES configuration set/event destination, SNS
topic/policy/subscription, scoped invocation permissions, bounded retries and
suppression processing/delivery alarm, plus the daily withdrawal rule and its
scoped invocation permission. The configuration set is selected only by waitlist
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

## One-off creation or parameter changes

Only use `CREATE` when no stack exists. The following example is for the
first staging setup in a new account. Select the profile and approve
preparation before running it.

```bash
export WAITLIST_CHANGE_SET_NAME=waitlist-initial-review
export WAITLIST_CHANGE_SET_TYPE=CREATE
export WAITLIST_SITE_URL=https://staging.crystallattice.dev
export WAITLIST_PREVIEW_ORIGIN=''
ALLOW_AWS_DEPLOY=1 WAITLIST_DEPLOY_ACTION=prepare bash deploy/aws-waitlist/deploy.sh
```

Preparation creates a CloudFormation change set and therefore needs AWS
mutation approval, but creates no application resources. It discovers the
same-account identity privately, packages/validates, checks sender readiness
and prints only logical resource changes. Review the actual change set before
execution. Preparation never falls through to execution.

After separate approval of that exact change set:

```bash
ALLOW_AWS_DEPLOY=1 WAITLIST_DEPLOY_ACTION=execute bash deploy/aws-waitlist/deploy.sh
```

Execution selects the named available change set without rebuilding source.
For other parameter updates, prepare and execute with
`WAITLIST_CHANGE_SET_TYPE=UPDATE` and a new change-set name. Set both
`WAITLIST_SITE_URL` and `WAITLIST_PREVIEW_ORIGIN` explicitly. Remove an
additional origin only after its links are no longer needed.

Reviewed optional inputs are `WAITLIST_STACK_NAME`,
`WAITLIST_DAILY_SEND_LIMIT` and `WAITLIST_LAUNCH_WITHDRAW_AT`. On UPDATE, omitted
daily/automatic-withdrawal values and route limits use their previous stack values;
they are not reset to initial defaults. CREATE defaults remain 100/day and an
unscheduled launch cutoff. Receipt URLs allow only the two approved HTTPS
sites; an extra origin allows those sites or an explicit loopback test port.
The script uses `CAPABILITY_IAM`; it does not verify identities, request
production access or modify DNS.
An optional `WAITLIST_SENDER_IDENTITY_ARN` override must reference the approved
support address/domain in that same account; cross-account delegation is
outside this release.

## Hosted acceptance and activation

Approve actual sending and a fresh controlled recipient. Create mode-0600
JSON config outside the repository with `profile`, `stack`, `email`. For
initial staging acceptance run:

```bash
WAITLIST_PUBLIC_TEST=1 WAITLIST_PUBLIC_PHASE=signup \
WAITLIST_SITE_URL=https://staging.crystallattice.dev \
WAITLIST_PRIVATE_TEST_CONFIG="$WAITLIST_PRIVATE_CONFIG" \
yarn --cwd landing_page test:waitlist:browser
```

Inspect the received plain receipt, authentication and absence of tracking.
Add its exact received URL privately as `withdrawalUrl`, then rerun with
`WAITLIST_PUBLIC_PHASE=withdrawal`. Set `WAITLIST_SITE_URL` to the host
in that message. New receipts use `https://crystallattice.dev` even when
signup started on staging. Older staging links keep their staging origin.
The hosted harness validates that URL's host/path and opens it unchanged;
it cannot reconstruct a convenient URL on another host from a token.

The hosted checks use a bounded reporter, no screenshots/video/traces,
temporary private output outside the repository, and only inspect the chosen
record. Prelaunch previews do not prove the received link works on the
production website; repeat that actual link flow after publication.
Backend deployment alone does not establish hosted browser or inbox acceptance.

Also exercise SES mailbox-simulator bounce/complaint through the real
configuration set -> SNS -> deployed handler -> stored state, inspect deployed
IAM/schema/logs, and prove EventBridge -> worker -> separate automatic-withdrawal
entry for a controlled due record while retaining its original. Observe the
actual daily invocation; any accelerated test schedule must be separately
approved and restored before activation. Verify private operator behavior and
remove approved test
records. Configure `PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL` only after the
public contract passes. Finalize privacy text and obtain integrated-site
review plus commit/push/publication approval. Repeat both phases on
`WAITLIST_SITE_URL=https://crystallattice.dev` after production activation.
Use distinct controlled recipients or obtain bounded cleanup approval before
reusing a withdrawn address; do not add a test-only reactivation path.

## Rollback and retirement

Removing the public endpoint variable disables both signup and withdrawal on
the next site build. Keep the existing withdrawal page and its assets working
for issued links when rolling back the homepage. An emergency API Lambda
concurrency pause requires an
authorized AWS change; disabling the form alone does not close the endpoint.
Keep suppression active while sending is paused.

The table is retained on stack deletion and deletion-protected. No automatic
destructive teardown or routine backup/PITR. Retirement needs approved purge
of recipients, token lookup and suppression hashes, verification of removal,
then explicit table-deletion approval. Retaining a table does not complete
a deletion request.
