#!/usr/bin/env python3
"""Deploy the prepared account portal image with the matching identity profile."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from deployment_environment import load, run, ReleaseEnvironmentError  # noqa: E402


def main() -> int:
    deployment = load("portal", ROOT)
    deployment.require(
        "BRIDGE_REMOTE",
        "BRIDGE_PUBLIC_URL",
        "BRIDGE_REMOTE_DIR",
        "BRIDGE_REMOTE_ENV_FILE",
        "BRIDGE_COMPOSE_PROJECT",
        "BRIDGE_ADMIN_URL",
        "BRIDGE_ADMIN_IMAGE",
    )
    if os.environ.get("BRIDGE_AUTHENTIK_PROFILE") != "portal":
        raise ReleaseEnvironmentError(
            "Set BRIDGE_AUTHENTIK_PROFILE=portal for portal deployment."
        )
    os.environ["BRIDGE_ADMIN_REVISION"] = deployment.revision
    deployment.report(os.environ["BRIDGE_REMOTE"], "bridge-admin")
    return (
        0
        if deployment.check
        else deployment.call("bridge-elixir/deploy/remote-docker/portal.sh", "up")
    )


if __name__ == "__main__":
    raise SystemExit(run(main))
