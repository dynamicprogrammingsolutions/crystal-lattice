#!/usr/bin/env python3
"""Deploy the bridge; package-local orchestration with shared environment loading."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from deployment_environment import load, run, ReleaseEnvironmentError  # noqa: E402


def main() -> int:
    deployment = load("bridge", ROOT)
    deployment.require("BRIDGE_REMOTE", "BRIDGE_PUBLIC_URL")
    if os.environ.get("BRIDGE_REMOTE_ENV_FILE"):
        deployment.require("BRIDGE_REMOTE_DIR", "BRIDGE_COMPOSE_PROJECT")
    else:
        deployment.require("BRIDGE_TOKEN_SECRET")
        if deployment.explicit_revision:
            raise ReleaseEnvironmentError("--sha requires a prepared Compose project.")
    os.environ["BRIDGE_DEPLOY_REVISION"] = deployment.revision
    deployment.report(os.environ["BRIDGE_REMOTE"], "bridge")
    return (
        0
        if deployment.check
        else deployment.call("bridge-elixir/deploy/remote-docker/deploy.sh")
    )


if __name__ == "__main__":
    raise SystemExit(run(main))
