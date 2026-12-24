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
