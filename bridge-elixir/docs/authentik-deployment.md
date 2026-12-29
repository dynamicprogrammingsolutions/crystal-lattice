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

The bundled issuer mounts `user_settings.py` read-only under `/data` to
redact token fields from Authentik warnings. Keep this file with `compose.yml`.
If you already maintain custom Authentik settings, review them before mounting
the managed profile. The portal overlay supplies its own settings and loads
the same filter. An external issuer needs its own log protection.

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
(`vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`), the
development page (`http://localhost:5173/sign-in`), and the published Web
application (`https://app.crystallattice.dev/sign-in`). Register each URI as
an exact match. The blueprint carries them all; on a deployment whose
provider takes the managed blueprints, `npm run deploy:authentik` updates
them.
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

The initial setup uses local usernames and passwords. Authentik handles the
web callbacks for all clients. Use your public Authentik hostname in place of
`auth.example.com` below and keep the trailing slashes. Store provider keys
and secrets privately outside the checkout.

### Register Apple sign-in

1. In [Apple Developer](https://developer.apple.com/account/) select the team
   that owns your iOS app. Open **Certificates, Identifiers & Profiles →
   Identifiers → App IDs**, select the app, enable **Sign in with Apple** and
   click **Configure** or **Edit**. For a new primary app select **Enable as a
   primary App ID**, save the dialog and save the App ID. The server notification
   endpoint handles account changes. Leave the login callback out of that field.
2. In **Identifiers** use the top-right **Services IDs** filter to find your
   website. If it is missing, click **+ → Services IDs → Continue**. Enter a
   description and a unique reverse-domain identifier such as `com.example.auth`,
   then **Continue → Register**. Reopen the entry under **Services IDs**.
3. Enable **Sign in with Apple → Configure**. Select the same **Primary App ID**.
   In **Domains and Subdomains** enter `auth.example.com`. In **Return URLs**
   enter `https://auth.example.com/source/oauth/callback/crystal-bridge-apple/`.
   Click **Done → Continue → Save**. Copy the Services ID's **Identifier** to
   `BRIDGE_APPLE_SERVICES_ID`.
4. Open **Keys** and reuse a **Sign in with Apple** key associated with that
   primary app if you have the downloaded file. Otherwise choose **Keys → +**,
   enter a name, select **Sign in with Apple → Configure**, choose the primary
   app, save, continue and confirm registration. Click **Download** and keep
   the `.p8` file safe. Apple allows only one download.
5. Click the key name to find `BRIDGE_APPLE_KEY_ID`. Under **Account →
   Membership details**, copy the team ID to `BRIDGE_APPLE_TEAM_ID`. Supply the
   full `.p8` contents including line breaks as `BRIDGE_APPLE_PRIVATE_KEY`.
   Authentik signs the Apple client secret.

See Apple's [web registration](https://developer.apple.com/help/account/capabilities/configure-sign-in-with-apple-for-the-web/)
and [key setup](https://developer.apple.com/help/account/capabilities/create-a-sign-in-with-apple-private-key/).

### Register Google sign-in

Use the [Google Cloud console](https://console.cloud.google.com/) or a
configured Google Cloud CLI for the project steps. Replace `PROJECT_ID` with
your chosen project ID in the commands.

| Step | Console | Terminal |
|---|---|---|
| Find the right account and project | Click your avatar and the project selector. | `gcloud auth list --filter=status:ACTIVE` and `gcloud projects list --format='table(projectId,name)'` |
| Create a project if needed | Project selector → **New project**. Enter a name, choose the organization or folder if required, and click **Create**. | `gcloud projects create PROJECT_ID --name="Crystal Lattice"` with `--organization=ID` or `--folder=ID` if required |
| Confirm the project | Select the project and check its ID. | `gcloud projects describe PROJECT_ID --format='table(projectId,name,projectNumber)'` |

Google requires the console for [standard OAuth client registration](https://developers.google.com/identity/protocols/oauth2/resources/best-practices).
Use the same project in the browser. The CLI's `iam oauth-clients` commands
are for workforce federation and the IAP OAuth administration API is retired.

1. Go to **Google Auth Platform → Branding → Get started**. Enter the app
   name and support email, then click **Next**. Choose **External** for users
   outside your organization, click **Next**, enter the developer contact
   email and click **Next**. Review the policy, accept if appropriate and click
   **Continue → Create**. For a configured project, review the existing settings.
2. Under **Branding → Authorized domains → Add domain** enter the parent
   domain, for example `example.com`, and save. Under **Audience** use
   **Testing** for a new test project. **Test users → Add users** lets you
   add testers, but [basic identity scopes are exempt](https://support.google.com/cloud/answer/15549945?hl=en)
   from this restriction. Keep the bridge access policy in Authentik.
3. Under **Data Access** use only basic identity scopes. In **Clients →
   Create client**, choose **Web application**, name the client and leave
   **Authorized JavaScript origins** empty. Under **Authorized redirect URIs**
   click **Add URI** and enter `https://auth.example.com/source/oauth/callback/crystal-bridge-google/`.
   Click **Create**. For a dedicated existing web client, add the URI and save.
4. Download the web-client JSON immediately. Save `web.client_id` as
   `BRIDGE_GOOGLE_CLIENT_ID` and `web.client_secret` as
   `BRIDGE_GOOGLE_CLIENT_SECRET`. Google displays the full secret only on
   creation. If lost, open **Clients → your client → Add secret** and save the
   replacement. Keep any existing secret in use until the replacement works.

If you previously stored the JSON in Secret Manager, retrieve it through
**Secret Manager → your secret → Versions → Actions → View secret value** or
with `gcloud secrets versions access VERSION --project=PROJECT_ID --secret=SECRET_NAME --out-file=PRIVATE_FILE`.
Choose a new file in a private directory. This reads a saved copy only.

### Enable both sources in Authentik

For a host running the administration portal, follow the
[managed portal update](remote-docker-deployment.md#enable-apple-and-google-for-the-portal)
to preserve its email, account and invitation policies. The following example
applies to a standalone issuer without the administration portal.

On a Compose host, start from the existing managed identity installation.
Keep its project name, env file and private overrides. Export the two Google
values `BRIDGE_GOOGLE_CLIENT_ID` and `BRIDGE_GOOGLE_CLIENT_SECRET`, the three
Apple identifiers `BRIDGE_APPLE_SERVICES_ID`, `BRIDGE_APPLE_TEAM_ID` and
`BRIDGE_APPLE_KEY_ID`, and the protected path `BRIDGE_APPLE_PRIVATE_KEY_FILE`.
The following example assumes the base project uses `compose.yml` and `.env`
in `bridge-elixir/deploy/authentik`. Run it there after configuring both
provider callbacks. It recreates the two identity services if their settings
change, which can briefly interrupt sign-in. Existing servers with a custom
project or override must retain their original Compose arguments.

```bash
(
  set -eu
  BRIDGE_APPLE_PRIVATE_KEY="$(cat "$BRIDGE_APPLE_PRIVATE_KEY_FILE")"
  export BRIDGE_APPLE_PRIVATE_KEY
  docker compose -f compose.yml -f social.yml up -d --wait authentik-server authentik-worker
  docker compose -f compose.yml -f social.yml exec -T authentik-server ak shell < enable_social.py
)
```

The `social.yml` overlay mounts the source blueprint in the server and worker.
Keep using the overlay and these protected settings for subsequent identity
updates. Never print the rendered Compose configuration or enable shell
tracing with credentials loaded. With `BRIDGE_AUTHENTIK_PROFILE=base`,
`deploy:authentik` only updates the two base
sign-in blueprints.

Look for `CRYSTAL_SOCIAL_SOURCES_READY`. The selector adds Apple and Google
without removing other sources or the password option. If the marker is
missing, check the blueprint status before retrying. To select the buttons
manually after a successful import, open **Flows and Stages → Stages** and
edit `default-authentication-identification`. Add **Apple** and **Google**
to the existing **Sources** and enable **Show source labels**. Both supplied
sign-in flows share this stage. Authentik adds the localized “Continue with”
prefix to each name.

Use the source-specific identifier for account matching. A new social
identity can be distinct from an existing local account, even with a matching
email address. Verify which account you are granting access to before adding
it to `bridge-users`.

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
invalidates pairing credentials. To rehearse recovery, restore the database
archive into a separate database on an isolated host. Compare user IDs,
group membership and provider settings with the backup source. Keep outbound
mail disabled or route it to a test inbox. Retain the original database until
you have verified the restored accounts and issuer.

### Rotate the issuer signing key

The bundled Authentik 2026.8.5 provider publishes one signing key at a time.
Plan a maintenance window. A key change can make clients sign in again.

1. Back up the current key and issuer configuration. Create the replacement
   certificate and key pair in Authentik. Keep the original available for rollback.
2. Set the **Crystal Bridge** OAuth2 provider's signing key to the replacement.
   Update the `signing_key` reference in the managed `crystal-bridge.yaml`
   blueprint too, so the worker retains the change. Keep the portal provider's
   separate configuration in mind before retiring a shared certificate.
3. Sign in with a regular account. Confirm that the server registers, appears
   on the phone and opens a session. The bridge refreshes its cached public
   keys when it encounters a new key ID. Once refreshed, it rejects tokens
   signed by the removed key. Other nodes may cache the old set for up to
   five minutes. Existing channels close at their token expiry.
4. If the new grant fails, restore the original provider and blueprint key
   reference and sign in again. Keep the old certificate until you have checked
   all providers that use it.

For an external issuer supporting simultaneous signing keys, publish both
before switching issuance. Leave the old key published until the last token
issued with it has expired, including the configured clock skew.

## External Authentik

Operators with an existing Authentik deployment may omit the three Authentik
services and configure the bridge with that issuer. The public descriptor and
OIDC verifier contract are unchanged.