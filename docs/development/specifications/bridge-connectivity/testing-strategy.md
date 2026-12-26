# Bridge connectivity testing strategy

## Purpose

This strategy records the decisive boundaries for transport and authenticated
bridge behavior. Focused package tests remain documented with their owning
packages.

## Test layers

| Boundary | Decisive evidence |
| --- | --- |
| Effective policy and verifier | Elixir unit tests using generated signing keys and deterministic discovery/JWKS fixtures |
| HTTP and WebSocket authorization parity | Real route/channel tests crossing join/header parsing, registry, pairing policy, resume, and proxy authorization |
| Server login and registration | Python application-plugin/credential tests plus a real Python `BridgeClient` against the bridge |
| Frontend descriptor and policy behavior | Frontend SDK unit tests plus production transport integration |
| Account isolation | One E2E with two real subjects, two registered servers, and production discovery/proxy adapters |
| Authentik compatibility | Real local Authentik login, refresh, issuer/JWKS, invitations/groups, Apple/Google fixture or real-provider checkpoints |
| The sign-in flow as a user meets it, from a page | The local sign-in environment: the real provider, the bridge, a server of the account, and a browser on one machine, with no domain |
| The sign-in as the Web application performs it, from its own page | The same environment, driving the application's built page served statically: the suite `npm run integration:bridge:web-sign-in` (`bridge-elixir/deploy/tests/local_sign_in_suite.py`), which starts and stops everything. By hand: `local_sign_in_web_app.py` |
| The sign-in as the Electron desktop application performs it | The same environment, driving the real application: the same suite with `--shell electron` (`test/e2e/bridge.e2e.test.ts` of the desktop shell, opened by the suite). The application process owns the sign-in, its sealed store, and the loopback receiver; the sign-in page is opened by a scripted browser in place of the system one. Off the environment the test is gated: skipped, and reported as skipped |
| Native UX | Production mobile/desktop components and native browser adapters; physical iOS/Android for hosted acceptance |
| Edge/deployment | Actual HTTPS/WSS traffic, public descriptor, no-cache/header forwarding, restart, backup/restore, and log inspection |

## Security cases

Verifier coverage includes:

- supported valid token;
- malformed compact token;
- algorithm not on the allowlist;
- unknown and rotated `kid`;
- bad signature;
- wrong issuer;
- missing/wrong audience;
- missing/empty subject;
- expired and not-yet-valid token;
- bounded clock skew;
- unavailable discovery/JWKS;
- provider response and token redaction.

Authorization coverage includes:

- unauthenticated registration/discovery/proxy rejection;
- server and frontend same subject;
- cross-subject registration/discovery/pair/resume/proxy rejection;
- pairing-required code flow;
- pairing-disabled automatic authorization without code creation;
- unsafe profile startup rejection;
- account expiry closing or rejecting long-lived access;
- account token never becoming backend `Authorization`.

## Compatibility matrix

Every implementation change retains:

- `local_open` plus pairing required;
- `static_server_token` plus pairing required;
- `oidc` plus pairing required;
- `oidc` plus pairing disabled;
- HTTP product mode;
- explicit WebSocket and hybrid diagnostics;
- direct HTTP and Bonjour application connections;
- existing valid saved pairing behavior where profile identity remains
  compatible.

## Prepared remote-host acceptance

Prepared remote-host deployment has separate coverage:
`bridge-elixir/deploy/tests/test_remote_compose.py` exercises real Git/rsync and
local filesystem state through an SSH-command adapter, with recorded Docker
and HTTP boundaries. It proves source/private-state separation, ownership
checks and no replacement after a failed build. It also checks that the bridge
sync preserves watched files, the Authentik target backs up the two managed
files once, and unsafe targets, missing mounts, unrecognized edits, worker
failures and issuer mismatches fail the operation. For a real Compose upgrade,
start with the previous sign-in files, run the Authentik command twice, verify
the worker's applied hashes and one backup, compare all container IDs and
start times, then complete a browser login. A local SSH adapter leaves the
network SSH boundary untested.
The `integration:bridge:remote-auth` command uses a deployed public issuer and
bridge, real browser/terminal login and production SDK proxying, including a
reviewed project-only restart script. It removes only its disposable account/
invitation fixtures and does not provision infrastructure or reboot the host.
The real remote deployment and this hosted run have passed together. Native
OS callback/desktop/device UI acceptance remains separate; the test does not
claim those boundaries.

