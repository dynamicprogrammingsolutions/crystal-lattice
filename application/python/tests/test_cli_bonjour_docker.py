"""Docker Bonjour discovery integration test.

Starts the CLI in a Docker container with ``--enable-bonjour``, then runs
a discovery script in another container on the same Docker network to verify
the service is advertised via mDNS.

Marked ``integration`` + ``docker`` so it is excluded from default runs.
Run with::

    pytest application/python/tests/test_cli_bonjour_docker.py -m 'integration and docker' -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest


pytestmark = [pytest.mark.integration, pytest.mark.docker]


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "bonjour-docker"


def _ensure_docker() -> None:
    if shutil.which("docker") is None:
        pytest.skip("Docker is not available")
    result = subprocess.run(
        ["docker", "info"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode != 0:
        pytest.skip(f"Docker daemon is not available\n{result.stdout}")


def _docker_compose_cmd() -> list[str]:
    if shutil.which("docker-compose") is not None:
        return ["docker-compose"]
    return ["docker", "compose"]


def test_bonjour_discoverable_from_another_container() -> None:
    """CLI with --enable-bonjour is discoverable via mDNS from another container."""
    _ensure_docker()

    compose = [*_docker_compose_cmd(), "-p", f"bonjour-test-{uuid4().hex[:10]}"]
    try:
        subprocess.run(
            [*compose, "up", "-d", "server"], cwd=FIXTURES_DIR, check=True, timeout=180
        )
        result = subprocess.run(
            [*compose, "run", "--rm", "discoverer"],
            cwd=FIXTURES_DIR,
            capture_output=True,
            text=True,
            timeout=240,
        )
        if result.returncode:
            subprocess.run([*compose, "logs", "server"], cwd=FIXTURES_DIR, timeout=20)
            pytest.fail(f"Discovery failed: {result.stderr}")
        assert json.loads(result.stdout)["message"] == "Hello from Bonjour Server!"
    finally:
        subprocess.run(
            [*compose, "down", "--remove-orphans", "-v"],
            cwd=FIXTURES_DIR,
            check=True,
            timeout=60,
        )
