# Hosted portal acceptance

## Local release check

From the repository root, build both service images and run the disposable
HTTPS integration with Python 3.11, `requests`, `cryptography`, Playwright
Chromium and Docker Compose v2. The test uses an ephemeral issuer, Mailpit,
PostgreSQL and a local reverse proxy. The browser and Docker network must
resolve `issuer.localhost` to their respective local test edge.

```bash
docker build -t bridge-elixir-bridge:latest bridge-elixir
docker build -t crystal-lattice-bridge-admin:local bridge-admin
python bridge-elixir/deploy/tests/portal_login.py
```

To inspect SMTP password escaping and which containers receive each secret,
run `RUN_PORTAL_COMPOSE_TESTS=1 python -m pytest bridge-elixir/deploy/tests/test_portal_deploy.py`
with Docker Compose and the `postgres:16-alpine` image available. The test
creates containers with synthetic settings and inspects their actual environment
without starting the services. It removes its own project and volumes.

The fixture exercises member status, operator sign-in, directory denial, live role removal,
CSRF, signed command rejection and real portal actions. It uses a private test
CA for the TLS edge, browser, Python server, bridge and Node SDK. Install the
repository's SDK test dependencies and Python terminal application first. The
production SDK test uses the standard loopback callback on port 1455.

The unified portal check uses `portal_relay.py` with the production browser SDK,
a signed-in account, the Nginx routing include and a registered Python client.
It checks the application headers and returned media type, session continuity
and cookie isolation with both the SDK and an explicit credentialed fetch.
Install the root npm dependencies for the browser bundle. The hosted harness
runs this check on both CloudFormation and prepared-host installations.

Keep one browser open after signing out. Check that a warm issuer still asks
for credentials on the first portal visit and after logout from both workspaces.
Sign in as a different user, remove just the portal session cookie, and verify
that recovery requires named confirmation. Exercise **Not you?** and a saved
account route, the mobile drawer and the deployment-specific setup example.
With social fixtures, sign in to a passwordless Apple account and check the
exact list of connected methods.

The browser creates both invitation types. Check that creation sends no mail,
that the link is immediately visible, that copying and requesting email return
the same link, and that the issuer rejects delivery for a username invitation.
Verify that the assigned username survives enrollment with a verified address. It verifies the
recipient in a separate context and exercises concurrent redemption, replay,
interruption and replacement. For expiry, shorten one real invitation via the
issuer API, wait past its deadline and submit the mailed URL. Verify denial
before any user exists. At phone width the reviewer uses the drawer, opens and cancels an invitation,
searches for the approved user and returns from details to the filtered list.
Independent reviewers race conflicting decisions.
Check captured reviewer and applicant mail, preservation of other groups, and
fresh provider grants. Verify the intended email address in the confirmation
UI and inspect the captured MIME parts, including the actual inline PNG and
plain-text alternative for each type of message. The production SDK test
registers a real Python server, checks owner-only discovery and proxies a
request. The local run leaves cloud
capacity, live delivery, backup restoration and signed provider acceptance to
the hosted checks.

Both public flows must accept an email or username with a password and return
the same error for an unknown email and a wrong password. Sign in as `akadmin`
without email. Check missing-mailbox verification and identifier conflicts. Exercise separate operator
recovery and ambiguous-address rejection.

The last part disables an approved user in the portal. The bridge still
accepts the existing signed bearer while Authentik refuses refresh and new
login for that account. The invited owner can still refresh. In the local fixture, then deactivate
that owner through Authentik with bridge membership intact and verify that
fresh login and refresh both fail. Set
`PORTAL_WAIT_FOR_EXPIRY=1` to also keep the fixture running through the
original ten-minute token lifetime and 30-second clock allowance and verify
HTTP 401 with `invalid_access_token` on the real server listing endpoint.

```bash
PORTAL_WAIT_FOR_EXPIRY=1 python bridge-elixir/deploy/tests/portal_login.py
```

## Component and service checks

```bash
(cd bridge-admin/frontend && npm ci && npm test && npm run build)
(cd bridge-admin/backend && mix deps.get && mix test)
```

Use the portal's normal production build for browser acceptance.

- Use Vitest and Testing Library for the independent React screens, keyboard
  behavior, validation, failure and retry states, stale results and logout.
- Use ExUnit and Phoenix connection tests for callback validation, session
  rotation, authorized reads, CSRF, object scope, redaction and reconciliation.
  Test adapter decisions against the pinned Authentik public API.
- Use Playwright with the compiled frontend served by the release. Check
  browser history, direct review links, reloads, missing assets and API errors.
  An HTML fallback must never mask an API or callback failure.

