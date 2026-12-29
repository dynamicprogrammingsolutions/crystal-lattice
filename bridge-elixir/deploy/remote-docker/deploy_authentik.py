#!/usr/bin/env python3
"""Apply this installation's base or portal-enabled Authentik profile."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from deployment_environment import load, run, ReleaseEnvironmentError  # noqa: E402


def main() -> int:
    deployment = load("authentik", ROOT)
    deployment.require(
        "BRIDGE_REMOTE",
        "BRIDGE_PUBLIC_URL",
        "BRIDGE_REMOTE_DIR",
        "BRIDGE_REMOTE_ENV_FILE",
        "BRIDGE_COMPOSE_PROJECT",
        "BRIDGE_AUTHENTIK_PROFILE",
    )
    profile = os.environ["BRIDGE_AUTHENTIK_PROFILE"]
    if profile not in ("base", "portal"):
        raise ReleaseEnvironmentError(
            "BRIDGE_AUTHENTIK_PROFILE must be base or portal."
        )
    if profile == "portal":
        deployment.require("BRIDGE_ADMIN_URL", "BRIDGE_ADMIN_IMAGE")
    os.environ["BRIDGE_DEPLOY_REVISION"] = deployment.revision
    os.environ["BRIDGE_ADMIN_REVISION"] = deployment.revision
    deployment.report(os.environ["BRIDGE_REMOTE"], f"Authentik {profile} profile")
    if deployment.check:
        return 0
    status = deployment.call(
        "bridge-elixir/deploy/remote-docker/deploy.sh", "--authentik"
    )
    if status or profile == "base":
        return status
    return deployment.call("bridge-elixir/deploy/remote-docker/portal.sh", "identity")


if __name__ == "__main__":
    raise SystemExit(run(main))
