"""CLI-level tests for project port resolution.

These launch the real ``crystal-lattice`` server command as a subprocess
with an isolated ``HOME`` so ``~/.crystal/projects.json`` is a test file.
They prove, through the public command, that a configured port is honored
and a busy configured port is a clear failure instead of a silent switch to
another port.

Marked ``integration`` so they are excluded from default runs. Run with::

    pytest application/python/tests/test_cli_port_resolution.py -m integration -q
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.integration


ROOT = Path(__file__).resolve().parents[3]


def _make_env(home_dir: Path) -> dict[str, str]:
    return {
        **os.environ,
        "HOME": str(home_dir),
        "USERPROFILE": str(home_dir),
        "PYTHONPATH": os.pathsep.join(
            [
                str(ROOT / "core" / "python"),
                str(ROOT / "application" / "python"),
            ]
        ),
        "PYTHONUNBUFFERED": "1",
    }


def _listen(address: str, port: int) -> socket.socket:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((address, port))
    server.listen(1)
    return server


def _reserve_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _leave_time_wait_on(port: int) -> None:
    """Leave a server-side ``TIME_WAIT`` tuple on *port* (see test_project_profile)."""
    server = _listen("127.0.0.1", port)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(("127.0.0.1", port))
    connection, _ = server.accept()
    server.close()
    connection.close()
    client.close()


def _write_projects_file(home_dir: Path, project_dir: Path, port: int) -> str:
    projects_file = home_dir / ".crystal" / "projects.json"
    projects_file.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(
        {
            "projects": {
                str(project_dir.resolve()): {
                    "name": "port-test",
                    "port": port,
                    "bridge_server_id": "port-test-id",
                }
            }
        },
        indent=2,
    )
    projects_file.write_text(text)
    return text


def _write_minimal_config(home_dir: Path) -> Path:
    """Write a plugin-free config so startup does not install plugins.

    The isolated ``HOME`` has no warm plugin cache; the bundled echo
    provider keeps the server start fast and the test about port
    resolution.
    """
    config_path = home_dir / "config.json"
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


def _run_to_completion(*cli_args: str, cwd: Path, env: dict[str, str]) -> Any:
    return subprocess.run(
        [sys.executable, "-m", "agent_terminal_app", *cli_args],
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    )


def _wait_for_health(
    base_url: str, process: subprocess.Popen[str], timeout: float = 60.0
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"{base_url}/api/hello", timeout=2) as response:
                if response.status == 200:
                    return True
        except (OSError, ValueError):
            time.sleep(0.25)
    return False


def _terminate(process: subprocess.Popen[str]) -> None:
    if process.poll() is None:
        process.send_signal(signal.SIGTERM)
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=15)


def test_server_with_busy_cli_port_exits_with_clear_error(tmp_path: Path) -> None:
    """``--port`` on a busy port fails; no other port is chosen."""
    home_dir = tmp_path / "home"
    workspace = tmp_path / "workspace"
    home_dir.mkdir()
    workspace.mkdir()
    port = _reserve_port()
    listener = _listen("127.0.0.1", port)
    try:
        result = _run_to_completion(
            "--server",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            cwd=workspace,
            env=_make_env(home_dir),
        )
    finally:
        listener.close()

    output = result.stdout + result.stderr
    assert result.returncode == 2, output
    assert f"Port {port}" in result.stderr
    assert "--port" in result.stderr
    assert "Traceback" not in output
    assert "HTTP:" not in result.stdout


def test_server_with_busy_stored_port_fails_and_keeps_stored_port(
    tmp_path: Path,
) -> None:
    """A busy port stored in ``~/.crystal/projects.json`` fails and is not replaced."""
    home_dir = tmp_path / "home"
    workspace = tmp_path / "workspace"
    home_dir.mkdir()
    workspace.mkdir()
    port = _reserve_port()
    original = _write_projects_file(home_dir, workspace, port)
    listener = _listen("0.0.0.0", port)
    try:
        result = _run_to_completion(
            "--server",
            "--host",
            "127.0.0.1",
            cwd=workspace,
            env=_make_env(home_dir),
        )
    finally:
        listener.close()

    output = result.stdout + result.stderr
    assert result.returncode == 2, output
    assert f"Port {port}" in result.stderr
    assert "projects.json" in result.stderr
    assert "Traceback" not in output
    projects_file = home_dir / ".crystal" / "projects.json"
    assert projects_file.read_text() == original


def test_server_reuses_stored_port_after_time_wait(tmp_path: Path) -> None:
    """Regression: ``TIME_WAIT`` sockets from a previous run do not change the port.

    Before the fix the stored port looked busy on the next start, another
    port was selected and persisted, and the configured port was gone.
    """
    home_dir = tmp_path / "home"
    workspace = tmp_path / "workspace"
    home_dir.mkdir()
    workspace.mkdir()
    port = _reserve_port()
    _write_projects_file(home_dir, workspace, port)
    config_path = _write_minimal_config(home_dir)
    _leave_time_wait_on(port)

    stdout_file = tmp_path / "stdout.log"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "agent_terminal_app",
            "--server",
            "--host",
            "127.0.0.1",
            "--config",
            str(config_path),
            "--no-log-file",
        ],
        cwd=str(workspace),
        env=_make_env(home_dir),
        stdout=open(stdout_file, "w"),
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        assert _wait_for_health(
            f"http://127.0.0.1:{port}", process
        ), stdout_file.read_text()
    finally:
        _terminate(process)

    assert f"http://127.0.0.1:{port}" in stdout_file.read_text()
    projects_file = home_dir / ".crystal" / "projects.json"
    assert (
        json.loads(projects_file.read_text())["projects"][str(workspace.resolve())][
            "port"
        ]
        == port
    )
