# Bridge deployment and operations specification

## Supported topologies

### Single node

One Phoenix endpoint may serve health, server/app WebSockets, and HTTP v1
routes. This is suitable for development and trusted-network use. An
internet-facing deployment requires TLS termination at an edge or reverse
proxy.

### Cluster behind a load balancer

Multiple bridge nodes may run behind round-robin HAProxy or another
WebSocket-capable HTTP load balancer. Nodes form an Erlang cluster through
either:

- gossip, the default local/Docker strategy;
- DNS polling for service-discovery environments; or
- no clustering for intentionally single-node tasks.

The load balancer does not need sticky sessions for HTTP v1:

- server registration is replicated through PubSub;
- HTTP pairing confirmation dispatches to the owner of the pending code;
- transfer consumers/uploaders attach through the cluster-wide transfer topic.

Legacy frontend WebSocket sessions naturally remain on the node that owns the
socket.

### Secure edge

A public edge must:

- redirect or require HTTPS/WSS;
- forward WebSocket upgrade headers;
- forward query strings and all supported HTTP methods;
- forward `Authorization`, `Content-Type`,
  `X-Crystal-Bridge-Access-Token`, `X-Crystal-Bridge-Token`, and
  `X-Crystal-Bridge-Body-Present`;
- disable caching for control, proxy, and transfer traffic;
- use timeouts compatible with long request/response streaming.

The committed secure CloudFront definitions advertise HTTP/2 to viewers,
enable compression, and disable application-response caching. The TLS HAProxy
example advertises `h2,http/1.1`. Plain Phoenix origins normally use HTTP/1.1.

## Shared cluster configuration

All nodes in one logical bridge deployment must share:

- the Erlang distribution cookie;
- `BRIDGE_TOKEN_SECRET`;
- `BRIDGE_TOKEN_SALT`;
- `BRIDGE_HTTP_TRANSFER_TOKEN_SALT`;
- compatible credential lifetimes and transfer limits.
- the same effective authentication/pairing profile, OIDC issuer/client/
  audience/algorithm settings, and descriptor.

Changing a signing secret invalidates credentials issued under the old secret.
Rotate with an explicit re-pairing plan.

## Configuration contract

| Setting | Default | Purpose |
| --- | --- | --- |
| `PORT` | `4000` | Phoenix HTTP/WebSocket listener. |
| `BRIDGE_CLUSTER_STRATEGY` | `gossip` | `gossip`, `dns_poll`, or `none`. |
| `GOSSIP_PORT` | `45892` | Gossip cluster port. |
| `GOSSIP_MULTICAST_ADDR` | `230.1.1.251` | Gossip multicast address. |
| `BRIDGE_CLUSTER_DNS_NAME` | `bridge.local` | DNS polling query. |
| `BRIDGE_CLUSTER_NODE_BASENAME` | `bridge` | DNS cluster node basename. |
| `PAIRING_CODE_TTL` | `300` seconds | Pairing-code lifetime. |
| `MAX_PAIRING_ATTEMPTS` | `3` | Wrong-code attempt limit. |
| `SESSION_TIMEOUT` | `3600` seconds | Legacy session inactivity lifetime. |
| `BRIDGE_PAIRING_TOKEN_TTL_SECONDS` | `2592000` | Signed pairing credential lifetime. |
| `BRIDGE_HTTP_TRANSFER_TOKEN_TTL_SECONDS` | `180` | Body-transfer credential lifetime. |
| `BRIDGE_HTTP_TIMEOUT_MS` | `120000` | Legacy response and HTTP transfer timeout. |
| `BRIDGE_HTTP_MAX_BODY_BYTES` | `104857600` | HTTP v1 request/response byte limit. |
| `BRIDGE_MAX_PENDING_HTTP_TRANSFERS` | `128` | Intended per-node active transfer bound. |
| `BRIDGE_MAX_PENDING_HTTP_REQUESTS` | `128` | Per-app legacy response-waiter bound. |
| `BRIDGE_HTTP_COMPRESS_THRESHOLD_BYTES` | `1024` | Cowboy viewer gzip threshold. |
| `BRIDGE_SERVER_ID_CONFLICT_POLICY` | `takeover` | `takeover` or `reject`. |
| `BRIDGE_AUTH_MODE` | `local_open` | `local_open`, `static_server_token`, or `oidc`. |
| `BRIDGE_PAIRING_MODE` | `required` | `required` or `disabled`; disabled requires OIDC. |
| `BRIDGE_SERVER_TOKEN` | none | Required secret for `static_server_token` server registration. |
| `BRIDGE_OIDC_ISSUER` | none | Exact issuer for OIDC discovery and token validation. |
| `BRIDGE_OIDC_CLIENT_ID` | none | Public client identifier advertised to clients. |
| `BRIDGE_OIDC_AUDIENCE` | none | Required access-token audience. |
| `BRIDGE_OIDC_SCOPES` | `openid profile email offline_access` | Public scopes advertised to clients. |
| `BRIDGE_OIDC_ALLOWED_ALGORITHMS` | `RS256` | Comma-separated asymmetric JWT algorithm allowlist. |
| `BRIDGE_OIDC_CLOCK_SKEW_SECONDS` | `30` | Bounded time-claim verification skew. |
| `BRIDGE_OIDC_ACCESS_TOKEN_TTL_SECONDS` | `600` | Configured/default hosted authorization bound. |

The HTTP transfer supervisor enforces the active limit atomically when starting
temporary coordinator children.

