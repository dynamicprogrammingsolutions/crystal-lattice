from __future__ import annotations

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Iterator

import pytest


pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[3]
PLUGIN_ROOT = ROOT / "plugins" / "anthropic-compatible"


@contextmanager
def _anthropic_models_server() -> Iterator[tuple[str, list[str]]]:
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            requests.append(self.path)
            if self.path.startswith("/v1/models"):
                payload = json.dumps(
                    {
                        "data": [
                            {
                                "id": "claude-local-fixture",
                                "display_name": "Claude Local Fixture",
                            }
                        ]
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            self.send_error(404)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        yield f"http://{host}:{port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _wait_for_output(
    output_path: Path,
    process: subprocess.Popen[bytes],
    expected: str,
    *,
    timeout: float,
) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        output = output_path.read_text(encoding="utf-8", errors="replace")
        if expected in output:
            return output
        if process.poll() is not None:
            raise AssertionError(
                f"terminal exited before {expected!r} appeared:\n{output}"
            )
        time.sleep(0.1)
    output = output_path.read_text(encoding="utf-8", errors="replace")
    raise AssertionError(f"terminal did not emit {expected!r}:\n{output}")


def test_alphabetical_anthropic_default_agent_starts_without_sdk_collision(
    tmp_path: Path,
) -> None:
    with _anthropic_models_server() as (base_url, requests):
        plugin_cache = tmp_path / "plugin-cache"
        config_path = tmp_path / "config.json"
        config_path.write_text(
            json.dumps(
                {
                    "plugin_cache_dir": str(plugin_cache),
                    "plugins": [f"path:{PLUGIN_ROOT}"],
                    "providers": {
                        "anthropic": {
                            "provider": "anthropic",
                            "api_key": "local-test-key",
                            "base_url": base_url,
                            "model": "claude-local-fixture",
                            "max_retries": 0,
                        }
                    },
                    "agents": {
                        "z-other": {"provider": "anthropic"},
                        "claude-anthropic": {"provider": "anthropic"},
                    },
                }
            ),
            encoding="utf-8",
        )
        output_path = tmp_path / "terminal-output.log"
        env = {
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                [
                    str(ROOT / "application" / "python"),
                    str(ROOT / "core" / "python"),
                    os.environ.get("PYTHONPATH", ""),
                ]
            ).rstrip(os.pathsep),
        }
        command = [
            sys.executable,
            "-c",
            "import httpcore2; from agent_terminal_app.__main__ import main; main()",
            "--console",
            "--no-tty",
            "--config",
            str(config_path),
            "--sessions-dir",
            str(tmp_path / "sessions"),
            "--no-log-file",
            "--log-level",
            "INFO",
        ]
        with output_path.open("wb") as output:
            process = subprocess.Popen(
                command,
                cwd=tmp_path,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
        try:
            observed = _wait_for_output(
                output_path,
                process,
                "Session started",
                timeout=180,
            )
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=15)

        output = output_path.read_text(encoding="utf-8", errors="replace")
        assert process.returncode == 0
        assert "anthropic model discovery failed" not in observed
        assert "SyncHttpxClientWrapper" not in output
        assert "default_ssl_context()" not in output
        assert any(path.startswith("/v1/models") for path in requests)
        assert list(plugin_cache.glob("anthropic-compatible@*/anthropic-*.dist-info"))
        assert list(plugin_cache.glob("anthropic-compatible@*/httpx2-2.9.1.dist-info"))
