# Authentik-backed bridge deployment

This Compose project runs Authentik 2026.8.5 and the Crystal Bridge on one
Docker host. An external Nginx or equivalent TLS edge publishes separate
Auth and Bridge hostnames.

The embedded Authentik outpost is disabled, so the worker does not require the
Docker socket or root privileges.

For a complete AWS setup, start with the
[single-server EC2 installation guide](ec2-single-host.md), which installs
Authentik and the bridge together. To install them separately, use the
[separate-server EC2 guide](ec2-bridge-with-user-login.md).
For first-user setup and invitations, see [Manage bridge users](authentik-users.md).

## Sign-in identity and account switching

The bundled `crystal-lattice-login.yaml` blueprint selects the Crystal Lattice
logo, title and theme variants. It creates **Crystal Lattice sign-in** and
selects it as the default Brand's **User switch flow**. The Compose profile
mounts the maintained branding assets into Authentik's public media directory.

The `crystal-bridge.yaml` blueprint selects **Confirm Crystal Lattice sign-in**
as the provider's authorization flow. Install it together with
`crystal-lattice-login.yaml`. The two flows distinguish a new sign-in from
an existing browser session.

- A fresh password login returns to the app after authentication. A browser
  session that is already signed in shows **Continue as …?** with the email
  address or username. **Not you?** opens sign-in for another account.
- Terminal device login always asks for approval. Approve only a device login
  you started.
- Crystal Lattice uses your profile and email to identify your account and
  saves a refresh credential to stay signed in. These standard permissions are
  unchanged. The account screen omits the generic permissions list. The
  provider still checks `bridge-users` membership.

Update both the Python server and mobile app to use conditional confirmation.
Older clients that explicitly request consent still receive a confirmation after
entering credentials. Keep the provider's approval stage enabled during upgrades.

When managing provider settings manually, open **Applications → Providers →
Crystal Bridge**, edit **Authorization flow**, and select **Confirm Crystal
Lattice sign-in**. In **Flows and Stages → Stages**, the
`crystal-bridge-browser-consent` stage must use **Always require consent**.
Keep the bundled policies on the user login and consent stages. The policy
skips the consent stage only for the matching fresh sign-in. A temporary or
permanent consent record could suppress a later account check.

Crystal Lattice reads the public Brand's user-switch flow when it needs a
fresh login. Keep that selection configured.

For Apple or Google accounts, the configured source controls its authentication
challenge. These sources use the identification stage's source options.

