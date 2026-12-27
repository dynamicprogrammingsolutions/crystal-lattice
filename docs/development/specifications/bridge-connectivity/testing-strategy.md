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
| Server registration | A real Python `BridgeClient` authenticates, rejoins and registers against the bridge |
| Frontend descriptor and policy behavior | Frontend SDK unit tests plus production transport integration |
| Account isolation | One E2E with two real subjects, two registered servers, and production discovery/proxy adapters |
| The sign-in flow as a user meets it, from a page | The local sign-in environment: the real provider, the bridge, a server of the account, and a browser on one machine, with no domain |
| The sign-in as the Web application performs it, from its own page | The same environment, driving the application's built page served statically: the suite `npm run integration:bridge:web-sign-in` (`bridge-elixir/deploy/tests/local_sign_in_suite.py`), which starts and stops everything. By hand: `local_sign_in_web_app.py` |
| The sign-in as the Electron desktop application performs it | The same environment, driving the real application: the same suite with `--shell electron` (`test/e2e/bridge.e2e.test.ts` of the desktop shell, opened by the suite). The application process owns the sign-in, its sealed store, and the loopback receiver; the sign-in page is opened by a scripted browser in place of the system one. Off the environment the test is gated: skipped, and reported as skipped |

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

## End-to-end evidence

Use the production SDK, bridge and registered server for request and response
parity, including streaming and cancellation. Exercise non-sticky routing on a
cluster. Verify TLS forwarding, no caching, compression and redaction at a real
edge. Keep physical pairing-required and pairing-disabled UX checks separate
from route tests. A skipped gated case is unverified.

- [Account login tests](../bridge-account-authentication/testing-strategy.md) include native callbacks and provider sessions.
- [Deployment acceptance](../../../../bridge-elixir/docs/development/specifications/bridge-deployment/testing-strategy.md) exercises secure edges, restarts and recovery.
- [Mobile verification](../../../../mobile/crystal-lattice-control-rn/docs/development/specifications/connection-lifecycle/technical-spec.md#accessibility-and-native-verification) covers the device lifecycle.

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
