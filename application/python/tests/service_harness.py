"""Shared helpers for service lifecycle tests.

This module is test support, not a test module. It gives the macOS, Linux,
and Windows backend tests one implementation of:

- an isolated environment (``HOME``, ``CRYSTAL_SERVICES_DIR``) for CLI runs;
- a plugin-free configuration so a server starts quickly;
- invoking ``crystal-lattice service <verb> --json`` and parsing the result;
- port reservation and HTTP health checks against the real server;
- the backend-agnostic lifecycle body: install → start → health → forced
  crash → restart → stop → start → uninstall.

The lifecycle body is driven through a ``run`` callable so it works both
in-process (with an injected backend) and as real CLI subprocesses.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_HEALTH_TIMEOUT = 60.0


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


def pythonpath() -> str:
    return os.pathsep.join(
        [str(ROOT / "core" / "python"), str(ROOT / "application" / "python")]
    )


def make_env(home_dir: Path, services_dir: Path) -> dict[str, str]:
    """Environment for CLI subprocesses with isolated HOME and services root."""
    home_dir.mkdir(parents=True, exist_ok=True)
    services_dir.mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "HOME": str(home_dir),
        "USERPROFILE": str(home_dir),
        "CRYSTAL_SERVICES_DIR": str(services_dir),
        "PYTHONPATH": pythonpath(),
        "PYTHONUNBUFFERED": "1",
    }


def write_minimal_config(home_dir: Path) -> Path:
    """Write a plugin-free config using the bundled echo provider.

    The file goes to ``<home>/.crystal/config.json``, the user-level fallback
    the server finds when a project has no local config.
    """
    config_path = home_dir / ".crystal" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(
            {
                "plugin_cache_dir": str(home_dir / "cache" / "plugins"),
                "providers": {
                    "echo_default": {
                        "provider": "echo_openai_like",
                        "model": "echo-fallback",
                    }
                },
                "plugins": ["plugins.echo_openai_like_provider.EchoOpenAILikeProvider"],
                "agents": {"default": {"provider": "echo_default"}},
            }
        )
    )
    return config_path


def make_project_dir(tmp_path: Path, name: str = "project") -> Path:
    project_dir = tmp_path / name
    (project_dir / ".crystal").mkdir(parents=True)
    return project_dir


# ---------------------------------------------------------------------------
# CLI invocation
# ---------------------------------------------------------------------------


class CliResult:
    """One ``service`` verb result: exit code plus parsed ``--json`` output."""

    def __init__(self, code: int, text: str) -> None:
        self.code = code
        self.text = text

    @property
    def json(self) -> Any:
        return json.loads(self.text)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"CliResult(code={self.code}, text={self.text!r})"


def subprocess_runner(env: dict[str, str]) -> Callable[[list[str]], CliResult]:
    """Return a ``run(args)`` that invokes the real CLI in a subprocess."""

    def run(args: list[str]) -> CliResult:
        result = subprocess.run(
            [sys.executable, "-m", "agent_terminal_app", "service", *args, "--json"],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
        )
        return CliResult(
            result.returncode, result.stdout.strip() or result.stderr.strip()
        )

    return run


# ---------------------------------------------------------------------------
# Ports and health
# ---------------------------------------------------------------------------


def reserve_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def is_healthy(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/health", timeout=timeout
        ) as response:
            if response.status != 200:
                return False
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return False
    return isinstance(payload, dict) and payload.get("status") == "ok"


def wait_until(
    predicate: Callable[[], bool],
    *,
    timeout: float = DEFAULT_HEALTH_TIMEOUT,
    interval: float = 0.25,
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


def wait_for_health(port: int, timeout: float = DEFAULT_HEALTH_TIMEOUT) -> bool:
    return wait_until(lambda: is_healthy(port), timeout=timeout)


def wait_for_no_health(port: int, timeout: float = 30.0) -> bool:
    return wait_until(lambda: not is_healthy(port, timeout=0.5), timeout=timeout)


def kill_pid(pid: int) -> None:
    """Kill *pid* without giving it a chance to clean up (a crash)."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/F"], capture_output=True, check=False
        )
        return
    os.kill(pid, signal.SIGKILL)


def terminate_pid(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.1)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Lifecycle body
# ---------------------------------------------------------------------------


