# Bridge authentication and pairing policy

Status: Approved target; not implemented

## Purpose

Bridge authentication establishes which account may register, discover,
pair with, resume, and proxy through a server. It is separate from:

- the short-lived six-digit pairing confirmation;
- the signed pairing/connection credential;
- direction-scoped body-transfer credentials;
- the proxied application's `Authorization` header;
- future entitlement, billing, quota, or durable server-claim services.

The first deployed identity provider is Authentik through standard OIDC.
Bridge and client contracts remain provider-neutral.

## Effective profiles

| Profile | Server registration | Frontend discovery/proxy | Pairing |
| --- | --- | --- | --- |
| `local_open` | No deployment credential; explicit development use only | Existing local/open behavior | Required |
| `static_server_token` | Operator-controlled static server token | Existing pairing credential | Required |
| `oidc` | Verified OIDC account access token | Verified OIDC account access token plus connection credential | Required or disabled |

Missing or unknown profile configuration fails startup. Pairing-disabled
operation is valid only for `oidc`.

The effective public descriptor reports profile and pairing behavior, never
secret values.

## Normalized verified identity

The bridge identity verifier returns:

```text
subject       stable issuer-scoped account identifier
issuer        normalized configured issuer
audience      verified bridge audience
expires_at    token expiration
claims        bounded verified claims needed by policy
```

The OIDC verifier must:

- discover or load the configured issuer metadata and JWKS;
- whitelist configured asymmetric signing algorithms;
- select keys by protected `kid`;
- verify signature, exact issuer, accepted audience, non-empty subject, expiry,
  and not-before/issued-at bounds with bounded clock skew;
- cache discovery/JWKS with bounded refresh and retry once after an unknown key
  to support rotation;
- fail closed on malformed tokens, unavailable required keys, wrong claims, or
  unsupported algorithms;
- return stable redacted errors without token or provider-body content.

The initial hosted access-token lifetime defaults to ten minutes. Long-lived
channels close or reauthenticate no later than token expiry. Immediate
introspection is deferred.

The server's saved account login outlives an individual access token while its
refresh grant remains authorized. Credential access and explicit status reads
renew expiring tokens, retain rotated refresh credentials, and serialize renewal
with logout. Temporary identity-provider failure retains saved credentials and
permits use of an unexpired access token. After expiry, that condition reports
temporary unavailability; rejection of the refresh grant requires sign-in.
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

## Server registration and discovery

OIDC server channel join verifies the account token and stores its normalized
identity in socket state. `register` may only register the joined identity.
The cluster-visible server record includes the subject and issuer internally;
public server records do not expose them.

OIDC app channel join and HTTP discovery verify the frontend token.
`list_servers` and `/bridge/v1/servers` return only active records with the
same normalized subject and issuer/profile identity.

This active registry is not durable ownership. Offline inventory, transfer,
unclaim, and dedicated server credentials remain later work.

## Pairing required

The existing request/confirm flow remains. In OIDC mode:

- the requesting frontend identity must match the selected server identity;
- pending pairing state and signed request handles record the normalized
  subject/profile identity;
- the issued pairing credential records subject/profile identity;
- resume and proxy require both a current account token and matching pairing
  credential.

## Pairing disabled

An authenticated frontend selects an active owned server and calls the
automatic authorization operation. The bridge:

1. verifies pairing is disabled;
2. verifies current frontend identity;
3. resolves the active server;
4. verifies subject/profile equality;
5. issues the same signed account-bound connection credential used by resume
   and proxy paths;
6. creates a legacy session only when the selected transport needs one.

No pairing request, code, attempt counter, or server-side prompt is created.

## Credential transport and storage

HTTP account tokens use `X-Crystal-Bridge-Access-Token`. Pairing/connection
tokens keep `X-Crystal-Bridge-Token`. Application `Authorization` remains
available to the local backend.

Phoenix app/server channel joins use an `access_token` field in the join
payload. URL query-token authentication is prohibited.

Clients store:

- public bridge/authentication descriptors in ordinary settings;
- access tokens only in memory when practical;
- refresh credentials in platform/server secure storage;
- pairing/connection credentials through the existing connection credential
  boundary, migrated to secure storage when the host supports it.

Account tokens and refresh credentials must not appear in connection metadata,
logs, diagnostics, exceptions, event records, URLs, or backend request headers.

## Client ownership

- Mobile owns a global bridge-account session before server connection.
- The Python bridge-auth application plugin owns terminal/server refresh
  credentials and supplies short-lived access to `BridgeClient`.
- Desktop triggers login through a directly connected local server and uses
  only in-memory short-lived access supplied by that server.
- One global mobile `Log in` action opens the Authentik-hosted source chooser;
  the hosted flow visibly offers Apple and Google.

## Errors

Stable categories distinguish:

- authentication required;
- invalid/expired account token;
- identity provider unavailable;
- account/server mismatch;
- pairing required;
- pairing disabled;
- invalid pairing/connection credential;
- server unavailable;
- unsupported authentication descriptor/profile.

Provider response bodies and credentials are never exposed as error detail.