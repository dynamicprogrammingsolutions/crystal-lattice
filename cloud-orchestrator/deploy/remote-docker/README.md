# Remote Docker Deployment

This deployment path copies the repository paths needed by `cloud-orchestrator/`
and the Python runtime to a remote Docker host, builds the orchestrator image,
builds the Python cloud runtime image, and starts the single-node Compose
service.

Required:

- SSH access to a host with Docker and Docker Compose
- a stable public URL that reaches the orchestrator HTTP port through HTTPS or a trusted reverse proxy

From the repository root, create a protected
`~/.config/crystal-lattice/cloud-deploy.env` assignment/include file:

```bash
export CLOUD_ORCHESTRATOR_REMOTE=deploy@example-host
export CLOUD_ORCHESTRATOR_PUBLIC_URL=https://cloud.example.com
```

Then use `npm run deploy:cloud`. It calls this package's `deploy.py`; every
worktree loads the same file using the shared release environment loader.
`CRYSTAL_LATTICE_CONFIG_DIR` overrides the directory. Existing exports win.
The file can include shared assignments with `. file`; it cannot execute Bash.
 Add
`-- --config FILE` for another target or `-- --check` to validate local settings
without contacting the host. This deployment uses the current checkout; it does
not support `--sha`. The underlying script still accepts explicit environment
variables for automation.

Optional:

```bash
CLOUD_ORCHESTRATOR_REMOTE_DIR=~/cloud-orchestrator
CLOUD_ORCHESTRATOR_HOST_DATA_DIR=/var/lib/cloud-orchestrator
CLOUD_ORCHESTRATOR_CONTROL_TOKEN=replace-with-a-secret-token
CLOUD_ORCHESTRATOR_TOKEN_SECRET=replace-with-a-secret-signing-key
CLOUD_ORCHESTRATOR_DOCKER_PROXY_HOST=host.docker.internal
CLOUD_ORCHESTRATOR_DOCKER_BIND_HOST=172.17.0.1
```

After deployment:

```bash
curl -fsS https://cloud.example.com/health
```

The host data directory must be an absolute path. The orchestrator container passes this path to sibling runtime containers through Docker bind mounts.

The Python runtime image is built from a prepared plugin-owned runtime context.
The deploy script prepares that context locally, uploads it with the source
bundle, and only runs Docker builds on the remote host. The image is generic:
user config, secrets, sessions, and workspace files are supplied only through
per-instance transfer/storage at runtime.

The standard CLI also ships a bundled local-validation runtime asset copy under
`plugins/cloud-agent-app`; that plugin owns the default Dockerfile and runtime
assets used by deployment and validation.

On Linux Docker hosts, the deploy script defaults runtime port binding to `172.17.0.1` and runtime proxying to `host.docker.internal`. That keeps runtime containers reachable from the orchestrator container without publishing per-session runtime ports on all public interfaces. Override both values if your Docker bridge gateway differs.

The deploy script auto-selects:

- `docker compose` with `docker-compose.single-node.yml` on modern Docker
- `docker-compose` with `docker-compose.single-node-v2.yml` on older hosts

For the current development deployment flow, the script also removes existing
`cloud-agent-*` and `cloud-transfer-*` containers and prunes dangling Docker
images before uploading the new bundle so the host can recover disk space. This
is a temporary development workaround, not the final long-term cleanup/storage
strategy.