## Single-host AWS acceptance

The single-host deployment uses `integration:bridge:aws:single-host` to
provision fresh runtime/build resources and run the same real Authentik browser,
terminal device login, saved-credential CLI registration and production SDK
account-isolation checks used for hosted acceptance. All auth/client traffic
uses the generated public endpoints. A whole-instance reboot exercises both
identity persistence and relay reconnection together.

Capacity evidence records the actual one-instance topology, available host
memory, container cgroup memory peaks and zero kernel OOM kills before and
after reboot on the selected 2 GiB instance. A 2 MiB public API upload and
concurrent downloads exercise the new reverse proxy beyond its ordinary small
request path. These checkpoints are not a continuous aggregate-memory profile
or a load/capacity guarantee for larger installations. Other instance sizes
remain selectable; untested smaller sizes are not qualified by this run.

The fixture checks test-owned stack/runtime/build cleanup even when setup
fails. Existing two-host entry points keep their original defaults and can be
run with the original gated command. Native browser callback delivery and
physical device UX retain their separate manual checkpoints.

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

Both AWS identity source archives must contain the account-switch blueprint and
all logo variants. The local recording-AWS lifecycle test checks the actual
uploaded archive members. Compose consumers and the real browser fixture verify
that the blueprint and mounted media operate on the pinned Authentik version.

## Local sign-in environment

The local sign-in environment is the decisive evidence for the sign-in flow of
any client that has a page, on one machine and with no domain: the real
provider with its login page, the bridge in sign-in mode, a server of the
account, and a browser. Everything is on `localhost` with a port, and every
address is a setting. It proves, with the real issuer, the real signing keys,
and the real token lifetimes:

- the return from the provider to the client's address, with the code and the
  unchanged state;
- the exchange of the code with the PKCE verifier, from the page, across
  origins;
- the bridge accepting the access token and listing the servers of the account,
  and no other;
- a server of the account registering through the application plugin's device
  login, which a headless browser approves;
- a request from the page to that server, through the bridge, and its answer.

Driven with the Web application's own page, it proves the application's code
the same way: the page signs in, the provider returns to it, the page
finishes the sign-in and keeps the credential, lists the account's servers,
connects to one through the bridge, reads that server's sessions, and is
still signed in after a reload, and creates a session through the bridge: a
write, with the `Idempotency-Key` header the SDK sends, which the bridge's
preflight admits since 2026-12-24.

It does not stand in for a deployment. TLS, the edge, hosted providers, and
device UX keep their own layers above. The bridge runs on the host in it,
because it fetches the provider's settings at the issuer's address and inside a
container `localhost` is the container itself. The commands, the addresses, and
what to know when running it are with the bridge:
[Local sign-in environment](../../../../bridge-elixir/docs/development/testing.md#local-sign-in-environment).

## Manual checkpoints

Automation does not replace:

- Apple and Google login through the selected hosted Authentik flow;
- global mobile login before server selection;
- desktop-triggered login making the local server authenticated;
- physical-device pairing-required and pairing-disabled UX;
- provider-owner credential setup;
- hosted deployment, relay-visibility, revocation-bound, and invitation
  acceptance.

Skipped gated tests are reported as not run unless their gate is explicitly
enabled and the scenario is collected successfully.

The disposable bridge-auth fixture's `check-browser-login` exercises the
notification and action APIs with a real Authentik account and Chromium
loopback redirect. It checks notification revisions, resolution and proxy use.
The packaged macOS XCTest covers both Sessions and notification entry points
through the native receiver. Its GUI runner requires an unlocked Mac console.
[Fixture commands](../../../../test/fixture/bridge-auth/README.md)
