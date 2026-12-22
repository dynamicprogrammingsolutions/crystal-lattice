# Bridge connectivity technical specification

## Architecture

The frontend chooses HTTP or a legacy WebSocket path. Both reach the same
registered server through its persistent control WebSocket. The HTTP path
carries body bytes on separate transfer endpoints. The server forwards the
assembled request to the local application. The [wire protocol](protocol.md)
defines the messages and HTTP routes.

See [relay internals](../../../../bridge-elixir/docs/development/architecture.md) for process supervision,
node-local state and replication, and the [Python adapter](../../../../application/python/docs/development/bridge-server-adapter.md) for
startup configuration and shutdown. [Account authentication](../bridge-account-authentication/index.md)
supplies short-lived access credentials to both sides of the connection.

## State and authority

### Effective authentication policy

One normalized policy is validated before the endpoint starts. It contains:

- profile: `local_open`, `static_server_token`, or `oidc`;
- pairing mode: `required` or `disabled`;
- public descriptor fields;
- static server-token presence without exposing its value; or
- OIDC issuer, client ID, audience, scope, supported flows, allowed algorithms,
  clock skew, and access-token lifetime expectations.

Unknown profiles, missing required values, open/static plus disabled pairing,
empty production secrets, and unsupported algorithm configuration fail
startup.