def run_lifecycle(
    run: Callable[[list[str]], CliResult],
    *,
    name: str,
    project_dir: Path,
    port: int,
    services_dir: Path,
    home_dir: Path,
    on_installed: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Run the full service lifecycle through *run* and assert each step.

    Returns the status document observed after uninstall. The forced crash
    (``SIGKILL`` of the server process) proves the backend's restart policy;
    the caller passes a port reserved for this test. *on_installed* runs right
    after the install step so a backend test can inspect its OS unit.
    """

    def status() -> dict[str, Any]:
        result = run(["status", "--name", name])
        assert result.code in (0, 1), result
        return result.json

    projects_file = home_dir / ".crystal" / "projects.json"
    project_key = str(project_dir.resolve())
    local_profile = project_dir / ".crystal" / "profile.json"

    # install → running
    result = run(
        [
            "install",
            "--project-dir",
            str(project_dir),
            "--name",
            name,
            "--port",
            str(port),
        ]
    )
    assert result.code == 0, result
    assert result.json["state"] == "running", result
    assert result.json["port"] == port
    assert is_healthy(port)
    if on_installed is not None:
        on_installed()

    # status → running with a live server pid
    document = status()
    assert document["state"] == "running", document
    first_pid = document["pid"]
    assert isinstance(first_pid, int) and first_pid > 0, document

    # forced crash → backend restarts the server with a new pid. Task
    # Scheduler restarts a failed task on a one-minute interval, so allow
    # for that on Windows.
    kill_pid(first_pid)
    restart_timeout = 150.0 if sys.platform == "win32" else 90.0
    restarted = wait_until(
        lambda: _restarted_with_new_pid(status, first_pid, port),
        timeout=restart_timeout,
    )
    assert restarted, status()

    # stop → not running, port closed
    result = run(["stop", "--name", name])
    assert result.code == 0, result
    assert wait_for_no_health(port)
    assert wait_until(lambda: not _processes_alive(status())), status()
    document = status()
    assert document["state"] in {"stopped", "failed"}, document

    # start → running again
    result = run(["start", "--name", name])
    assert result.code == 0, result
    assert wait_for_health(port)
    assert status()["state"] == "running"

    # uninstall → definition and process gone, workspace configuration kept
    projects_before = projects_file.read_text() if projects_file.is_file() else None
    profile_before = local_profile.read_text() if local_profile.is_file() else None
    result = run(["uninstall", "--name", name])
    assert result.code == 0, result
    assert wait_for_no_health(port)
    assert not (services_dir / name).exists()
    # Per-workspace configuration is untouched by uninstall.
    if projects_before is not None:
        assert (
            json.loads(projects_file.read_text())["projects"][project_key]
            == json.loads(projects_before)["projects"][project_key]
        )
    if profile_before is not None:
        assert local_profile.read_text() == profile_before
    return status()


def _processes_alive(document: dict[str, Any]) -> bool:
    return any(
        isinstance(document.get(key), int) and document.get(key) > 0
        for key in ("pid", "supervisor_pid")
    )


def _restarted_with_new_pid(
    status: Callable[[], dict[str, Any]], old_pid: int, port: int
) -> bool:
    document = status()
    pid = document.get("pid")
    return bool(
        isinstance(pid, int)
        and pid > 0
        and pid != old_pid
        and is_healthy(port, timeout=1.0)
    )


#: The plugin whose installation takes ``SLOW_PLUGIN_SECONDS`` to build.
SLOW_PLUGIN_DIR = Path(__file__).resolve().parent / "fixtures" / "slow-plugin"
#: How the tool names it while it installs it: the distribution name.
SLOW_PLUGIN_NAME = "slow-plugin"
SLOW_PLUGIN_SECONDS = float(os.environ.get("CRYSTAL_SLOW_PLUGIN_BUILD_SECONDS", "45"))
#: The window within which a server had to answer before its phase was reported.
OLD_STARTING_WINDOW = 30


def run_slow_start(
    run: Callable[[list[str]], CliResult],
    *,
    name: str,
    project_dir: Path,
    port: int,
    services_dir: Path,
    home_dir: Path,
) -> None:
    """Install a workspace whose first start installs a slow plugin, and assert.

    The plugin's wheel takes ``SLOW_PLUGIN_SECONDS`` to build, longer than the
    old 30-second window. While it builds, ``status`` says ``starting`` with
    the phase's words, also after that window; ``install`` keeps waiting and
    exits 0; the workspace runs. A stop and a start follow (the plugin is
    built once), then the uninstall. The caller's fixture cleans up by *name*.
    """
    del services_dir  # the environment of *run* already carries it
    config_path = home_dir / ".crystal" / "config.json"
    config = json.loads(config_path.read_text())
    config.setdefault("plugins", []).append(f"path:{SLOW_PLUGIN_DIR}")
    config_path.write_text(json.dumps(config))

    def status() -> dict[str, Any]:
        result = run(["status", "--name", name])
        assert result.code in (0, 1), result
        return result.json

    outcome: dict[str, CliResult] = {}

    def install() -> None:
        outcome["install"] = run(
            ["install", "--project-dir", str(project_dir), "--name", name, "--port", str(port)]
        )

    thread = threading.Thread(target=install, name="slow-start-install")
    thread.start()
    try:
        installing: dict[str, Any] = {}

        def plugin_is_being_installed() -> bool:
            document = status()
            if document.get("state") == "starting" and document.get("startup_plugin") == SLOW_PLUGIN_NAME:
                installing.update(document)
                return True
            return False

        assert wait_until(plugin_is_being_installed, timeout=SLOW_PLUGIN_SECONDS), status()
        assert installing["startup_phase"] == "preparing_plugins", installing
        assert installing["startup_action"] == "install", installing
        assert SLOW_PLUGIN_NAME in installing["detail"], installing

        # Past the old window the service is still starting, and not failed.
        time.sleep(OLD_STARTING_WINDOW + 1)
        document = status()
        assert document["state"] == "starting", document
        assert document["startup_plugin"] == SLOW_PLUGIN_NAME, document
        assert not is_healthy(port)
    finally:
        thread.join(timeout=SLOW_PLUGIN_SECONDS + OLD_STARTING_WINDOW + 120)
    assert not thread.is_alive(), "install did not return"

    result = outcome["install"]
    assert result.code == 0, result
    assert result.json["state"] == "running", result
    assert is_healthy(port)
    assert status()["state"] == "running"

    result = run(["stop", "--name", name])
    assert result.code == 0, result
    result = run(["start", "--name", name])
    assert result.code == 0, result
    assert status()["state"] == "running"
    result = run(["uninstall", "--name", name])
    assert result.code == 0, result


__all__ = [
    "CliResult",
    "DEFAULT_HEALTH_TIMEOUT",
    "make_env",
    "make_project_dir",
    "is_healthy",
    "kill_pid",
    "reserve_port",
    "run_lifecycle",
    "run_slow_start",
    "subprocess_runner",
    "terminate_pid",
    "wait_for_health",
    "wait_for_no_health",
    "wait_until",
    "write_minimal_config",
]
