# Account authentication verification

Exercise a real issuer with two accounts, registered Python servers and a
production frontend adapter. Check the [wire contract](../bridge-connectivity/testing-strategy.md)
through discovery and proxying. Use focused tests for refresh serialization
across CLI and server processes, temporary issuer outages, renewal before
expiry, denial without a retry loop, switching, logout and late callbacks.
Verify that a newly saved grant wakes a running server. Check redaction and
secure persistence across restart.

## Login intent and account changes

The shared bridge-auth fixture's `check-login-policy` uses two regular invited
users and a persistent Chromium context. It completes real PKCE callbacks,
revokes actual refresh grants, and checks server registration/proxying. It covers
direct callback after fresh login and explicit logout, browser recovery with
and without cookies, changed and replayed PKCE requests, explicit consent from
older clients, three successive same-account confirmations, **Not you?**,
cancellation, and a policy exception. The standard approval screens must omit
the permissions list. For reused sessions, no callback may arrive before
approval. The CLI test drives device verification through a PTY and waits for
browser approval even on fresh sign-in. The saved identity must remain unchanged
until approval. Refresh-token rotation can still occur while the test waits.

Mobile tests persist token-free profile history in the same secure-store boundary
as credentials and check generation guards around browser completion. The
packaged iOS account suite combines Detox entry/notification coverage with XCTest
browser sign-in and recovery. XCTest verifies the selected bridge account from
the saved card and from the Sessions menu while disconnected. Detox reuses that
installation to verify independent pins, relaunch, session creation and the
issuer reached from the card menu. The pairing suite checks that open and
static-token bridges omit login. A separate XCTest system-consent driver accepts the
real iOS authentication alert during Detox's handoff check. The app supplies no
test-only credentials or login route. macOS XCTest uses the packaged production
app and default browser and requires an unlocked Mac console.

The disposable bridge-auth fixture's `check-browser-login` exercises the
notification and action APIs with a real Authentik account and Chromium
loopback redirect. It checks notification revisions, resolution and proxy use.
The packaged macOS XCTest covers both Sessions and notification entry points
through the native receiver. Its GUI runner requires an unlocked Mac console.
[Fixture commands](../../../../test/fixture/bridge-auth/README.md)

Run the portal browser suite with `PORTAL_SOCIAL_TESTS=1`. Verify switching
from a password session to another existing Apple association, refusal of a
new cross-account link, Apple JS cancellation, state replay and unregistered
callbacks. Verify an unsuccessful portal return creates no session. The SDK
integration case `bridge.auth.e2e.integration.test.ts` uses a real Python
server and bridge to reject a saved pairing under another subject and resume
it under its owner. Mobile tests cover the banner, retained pairing and
background authorization. Repeat Apple and Google on signed iOS for acceptance.

## Acceptance boundaries

Verify pre-connection mobile login, shared and independent issuer profiles,
Desktop-initiated server login, terminal device approval and physical device
callbacks separately. A dummy-source chooser check proves labels and local
sign-in remain available. It cannot verify owner credentials or a completed
Apple or Google login. Require a real hosted login with each configured source
for that claim. Keep provider approval, OS versions and automated versus
physical acceptance distinct. A skipped gated case is unverified.
