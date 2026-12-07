# Bridge connection integration

This page describes how the mobile application integrates the shared bridge
transports: connection selection, pairing, saved-record reconstruction,
foreground recovery, and repair. The frontend SDK owns the transport
implementations and their portable contracts.

Bridge transports are created only through the frontend SDK's
`createBridgeConnectionTransport()` factory. Mobile supports:

| Selection | Mobile behavior |
| --- | --- |
| HTTP | Product default for discovery, pairing, events, and requests through bridge HTTP v1; no frontend WebSocket. |
| WebSocket | Explicit legacy development override for all bridge operations. |
| Hybrid | Explicit legacy development override: HTTP discovery/pairing/normal requests and WebSocket only for exact `GET /events`. |

The Home connection modal has no transport selector. Home → Development
Settings presents a general window with a Bridge section. Its versioned,
app-wide preference is hydrated before construction, separately persisted,
and changes only future transports. Reset preserves other settings.
There is no automatic fallback or in-flight replay.

## Global bridge account login

Mobile seeds a non-persisted default bridge choice and permits saved additional
bridge endpoints. Home's top-right account menu owns global login independently
of those endpoints. `accountProfileSettings.ts` persists its default/custom issuer
and public client ID; the main action discovers that issuer directly without
requiring bridge discovery or a server connection.

Each bridge's public authentication descriptor remains authoritative for its
own login profile. Authenticated bridge entries, the manual address form and
the current bridge's Sessions surface offer targeted login. The Connections
section header contains only New connection. Account credentials are reused
only for matching issuer/client context and compatible bridge audience/scopes;
a different profile leaves the main account unchanged.

Login opens the issuer in the system browser with Authorization Code +
PKCE (S256). On iOS, the system authentication session receives
`crystal-lattice://bridge-auth/callback`. This lets the user switch apps
without depending on a localhost listener. Android receives the same URI
through its application handler. State and verifier live only in
memory; after process death start login again. The hosted page can use an
invited local account without Apple or Google configured. Access/refresh tokens are keyed by issuer and public client
ID; refresh credentials are stored with `react-native-keychain` in iOS
Keychain/Android Keystore-backed storage rather than AsyncStorage.
Sign out clears only the selected profile's credential. Native writes/deletes
are serialized per profile and retired attempt generations cannot restore a
credential after logout. Status snapshots are scoped to the selected profile
so delayed reads from another issuer cannot replace its identity. On iOS each interactive
bridge login uses a private browser session to show the account form again.
Android asks the issuer to reauthenticate when it opens the system browser.

The iOS account modal completes native dismissal before starting the system
browser. Bridge discovery polls while its directory is visible, allowing
registrations and reconnects to appear without reopening the modal.

Bridge transports receive only an async short-lived access-token provider.
Account tokens remain separate from saved pairing/connection credentials and
application `Authorization`.

Bridge input prefers a bare-domain placeholder. The shared address helper
validates it with HTTPS as the omitted-scheme default, while explicit
HTTP(S)/WS(S) values remain supported. History retains the trimmed entered
address; transport construction derives its HTTP base or legacy endpoint.
Connectivity testing shares that normalization.

The connection wizard requests keyboard avoidance from
`CenteredModalSurface`. The keyboard wrapper uses iOS padding/Android height
behavior and contains a flex viewport; modal percentages and the wizard
scroll area are bounded by the remaining space. Native checks type into the
real field with the software keyboard and compare modal/viewport bounds.

Successful authorization stores a `BridgeConnectionRecord` with bridge URL,
public authentication profile ID, server ID/name, account-bound
pairing/connection token, and product `transportMode: 'http'`, even with a
diagnostic override. Historical modes remain readable but do not select the
production transport. The effective mode is the development override or HTTP;
saved identity, URL, token, and cache ownership remain intact.

`useSavedBridgeUrls` uses the SDK endpoint store independently of paired
connections. Successful discovery upserts the endpoint before pairing; failed
discovery does not write it. Its serialized writes wait for hydration and
preserve labels when refreshing timestamps. Removing an endpoint leaves paired
connections intact.

Reopening a saved record resolves the bridge account session and supplies its
server ID and pairing/connection token to the mode factory. Invalid token,
account mismatch, or server mismatch clears or repairs stale authorization. A
temporarily absent server keeps the record available for later repair.

When pairing is disabled, server selection invokes automatic account-bound
authorization and never opens pairing-code UI. When pairing is required, the
existing six-digit flow remains unchanged.

Foreground recovery uses the structural `BridgeConnectionTransport` lifecycle:

1. call `prepareForResume()`;
2. reconnect/validate;
3. persist a changed pairing token if one is returned;
4. open repair when the server or credential is no longer valid.

Production selectors cover Home's development entry, settings controls, saved
endpoint rows/removal, and server pairing. Component tests cover historical
record modes, independent preference fields, hydration, and endpoint persistence.
The real-bridge App integration starts from Home and crosses production
discovery/pairing, persisted reopen, and session creation. Deterministic native
checks supplement real network evidence.

## Native verification

Run `npm run test:ios-ui:accounts` from the mobile package for the global and
per-bridge sign-in flows. The [shared fixture guide](../../../../test/fixture/bridge-auth/README.md#mobile-account-profiles)
also includes the Android Detox invocation and the scope of each native test.

The focused native scenarios are `bridgeTransportMode.e2e.test.ts` and
`bridgeConnection.e2e.test.ts`. The former checks the production Home menu,
settings persistence/reset, and normal wizard; the latter starts a real
registered backend and crosses discovery, pairing, send/response, relaunch,
endpoint removal, and saved-server reopen.

Android verification uses an isolated API 35 plain AOSP ARM64 emulator.
Select your AVD with `DETOX_ANDROID_AVD`; the package's Android test scripts
perform the standard emulator preparation. Both iOS and Android scenarios
must finish successfully, including teardown, before counting native coverage.

The `IS_DETOX_E2E` variant keeps navigation/system UI stable at startup and
on window focus. `MainActivity` applies the same immersive-mode guard in
both lifecycle callbacks so Android's first-run fullscreen prompt cannot
steal focus from production controls. Ordinary builds retain their
existing immersive behavior; native UI, connection handlers, SDK adapters,
and backend routes remain the production implementations.

See the frontend SDK's
[bridge transport implementation](../../../../packages/frontend-sdk/docs/development/bridge-transport-implementation.md)
for mode-specific transport ownership. The cross-package
[bridge-connectivity frontend specification](../../../../docs/development/specifications/bridge-connectivity/frontend-behavior.md)
owns portable mode and migration behavior, while the mobile
[connection lifecycle specification](specifications/connection-lifecycle/index.md)
defines mobile lifecycle requirements.

Maintainer entry points:

- `App.tsx`
- `src/connectionInfo.ts`
- `src/bridgeConnection.ts`
- `src/bridgeAuth/mobileBridgeAuth.ts`
- bridge connection and transport-mode component tests
- focused bridge transport Detox scenarios