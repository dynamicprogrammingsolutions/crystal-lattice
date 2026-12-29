#!/usr/bin/env python3
"""Deploy Cloud Orchestrator from the current checkout using local settings."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from deployment_environment import load, run, ReleaseEnvironmentError  # noqa: E402


def main() -> int:
    deployment = load("cloud", ROOT)
    if deployment.explicit_revision:
        raise ReleaseEnvironmentError(
            "Cloud uses the current checkout; --sha is not supported."
        )
    deployment.require("CLOUD_ORCHESTRATOR_REMOTE", "CLOUD_ORCHESTRATOR_PUBLIC_URL")
    deployment.report(
        os.environ["CLOUD_ORCHESTRATOR_REMOTE"],
        "cloud-orchestrator and runtime images (current checkout)",
    )
    return (
        0
        if deployment.check
        else deployment.call("cloud-orchestrator/deploy/remote-docker/deploy.sh")
    )


if __name__ == "__main__":
    raise SystemExit(run(main))