## Compression

The Python server requests identity encoding from the local application and
removes stale encoding/length response headers. The viewer-facing Phoenix
endpoint may negotiate gzip for responses at or above its threshold.

Brotli is edge-dependent. The Phoenix origin does not require an in-process
Brotli implementation. A compatible edge may negotiate Brotli when its
compression policy and response type allow it.

## Health

`GET /health` returns:

```json
{
  "status": "healthy",
  "node": "bridge@node",
  "cluster_size": 2,
  "active_servers": 1,
  "active_sessions": 3
}
```

`cluster_size` is the current node plus connected Erlang nodes.
`active_servers` is the local node's replicated registry view.
`active_sessions` is the local node's ephemeral legacy-session count, not a
cluster aggregate.

Load balancers should use `/health` for origin checks. HAProxy statistics can
be exposed separately and must not be treated as a bridge API.

## Logging and credentials

Proxy and edge logs must not capture pairing credentials, transfer bearer
tokens, or request bodies. The bridge's common responses are no-store, but
operators must also disable caching at the edge.

Production deployments must not use the development fallback token secret.
WebSocket origin checks are permissive in the current mobile-oriented endpoint;
deployments with a fixed browser origin should restrict allowed origins.

Account tokens, static server tokens, OIDC provider secrets, Apple/Google
credentials, refresh credentials, and tester records must not be written to
proxy access logs, application logs, deployment output, or public config.
`/bridge/v1/authentication` exposes only public OIDC client metadata.

## Authentik-backed deployment

The recommended first hosted topology is one Docker host and one Compose
project containing Authentik services/persistence and the bridge behind an
existing TLS edge on separate public hostnames.

Repository-owned deployment configuration may declare:

- the Authentik OAuth/OIDC provider and Crystal Bridge application;
- authorization-code-with-PKCE and device authorization support;
- invitation enrollment;
- the required bridge-access group/policy;
- Apple and Google source definitions without credentials;
- bridge issuer/client/audience and pairing policy.

Operator-owned secrets include Authentik/bootstrap/database credentials,
provider client secrets, Apple keys, Google credentials, and bridge signing/
static tokens. A human supplies them through the approved secret boundary.

The initial hosted Authentik access-token lifetime defaults to ten minutes.
Disabling a user or removing access membership prevents renewed access, while
already-issued tokens remain valid no later than their expiry. Immediate
introspection is not part of the first release.

An existing external Authentik deployment may be used through the same public
descriptor and OIDC verifier. No additional Crystal account/grant service is
required.

### Single-host EC2 deployment

The recommended AWS installation uses the
`bridge-elixir/deploy/aws-ec2-single-host/` entry point to place
Authentik server/worker, PostgreSQL and the bridge on one EC2 instance with a
selectable instance type. Separate generated HTTPS endpoints retain the public
OIDC issuer and bridge descriptor contracts. The existing two-host entry points
and defaults remain available independently.

The runtime CloudFormation stack owns the host, private identity persistence,
secrets, two CloudFront distributions and an SSM startup association. The
association configures the generated public issuer after its hostname becomes
available, then starts the prebuilt bridge image. This keeps identity bootstrap
separate from EC2 creation without requiring a second runtime host. The helper
waits for the public issuer discovery document as well as process health;
worker blueprint creation can outlive initial web readiness.

Both local proxy hops preserve HTTPS scheme and required headers. Bridge
proxying preserves opaque bodies, WebSocket upgrades and long request timeouts.
The two public origin ports use separate CloudFront-only security groups so
the AWS-managed prefix list's rule weight fits each group. This topology does
not imply autoscaling or independent failure domains for identity and relay.

## Recovery

- A failed bridge node is removed from the Erlang cluster by normal cluster
  membership behavior.
- A pending HTTP pairing owned by the failed node cannot be confirmed; request
  a new code.
- A transfer coordinator lost with its node fails that request; clients may
  decide whether a later request is safe to retry.
- A reconnecting server registers the same stable ID and becomes discoverable.
- A valid pairing credential survives bridge process/node changes because it
  is stateless and signed, provided the signing configuration is unchanged.
- Authenticated access additionally requires a current account token and
  matching subject, so a pairing credential alone does not restore access.
- Authentik persistence backup/restore and signing-key rotation require an
  overlap/acceptance procedure before hosted invitation release.

## Operating guides

The prepared-project mode in `deploy/remote-docker/deploy.sh` selects an
existing private Compose environment/override outside a dedicated synced
source directory. It uploads committed source and builds/redeploys only the
bridge service with the Compose plugin, preserving the configured project,
identity services and persistent data. It requires no general DNS, root-access,
TLS or host-management framework; those are one-time operator prerequisites.
Source ownership checks and build-before-replacement behavior have local
script coverage. The documented npm command has also run through real SSH,
rsync and Compose, followed by public Authentik browser/terminal/SDK acceptance
and a project-only restart with persisted credentials.

User setup and cleanup procedures are in the [single-host EC2 guide](../../../../bridge-elixir/docs/ec2-single-host.md),
[two-host EC2 guide](../../../../bridge-elixir/docs/ec2-bridge-with-user-login.md)
and [Authentik guide](../../../../bridge-elixir/docs/authentik-deployment.md).
`bridge-elixir/PRODUCTION_DEPLOYMENT.md` covers advanced Docker/TLS setup. The
bridge package quickstart covers local first use. This specification defines required
behavior, not provider-specific deployment steps.
