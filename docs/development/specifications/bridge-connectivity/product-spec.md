# Bridge connectivity product specification

## Purpose

The bridge lets a frontend reach a Crystal Lattice server that is not directly
addressable from the frontend's network. A deployment may require account
authentication, then either authorize an owned server directly or require the
existing explicit pairing flow. The bridge relays HTTP-shaped application
requests without interpreting the proxied application API.

The supported roles are:

- a local server that registers through a long-lived WebSocket control
  connection;
- a frontend that discovers and pairs with that server;
- one or more bridge nodes that coordinate discovery, pairing, sessions, and
  request routing;
- the local HTTP application behind the registered server.

## Bridge endpoints and login

A frontend starts with a bridge URL, not a server connection. The bridge
publishes a versioned, unauthenticated descriptor containing its effective
authentication and pairing policy plus public OIDC client information when
applicable.

Mobile has one configured default bridge and may save additional bridges. Its
bridge-account login is global to the application and may complete before any
server is selected. Login state is associated with the normalized public
authentication profile, so bridges sharing the same issuer and public client
may reuse one session while different profiles remain isolated.

The first authenticated deployment uses Authentik OIDC. The hosted login page
offers Apple and Google. The bridge and clients consume standard public OIDC
metadata and verified subjects rather than Authentik administration APIs.

## Server availability

A registered server has a stable `server_id`, current display metadata, and,
in authenticated mode, a verified account subject. Available servers are
discoverable through both frontend control transports.
Registration is cluster-visible, and disappearance of the active server
control connection removes the server from discovery.

Authenticated discovery returns only currently connected servers whose
registration subject matches the frontend subject. This release does not
provide an offline server inventory or durable server claim.

The default duplicate-identity policy is takeover: a new control connection for
the same `server_id` becomes active and the previous connection is told that it
was superseded. Deployments may instead reject a duplicate registration.

## Pairing policy and later access

Pairing is a deployment-level policy.

When pairing is `required`, authorization remains deliberate and
user-mediated:

1. The frontend selects an available server.
2. The bridge creates a six-digit code with a configured lifetime and attempt
   limit.
3. The code is shown only by the registered server.
4. The user enters the code in the frontend.
5. The bridge issues a signed pairing credential bound to the server and
   client identity.

The pairing credential represents durable logical authorization for its
configured lifetime. It is stateless at the bridge; active WebSocket session
identifiers are separate, ephemeral values.

A valid credential can:

- create a fresh legacy WebSocket session after reconnection; or
- validate HTTP access and current server availability without creating a
  frontend WebSocket session.

Invalid, expired, tampered, or server-mismatched credentials do not grant
access.

When authenticated pairing is `disabled`, selecting an owned server performs
the same subject/server authorization without a code and issues a signed
account-bound connection credential for the existing proxy boundary.

Pairing-disabled operation is invalid unless account authentication is enabled.
Open/local and login-disabled static-server-token profiles require pairing.
Regardless of pairing policy, current account authorization is required for
authenticated resume and proxy access; a saved connection credential cannot
bypass account expiry.

## Frontend transport modes

The frontend uses HTTP in normal product operation. Development callers may
explicitly select the retained legacy modes:

| Mode | Discovery and pairing | `GET /events` | Other proxied requests |
| --- | --- | --- | --- |
| `websocket` | Legacy WebSocket | Legacy WebSocket | Legacy WebSocket |
| `http` | HTTP v1 | HTTP v1 proxy | HTTP v1 proxy |
| `hybrid` | HTTP v1 | Legacy WebSocket | HTTP v1 proxy |

An omitted SDK mode selects HTTP. Mobile applies the HTTP default to new and
historical saved records while preserving their server identity and pairing
credentials. Home → Development Settings provides a separately persisted,
app-wide legacy override for later connection construction.

Hybrid routing is exact. Only a `GET` whose path is `/events` or starts with
`/events?` uses the legacy path. Every control operation and every other
proxied request uses HTTP.

There is no automatic fallback between HTTP and WebSocket. A failed HTTP
request might already have reached the local application, so retrying it over
WebSocket could duplicate a non-idempotent operation. Rollback is an explicit
mode change applied to later requests.

## Payload behavior

The existing WebSocket path remains text-oriented:

- small request and response bodies are carried in the Phoenix message;
- large UTF-8 bodies use ordered application-level chunks;
- callers continue to receive the existing frontend `Transport` result.

The HTTP path uses raw HTTP bytes:

- request bodies move from frontend to bridge to server without JSON framing
  or base64 conversion;
- response bodies move from server to bridge to frontend as raw bytes;
- only request metadata, response status/headers, paths, and short-lived
  transfer credentials use the server WebSocket;
- JSON and text retain the normal frontend response behavior, while non-text
  responses are exposed as binary data.

## Availability and failure behavior

Transient bridge loss may be retried by reconnecting the server control
connection or by explicitly reconnecting the frontend transport. A server
restart does not require a new pairing while the signed credential remains
valid and the server returns with the same `server_id`.

Each proxied request has one terminal result. Timeouts, byte limits, invalid
credentials, peer loss, server loss, or protocol failure cancel remaining work
and release per-request state. If an HTTP response has already started, later
failure terminates the stream rather than fabricating a second HTTP response.

## Security posture

The pairing code is short-lived and attempt-limited. Durable pairing and
transfer credentials are signed and expire. Frontend bridge authentication
uses `X-Crystal-Bridge-Token`, leaving a caller's `Authorization` header
available to the local application.

Authenticated profiles use a separate bridge account credential. HTTP carries
it in `X-Crystal-Bridge-Access-Token`; WebSocket clients carry it in the
channel join payload. The credential is never placed in the WebSocket URL,
forwarded to the local application, or persisted in ordinary connection
metadata.

OIDC access tokens are verified for allowed algorithm, signature, issuer,
audience, subject, and time bounds. The initial deployment uses a configurable
ten-minute access-token lifetime. Long-lived sockets reauthenticate or close
at expiry; user disablement therefore converges no later than the accepted
token-expiry bound.

Hop-by-hop headers, bridge credentials, host, stale content length, and stale
content encoding are not forwarded across inappropriate boundaries.
Internet-facing deployments terminate TLS before the bridge origin.

## Compatibility and rollout

The legacy `BridgeTransport` and its wire messages remain supported and are not
internally rewritten to use the HTTP path. WebSocket and hybrid are explicit
development choices. Existing unauthenticated development and static-token
profiles remain explicit compatibility modes. Authenticated behavior is a
target until BRG-018 through BRG-025 receive implementation evidence.

## Non-goals

- Choosing a route based on payload size or endpoint frequency.
- Automatic transport fallback or replay.
- Replacing the registered server's WebSocket control connection.
- Defining the application API carried through the bridge.
- Durable offline server inventory, ownership transfer, entitlement, billing,
  push delivery, or end-to-end encryption.
