# Authentik deployment files

This directory contains the Compose profile, configuration example,
blueprints and optional AWS helpers.

Follow [Authentik deployment](../../docs/authentik-deployment.md) for setup,
credentials, callbacks and backups, or the
[single-server EC2 installation guide](../../docs/ec2-single-host.md)
for a complete AWS installation.

For account administration, see [Manage bridge users](../../docs/authentik-users.md).

Brand assets are derived from `docs_site/source/assets/brand/`. Regenerate them
from the repository root with:

```bash
python bridge-elixir/deploy/authentik/generate-branding.py
```

The sign-in blueprint and read-only media bind mount provision new installations.
For a running installation whose Compose profile has not yet been updated,
`apply-branding.py` can run under `ak shell`. Copy the `branding` directory into
the server container as `/tmp/crystal-lattice-branding`, then pass the script on
standard input. It saves the previous Brand settings and default flow title in
`/data/backups/crystal-lattice-branding/` before applying the identity. Treat those
backups as private operational files. The separate sign-in blueprint configures
the account-switch flow.

## Check the social sign-in chooser

From the repository root with Docker Compose, Python `requests` and Playwright
Chromium installed, run the disposable browser test.

```bash
.venv/bin/python bridge-elixir/deploy/tests/social_chooser.py
```

It imports the optional source example with dummy values, selects both
sources on the identification stage and checks both sign-in screens and
local password login. It does not authenticate with Apple or Google.
