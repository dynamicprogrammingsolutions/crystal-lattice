# Remote Docker deployment

`deploy.sh` copies a clean Bridge service source bundle to an explicit remote
Docker host, selects the installed Compose command, builds and recreates one
bridge node, and verifies the origin and public HTTP v1 capability endpoints.

The deploy script is parameterized and safe to commit. Put target settings in
a protected user configuration file; keep SSH keys and runtime secrets outside
Git.

See [Remote Docker deployment](../../docs/remote-docker-deployment.md) for
configuration, first deployment, edge requirements, and verification.

For a prepared Authentik/bridge project, copy `configured.env.example` to
`~/.config/crystal-lattice/bridge-target.env`. Include it from each command's
`bridge-deploy.env`, `authentik-deploy.env` or `portal-deploy.env`. All commands
load their own files automatically, sharing assignment/include parsing with
the release commands. `CRYSTAL_LATTICE_CONFIG_DIR` overrides the directory;
explicit exported values take precedence. No Bash is executed from these files.

Use `npm run deploy:bridge`, `deploy:authentik` or `deploy:portal` for that
component. The root scripts call the package's own entry points, not a central
dispatcher. Use `-- --config FILE` for another target, `-- --sha COMMIT` for a
prepared project's revision, or `-- --check` for local validation.

`BRIDGE_REMOTE_ENV_FILE` selects the small sync/Compose mode; private files and
identity data must be outside its dedicated source directory. Local script
coverage and real remote deployment/browser/CLI/SDK acceptance verify this
mode. Host DNS/TLS/swap setup remains a one-time operator task.

Use [the portal helper](../../docs/remote-docker-deployment.md#add-the-administration-portal)
for the separately versioned administration service and managed enrollment
flows. It uses the existing prepared Compose project and a preloaded image.