The [verifier](authentication.md#normalized-verified-identity) returns the
normalized subject, issuer, audience and expiry to the connection handlers.
Token verification is independent of provider-specific account management.

### Active server records

Registration binds the stable `server_id`, display name, computer name,
optional location and connection time to the active channel and, when required,
its verified subject and issuer. Nodes converge on one current record. The
record disappears when the channel dies. Discovery never reveals internal
ownership metadata.

By default, a duplicate `server_id` replaces the old registration and sends it
`superseded`. With the reject policy, the new registration receives
`already_registered`.

### Pairing codes

Pending codes are scoped to a server and client with an expiry and attempt
limit. Only the registered server receives the code. HTTP confirmation can
arrive on another node. Its signed opaque handle binds the server, client,
owner, expiry and unique request identity.

If the owner node is unavailable, HTTP confirmation fails and the frontend
must request a new code.

### Pairing credentials

A durable pairing credential is a stateless HMAC-signed payload containing:

- format version and credential type;
- server ID and optional client ID;
- normalized authentication profile identity and subject when authenticated;
- issued-at and expiration timestamps;
- unique credential ID.

All bridge nodes that accept the credential must share the signing secret and
salt. No bridge-side credential record is required.

### Legacy sessions

A successful legacy pairing or resume creates a fresh UUID session on the
app channel’s node. The session identifies server,
client, owning nodes, creation time, and last activity. Legacy requests update
activity; an inactivity cleanup removes expired sessions.

HTTP mode does not create a frontend bridge session. It verifies current
account authorization, the pairing/connection credential, matching
profile/subject/server ownership, and current registration for each
connection/resume or proxy operation.

### Pairing-disabled authorization

The automatic authorization path uses the same registry and signed credential
boundary as six-digit pairing. It creates no pending code.
Legacy WebSocket mode creates the normal ephemeral session after subject/server
authorization; HTTP mode returns the signed credential and validates it on
resume/proxy.

## Legacy WebSocket request path

The frontend joins `app:<client_id>`, obtains an ephemeral session, and submits
HTTP-shaped request metadata through the app channel.

For a small body, `http_request` contains the UTF-8 string body. For a large
body, the frontend sends:

1. `http_request_init`;
2. ordered `http_request_chunk` events;
3. `http_request_end`.

The app channel validates the session, resolves the active server and prepares
to receive replies before forwarding the event. Slow requests do not block
later channel messages.

The Python server forwards the assembled request to its local HTTP application.
Small text responses use `http_response`. Large text responses use
`http_response_init`, ordered `http_response_chunk`, and `http_response_end`.
The bridge republishes those events to the waiting app channel, and the SDK
reassembles the response.

The legacy path is bounded by per-app pending waiter count and request timeout.
The Python adapter enforces its configured chunked-body size while
reassembling. It remains a text-oriented compatibility protocol.

## HTTP v1 request path

### Control

The HTTP frontend:

1. checks `/bridge/v1/capabilities`;
2. reads `/bridge/v1/authentication`;
3. resolves a valid account session when required;
4. discovers owned servers through `/bridge/v1/servers`;
5. authorizes through automatic server authorization when pairing is disabled,
   pairs through request/confirmation when required, or validates a saved
   credential through the resume route.

The SDK never opens a frontend WebSocket in HTTP mode.

### Proxy transfer

For each authenticated proxy request:

1. The bridge verifies current account authorization when required, verifies
   the pairing/connection credential, checks matching subject/server
   ownership, and resolves the active server.
2. It creates a request ID, direction-scoped transfer credentials, and a
   temporary transfer coordinator.
3. It sends `http_request_v2` metadata to the server WebSocket.
4. If a body is present, the Python server attaches to the request-body
   endpoint and downloads raw chunks while forwarding them into the local HTTP
   request.
5. The Python server sends `http_response_v2_init` with status and filtered
   headers.
6. It attaches to the response-body endpoint and uploads the local response as
   raw chunks.
7. The coordinator relays those chunks to the waiting frontend HTTP response.

The server metadata frame contains no body bytes. The same flow is used for
small and large bodies.

### Transfer coordination

Transfer coordination starts before notifying the registered server. Request
download and response upload may reach different healthy nodes from each
other, the frontend request and the server channel.

Exactly one request consumer and one response uploader may attach. Transfer
credentials bind request ID, server ID, direction, and expiry. The coordinator
also checks those claims against its state.

Chunk flow is demand/acknowledgement based:

- the request consumer attaches, then the coordinator demands one frontend
  chunk;
- the next request chunk is not demanded until the consumer acknowledges the
  previous one;
- response upload is not demanded until response metadata is available and the
  frontend chunked response is ready;
- the uploader receives the next demand only after the frontend acknowledges
  the previous response chunk.

This bounds in-flight chunk data while preserving raw bytes across nodes.

### Terminal behavior

The coordinator monitors the frontend process, registered server connection, request
consumer, and response uploader. It has one overall timeout and byte counters
for each direction.

Normal completion acknowledges the final response upload and terminates the
temporary coordinator. Failure sends the frontend an HTTP error when possible,
notifies attached peers, sends `http_request_v2_cancel` when server work may
still be running, and terminates.

The Python adapter tracks each v2 request by request ID. A repeated request ID
cancels the earlier task. Explicit cancel, WebSocket disconnect, server
supersession, or shutdown cancels tracked work.

Admission enforces the active-transfer limit atomically. Saturation returns
HTTP `429` with `too_many_transfers`.

## Header and encoding boundaries

The frontend account token and bridge pairing/connection token are consumed by
the bridge and never forwarded. A caller's `Authorization` header remains an
application header.

The bridge removes request hop-by-hop headers, host, bridge control headers,
including `X-Crystal-Bridge-Access-Token`, content length, and transfer
encoding before sending metadata to the Python server. The Python adapter
additionally removes `Accept-Encoding` and requests `identity` from the local
application so viewer compression is applied once.

Local response `content-length`, `content-encoding`, transfer encoding, and
hop-by-hop headers are removed before the bridge starts its streamed frontend
response.

With `BRIDGE_SHARED_ORIGIN=true`, capabilities also advertise
`relay_policy: data-only`. The SDK omits ambient browser credentials. The
bridge strips incoming Cookie headers independently. For a proxied response,
it retains the status and streams the payload with a normalized JSON, plain
text or binary media type and restrictive browser headers. It discards upstream
cookies, redirect destinations and other response headers. Connected servers
cannot rely on document navigation or cookie sessions in this deployment.
The independent application Authorization header still crosses the relay.

## Connection recovery

The Python server obtains a current access token when required, reconnects its
control WebSocket after transient closure, rejoins, and registers the same
configured `server_id`. Takeover makes one connection the active target.
Authenticated sockets close or reauthenticate no later than account-token
expiry.

The legacy frontend monitors Phoenix heartbeats. It can validate a suspect
socket, reconnect, and create a fresh ephemeral session from the pairing
credential. HTTP mode validates the credential and server availability on
connect or after `prepareForResume`. Hybrid applies both lifecycles.

The frontend does not replay a failed request through another transport.

## Verification boundaries

- Elixir unit tests own registries, pairing state, sessions, route
  authentication, coordinator transitions, token scope, and deployment
  configuration.
- Python unit tests own local forwarding, byte streaming, filtering, task
  tracking, and cancellation.
- SDK unit tests own mode selection, exact routing, parsing, timeout, and
  no-fallback behavior.
- One real SDK-to-bridge-to-Python E2E owns cross-runtime parity.
- One HAProxy cluster E2E owns no-affinity behavior.
- One secure hosted edge owns real TLS/HTTP2 and edge configuration evidence.
- Native tests own mobile mode selection and rollback, not protocol payload
  duplication.
- The [authorization tests](testing-strategy.md) exercise account isolation
  with two subjects through production adapters.
