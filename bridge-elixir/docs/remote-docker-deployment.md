# Remote Docker deployment

Use the same SSH target and Docker Compose project for the bridge and
Authentik. Choose the command for the change you want to deploy.

| Command | Effect on an existing installation |
|---|---|
| `npm run deploy:bridge` | Sync committed source and rebuild the bridge. Preserve the existing Authentik blueprint directory. |
| `npm run deploy:authentik` | Update the configured identity profile: base blueprints, plus enrollment and providers for a portal installation. |
| `npm run deploy:portal` | Recreate the account portal using its prepared image and matching identity revision. |

## Redeploy an already configured project

Prepare the host once using the [Authentik profile](authentik-deployment.md)
and the TLS instructions below. Keep its private environment, writable
Authentik mounts and backups outside the source directory. Use a stable
project name and a private Compose override with absolute data paths. Start
PostgreSQL and both Authentik services, then the bridge; wait for public OIDC
discovery before logging in.

Set up a shared target once per user:

```bash
mkdir -p ~/.config/crystal-lattice
cp bridge-elixir/deploy/remote-docker/configured.env.example \
  ~/.config/crystal-lattice/bridge-target.env
chmod 600 ~/.config/crystal-lattice/bridge-target.env
```

Each package entry point loads its own file from that directory:

| Command | File |
|---|---|
| `deploy:bridge` | `bridge-deploy.env` |
| `deploy:authentik` | `authentik-deploy.env` |
| `deploy:portal` | `portal-deploy.env` |

Create the files for the commands you use. Each can include the shared target:

```bash
. "$HOME/.config/crystal-lattice/bridge-target.env"
```

Use `CRYSTAL_LATTICE_CONFIG_DIR` to select another configuration directory,
following the release commands' convention. Files contain assignments, optional
`export`, and `. file` or `source file` includes. Values can use `$NAME` and
`${NAME}`. These are configuration files, not executable Bash scripts: functions
and command substitution are not executed. Keep them protected with mode `0600`.
Existing non-empty environment values win; no manual `source` step is needed.
A missing optional file is acceptable when the required values are exported.

Choose `BRIDGE_AUTHENTIK_PROFILE=base` for a standalone issuer or `portal` for
an installation with the account portal. The portal profile also needs
`BRIDGE_ADMIN_URL` and `BRIDGE_ADMIN_IMAGE`. Shared settings may include an
assignment-only private target file using an absolute path. Public tools do
not require a private repository. Root entry points use Python 3.10+; environment
loading uses its standard library and needs no virtual environment.

Use `-- --config /path/to/another.env` to choose another target. Use
`-- --sha <commit>` to deploy a committed revision to a prepared project.
`-- --check` validates local settings and prints the target, revision and scope
without contacting the server. There is no checkout-local configuration fallback.

Edit its SSH target, public URL and remote paths. `BRIDGE_REMOTE_DIR` must
be an absolute dedicated source-only directory, initially empty.
`BRIDGE_REMOTE_ENV_FILE` and optional `BRIDGE_COMPOSE_OVERRIDE` point to
existing private files outside it. Each contributor sets up their own target
and SSH access. Do not copy deployment settings into each worktree.

Run the bridge command from the repository root after committing bridge changes.

```bash
npm run deploy:bridge
```

The command syncs the checked-out Git commit, validates Compose, builds
`bridge`, and runs `up -d --no-deps --wait bridge`. It removes stale source
files but refuses to adopt a nonempty directory or a directory belonging to
another project. The first sync seeds the blueprint directory if it is missing.
Later bridge syncs leave it alone, including any operator-managed social sources.
An installed `deploy/authentik/portal/` directory is also preserved. Its
policies, Compose file and matching portal image need a coordinated release.
Neither of the commands above updates the portal.
A failed build leaves the running service in place.
The host needs Linux, rsync, curl and the Docker Compose plugin with `--wait`
support; the caller needs Git, rsync, SSH, Python 3 and curl.

Changing local source requires a commit before redeploying this mode. Keep
private configuration outside the synced tree and back up the database and
signing material. DNS, Nginx, certificates, swap and manual rollback are
host preparation, not responsibilities of the sync command. Observe memory,
swap activity and response times when building/deploying on a shared host.

