# Bridge connectivity

Status: Transport baseline verified; authenticated bridge target approved and
not implemented

The bridge-connectivity specification defines how a remote Crystal Lattice
frontend discovers, pairs with, and sends HTTP-shaped requests to a registered
local server through the distributed bridge service.

It covers the complete current subsystem, including the compatibility
WebSocket path and the HTTP product path with explicit legacy diagnostics:

- [Product behavior](product-spec.md)
- [Technical architecture](technical-spec.md)
- [Wire protocol](protocol.md)
- [Authentication and pairing policy](authentication.md)
- [Deployment and operations](deployment-and-operations.md)
- [Frontend behavior](frontend-behavior.md)
- [Testing strategy](testing-strategy.md)
- [Requirements and evidence](requirements.md)

## Ownership

The contract is cross-package because no single package owns the end-to-end
behavior:

| Responsibility | Current owner |
| --- | --- |
| WebSocket channels, pairing, server registry, sessions, HTTP API, and transfer coordination | `bridge-elixir` |
| Frontend transport contract and WebSocket/HTTP/hybrid implementations | `packages/frontend-sdk` |
| Registered server connection and local HTTP forwarding | `application/python/agent_terminal_app` |
| Server bridge-account login and credential refresh | first-party bridge-auth application plugin plus `agent_terminal_app` |
| Global bridge-account login, saved bridge identities, mode selection, foreground recovery, and repair flow | `mobile/crystal-lattice-control-rn` |
| Desktop-triggered local-server bridge login | `desktop/crystal-lattice-control-desktop-rn` |
| Cluster and secure-edge configuration | `bridge-elixir` deployment assets |

The formal specification owns the portable target and requirement status.
Package documentation describes the current implementation and operating
commands without redefining this contract.

## Scope

The bridge-connectivity subsystem begins when a local server opens its bridge
control WebSocket and ends where that server forwards a proxied request into
its local HTTP application. It includes:

- registration, discovery, health, conflict handling, and cluster visibility;
- public authentication discovery, verified account subjects, authenticated
  registration, account-filtered discovery, and token expiry;
- pairing codes, signed pairing credentials, resume, and ephemeral legacy
  sessions;
- authenticated pairing-required and pairing-disabled policies;
- legacy WebSocket proxying and text chunking;
- HTTP v1 control/proxy routes and v2 server control events;
- raw request and response streaming, limits, cancellation, and cleanup;
- frontend transport selection, persistence, and rollback;
- single-node, clustered, load-balanced, and TLS-edge behavior.

## Explicit exclusions

The specification does not define:

- the semantics or payload schemas of proxied application routes such as
  `/sessions`, `/messages`, or `/events`;
- event contents, polling cadence, or frontend refresh orchestration;
- agent, provider, plugin, tool, or model behavior;
- cloud-orchestrator connectivity;
- direct HTTP or Bonjour discovery beyond distinguishing them from the bridge;
- commercial product-account linking, billing, entitlements, quotas, or
  durable offline server claims;
- push notification routing and delivery;
- historical or abandoned bridge designs.

## Sources and evidence

Current claims are bounded to the directly connected bridge modules, SDK
transports, Python server adapter, mobile connection host, deployment
definitions, and their focused tests. Inspection alone is not accepted as
verification. The [requirements table](requirements.md) distinguishes
implemented behavior, automated evidence, pending evidence, and human rollout
gates.

Primary delivery tracking:

- `tasks/20260610-mobile-message-refresh-performance/050-plain-http-bridge-large-payload-path.md`
- `tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`
- commit `61140c0e` (`Add opt-in HTTP bridge transport path`)
- commit `70346cec` (`Harden HTTP bridge integration coverage`)
