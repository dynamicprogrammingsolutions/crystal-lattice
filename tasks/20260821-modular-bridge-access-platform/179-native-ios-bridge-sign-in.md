# Native Apple and Google bridge sign-in on iOS

Deliver native provider sign-in for Crystal Lattice Control on iOS (Option C).
The owner selected this follow-up on December 18, 2026. The current hosted
provider test uses the system browser (Option A) and remains in its own task.

## Requirements checklist

- [ ] **Native provider sign-in** — From the iOS bridge account flow, users can
  sign in with Apple through the system authorization sheet and with Google
  through Google's iOS sign-in SDK, including before selecting a server.
- [ ] **Account continuity** — For the same linked account, browser and native
  sign-in reach the same authorized servers. Preserve issuer isolation, the
  invitation and approval rules, access removal, session renewal, logout and
  account switching. Cancellation must leave the current account usable.
- [ ] **Compatibility** — Preserve the system-browser path for existing and
  self-hosted issuers, including local sign-in and deployments where the
  app's native provider registrations do not apply.

Parent Task: tasks/20260821-modular-bridge-access-platform/000-main.md

Depends On: tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md
for hosted Apple and Google behavior, the shared identity decision, and the
signed-device baseline in steps 12.5–12.6. Other release work is independent.

## Open questions

- Which issuer deployments will be eligible for native credentials, and how
  will the app establish that trust when a user supplies a custom bridge URL?
- How will a verified native response create a renewable session for the
  same human Authentik subject? The server integration and any new service
  boundary are undecided. The native client inherits the agreed linking
  policy, including Apple's private relay and existing-account protection.

## Supporting details

`mobile/crystal-lattice-control-rn/src/bridgeAuth/mobileBridgeAuth.ts` discovers
OIDC endpoints, performs PKCE and requires an access and refresh token at first
login. `ios/CrystalLatticeBrowserAuth/Sources/CrystalLatticeBrowserAuth.swift`
under that app uses `ASWebAuthenticationSession`. This remains the hosted
baseline. The bridge validates the configured issuer's token and scopes server
ownership to its stable subject. Keep upstream provider tokens and server
secrets outside the bridge's ordinary bearer contract.

Apple's native capability and signing entitlement belong to the app target.
Check the association between the primary App ID and the existing Services ID.
Google needs an iOS client for the bundle ID and a server client audience.
Its SDK can present a browser during authorization. Provider-owned screens are
part of the expected experience. Validate provider proofs and bind them to
the intended issuer and single login attempt before issuing a session.

In the pinned Authentik 2026.8.5 image, `create_token_exchange_response` in
`authentik/providers/oauth2/views/token.py` returns an access token without a
refresh token. `token/base_fed.py` can map an external JWT to a generated
service account. A successful exchange alone does not demonstrate renewable
access for the existing human identity. See the [account contract](../../docs/development/specifications/bridge-account-authentication/index.md).

## Acceptance evidence

On a signed physical iPhone, register a real Python server through the existing
hosted flow. For each native provider, sign in before selecting a server,
locate and open that server through the production mobile client and reconnect
after real token expiry. Confirm that a second account cannot see the first
account's server. Exercise cancellation, explicit logout, revocation and the
browser fallback on a separate issuer. Record outcomes without credentials,
callback parameters or personal identifiers. Keep device acceptance separate
from automated coverage of proof validation, replay and session handling.
