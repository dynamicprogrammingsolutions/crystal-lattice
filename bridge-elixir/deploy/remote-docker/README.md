# Remote Docker deployment

`deploy.sh` copies a clean Bridge service source bundle to an explicit remote
Docker host, selects the installed Compose command, builds and recreates one
bridge node, and verifies the origin and public HTTP v1 capability endpoints.

The deploy script is parameterized and safe to commit. Put concrete hostnames,
SSH identities, and the stable signing secret in a gitignored local wrapper.

See [Remote Docker deployment](../../docs/remote-docker-deployment.md) for
configuration, first deployment, edge requirements, and verification.

For a prepared Authentik/bridge project, copy `configured.env.example` to
`.crystal/bridge-deploy.env` at the repository root and fill in the target.
Both npm commands load that ignored file automatically. Use `npm run deploy:bridge`
for the bridge service and [npm run deploy:authentik](../../docs/remote-docker-deployment.md#update-authentik-sign-in)
for the managed login blueprints. Both use the same `deploy.sh` entry point.
`BRIDGE_REMOTE_ENV_FILE` selects the small sync/Compose mode; private files and
identity data must be outside its dedicated source directory. Local script
coverage and real remote deployment/browser/CLI/SDK acceptance verify this
mode. Host DNS/TLS/swap setup remains a one-time operator task.

Use [the portal helper](../../docs/remote-docker-deployment.md#add-the-administration-portal)
for the separately versioned administration service and managed enrollment
flows. It uses the existing prepared Compose project and a preloaded image.
