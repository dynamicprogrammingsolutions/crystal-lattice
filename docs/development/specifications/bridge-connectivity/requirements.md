# Bridge connectivity requirements

Status values describe the complete requirement. Partial evidence is recorded
without promoting an incompletely covered requirement to verified.

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-001 | While a server is registered through its bridge control connection, the bridge maintains one cluster-visible server record keyed by its stable `server_id` and containing supported display metadata. Every bridge node exposes that record through supported discovery interfaces, the record is removed when registration ends, and health retains the established status, node, cluster-size, active-server, and active-session fields. | Implemented | Automated | Documented | Registry, takeover, process-down, WebSocket discovery, HTTP discovery, health, and two-node Docker integration tests. |
| BRG-002 | A frontend can pair with an available server by completing the time-bounded code-verification flow and receiving a signed pairing credential bound to server and client identity. While valid and the server is available, the frontend can re-establish or validate access without another code through either supported control transport. Invalid, expired, tampered, or server-mismatched credentials do not grant access. | Implemented | Automated | Documented | Pairing manager attempts/expiry, signed-token tampering/expiry, legacy and HTTP resume mismatch/invalid/unavailable-server routes, owner-node validation, Docker legacy/HTTP pairing, and SDK E2E tests. |
| BRG-003 | Explicit legacy development WebSocket mode preserves the established Phoenix app/server channel contract, creates ephemeral sessions from valid pairings, supports concurrent small and chunked UTF-8 proxy requests/responses, and enforces legacy timeout/pending limits. | Implemented | Automated | Documented | Unchanged `BridgeTransport`, Elixir/Python regression suites, SDK tests, and local real legacy E2E. |
| BRG-004 | HTTP is the normal frontend product mode and omitted SDK mode selects HTTP. Explicit legacy WebSocket/hybrid constructors remain available for development. HTTP discovery, pairing, validation, event polling, and proxying require no frontend WebSocket or automatic fallback. | Implemented | Automated | Documented | Factory/HTTP/no-fallback tests, historical-record App tests, Docker SDK 5/5, cluster App integration, and iOS/Android settings and real-bridge Detox. |
| BRG-005 | Explicit legacy hybrid mode routes only exact `GET /events` and `GET /events?...` requests through the legacy WebSocket transport; all control and other application requests use HTTP, and no HTTP failure is automatically replayed over WebSocket. | Implemented | Automated | Documented | SDK matcher/routing/no-fallback tests and real hybrid E2E with production adapters. |
| BRG-006 | HTTP bridge protocol v1 provides capability negotiation, discovery, pairing request/confirmation, pairing validation, authenticated opaque-path proxying, and direction-scoped request-download/response-upload routes while server request/response metadata and cancellation remain versioned WebSocket control events. | Implemented | Automated | Documented | Elixir router/token tests, Python v2 metadata tests, SDK HTTP tests, and local/hosted E2E. |
| BRG-007 | Requests selected for HTTP move request and response bodies as backpressured raw bytes without JSON text framing or base64 conversion. JSON/text preserve the frontend transport result contract and non-text responses remain binary. | Implemented | Automated | Documented | Coordinator/router byte tests, Python raw-stream tests, SDK binary/parsing tests, multi-megabyte JSON and binary E2E, and cross-node raw transfer E2E. |
| BRG-008 | Pairing, frontend proxy, and body-transfer credentials are signed, expire, and are scoped to their intended identity and boundary. Bridge credentials and hop-by-hop/stale framing headers are not forwarded to the local application or viewer, while application `Authorization` remains available. | Implemented | Automated | Documented | Pairing/transfer token tampering, expiry, direction, request/server mismatch, duplicate attachment/replay, HTTP resume errors, Python header filtering, and CloudFront forwarding validation. |
| BRG-009 | HTTP transfers apply atomic active-transfer admission, bounded request and response bytes, one consumer/uploader per direction, backpressure, timeout, cancellation, and deterministic cleanup after normal completion or any frontend/server/consumer/uploader failure. | Implemented | Automated | Documented | Supervisor saturation, request/response limits, invalid/duplicate attachment, timeout, all four monitored peer-loss cases, coordinator removal, Python phase cancellation/task-map cleanup, and real cluster/SDK E2E. |
| BRG-010 | HTTP pairing and each transfer leg can reach different healthy bridge nodes behind a non-sticky load balancer; cluster routing preserves identity, order, and completion without JSON/base64 body conversion. | Implemented | Automated | Documented | Two-node HAProxy test confirms pairing plus a 1.2 MB request and 900 KB response whose proxy/download/upload legs span both nodes. |
| BRG-011 | The subsystem converges after connection loss: dead registrations disappear, duplicate server identities follow the configured takeover/reject policy, superseded Python clients stop, valid pairings can resume with fresh legacy sessions or HTTP validation, and bridge restart does not require re-pairing when identity and signing configuration remain stable. | Implemented | Automated | Documented | Takeover/down tests, superseded Python test, heartbeat/reconnect SDK tests, app resume tests, and self-managed bridge restart E2E. |
| BRG-012 | Viewer responses support negotiated gzip at the Phoenix origin, secure supported edges retain HTTP/2 and may supply Brotli, bridge control/proxy/transfer traffic is not cached, and required methods, query strings, WebSocket headers, and bridge/application authentication headers cross the edge. | Implemented | Automated configuration and gzip; hosted HTTP/2 manually confirmed | Documented | Deployment configuration tests, gzip E2E, CloudFormation validation, and live CloudFront HTTP/2/configuration inspection. |
| BRG-013 | Mobile uses HTTP for new and historical saved bridge records unless an app-wide development override is active. IDs, URLs, server identity, pairing credentials, and cache ownership remain intact; new records persist HTTP independently of diagnostics. Foreground recovery uses the active transport, and preference changes affect later construction without replay/replacement. | Implemented | Automated; foreground adapter inspected | Documented | Historical mode matrix, retained repair/in-flight request tests, cluster App integration, Docker restart/resume, and iOS/Android native pairing/relaunch/saved reopen. |
| BRG-014 | The HTTP product default retains explicit legacy diagnosis and rollback. A mode change affects subsequent construction without replaying in-flight requests. | Mobile implemented; desktop deferred | Human review pending | Documented | SDK/component, real bridge/cluster/restart, and iOS/Android native checks pass. Review builds and walkthrough are available; human confirmation remains open. Physical-network and bounded-soak checks have not been rerun. |
| BRG-018 | Every bridge exposes a versioned unauthenticated authentication descriptor containing its effective public profile, OIDC client metadata and supported flows when applicable, and pairing policy without exposing credentials or private provider configuration. Invalid or unsafe profile combinations fail startup. | Implemented | Automated | Documented | Access-policy/parser tests, HTTP descriptor/capability tests, WebSocket capability response, and startup policy validation. |
| BRG-020 | Authenticated server registration binds the active server record to a verified issuer-scoped account subject, and HTTP/WebSocket discovery returns only currently connected servers owned by the authenticated frontend subject without exposing internal ownership metadata. | Implemented | Automated | Documented | OIDC verifier, authenticated channel/HTTP two-subject tests, registry filters, public-record projection, and real OIDC → Elixir → Python → SDK production-adapter E2E. |
| BRG-021 | Authenticated deployments support pairing `required` or `disabled`. Required preserves the six-digit flow; disabled creates no code and automatically issues an account-bound connection credential after owned-server selection. Pairing-disabled operation is rejected without OIDC authentication. | Implemented | Automated, iOS simulator and physical code-free acceptance | Documented | Policy tests, HTTP/channel automatic authorization, no-code state assertions, account-bound tokens, SDK transport tests, authenticated six-digit pairing with cross-account resume rejection, iOS simulator pairing and saved reconnect. Physical authenticated six-digit pairing remains open. |
| BRG-022 | Authenticated resume and proxy require both a current account token and a matching account-bound pairing/connection credential. Account credentials use a bridge-owned header/join field, never URL query parameters, are stripped before backend forwarding, and long-lived sockets reauthenticate or close at expiry. | Implemented | Automated HTTP, real channel expiry and hosted bearer expiry | Documented | HTTP/channel account mismatch, session binding, pairing-token identity, header filtering, SDK token injection, Python join payload and disposable Authentik channel expiry with rejected renewal and stale rejoin. Hosted tests cover HTTP bearer expiry separately. |
| BRG-025 | Local-open and static-server-token compatibility profiles remain independent of Authentik, existing transport modes and direct/Bonjour application connections remain usable, and missing authenticated or push configuration cannot silently weaken or break unrelated operation. | Implemented | Automated, iOS simulator and Docker discovery | Documented | Full Elixir compatibility suite, static server-token channel tests, SDK HTTP/WebSocket/hybrid suites, Python integration-setting tests, iOS Detox direct HTTP and two-container Bonjour discovery through the advertised HTTP endpoint. Physical Bonjour selection remains open. |

