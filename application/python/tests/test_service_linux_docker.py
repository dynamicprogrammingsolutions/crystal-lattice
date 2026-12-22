"""Linux service lifecycle verification from any host with Docker.

Starts a container with systemd as PID 1 (fixture image built from
``tests/fixtures/service-docker/``), installs the CLI from the mounted
working tree into a persistent venv, and runs the native Linux lifecycle
test inside the container as an unprivileged user. Then restarts the
container to stand in for a machine boot and proves the service starts
through lingering without anyone starting it.

Marked ``integration`` + ``docker`` + ``service`` so it is excluded from
default runs. Run from macOS, Linux, or Windows with::

    pytest application/python/tests/test_service_linux_docker.py -m 'integration and docker and service' -q

Costs: the first run pulls ``ubuntu:24.04`` and installs systemd (a few
minutes); later runs reuse the image and the venv volume.
"""

from __future__ import annotations

import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest


pytestmark = [pytest.mark.integration, pytest.mark.docker, pytest.mark.service]


ROOT = Path(__file__).resolve().parents[3]
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "service-docker"
IMAGE = "crystal-lattice-service-test:local"
VENV_VOLUME = "crystal-lattice-service-test-venv"
INNER_TEST = "application/python/tests/test_service_linux_integration.py"
TESTER = "tester"


def _ensure_docker() -> None:
    if shutil.which("docker") is None:
        pytest.skip("Docker is not available")
    result = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if result.returncode != 0:
        pytest.skip(f"Docker daemon is not available\n{result.stdout}")


def _docker(
    *args: str, timeout: float = 600.0, check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=timeout, check=False
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"docker {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}"
        )
    return result


def _exec(
    container: str,
    *args: str,
    user: str | None = None,
    env: dict[str, str] | None = None,
    cwd: str | None = None,
    timeout: float = 900.0,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    command = ["exec"]
    if user:
        command.extend(["-u", user])
    if cwd:
        command.extend(["-w", cwd])
    for key, value in (env or {}).items():
        command.extend(["-e", f"{key}={value}"])
    command.append(container)
    return _docker(*command, *args, timeout=timeout, check=check)


def _wait_for_systemd(container: str, timeout: float = 180.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = _exec(
            container, "systemctl", "show", "-p", "SystemState", "--value", check=False
        )
        state = result.stdout.strip()
        if state in {"running", "degraded"}:
            return
        time.sleep(1.0)
    raise AssertionError(
        f"systemd did not come up in {container}:\n{_exec(container, 'systemctl', '--failed', '--no-pager', check=False).stdout}"
    )


def _user_session_env(container: str) -> dict[str, str]:
    uid = _exec(container, "id", "-u", TESTER).stdout.strip()
    return {
        "HOME": f"/home/{TESTER}",
        "XDG_RUNTIME_DIR": f"/run/user/{uid}",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/bus",
        "USER": TESTER,
        "LOGNAME": TESTER,
    }


def _start_user_manager(container: str) -> None:
    """The container's stand-in for a login: start the user's manager and
    wait until ``systemctl --user`` works for the user."""
    uid = _exec(container, "id", "-u", TESTER).stdout.strip()
    _exec(container, "systemctl", "start", f"user@{uid}.service")
    env = {
        "HOME": f"/home/{TESTER}",
        "XDG_RUNTIME_DIR": f"/run/user/{uid}",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/bus",
    }
    deadline = time.monotonic() + 120.0
    while time.monotonic() < deadline:
        result = _exec(
            container,
            "systemctl",
            "--user",
            "show",
            "-p",
            "Version",
            user=TESTER,
            env=env,
            check=False,
        )
        if result.returncode == 0 and "Version=" in result.stdout:
            return
        time.sleep(1.0)
    raise AssertionError(f"systemctl --user did not become usable for {TESTER}")


def _install_cli(container: str) -> None:
    if (
        _exec(container, "test", "-x", "/opt/venv/bin/python", check=False).returncode
        != 0
    ):
        _exec(container, "python3", "-m", "venv", "/opt/venv")
    _exec(
        container,
        "/opt/venv/bin/pip",
        "install",
        "-q",
        "pytest",
        "-e",
        "/workspace/core/python",
        "-e",
        "/workspace/application/python",
    )
    _exec(container, "chown", "-R", TESTER, "/opt/venv")


def _run_inner(
    container: str,
    *pytest_args: str,
    env_extra: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = {**_user_session_env(container), **(env_extra or {})}
    command = [
        "/opt/venv/bin/python",
        "-m",
        "pytest",
        INNER_TEST,
        "-q",
        "-p",
        "no:warnings",
        "-m",
        "integration and service",
        "-x",
        "-rs",
        *pytest_args,
    ]
    result = _exec(
        container,
        *command,
        user=TESTER,
        env=env,
        cwd="/workspace",
        timeout=1200,
        check=False,
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"inner pytest failed ({result.returncode}):\n{result.stdout[-6000:]}\n{result.stderr[-3000:]}"
        )
    return result


def test_linux_lifecycle_and_boot_start_in_docker() -> None:
    _ensure_docker()
    _docker("build", "-q", "-t", IMAGE, str(FIXTURE_DIR), timeout=1800)
    container = f"cl-svc-docker-{uuid.uuid4().hex[:8]}"
    _docker(
        "run",
        "-d",
        "--name",
        container,
        # systemd needs a private /run and writable cgroup access; the test
        # container is throwaway, so privileged is the simplest working setup.
        "--privileged",
        "--tmpfs",
        "/run",
        "--tmpfs",
        "/run/lock",
        "-v",
        f"{ROOT}:/workspace",
        "-v",
        f"{VENV_VOLUME}:/opt/venv",
        IMAGE,
    )
    try:
        _wait_for_systemd(container)
        _install_cli(container)
        _start_user_manager(container)

        # 1. The full lifecycle against systemd's real user manager.
        result = _run_inner(container, "-k", "systemd_service_lifecycle")
        assert "1 passed" in result.stdout, result.stdout

        # 2. Install a service and leave it; restart the container (boot).
        result = _run_inner(
            container,
            "-k",
            "boot_start",
            env_extra={"CRYSTAL_SERVICE_BOOT_PHASE": "install"},
        )
        assert "1 passed" in result.stdout, result.stdout
        _docker("restart", container, timeout=300)
        _wait_for_systemd(container)
        # No user manager is started by hand this time: lingering must do it.
        time.sleep(5)

        # 3. The service runs by itself; then clean up.
        result = _run_inner(
            container,
            "-k",
            "boot_start",
            env_extra={"CRYSTAL_SERVICE_BOOT_PHASE": "verify"},
        )
        assert "1 passed" in result.stdout, result.stdout
    finally:
        _docker("rm", "-f", container, check=False)
