# Account session and credential ownership

## Browser portal

The [account portal](../../../../bridge-admin/docs/development/specifications/administration/technical-spec.md)
uses its own confidential client and server-side session. Portal access,
operator status and eligibility for a bridge grant are distinct. Redirecting
the issuer root leaves native client discovery, subject mapping, provider
callbacks, code exchange and renewal unchanged.

## Profile selection

Use the global public issuer and client settings for the independent mobile
account. For a bridge session, resolve its [descriptor](../bridge-connectivity/protocol.md#public-authentication-descriptor)
first. Reuse an account session only for the same normalized issuer and public
client, with compatible audience and scopes. A different profile requires a
separate secure-store entry. Refresh credentials stay with the host that owns
the grant. The SDK's session provider supplies current access tokens on demand.
A change of account invalidates reuse of the previous account's connection
credential. The [transport](../bridge-connectivity/frontend-behavior.md) owns
how it is presented and validated.

After an authenticated pairing or accepted resume, mobile records the OIDC
subject alongside the issuer/client profile. These fields only suppress
requests. The bridge verifies every grant. For an older connection without
an owner, let the bridge decide and remember a rejected account for that
connection until the account changes. Foreground reads share an in-flight
HTTP resume. Background status reads use the same profile and pairing.
A mismatch leaves both credentials intact. Disconnect an active transport
when its account signs out or changes, including an established socket.

## Credential boundaries

Clients separate public settings and credentials as follows.

- public bridge/authentication descriptors in ordinary settings;
- access tokens only in memory when practical;
- refresh credentials in platform/server secure storage;
- pairing/connection credentials through the existing connection credential
  boundary, migrated to secure storage when the host supports it.

Account tokens and refresh credentials must not appear in connection metadata,
logs, diagnostics, exceptions, event records, URLs, or backend request headers.

## Client responsibilities

- Mobile owns a global bridge-account session before server connection.
- The Python bridge-auth application plugin owns terminal/server refresh
  credentials and supplies short-lived access to `BridgeClient`.
- Desktop starts bridge login from Sessions or a connection-owned application
  notification. Desktop binds a loopback listener before opening the system
  browser and forwards the callback to the same server and attempt. The
  server validates the redirect,
  state, expiry and single use, exchanges the code with its PKCE verifier and
  persists the grant. Desktop receives the completion status. The server updates
  the active banner during login and resolves it after success.

## Login attempts

The server's private credential store and each mobile issuer/client profile
retain token-free successful-login history across a rejected or missing grant.
Explicit logout clears that history. First login and login after explicit
logout require fresh identification. Ordinary recovery attempts refresh first,
then allow the existing browser session. For older grants, locally stored issuer
and subject claims establish the prior identity. A failed or canceled fresh
attempt does not create successful-login history.

The applications complete login after the provider-authorized callback without
adding another account-change prompt.
The phone rechecks its profile generation before persistence. A late callback
cannot restore a logged-out or replaced account. The server socket rejoins with
a changed credential so discovery belongs to the accepted account.

The [issuer integration](authentik-integration.md) distinguishes fresh login
from reuse of an existing browser session. Keep the provider's interaction
separate from token refresh and from local connection repair.

For authorization-code login, accept exactly one matching state, the expected
callback and a single code or error. Check the issuer when supplied. A valid
error completes that attempt without exchanging a code or replacing a saved
grant. Keep provider descriptions out of the UI and logs. Desktop reports the
terminal status through its existing foreground action. Mobile displays a
retry banner for a denial. The portal consumes its own login cookie and returns
to the public home page on failure. Terminal device authorization retains its
polling and approval contract.

## Server renewal and recovery

The server's saved account login outlives an individual access token while its
refresh grant remains authorized. Credential access and explicit status reads
renew expiring tokens, retain rotated refresh credentials, and serialize renewal
with logout. Temporary identity-provider failure retains saved credentials and
permits use of an unexpired access token. After expiry, that condition reports
temporary unavailability. Rejection of the refresh grant requires sign-in.
The Python server owns device grant polling through browser approval,
credential persistence, and re-registration. Status reads only observe a
pending attempt. Its display offers a manual code when the provider supplies
a verification URI without a complete login link.

A registered, idle Python server renews before expiry. Processes sharing the
credential path serialize rotation and persist the retry deadline or definitive
denial with the grant. After channel expiry, the server rejoins with the
renewed credential. Temporary issuer or bridge failure uses exponential backoff
with jitter capped at 60 seconds. Once the grant is denied, both status reads
and reconnection wait for a new local login without issuing another token
request or an anonymous OIDC join. A new CLI login wakes the running server.
A bridge rejection of supplied access permits one forced renewal before
backing off and reporting an issuer/client/audience diagnostic.

For desktop and terminal integration see the
[bridge-auth plugin](../../../../plugins/bridge-auth-app/README.md) and the
[registered-server adapter](../../../../application/python/docs/development/bridge-server-adapter.md).
The [protocol error categories](../bridge-connectivity/authentication.md#errors)
distinguish a missing grant, an unavailable provider and a mismatched account.
