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

Mobile owns account sessions outside server connections. The global account
has a default, user-configurable OIDC issuer and public client ID in app
settings and can log in without selecting a bridge. A stable top-right Home
account menu owns login/status/switch/logout. Bridge descriptors independently
select bridge login profiles; account state is keyed by issuer/client and
reuse requires compatible audience/scopes. Connecting to a bridge on another
profile does not replace the global account identity.

Authentication-enabled bridge entries expose targeted login. On mobile,
**Log in** and **New session** use the saved connection card and Sessions
header action bars. Both are pinned by default. The overflow menus retain
available actions when unpinned. Card preferences are shared across cards,
while Sessions pins are per connection. A saved empty layout remains empty.
The selected bridge's login stays enabled in Sessions when the backend is
disconnected. The Connections section header has no account login/logout
controls. Client-owned standard recovery banners remain usable
before backend access and dispatch their own login follow-up. Discovery
refreshes while the bridge directory is open.

The first mobile action is one global `Log in` action opening the
Authentik-hosted provider chooser. The hosted chooser offers Apple and Google.
Refresh credentials use platform secure storage; access tokens stay in memory
when practical and are injected into transports through an auth-session
provider.

Desktop starts login from the connected server's pinned Sessions header action
or its application notification. Both open the Mac's browser after binding the
local receiver. Desktop forwards the callback to the originating server, which
performs the code exchange and stores the refresh credential. Terminal/server login is owned by the server bridge-auth application
plugin.

Fresh bridge sign-in asks for another account after explicit logout or switching,
even with an active issuer browser session. Recovery after grant loss retains
its profile history and may use that browser session without credentials. Every interactive login displays **Sign in as <account name>?** in Authentik and
requires browser approval before completing the callback, including login as the
same account. The phone and Desktop do not add a second confirmation afterward.
Closing the browser before approval keeps the old account context. iOS shares
its system browser session and may separately present the OS domain-consent prompt.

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

Saved bridge endpoints are independent entries with a URL, optional label, and
last-use timestamp. They contain no pairing credential or transport preference.
Removing an endpoint does not delete paired server connections.

Changing modes retains the same server ID and pairing credential. A mode
change affects a newly constructed transport and does not retry an in-flight
request.

## Mobile lifecycle

The Home connection modal shows the configured default bridge and saved bridge
endpoints first and offers Add New Bridge. Selecting an endpoint reads its
public descriptor. If login is required and no current account session exists,
the wizard offers global login before protected server discovery. Successful
descriptor discovery saves the endpoint before login/pairing, including an
empty server list. Failed descriptor discovery does not save it. Normal setup
contains no transport selector.
The address placeholder uses the bare-domain form. Explicit HTTP(S)/WS(S)
addresses remain supported; legacy diagnostics derive the corresponding
WebSocket endpoint when needed. Existing configured WebSocket endpoints
remain intact. Setup uses a keyboard-adjusted viewport on both mobile
platforms so the input and actions remain reachable.

Home → Development Settings opens a general settings window whose Bridge
section offers the HTTP product default and explicit legacy WebSocket/hybrid
diagnostics. The override is separately persisted and app-wide. Changing or
resetting it affects later transport construction, preserves other settings,
and leaves an open transport and its requests untouched. Bridge construction
waits for preference hydration.

Reopening a saved bridge record:

1. constructs HTTP unless an explicit development override is active;
2. resolves the current bridge authentication profile/account session;
3. validates/resumes with the saved server ID and pairing credential;
4. enters a repair flow if the credential is invalid, the server is absent, or
   the expected server mismatches;
5. clears an invalid or mismatched credential before automatic authorization
   or re-pairing.

When authenticated pairing is disabled, selecting an owned server performs
automatic authorization and skips pairing-code UI. When pairing is required,
the established six-digit UI remains. A saved record whose authentication
profile or account changes cannot silently reuse the previous connection
credential.

On foreground recovery, the host calls `prepareForResume()` and reconnects
through the structural bridge interface rather than checking for one concrete
transport class.

## Rollout rule

Existing legacy implementations remain development controls and never provide
automatic fallback. Authenticated mobile/desktop behavior remains target-only
until BRG-018 through BRG-025 receive implementation and human evidence.
