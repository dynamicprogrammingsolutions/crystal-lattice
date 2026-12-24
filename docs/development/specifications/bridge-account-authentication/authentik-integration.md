# Authentik integration

Authentik is the first supported hosted issuer for the public bridge client.
Browser login uses an authorization code with PKCE. The terminal can use device
authorization. Advertise the actual supported grants in the
[bridge descriptor](../bridge-connectivity/protocol.md#public-authentication-descriptor).
The issuer determines who may obtain a grant. The bridge consumes the resulting
verified subject, without using administrator APIs.

## Source chooser and access policy

The target Crystal Lattice sign-in page offers Apple and Google alongside
local sign-in. Use the Crystal Lattice logo and source labels. Enable both
sources on the identification stage shared by the login flows. A source
registration alone does not display a button. Keep each provider's callback
on the public Authentik hostname. Preserve the original client authorization
request through source login and enrollment.

The portal profile accepts email or username and password on one page,
alongside enabled social sources. Resolve a single unambiguous account across
both identifiers. Keep `akadmin` usable without email. Existing ordinary
accounts missing an email must verify one before password login completes.
All new registrations verify a mailbox. Only username invitations supply a
user-facing username. Provider binding and stable account ownership are unchanged. The separate superuser recovery flow keeps its password and
MFA stages.

The managed application requires an active user with `bridge-users` membership.
A social login cannot bypass membership. Match the source identity by its
stable identifier. In the managed portal profile the first connection may use
a verified personal Gmail address or a verified address shared by Apple on
an eligible account with a matching verified mailbox. A provider email alone never grants access. Preserve the
original Authentik subject and require additional proof for other cases.
The issuer owns this policy for every client. See the
[administered enrollment policy](../../../../bridge-admin/docs/development/specifications/administration/technical-spec.md) and
[operator setup](../../../../bridge-elixir/docs/authentik-deployment.md#social-login).
The real-provider checkpoint is tracked in [requirements](requirements.md).

For an existing source association, recheck the account and association
under lock after MFA. Switching to that verified identity ends the previous
issuer session before starting Authentik's normal source login. An unrelated
browser session cannot establish a new link. Preserve the request through
both the Apple JS challenge and the source redirect endpoint.

The managed profile returns terminal sign-in failures only to a strictly
registered callback of the originating first-party client, with its original
state. Authentication input errors remain correctable in the flow. Missing
or invalid provider state, expired attempts and untrusted destinations must
stay on the issuer. Enrollment retains its own recovery and completion pages.

## Fresh login and session confirmation

The Authentik adapter recognizes its authorization endpoint and reads the public
Brand's configured `flow_user_switch`. It enters that flow with a same-origin,
relative `next` URL carrying the original PKCE or device-verification request.
The bundled flow asks for identification, applies the existing password/source
policy and MFA validation, then signs in. It preserves the resulting shared
browser session. Other OIDC providers receive `prompt=login consent` for fresh sign-in.
A missing Authentik user-switch flow is an actionable configuration error.

For the bundled Authentik endpoint, PKCE clients leave the confirmation decision
to the provider. Other issuers retain their explicit consent prompt. Authentik
checks application access independently of the confirmation stage.

At the login stage, after credentials and applicable MFA, the authentication
policy records a short-lived marker in the browser's server-side session for
an S256 code request. The authorization policy consumes it once. Skipping the
question requires a new successful login event for the same user within 60
seconds and the same client, redirect URI, state, challenge and scopes. A
missing or mismatched marker, explicit consent request or policy failure keeps
approval mandatory. The optional Apple and Google template attaches the same
policy to source login and enrollment. Background refresh never enters this flow.

The `always_require` stage asks **Continue as [account name]?** for an existing
session. **Not you?** starts fresh authentication with the original PKCE
request. Terminal device grants always require explicit device approval. For
Crystal Bridge's standard `openid`, `email`, `profile` and `offline_access`
scopes the flow clears only the presentation list, preserving actual scopes,
claims and refresh grants. Additional scopes retain the provider's normal UI.

## Grant lifetime

The managed access token defaults to ten minutes. Removing membership or
suspending the account must prevent renewal. Existing access is bounded by
[protocol expiry enforcement](../bridge-connectivity/authentication.md#normalized-verified-identity).
This lifetime is independent of the refresh grant and invitation expiry.
