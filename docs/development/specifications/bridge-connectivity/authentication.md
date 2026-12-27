# Protocol authentication and authorization

## Purpose

Bridge authentication establishes which account may register, discover,
pair with, resume, and proxy through a server. It is separate from:

- the short-lived six-digit pairing confirmation;
- the signed pairing/connection credential;
- direction-scoped body-transfer credentials;
- the proxied application's `Authorization` header;
- future entitlement, billing, quota, or durable server-claim services.

The [public authentication descriptor](protocol.md#public-authentication-descriptor)
allows the transport to select a compatible [account session](../bridge-account-authentication/index.md).
This page defines what the bridge accepts and enforces for a connection.
Acquiring and refreshing the account grant belongs to the account session.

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

Long-lived channels close or reauthenticate no later than token expiry.
The bridge validates signed tokens locally. Immediate introspection is deferred.
The [managed issuer lifetime](../bridge-account-authentication/authentik-integration.md#grant-lifetime)
bounds revocation for hosted accounts.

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

## Credential transport

HTTP account tokens use `X-Crystal-Bridge-Access-Token`. Pairing/connection
tokens keep `X-Crystal-Bridge-Token`. Application `Authorization` remains
available to the local backend.

Phoenix app/server channel joins use an `access_token` field in the join
payload. URL query-token authentication is prohibited.

Account tokens and refresh credentials must not appear in connection metadata,
logs, diagnostics, exceptions, event records, URLs, or backend request headers.

A static page has no secure storage. The Web UI keeps the account's tokens and
refresh credentials in the browser's local storage under keys of its own,
signs in again only through the provider, and ships a content security policy
that admits scripts from its own origin only. Access tokens live ten minutes
and refresh credentials rotate. This is inherent to the delivery and is
acknowledged; it is not a claim of secure storage.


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
