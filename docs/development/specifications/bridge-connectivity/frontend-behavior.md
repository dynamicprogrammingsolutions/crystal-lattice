# Bridge frontend behavior

## Shared transport interface

Frontend bridge implementations satisfy one structural connection interface:

- `connect()` and `disconnect()`;
- `prepareForResume()`;
- pairing/server identity accessors;
- `isPaired()`;
- discovery, pairing request, and code submission;
- the normal `Transport.request()` contract.

The factory accepts `websocket`, `http`, or `hybrid`. Omission selects `http`.
HTTP is the product default. Explicit WebSocket and hybrid constructors remain
available for development diagnostics, with their established behavior intact.

## Authentication discovery and account sessions

Before authenticated discovery, a frontend reads the bridge's public
authentication descriptor. The descriptor determines:

- authentication profile and normalized profile identity;
- public OIDC issuer, client ID, audience, scopes, and supported flows;
- pairing required/disabled;
- whether login is required before discovery.

A host supplies a compatible [account session](../bridge-account-authentication/technical-spec.md#profile-selection)
when required. The transport injects its current access token only at the
[bridge credential boundary](authentication.md#credential-transport). The
connection wizard and repair UI use [frontend lifecycle rules](../frontend-connection-lifecycle/frontend-behavior.md#bridge).

## WebSocket mode

WebSocket mode constructs the established `BridgeTransport` without adding
HTTP branches to it. It:

- opens and joins a Phoenix app channel;
- pairs or resumes to obtain an ephemeral session;
- validates liveness through Phoenix heartbeat;
- sends small UTF-8 bodies in one event;
- sends large UTF-8 bodies through ordered chunks;
- reconstructs chunked text responses;
- rejects in-flight work when the socket becomes unusable.

Timeout of a normal non-poll request can make the socket suspect and trigger
reconnection. Event-poll timeout does not alone destroy an otherwise
heartbeat-healthy socket.

## HTTP mode

HTTP mode:

- accepts bare domains, defaulting to HTTPS without implicit plaintext retry;
- derives `http` from `ws` and `https` from `wss`;
- removes a trailing `/ws` or `/ws/websocket` path;
- accepts an explicit HTTP base when public origins differ;
- checks capability version 1 during connect;
- reads the public authentication descriptor and requires a valid auth session
  before protected discovery/control use;
- validates a saved pairing credential when one is present;
- uses HTTP for discovery, pairing, resume, events, and every proxied request;
- never opens a frontend WebSocket.

`disconnect()` aborts active fetches. `prepareForResume()` requires pairing
validation before the next request/connection use.

Request timeout selection uses the same transport timeout policy inputs as the
other frontend transports.

## Hybrid mode

Hybrid owns one HTTP transport and lazily creates one unchanged legacy
WebSocket transport from the same server ID and pairing credential.

HTTP owns authentication discovery, server discovery, pairing, resume
validation, and normal requests. The
legacy transport is used only when:

```text
method == GET
and (path == /events or path starts with /events?)
```

When an already-paired hybrid transport connects, it validates HTTP access and
connects/resumes the legacy event transport. After a new HTTP pairing, it
rebuilds the legacy transport from the newly issued credential.

Both child transports disconnect or prepare for resume together.

## Response contract

HTTP JSON responses are parsed as JSON. Text, XML, JavaScript, and form
responses are returned as text. Other content types are returned as an
`ArrayBuffer`.

An HTTP error is raised with status, method, path, and an available server
error detail. A transport/network error is not replayed through the other
transport family.

## Persistence and migration

A saved bridge connection contains:

- configured bridge URL, including existing WebSocket-shaped URLs;
- server ID and display name;
- pairing credential, or `null` when repair is required;
- public authentication-profile identity and a secure account-credential
  reference when authentication is enabled;
- optional transport mode.

Refresh/access credentials are not serialized into the ordinary connection
record. Pairing/connection credentials remain in the existing shape until host
secure-storage migration is delivered, but cannot be reused under another
account/profile.

The mode remains readable for storage/downgrade compatibility. Mobile uses
HTTP for every saved record unless an app-wide development override is active,
including records with historical WebSocket/hybrid modes. Server identity,
pairing credentials, URLs, and cache ownership are retained. New mobile records
persist HTTP even during a diagnostic override.

Changing modes retains the same server ID and pairing credential. A mode
change affects a newly constructed transport and does not retry an in-flight
request.

## Saved connection and resume

Resolve the profile, then validate the saved server ID and connection
credential. Report invalid credentials, unavailable servers and identity
mismatches distinctly. A profile or account change prevents silent reuse.
A repair must validate the current account and reauthorize or pair according
to the descriptor. Only the authoritative host operation may clear a saved
credential. See [repair ownership](../frontend-connection-lifecycle/technical-spec.md)
and [mobile behavior](../frontend-connection-lifecycle/mobile-ux.md#bridge-reconnect-and-repair).

On foreground recovery, call `prepareForResume()` through the structural
bridge interface. An explicit development override applies to later transport
construction. No transport performs automatic fallback or request replay.
