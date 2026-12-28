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

### AWS deployment variants

The single-host installation below is the recommended EC2 option for a small
installation. Keep the two-host EC2 entry points available. The combined EC2
profile shares a host with the orchestrator and has independent image builds.
It is distinct from the single-host identity profile. The Fargate profiles
cover a public task and a secure edge with generated or custom domain names.
Origin replacement must restore service discovery for the new network and
preserve the public client contract. Check each variant through its own edge.

See the [EC2](../../../../deploy/aws-ec2/README.md) and
[Fargate](../../../../deploy/aws-fargate/README.md) references.

## Shared cluster configuration

All nodes in one logical bridge deployment must share:

- the Erlang distribution cookie
- `BRIDGE_TOKEN_SECRET`
- `BRIDGE_TOKEN_SALT`
- `BRIDGE_HTTP_TRANSFER_TOKEN_SALT`
- compatible credential lifetimes and transfer limits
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
Phoenix filters all channel parameter values, including refused joins. The
managed issuer filters structured token fields before console rendering.
The base Compose installation mounts `user_settings.py` directly. Portal
releases carry the same filter as `crystal_logging.py` so their own settings
retain both the filter and the account middleware on older installations.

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

Configure the issuer and bridge consistently with the
[managed grant lifetime](../../../../../docs/development/specifications/bridge-account-authentication/authentik-integration.md#grant-lifetime).
Test removal of access with both a fresh login and an established connection.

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

## Hosted portal and Authentik email

**Disposable AWS and SSH deployments verified · Live rollout pending.** The [administration design](../../../../../bridge-admin/docs/development/specifications/administration/technical-spec.md)
adds a fifth service to the managed single-host profile. PostgreSQL,
Authentik server, Authentik worker and the bridge retain their roles. One
additional container runs Phoenix and serves the compiled React application.
Existing deployments without a portal, including external issuers, keep
working independently.
No separate mail worker, database, community grant service or local admin
process is required. The bridge never calls the portal to authorize traffic.

### Portal image and release boundary

Build a single versioned image with `bridge-admin/` as the entire build
context. In separate build stages, use the frontend's npm lockfile to compile
Vite assets and the backend's Mix lockfile to build the Phoenix release.
Package the assets in the release's static directory before assembling the
runtime image. The final image needs the release, its runtime libraries and
trusted CA certificates. Keep Node.js, npm, Vite, Mix build tooling and source
checkouts out of production. Prefer building for the target architecture away
from a memory-constrained host.

Publish the UI and API together. Route browser pages, the OIDC callback and
the portal API through the same HTTPS origin. Apply public asset caching only
to fingerprinted files. Exclude the entry document, session data and dynamic
responses from shared caches. Configure the portal as an independent
release with Erlang distribution disabled. Keep bridge cluster cookies, node
discovery and relay credentials out of the portal.

Check portal health separately from issuer discovery and bridge health.
A portal-only update replaces just that service and can roll back to the
previous image with its matching UI. Coordinate identity-flow changes and
edge routing when an upgrade changes the login or enrollment contract.

### Compose preview

Use `deploy/authentik/portal/compose.yml` with the original identity Compose
file. `BRIDGE_ADMIN_URL`, `AUTHENTIK_URL` and `BRIDGE_PUBLIC_URL` identify
the portal, issuer and bridge. Only portal and bridge may share an origin. Provide origins without a trailing slash.
The public bridge address supplies the welcome page. Set separate random
`BRIDGE_ADMIN_CLIENT_SECRET` and `BRIDGE_ADMIN_SECRET` values, with at least
64 bytes for the latter. Only the portal and issuer share the client secret.

Generate a separate `BRIDGE_ADMIN_ACTION_KEY` with `openssl rand -hex 32`.
Supply it to Phoenix and both Authentik processes using protected settings.
The portal checks for a minimum of 32 bytes and rejects reuse of the other
portal secrets. Keep the key stable across updates. It also authenticates the
mailbox on pending decisions. Review pending requests before rotating it.
`BRIDGE_ADMIN_OPEN_REGISTRATION=true` opens verified registration with review.
It defaults to false. Use the same setting for the issuer and the portal.
The entry point is the portal's signed-out page.

The one-time `portal/bootstrap.py` helper requires Python `requests`, an
existing active non-superuser operator and a privileged Authentik API token
in its private environment. It waits for the five managed blueprints, retries
failed imports in dependency order, creates a dedicated membership reader and
role, then adds the chosen operator to `bridge-administrators`. Its `--output`
file is created exclusively with mode `0600` outside the repository. The
resulting `BRIDGE_ADMIN_API_TOKEN` belongs only to the portal and remains
valid until revoked. Running bootstrap again would create a new identity.
Inspect partial resources before retrying. Keep the privileged token out of
the portal container. The [local release check](../../../../../bridge-admin/docs/development/specifications/administration/testing-strategy.md#local-release-check)
exercises this setup in isolation. The separate [single-host portal deployment](../../../ec2-single-host.md#add-the-administration-portal) provisions the operator once.

### Start an isolated preview

Use a new private working directory for identity data, a test relay and
separate trusted HTTPS origins. The following commands assume the standard
managed profile in `bridge-elixir/deploy/authentik` and an already running
bridge. Preserve any project name, env files and private overrides required
by that installation. Build the matching image from the repository root with
`docker build -t crystal-lattice-bridge-admin:local bridge-admin`. Use a
protected operator environment for the variables above, SMTP and the
standard base profile settings. Turn off shell tracing.

```bash
cd bridge-elixir/deploy/authentik
docker compose -f compose.yml -f portal/compose.yml config --quiet
docker compose -f compose.yml -f portal/compose.yml up -d --wait authentik-server authentik-worker
```

Once an active regular operator exists, run bootstrap once with
`AUTHENTIK_URL` and `AUTHENTIK_BOOTSTRAP_TOKEN` available in the invoking
shell. Replace `operator` with the exact existing username and verify the
account beforehand. Use a new private output path.

```bash
umask 077
mkdir -p "$HOME/.config/crystal-lattice"
reader="$HOME/.config/crystal-lattice/portal-reader.env"
python portal/bootstrap.py --operator operator --output "$reader"
```

After successful bootstrap load the reader in the deployment shell, then
start only the portal. Keep this credential file for later deployments.

```bash
set -a
source "$reader"
set +a
docker compose -f compose.yml -f portal/compose.yml up -d --no-deps --wait bridge-admin
```

Terminate TLS at the portal's configured origin and proxy to the loopback
listener on port 4100. Check `/health` and the complete administrator sign-in
separately. A healthy static page does not establish a working identity
connection. Keep the public identity service reachable from the portal.
The base EC2 helper provisions two endpoints. New portal stacks reuse the
bridge distribution on port 4000 with a named Nginx virtual host. Existing
separate portals retain the third distribution and origin listener on 9000. The portal container listens on loopback
port 4100. CloudFront terminates viewer TLS and contacts the EC2 origin over
HTTP, as in the managed bridge and identity stacks. This layout does not
provide end-to-end TLS to the origin. Use a prepared host with direct HTTPS
termination when that boundary matters.

The portal builder uploads Git archives for the image and identity profile
under the stack’s `portal/<revision>` prefix. CodeBuild uses the existing ECR
repository with separate tags. The installer resolves the tag to a digest.
The portal stack attaches a read policy for the managed profile and two
Secrets Manager references to the original instance role. SSM transfers
references only. On the host, Compose reads the protected `.portal.env` file.
Identity services receive SMTP, the client secret and the action key. The
portal gets the service reader, client secret, session secret and action key.
A profile change restarts Authentik and can interrupt sign-in. An application
update with the same profile keeps existing identity service configuration.
Use [the SSH release procedure](../../../remote-docker-deployment.md#add-the-administration-portal)
for a prepared Compose project with its own image and private settings.

### Addresses and bootstrap

| Address | Purpose |
|---|---|
| `PortalUrl`, e.g. `https://bridge.example.com/` | Landing page, member portal, administration, callback and public completion pages |
| `AuthentikUrl`, e.g. `https://auth.example.com/` | Existing identity origin, flows, API and privileged diagnostic interface |
| Existing bridge endpoint, e.g. `wss://bridge.example.com/ws/websocket` | Server registration and client discovery. Use the actual deployment URL in onboarding. |

When portal and relay share an origin, require the data-only relay policy
on all nodes. Before routing browser sessions, verify the live capability,
strip cookies on bridge traffic at the edge including upgrades, and mask
Set-Cookie. Route `/health`, `/bridge/v1/` and `/ws/` to the relay and other
paths to the portal. Use `/api/public` for independent portal readiness.
Only the exact issuer root redirects. Separate operator sites can keep their
own HTTPS origin and existing relay policy.
The TLS edge forwards only the intended hosts, replaces untrusted forwarded
headers, disables caching on dynamic pages and excludes sensitive paths from
access logs. Bind the container to a private network or loopback origin. Keep
issuer, JWKS discovery, bridge descriptor, provider return URLs and existing
client registrations unchanged. The portal callback belongs to its own client.
The examples reserve no real hostname. Supply the portal origin, Authentik
issuer and API origin, public bridge URL, pairing policy and installation links
as deployment configuration. Supply the portal client secret, API credential
and session keys privately and independently of the public app configuration.

1. Prepare the public origins and private secrets. Back up the current identity
   database, signing material, flows, branding, edge and Compose configuration.
   Review outstanding invitations before changing flow bindings. Preserve a
   safe compatible path or arrange reissue explicitly before cutover.
2. Provision the portal client, restricted roles, enrollment and decision
   flows, notification rules and templates with repeatable Authentik setup.
   Bind the first operator using an explicitly selected existing identity.
   Keep bootstrap credentials out of the running portal. Validate discovery,
   exact redirect allowlists, object permissions and the operator's mailbox.
3. Start the portal on the same host and publish its configured address. On a
   prepared Docker host, use the existing private Compose override and stable
   project name. For single-host CloudFormation, use the `PortalUrl` output
   to register the exact callback after selecting the edge origin. A portal update
   must preserve database volumes, signing keys, other services and custom
   source definitions. Do not silently enlarge `deploy:bridge` or
   `deploy:authentik` to overwrite private portal settings.
4. Exercise identity and portal health independently, real enrollment, email
   receipt and authenticated proxying. Measure peak build and steady-state RAM,
   swap, disk and restart counts with all five services. The four-service
   measurements do not establish capacity. Roll back portal routing and
   versioned flow changes together, keeping accounts, access decisions and
   the original issuer intact. Test recovery from backup in isolation.

### Mail delivery

Use Authentik's global email configuration and worker for every portal email.
Pass the following variables explicitly to **both** `authentik-server` and
`authentik-worker` from protected deployment settings. The current base Compose
file leaves these values to the optional `portal/compose.yml` overlay. The
portal and bridge never receive them.

| Authentik settings | Operator input |
|---|---|
| `AUTHENTIK_EMAIL__HOST`, `AUTHENTIK_EMAIL__PORT` | SMTP relay hostname and submission port |
| `AUTHENTIK_EMAIL__USERNAME`, `AUTHENTIK_EMAIL__PASSWORD` | Private credentials if required by the relay |
| `AUTHENTIK_EMAIL__USE_TLS`, `AUTHENTIK_EMAIL__USE_SSL` | Choose STARTTLS or implicit TLS according to the provider. Never enable both. |
| `AUTHENTIK_EMAIL__FROM`, `AUTHENTIK_EMAIL__TIMEOUT` | Authorized sender address and timeout in seconds |

Keep secrets outside source, rendered deployment output and logs. A generic
host can use protected operator files. On AWS use separate protected secret
references with access limited to deployment and the consuming identity
services. The portal overlay mounts `portal/templates` read-only under
`/templates/crystal-lattice` in both identity services. Keep the existing
operator template directory in place. Authentik 2026.8.5 resolves `cid:logo`
from `/web/dist/assets/icons/icon_left_brand.png`. The worker mounts
`portal/email-logo.png` there, so other messages from that worker using the
same content ID also receive this icon. Check the worker path and the MIME
attachment when upgrading Authentik. Recreate both identity services to apply
mount changes and reapply the enrollment and operations blueprints together.
Use trusted public URLs for all links.

See the [mail workflows](../../../../../bridge-admin/docs/development/specifications/administration/technical-spec.md#mail-workflows) for
message recipients and triggers and Authentik's [global email settings](https://docs.goauthentik.io/install-config/email/)
for relay configuration.

Test with a private SMTP capture service in disposable environments. For a
hosted rollout, verify sender authorization, TLS, a monitored reviewer address,
worker delivery and link destinations with an approved test recipient before
opening enrollment. A queue response alone cannot establish mailbox delivery.
Use Authentik's worker diagnostics for delivery failures. Preserve review
access and existing login even when the mail provider is unavailable.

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
- Verify database recovery in isolation. The pinned Authentik provider
  publishes a single signing key. Exercise replacement and rollback, and test
  overlapping key sets separately with a multi-key issuer. See the
  [rotation procedure](../../../authentik-deployment.md#rotate-the-issuer-signing-key).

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

User setup and cleanup procedures are in the [single-host EC2 guide](../../../ec2-single-host.md),
[two-host EC2 guide](../../../ec2-bridge-with-user-login.md)
and [Authentik guide](../../../authentik-deployment.md).
`bridge-elixir/PRODUCTION_DEPLOYMENT.md` covers advanced Docker/TLS setup. The
bridge package quickstart covers local first use. This specification defines required
behavior, not provider-specific deployment steps.

The [remote Docker guide](../../../remote-docker-deployment.md) covers the
separate bridge and identity update paths. The Authentik target updates managed
blueprints without restarting the deployment. Validate the worker's applied
configuration and preserve local sources, secret files and persistent data.