Set `PORTAL_SOCIAL_TESTS=1` on the local `portal_login.py` run to include
both providers. The disposable fixture supplies synthetic upstream responses,
including a locally signed Apple ID token. It exercises the pinned issuer's
callback, account checks, email capture, invitation, approval, PKCE, refresh
and SDK paths. Check the single operator password screen, incorrect password,
recent password login in the same browser, a fresh browser, automatic Apple
and Gmail matches, and the separate private relay consent and code flow.
Exercise a previously linked Apple identity, a rejected profile, Apple and
Google cancellation and an abandoned redirect. Complete the same request
with a password and check the original Apple link and pending membership.
With and without social sources, let a verification link expire, resend,
restart in a new browser and reject attempts to reuse a completed account or
an invitation through public registration.
Signed-device provider UI and real callback registration
remain separate acceptance checks. Run the same suite without the flag to
cover an issuer with password sign-in only.

## Hosted workflow

Run the paid AWS test only in an account where you can create and remove
the [single-host installation](../../../../../bridge-elixir/docs/ec2-single-host.md).
Use Python 3.11, boto3, the local test dependencies above, the AWS CLI and
Session Manager plugin, OpenSSH, a free loopback port 1455 and a Git checkout
with the previous release available. Use a private terminal. The test creates
its own stacks, bucket, ECR repository, account data and private SMTP capture.
It uses SSH through SSM on the disposable host. It does not read the normal
remote deployment file. The SSH phase reuses the test host, HTTPS endpoints
and built images. It starts a separate Compose project with a new database,
secrets and operators after stopping the CloudFormation services. The following example includes two real expiry waits
and a switch to an earlier compatible release and back.

```bash
RUN_AWS_BRIDGE_TESTS=1 AWS_REGION=eu-west-1 PORTAL_WAIT_FOR_EXPIRY=1 \
  BRIDGE_PORTAL_PREVIOUS_REVISION="$(git rev-parse 5cdc4bd5d)" \
  python bridge-elixir/deploy/tests/hosted_portal_aws.py
```

Without the previous revision, the rollback phase is omitted. Without the
expiry flag, the test checks renewal denial and immediately valid access.
After interruption, use the same test and account with `RUN_AWS_BRIDGE_TESTS=1`
and `--cleanup-receipt` followed by the printed local JSON path. Cleanup checks
stack ownership, removes the portal before its host role, then verifies removal
of the instance, volumes, interfaces, secrets, distributions and build resources.

**`bridge-admin-hosted-e2e`** covers
[BRG-028 through BRG-032](requirements.md).
Use a disposable public HTTPS portal, real Authentik server, worker and
PostgreSQL, a test SMTP inbox, production bridge, Python server and SDK.
Drive the production portal through Playwright. Use separate browser contexts
for the operator, invited user, applicant and unrelated user. Only deployment
bootstrap may supply the first operator. Do not insert users or grants to simulate the
portal operation being accepted.

1. **Operator boundary.** Sign in, then exercise restricted pages and writes
   with a regular bridge user, an expired or revoked administrator, a bridge
   token, a forged target and a missing CSRF token. Also show that the portal's
   API identity cannot administer unrelated groups, privileged users or flows.
2. **Invitation.** Create a link for an email address, copy it and select
   **Send email**. Inspect the captured mail and external
   URL. Load the link as a preview, then complete enrollment with the actual
   recipient. Test changed email, wrong account, simultaneous redemption,
   interruption, retry, resend, withdrawal, expiry and replay. Require a single
   eligible identity, the correct welcome page and no admin permission error.
3. **Registration.** Prove closed registration rejects a direct URL. Open it,
   verify the address and check the pending page, reviewer inbox and denied
   bridge access. Opening the review link must leave the request pending.
   Approve through the portal, verify the applicant's email and link, and
   decline a separate request. Race two reviewers and check the final decision.
   Verify the reviewer receives the review alert and the applicant receives
   the approval message. A normal login, profile edit or invitation must never
   generate a pending-review email.
4. **Access.** Sign in on the real server and SDK as each enabled user. List
   only that user's live servers and proxy an application request. Confirm
   denial before approval, after decline and after access removal at token
   expiry. Preserve unrelated groups, independent account activation, existing
   social identity boundaries and app callback handling.
5. **Failure and recovery.** Interrupt SMTP and the portal independently.
   Verify saved requests and decisions, safe retry without duplicate grants,
   redaction, operator logout, restart and restore. Check public origin and
   cookie isolation, deployment outputs, prior invitations, the original
   issuer and bridge availability during an upgrade and rollback.

Record the deployed topology and resource measurements. A local captured
message proves handoff to the test relay. Verify actual delivery to a designated
mailbox separately before claiming hosted email acceptance. Use real provider
registrations for social-login evidence. Retain only sanitized results.