## Related requirement owners

Identifiers stay stable when ownership changes. Follow these links for the
current status and evidence. BRG-024 has two parts with separate verification status.
Both must be satisfied to complete the original outcome.

| Original ID | Authoritative requirement and evidence |
| --- | --- |
| BRG-015 | [Python integration configuration](../../../../application/python/docs/development/bridge-server-adapter.md#integration-requirement) |
| BRG-016, BRG-017 | [Mobile endpoint management and transport preferences](../../../../mobile/crystal-lattice-control-rn/docs/development/specifications/connection-lifecycle/requirements.md#bridge-setup-and-diagnostics) |
| BRG-019, BRG-023 | [Mobile and registered-server account sessions](../bridge-account-authentication/requirements.md) |
| BRG-024 | [BRG-024A, managed issuer behavior](../bridge-account-authentication/requirements.md#managed-issuer) and [BRG-024B, identity deployment](../../../../bridge-elixir/docs/development/specifications/bridge-deployment/requirements.md#identity-deployment) |
| BRG-026, BRG-027 | [Single-host and prepared-host deployments](../../../../bridge-elixir/docs/development/specifications/bridge-deployment/requirements.md#deployment-profiles) |
| BRG-028 through BRG-032 | [Hosted administration and enrollment](../../../../bridge-admin/docs/development/specifications/administration/requirements.md) |

The Web UI's connection through the bridge, on the account's sign-in over the
shared sign-in core of the frontend SDK, is owned by the Web UI specification:
`WUI-010` to `WUI-014` in
[its requirements](../../../../packages/frontend-web-ui/docs/development/specifications/frontend-ui/requirements.md).
Its page signs in, lists the account's servers, connects to one through the
bridge, and reads and writes through it; the evidence is the suite named there.


BRG-013 covers transport compatibility. Its [mobile host refinement](../../../../mobile/crystal-lattice-control-rn/docs/development/specifications/connection-lifecycle/technical-spec.md#bridge-endpoint-and-mode-persistence)
coordinates persistence and foreground handling with the connection lifecycle.
The platform task tracks the BRG-014 rollout review separately from transport
compatibility. Account login acceptance does not complete that review.

## Delivery references

The following tasks record the transport rollout and authenticated release.

- `tasks/20260610-mobile-message-refresh-performance/050-plain-http-bridge-large-payload-path.md`
- `tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`

These commits established the HTTP path and its verification baseline.

- `61140c0e` — opt-in HTTP/hybrid implementation
- `70346cec` — Docker, cluster, hosted-edge, and native verification hardening
