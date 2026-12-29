from __future__ import annotations

import sys
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
TEST_SUPPORT = ROOT / "test"
if str(TEST_SUPPORT) not in sys.path:
    sys.path.insert(0, str(TEST_SUPPORT))
CORE_PY = ROOT / "core" / "python"
if str(CORE_PY) not in sys.path:
    sys.path.insert(0, str(CORE_PY))

from model_discovery_stub import offline_model_discovery  # noqa: E402,F401
from network_fence import fence_off_external_network  # noqa: E402,F401
from repo_test_env import load_repo_root_env  # noqa: E402
from runtime_env_reset import (  # noqa: E402,F401
    reset_runtime_env_overlay_between_tests,
)

load_repo_root_env()


# The release environment -------------------------------------------------------
# No test reads the developer's release environment (~/.config/crystal-lattice
# /*-release.env) or inherits one exported in the shell: a test that needs a
# value sets it, as a test of a complaint leaves it out.

RELEASE_ENVIRONMENT_NAMES = (
    "CRYSTAL_APPLE_KEY_ID",
    "CRYSTAL_APPLE_ISSUER_ID",
    "CRYSTAL_APPLE_KEY_PATH",
    "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST",
    "CRYSTAL_LATTICE_WINDOWS_BUILD_USER",
    "CRYSTAL_LATTICE_WINDOWS_BUILD_PORT",
    "CRYSTAL_LATTICE_WINDOWS_BUILD_KEY",
)


@pytest.fixture(autouse=True)
def release_environment_of_a_test(tmp_path, monkeypatch):
    monkeypatch.setenv("CRYSTAL_LATTICE_CONFIG_DIR", str(tmp_path / "crystal-lattice"))
    for name in RELEASE_ENVIRONMENT_NAMES:
        monkeypatch.delenv(name, raising=False)
    yield
