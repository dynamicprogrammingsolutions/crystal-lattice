# Remote Docker deployment

Use the same SSH target and Docker Compose project for the bridge and
Authentik. Choose the command for the change you want to deploy.

| Command | Effect on an existing installation |
|---|---|
| `npm run deploy:bridge` | Sync committed source and rebuild the bridge. Preserve the existing Authentik blueprint directory. |
| `npm run deploy:authentik` | Update the two managed sign-in blueprints in running Authentik. All services stay up. |

## Redeploy an already configured project

Prepare the host once using the [Authentik profile](authentik-deployment.md)
and the TLS instructions below. Keep its private environment, writable
Authentik mounts and backups outside the source directory. Use a stable
project name and a private Compose override with absolute data paths. Start
PostgreSQL and both Authentik services, then the bridge; wait for public OIDC
discovery before logging in.

Set up the ignored deployment settings once per checkout:

```bash
mkdir -p .crystal
cp bridge-elixir/deploy/remote-docker/configured.env.example \
  .crystal/bridge-deploy.env
chmod 600 .crystal/bridge-deploy.env
```

Edit its SSH target, public URL and remote paths. `BRIDGE_REMOTE_DIR` must
be an absolute dedicated source-only directory, initially empty.
`BRIDGE_REMOTE_ENV_FILE` and optional `BRIDGE_COMPOSE_OVERRIDE` point to
existing private files outside it. Both commands load this trusted shell file
from the checkout. Each contributor sets up their own target and SSH access.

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

## Update Authentik sign-in

Use this command on a prepared host with both Authentik services running and
the bundled `deploy/authentik/blueprints` directory mounted at
`/blueprints/custom`. The same `.crystal/bridge-deploy.env` works without an
additional administrator token. The SSH user needs access to Compose and
permission to create a backup beside the source directory. Use Bash on the
host, `tar` on both machines, `shasum` locally and `sha512sum` on the host.

Commit the sign-in changes, then run from the repository root.

```bash
npm run deploy:authentik
```

This updates `crystal-lattice-login.yaml` and `crystal-bridge.yaml` from the
checked-out commit. The command stops before replacing uncommitted local edits
or unrecognized remote versions. If it reports an unfamiliar file, check that
your checkout has the deployed Git history and review any server edits.

For changed files the command prints the backup directory, installs each
file with an atomic rename and waits for the worker to apply both. It checks
the applied file hashes, bridge health, HTTP capabilities and the public OIDC
issuer advertised by the bridge. Repeating an unchanged deployment checks the
installation without another backup. The command leaves the images, branding
assets, optional social-source files and private runtime settings alone.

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
- retain `Authorization`, `X-Crystal-Bridge-Access-Token`, `X-Crystal-Bridge-Token`, and
  `X-Crystal-Bridge-Body-Present`;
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