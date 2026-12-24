# Bridge account authentication requirements

## Client sessions

The December 14, 2026 owner review covers the updated Desktop and iOS
experience. Automated tests, Android hardware, the separate terminal-only
check and real hosted providers have distinct acceptance boundaries.

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-019 | Mobile has a configured default bridge, permits additional bridges, and owns global bridge-account login/status/logout before server selection. The Authentik-hosted chooser offers Apple and Google, account sessions are keyed by normalized authentication profile, and refresh credentials use platform secure storage rather than ordinary connection records. | In progress | iOS and Android Detox, real Authentik iOS XCTest, physical iPhone acceptance | Documented | Configurable Home account and public client, pinnable Log in and New session on cards and Sessions, standard recovery banner, and profile-keyed secure credentials. iOS XCTest and Detox cover disconnected Sessions login and independent layouts across relaunches. Native checks cover global and bridge-specific browser routing, two bridges sharing an account, and a separate issuer whose server remains accessible after global sign-out. Android automation covers the browser handoff. The owner accepted the updated iOS UX on December 14, 2026. Physical Android and real Apple/Google acceptance remain open. |
| BRG-023 | A server configured with its bridge URL discovers public OIDC settings, supports browser and headless login, securely stores/refreshes its credential, and authenticates `BridgeClient`. Desktop can trigger that local-server login without persisting the server refresh token. | In progress | Automated components, native E2E and Desktop owner acceptance | Documented | `bridge-auth-app` device flow, CLI/global application actions, private atomic credentials, process-local token registry, authenticated `BridgeClient`, and plugin/Python tests. Real Authentik/CLI, iOS Detox and packaged macOS XCTest verify actual access expiry, bridge/provider outage, refreshed registration, persisted rotation and server restart; production SDK discovery/proxy succeeds. Desktop now starts application-scoped PKCE from Sessions and the server login banner. A live public-API and Chromium test verifies notification resolution and proxy recovery. Packaged macOS XCTest completed both real UI entry points in Safari, including automated fixture sign-in and proxy recovery. The owner accepted the baseline. Fresh-login/recovery refinements add private profile history, direct return after fresh sign-in, explicit approval for existing browser sessions and terminal devices, and prompt account re-registration; the real browser/CLI two-user test passes. The owner accepted the Desktop and iOS refinements on December 14, 2026. The separate terminal-only check remains open. |

## Managed issuer

BRG-024A owns the provider behavior of the original BRG-024. Its infrastructure
and operational evidence belong to [BRG-024B](../../../../bridge-elixir/docs/development/specifications/bridge-deployment/requirements.md#identity-deployment).
Portal invitations and approvals have [separate requirements](../../../../bridge-admin/docs/development/specifications/administration/requirements.md).

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-024A | Authentik issues bridge grants for eligible active members, supports the invitation and group policy, offers Apple and Google, and enforces a configurable ten-minute default access lifetime without an additional Crystal account or grant service. | In progress | Automated baseline, signed iOS login pending | Documented | Successful blueprint application, provider and application inspection, group policy, invitation flow, discovery/JWKS inspection and real device-authorization initiation. Crystal Lattice branding and fresh-account flow verified on the hosted issuer. The social template and disposable chooser test cover both labels and local sign-in with dummy registrations. Both hosted providers were activated on December 19. Local simulated upstream callbacks verified the same subject and real issuer grants for both providers. Portal removal and issuer deactivation each denied renewal and new access. Both original tokens received HTTP 401 after real expiry plus skew. Signed iOS acceptance remains open. |

See [account checks](testing-strategy.md) for the browser, CLI and native
boundaries. Sign-in success alone does not establish [connection authorization](../bridge-connectivity/requirements.md).