On a prepared remote Docker host, use [npm run deploy:authentik](remote-docker-deployment.md#update-authentik-sign-in)
to update the managed sign-in blueprints. `npm run deploy:bridge` preserves the
existing blueprint directory. For a manually managed installation, sync both
blueprints and the `branding` directory when upgrading the Compose profile.
In Authentik administration,
open **System → Brands**, edit the active default brand, and select
**Crystal Lattice sign-in** for **User switch flow** if that installation manages
Brand settings independently of the bundled blueprint. Preserve its other flow
and access settings.

<a id="optional-cloudformation-identity-host"></a>

## Separate CloudFormation identity host

For an operator who wants a separate identity host, the AWS helper
deploys the same PostgreSQL, Authentik server and worker services on a separate
EC2 instance, behind a generated CloudFront HTTPS hostname. It does not start
the Compose bridge; use the standalone bridge EC2 guide with its printed issuer.

From the repository root:

```bash
export ALLOW_AWS_DEPLOY=1
bridge-elixir/deploy/authentik/aws/deploy.sh up \
  --stack-name crystal-bridge --region eu-west-1
```

The default identity host is `t3.medium` with a 24 GB root disk. Budget for
that instance, EBS, public IPv4, CloudFront traffic, four Secrets Manager
secrets and the source bundle in S3, in addition to the bridge resources.
There is no custom-domain or certificate prerequisite for the generated
hostname. The helper archives
the committed profile and blueprint, not local `.env`, databases or backups.
CloudFront requires HTTPS from browsers and forwards HTTP to EC2 port 9000.
The security group allows that port only from CloudFront origin networks.
Nginx on EC2 sets the HTTPS scheme and forwards to Authentik on loopback. Deployment completes only after
the public discovery document and login page advertise HTTPS URLs.
This helper covers fresh installation and restart. Re-running `up` does not
apply profile/image upgrades to an existing identity host; that upgrade path
is not implemented.

On first startup it generates the administrator password, API token, database
password and Authentik key in Secrets Manager. Ordinary outputs contain no
credential values. To reveal only the initial administrator password for
private use:

```bash
bridge-elixir/deploy/authentik/aws/deploy.sh admin-password \
  --stack-name crystal-bridge --region eu-west-1
```

Sign in as `akadmin` at the printed `AuthentikUrl` and use the
[user-management guide](authentik-users.md). The optional
`admin-token` action explicitly reveals the API token for administration or
API automation; keep it out of logs. `status` prints stack
status and non-secret outputs.

To remove an identity host, first back up any data you need and confirm the target:

```bash
bridge-elixir/deploy/authentik/aws/deploy.sh down \
  --stack-name crystal-bridge --region eu-west-1
```

**This deletes its database, users, root disk and generated secrets.** Back up
an ongoing identity service before deletion. The source object and its bucket
are separate; remove only test-owned artifacts using the printed source
bucket and key. Do not delete shared objects or empty a shared bucket.

## Run on your own Docker host

From the repository root:

```bash
cd bridge-elixir/deploy/authentik
cp .env.example .env
```

Replace every required secret and set the real issuer, client ID, audience,
ports, and hostnames. Keep `.env`, Authentik data, certificates, backups, and
provider credentials outside source control.
For random database and signing secrets, `openssl rand -hex 32` produces a
64-character value. Choose a private initial administrator password;
the bootstrap API token is optional for manual administration.

Validate without starting services:

```bash
docker compose --env-file .env -f compose.yml config --quiet
```

Start the services with:

```bash
docker compose --env-file .env -f compose.yml up -d --build
docker compose --env-file .env -f compose.yml ps
```

The host needs Docker Compose v2 and enough capacity for Authentik, PostgreSQL
and the bridge; budget at least two CPU cores and 2 GB RAM for Authentik.
Configure the two HTTPS hostnames at the reverse proxy before client login.
The [separate-server EC2 guide](ec2-bridge-with-user-login.md) can also use
just the identity-provider services from this project:

```bash
docker compose --env-file .env -f compose.yml up -d postgresql authentik-server authentik-worker
```

In that arrangement this Docker host publishes the Authentik hostname, and
the bridge-only EC2 helper uses its generated CloudFront hostname. That helper
does not install Authentik; the separate identity-host helper above provisions
it. All required Compose
variables still need values when validating the file, including the bridge
signing secret even if the bridge service is not started.

Global mobile login uses the `crystal-lattice://bridge-auth/callback` URI on
iOS and Android. The blueprint also registers loopback callbacks
(`localhost:1455` and `localhost:1457`, path `/auth/callback`) for clients that
use a local browser callback, the VS Code extension's own address
(`vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`), and the
development page (`http://localhost:5173/sign-in`). Register each URI as an
exact match.
Terminal and desktop-delegated server login can use the device grant.

## Configure the application and users

The automatically loaded `blueprints/crystal-bridge.yaml` creates the public
OAuth provider/application, device and authorization-code grants, ten-minute
access tokens, `bridge-users` access policy, and invitation enrollment that
adds local invited users to that group.

Before connecting clients:

1. Verify that `BRIDGE_OIDC_CLIENT_ID` and `BRIDGE_OIDC_AUDIENCE` both match
   the public Authentik client ID.
2. Review the exact browser callback registrations.
3. Sign in as `akadmin` with the initial bootstrap password, then follow
   [Manage bridge users](authentik-users.md) to create the first
   user, invite others, or enable optional self-registration with administrator
   approval. Keep registration closed for the simplest initial deployment.

`AUTHENTIK_BOOTSTRAP_PASSWORD` and the optional bootstrap API token are used
only on the first database initialization. Changing them does not reset
existing administrator credentials.

## Social login

The initial setup uses local usernames and passwords. Apple and Google
require separate provider registrations, credentials and callback configuration;
they are not enabled by the default Compose profile.

The optional `deploy/authentik/blueprints/social-sources.yaml.example`
describes the source configuration. Enable a `.yaml` copy only after its
required credentials are available in both Authentik services' environments.
The default Compose file does not forward those social-provider variables.
Keep credentials outside source control.

Before offering Google to iOS users, also configure Apple and verify that
both appear and complete login in the hosted chooser. Social login must
still satisfy the `bridge-users` application policy.

## Edge requirements

The Authentik hostname proxies to port 9000. Preserve its public `Host` and
forward `X-Forwarded-Proto: https` so discovery and redirects use the HTTPS
issuer. The Bridge hostname proxies to
port 4000 and must:

- require HTTPS/WSS;
- forward WebSocket upgrades;
- forward `Authorization`, `Content-Type`, `Idempotency-Key`,
  `X-Crystal-Bridge-Access-Token`, `X-Crystal-Bridge-Token`, and
  `X-Crystal-Bridge-Body-Present`;
- disable caching for `/bridge/v1/*`;
- redact account, pairing, transfer, and provider credentials from access
  logs.

Authentik accepts forwarded headers only from its trusted proxy networks.
Set `AUTHENTIK_LISTEN__TRUSTED_PROXY_CIDRS` in `.env` to the actual proxy
source networks when they are outside the default private ranges; the
Compose profile passes this to both Authentik services. Preserve any
private ranges needed by local proxies and keep the configured networks
aligned with the proxies allowed to reach the origin.

If a login page reports a request/interceptor error, inspect the issuer
discovery document and the page's API base URL. An `http://` address on an
HTTPS site indicates incorrect forwarded-scheme handling. A healthy process
alone does not confirm that browser login can work.

## Backup and rollback

Back up:

- the `authentik_database` volume;
- `authentik-data/`;
- Authentik signing/certificate material;
- the private deployment `.env`.

Rollback preserves the database and data volumes and starts the previously
verified Authentik/bridge image versions. Rotating the bridge signing secret
invalidates pairing credentials. Rotating Authentik signing keys requires an
overlap window so the bridge JWKS cache can accept new tokens before old keys
are removed.

## External Authentik

Operators with an existing Authentik deployment may omit the three Authentik
services and configure the bridge with that issuer. The public descriptor and
OIDC verifier contract are unchanged.