When replacing a bridge hostname, update server configurations and saved app
URLs. Previously paired servers must log in if the replacement requires
account authentication.

## Add the administration portal

Use the existing SSH target and prepared Compose project with the standard
`deploy/authentik/compose.yml`. The login service, bridge and database must
already be running. Use the bridge address for the website and an independent
HTTPS hostname for Authentik. Existing separate operator sites can keep their
own hostname and proxy directly to port 4100. Keep the private environment and override
outside the synchronized source, alongside a dedicated `portal-releases`
directory. The deployment account needs `flock`, Bash, GNU tar and access
to the Docker Compose plugin. Check `docker compose version` as that user.

1. Back up [identity data, keys and configuration](authentik-deployment.md#backup-and-rollback).
   Choose an active regular operator with a mailbox. Reserve a window for
   the identity service restart. Build the portal for the target architecture
   from the same commit, for example `docker build -t crystal-admin:release bridge-admin`.
   Load or pull that image on the target before running the helper.
2. Set `BRIDGE_AUTHENTIK_PROFILE=portal`, `BRIDGE_ADMIN_URL` and
   `BRIDGE_ADMIN_IMAGE` in your local deployment file. In the **remote** private environment, set
   `AUTHENTIK_URL` to the issuer and both `BRIDGE_ADMIN_URL` and
   `BRIDGE_PUBLIC_URL` to the same bridge HTTPS origin without a trailing slash.
   For a separate operator site, keep its own origin in `BRIDGE_ADMIN_URL`. Add the [SMTP and registration
   settings](ec2-single-host.md#add-the-administration-portal) there. Generate
   independent random values for `BRIDGE_ADMIN_SECRET` (`openssl rand -hex 64`),
   `BRIDGE_ADMIN_CLIENT_SECRET` and `BRIDGE_ADMIN_ACTION_KEY` (each with
   `openssl rand -hex 32`). Keep these stable. Protect the file with mode `0600`.
3. For a shared address, set `BRIDGE_SHARED_ORIGIN=true` in the remote
   environment and deploy the current bridge first. The portal helper requires
   `relay_policy` to be `data-only` at `/bridge/v1/capabilities`. Keep that
   setting on every relay node. Cookie forwarding and browser redirects from
   connected servers are incompatible with hosting the portal on this origin.
4. Install `deploy/remote-docker/nginx-portal-locations.conf` on the gateway
   outside the automatically loaded `conf.d` directory. Keep the upgrade map
   from `nginx-site.example`. Replace the bridge TLS server's `location /`
   block with the following directives, substituting the private upstreams.

```nginx
access_log off;
error_log /dev/null;
set $bridge_origin 127.0.0.1:4000;
set $portal_origin 127.0.0.1:4100;
include /etc/nginx/snippets/nginx-portal-locations.conf;
```

In the Authentik TLS server add `location = / { return 302 https://bridge.example.com/; }`
with your actual bridge hostname. Keep the existing issuer proxy for every
other path. Validate with `sudo nginx -t` before reloading. The portal pages
become available after the portal starts. Keep `/health` on the bridge and
check the portal at `/api/public`.

Install the configured identity profile using the saved local settings.

```bash
npm run deploy:authentik
```

For the first installation only, load `AUTHENTIK_URL` and
`AUTHENTIK_BOOTSTRAP_TOKEN` from your private issuer settings in the local
terminal. Use Python 3.11 with `requests`. Replace `operator` with the exact
username. The command creates a new file and refuses to overwrite an existing
one. Use a separate path per deployment.

```bash
umask 077
mkdir -p "$HOME/.config/crystal-lattice"
reader="$HOME/.config/crystal-lattice/portal-reader.env"
python bridge-elixir/deploy/authentik/portal/bootstrap.py \
  --operator operator --output "$reader"
unset AUTHENTIK_BOOTSTRAP_TOKEN
```

Transfer only the resulting `BRIDGE_ADMIN_API_TOKEN` assignment to the remote
private environment. Keep the bootstrap token out of the web container.
Start the portal and sign in at `/admin` on `BRIDGE_ADMIN_URL`.

```bash
npm run deploy:portal
```

For an application-only update load the new image, change `BRIDGE_ADMIN_IMAGE`
and run `deploy:portal`. A changed profile requires `deploy:authentik` first.
Do not repeat the one-time bootstrap. To roll back, select the previous image and set
the revision with `-- --sha <commit>` for both commands. Apply `deploy:authentik`
then `deploy:portal`, keeping your original secrets. Changing registration or SMTP also
requires reapplying the identity settings. The helper leaves public routing,
certificates and host capacity to the operator.

For later Compose commands, read the active revision from `portal-releases/current`
beside the private runtime file. Set `PORTAL_RELEASE` to the absolute directory
`portal-releases/<revision>`. Use `<revision>.override.yml` after the host
override. With social login enabled, also include `bridge-social.env` as a
second environment file and `<revision>.social.yml` as the last override.
Both generated overrides live in `portal-releases/`.

## Enable Apple and Google for the portal

Use the [Apple and Google registration steps](authentik-deployment.md#social-login).
Keep both return URLs on the existing public issuer. Before changing the
issuer, back up PostgreSQL, the runtime settings and identity mounts. Check
for collisions across usernames and email addresses. Existing accounts keep
their identifiers. Ordinary password users without email verify a mailbox
on sign-in. The bootstrap administrator can use `akadmin` without email.
Apply the issuer profile and matching portal image together. During a mixed
version rollout, invitation creation can be unavailable until both are updated.

Use the pinned Authentik version on a dedicated issuer. The base profile
mounts its credential filter at `/data/user_settings.py`. The portal supplies
its own settings there and loads the same filter from `/data/crystal_logging.py`.
Preserve any custom settings before applying the profile. For an existing
portal deployment, apply the matching identity release to update the filter.
A bridge-only deployment leaves the running issuer unchanged. A portal-enabled
identity update recreates the two issuer services with the matching profile.

Create `bridge-social.env` beside the remote private runtime environment file.
Set mode `0600`. Use Compose environment syntax with one assignment per line
for `BRIDGE_GOOGLE_CLIENT_ID`, `BRIDGE_GOOGLE_CLIENT_SECRET`,
`BRIDGE_APPLE_SERVICES_ID`, `BRIDGE_APPLE_TEAM_ID`, `BRIDGE_APPLE_KEY_ID` and
`BRIDGE_APPLE_PRIVATE_KEY`. Supply the PEM contents in a quoted multiline
value. Only the two Authentik containers receive the provider credentials.

Keep the same target, portal URL and image in the saved configuration. Run
`npm run deploy:authentik` from the checkout.
Allow a brief interruption to login. The command keeps the private overrides
and imports the three portal blueprints and both social sources. It selects
both on the managed sign-in screen. Keep the protected file in place for later
updates. Never put a private key in the source tree or print the rendered
Compose file. Removing the file alone does not remove existing sources from
Authentik. Before reverting to a release without the managed callback, disable
both sources in Authentik and restore a compatible profile from backup.

## Update Authentik sign-in

Use this command on a prepared host with both Authentik services running and
the bundled `deploy/authentik/blueprints` directory mounted at
`/blueprints/custom`. The shared target settings work without an additional
administrator token. The SSH user needs access to Compose and
permission to create a backup beside the source directory. Use Bash on the
host, `tar` on both machines, `shasum` locally and `sha512sum` on the host.

Commit the sign-in changes, then run from the repository root.

```bash
npm run deploy:authentik
```

This updates `crystal-lattice-login.yaml` and `crystal-bridge.yaml` from the
selected commit. The command stops before replacing uncommitted local edits
or unrecognized remote versions. If it reports an unfamiliar file, check that
your checkout has the deployed Git history and review any server edits.

For changed files the command prints the backup directory, installs each
file with an atomic rename and waits for the worker to apply both. It checks
the applied file hashes, bridge health, HTTP capabilities and the public OIDC
issuer advertised by the bridge. Repeating an unchanged deployment checks the
installation without another backup. The base update leaves the images, branding
assets, optional social-source files and private runtime settings alone.
For a portal-enabled profile the command then applies the enrollment and provider profile and may briefly interrupt login.

If verification fails after replacement, inspect the blueprint status
and the Authentik worker logs. The backup contains the prior YAML files only.
Applying a previous blueprint may leave newly created objects in Authentik.
Keep your regular [database and signing backups](authentik-deployment.md).

## Bridge-only initial setup

From the repository root:

```bash
BRIDGE_REMOTE=user@example-host \
BRIDGE_PUBLIC_URL=https://bridge.example.com \
BRIDGE_TOKEN_SECRET=replace-with-a-stable-random-secret \
./bridge-elixir/deploy/remote-docker/deploy.sh
```

`BRIDGE_TOKEN_SECRET` signs saved pairing credentials. Keep the same value
across deployments. Replacing it requires frontends to pair again.

Common optional settings:

```bash
BRIDGE_REMOTE_DIR=bridge-elixir
BRIDGE_COMPOSE_PROJECT=bridgeelixir
BRIDGE_BIND_HOST=127.0.0.1
BRIDGE_PORT=4000
SSH_OPTS="-i /absolute/path/to/key -o BatchMode=yes"
```

Use an explicit `BRIDGE_COMPOSE_PROJECT` when adopting a container created by
an older Compose installation. Every later deployment must use the same
project name.

`BRIDGE_BIND_HOST=127.0.0.1` is appropriate when Nginx or another edge on the
same host is the only public entry point. Keep `0.0.0.0` only when direct
trusted-network access to the Cowboy port is intentional.

## Gitignored wrapper

A machine-specific wrapper can persist concrete values while the reusable
script remains committed:

```bash
#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
secret_file="${repo_root}/.crystal/bridge-token-secret"

if [[ ! -s "$secret_file" ]]; then
  umask 077
  openssl rand -hex 32 >"$secret_file"
fi

BRIDGE_REMOTE=user@example-host \
BRIDGE_PUBLIC_URL=https://bridge.example.com \
BRIDGE_COMPOSE_PROJECT=bridgeelixir \
BRIDGE_BIND_HOST=127.0.0.1 \
BRIDGE_TOKEN_SECRET="$(<"$secret_file")" \
SSH_OPTS="-i ${HOME}/.ssh/bridge.pem -o BatchMode=yes" \
"${repo_root}/bridge-elixir/deploy/remote-docker/deploy.sh"
```

Keep the wrapper and secret file outside Git with permissions `0700` and
`0600`, respectively. Back up the signing secret securely: losing it makes
existing saved pairings unverifiable after the next deployment.

## Deployment behavior

The command:

1. requires the stable signing secret and the committed Mix lockfile;
2. archives the Bridge service without local builds or dependency caches;
3. uploads the source and a private runtime environment file;
4. cleans the previous remote source tree so removed files cannot linger;
5. selects `docker compose` or `docker-compose`;
6. builds before replacing the running single-node container;
7. waits for origin health and HTTP v1 capabilities;
8. verifies the public health and capability endpoints.

Set `BRIDGE_VERIFY_LARGE_BODY=1` to require a 1.2 MB request to pass the public
edge and reach the bridge. A `413` response indicates that the edge request
limit is too small.

Set `BRIDGE_RUN_EXTERNAL_E2E=1` to run the frontend SDK bridge E2E against the
deployed public endpoint after the deployment checks pass.

## Edge requirements

An internet-facing bridge requires HTTPS/WSS. The edge must:

- forward WebSocket upgrades, query strings, and all HTTP methods;
- retain `Authorization`, `Idempotency-Key`, `X-Crystal-Bridge-Access-Token`,
  `X-Crystal-Bridge-Token`, and `X-Crystal-Bridge-Body-Present`;
- accept bodies up to the configured bridge limit;
- disable request/response buffering for streamed transfer paths;
- disable caching;
- use timeouts at least as long as the bridge transfer timeout.

See `deploy/remote-docker/nginx-site.example` for a complete Nginx example.

After changing Nginx:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## Verification

```bash
curl -fsS https://bridge.example.com/health
curl -fsS https://bridge.example.com/bridge/v1/capabilities
```

The capability response advertises HTTP protocol version 1. For full hosted
verification:

```bash
BRIDGE_E2E_MODE=external \
BRIDGE_E2E_URL=wss://bridge.example.com/ws/websocket \
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge
```

External mode verifies legacy WebSocket, HTTP-only, and hybrid operation
without restarting the independently managed bridge.