"""Environment captured for a service session.

launchd agents and systemd user units do not load the shell profile, so the
server started by a service would otherwise run without ``PATH`` and without
the variables the ``crystal-lattice`` launcher exported before starting
Python. The definition therefore records an allowlist of non-secret values.

Secrets are never recorded: they come from the dotenv chain the application
already loads (``.crystal/.env`` in the project, the config directory's
``.env``, and ``~/.crystal/.env``).
"""

from __future__ import annotations

import os
import re
from typing import Mapping
from urllib.parse import urlsplit

# Shell and locale variables the server and the tools it runs need.
_GENERAL_ALLOWLIST = (
    # The service runs as the installing user; recording HOME keeps the
    # application's user-level files (~/.crystal) the same under a service
    # manager as in an interactive session.
    "HOME",
    "USERPROFILE",
    "PATH",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TMPDIR",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "NO_PROXY",
    "no_proxy",
)

# Variables the Crystal Lattice launcher exports before starting Python.
# Recording them lets the launch command reproduce this installation
# (development, bundled runtime, or source layout).
_LAYOUT_ALLOWLIST = (
    "PYTHONPATH",
    "CRYSTAL_RUNTIME_LAYOUT",
    "CRYSTAL_PLUGIN_PYTHON",
    "CRYSTAL_PREINSTALLED_PLUGIN_MANIFEST",
    "CRYSTAL_PIP_CONSTRAINT",
    "CRYSTAL_SERVICES_DIR",
)

# Proxy variables are recorded only when the value carries no credentials.
_PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)

_SECRET_NAME_RE = re.compile(
    r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH|PRIVATE", re.IGNORECASE
)


def _proxy_has_credentials(value: str) -> bool:
    try:
        parts = urlsplit(value if "://" in value else f"http://{value}")
    except ValueError:
        return True
    return "@" in (parts.netloc or "")


def is_secret_name(name: str) -> bool:
    """Return ``True`` when *name* looks like it holds a secret."""
    return bool(_SECRET_NAME_RE.search(name))


def capture_environment(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return the allowlisted, non-secret environment values to record.

    Values whose names look like secrets are dropped even when allowlisted,
    and proxy values with embedded credentials are dropped as well.
    """
    source = os.environ if environ is None else environ
    captured: dict[str, str] = {}
    for name in (*_GENERAL_ALLOWLIST, *_LAYOUT_ALLOWLIST, *_PROXY_VARIABLES):
        if is_secret_name(name):
            continue
        value = source.get(name)
        if not isinstance(value, str) or not value:
            continue
        if name in _PROXY_VARIABLES and _proxy_has_credentials(value):
            continue
        captured[name] = value
    return captured


__all__ = ["capture_environment", "is_secret_name"]
