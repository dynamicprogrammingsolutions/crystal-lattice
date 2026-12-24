# Bridge connectivity

How does a frontend discover a registered server and use it to reach a local
HTTP application? This cross-package contract connects the frontend SDK,
the bridge service and the registered-server adapter. It covers the HTTP
product path and legacy diagnostics. Application payloads remain opaque.

- [Product behavior](product-spec.md)
- [Connection and transfer architecture](technical-spec.md)
- [Wire protocol](protocol.md)
- [Protocol authentication and authorization](authentication.md)
- [Frontend transport behavior](frontend-behavior.md)
- [Testing strategy](testing-strategy.md)
- [Requirements and evidence](requirements.md)

## Ownership

| Boundary | Owner |
| --- | --- |
| URL handling, capability discovery, mode selection, pairing, resume and proxy contract | [Frontend SDK transport](../../../../packages/frontend-sdk/docs/development/bridge-transport-implementation.md) |
| Registration, verified subject isolation, cluster visibility and transfer coordination | [Bridge service](../../../../bridge-elixir/docs/development/architecture.md) |
| Server control channel and local forwarding | [Registered-server adapter](../../../../application/python/docs/development/bridge-server-adapter.md) |

The bridge publishes the effective policy, accepts credentials and enforces
expiry. Changing how a person signs in, who gets an invitation, or where an
operator deploys the relay does not change the wire contract.

## Related specifications

- [Account authentication](../bridge-account-authentication/index.md) owns sign-in, callback delegation,
  profile selection and credential renewal.
- [Frontend connection lifecycle](../frontend-connection-lifecycle/index.md) owns wizard and repair attempts,
  cancellation, navigation, persistence of workspace state and offline UX.
- [Deployment and operations](../../../../bridge-elixir/docs/development/specifications/bridge-deployment/index.md) owns infrastructure, secrets,
  load balancer configuration, capacity, upgrades and recovery.
- [Hosted administration](../../../../bridge-admin/docs/development/specifications/administration/index.md) owns enrollment, invitations,
  administrator permissions and access decisions.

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

## Evidence

The [requirements table](requirements.md) records implementation and verification
independently. The [ownership map](requirements.md#related-requirement-owners)
locates the original BRG identifiers now maintained by other specifications.
