# Hosted portal acceptance

## Component and service checks

Use the portal's normal production build for browser acceptance.

- Use Vitest and Testing Library for the independent React screens, keyboard
  behavior, validation, failure and retry states, stale results and logout.
- Use ExUnit and Phoenix connection tests for callback validation, session
  rotation, authorized reads, CSRF, object scope, redaction and reconciliation.
  Test adapter decisions against the pinned Authentik public API.
- Use Playwright with the compiled frontend served by the release. Check
  browser history, direct review links, reloads, missing assets and API errors.
  An HTML fallback must never mask an API or callback failure.

## Hosted workflow

**Planned check · `bridge-admin-hosted-e2e`** covers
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
2. **Invitation.** Enter one address. Inspect the captured mail and external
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
