from __future__ import annotations

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import socket
import sys
import threading
from typing import Any, Iterator
from urllib.parse import parse_qs, urlparse

import pytest

from agent_app.application_future import AgentApplication
from agent_app.events import InMemoryEventStore
from agent_terminal_app import terminal
from agent_terminal_app.terminal_app import TerminalApplication


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class _TokenServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _TokenHandler)
        self.requests: list[dict[str, Any]] = []


class _TokenHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        server = self.server
        assert isinstance(server, _TokenServer)
        length = int(self.headers.get("Content-Length") or "0")
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        server.requests.append(payload)
        body = json.dumps(
            {
                "access_token": "application-access-canary",
                "refresh_token": "application-refresh-canary",
                "expires_in": 3600,
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        _ = (format, args)


@contextmanager
def token_server() -> Iterator[_TokenServer]:
    server = _TokenServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _config(
    tmp_path: Path,
    issuer: _TokenServer,
    *,
    callback_port: int,
) -> Path:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "anthropic_fixture": {
                        "provider": "anthropic",
                        "auth_mode": "oauth",
                        "model": "fixture-model",
                    }
                },
                "plugins": [
                    "fixtures.anthropic_auth_test_provider.AnthropicAuthTestProvider",
                    "anthropic_auth_app.AnthropicAuthAppPlugin",
                ],
                "agents": {
                    "default": {
                        "provider": "anthropic_fixture",
                    }
                },
                "application": {
                    "anthropic_auth": {
                        "credentials_path": str(tmp_path / "auth.json"),
                        "login_timeout_seconds": 30,
                        "fixture": {
                            "client_id": "fixture-client",
                            "scopes": ["scope:one"],
                            "authorize_endpoint": (
                                f"http://127.0.0.1:{issuer.server_port}/authorize"
                            ),
                            "token_endpoint": (
                                f"http://127.0.0.1:{issuer.server_port}/token"
                            ),
                            "callback_port": callback_port,
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def _frontend(
    tmp_path: Path,
    issuer: _TokenServer,
    *,
    callback_port: int,
) -> tuple[TerminalApplication, AgentApplication, Path]:
    config = _config(tmp_path, issuer, callback_port=callback_port)
    app = AgentApplication(
        config,
        tmp_path / "sessions",
        event_store=InMemoryEventStore(),
    )
    frontend = TerminalApplication(
        config_path=config,
        session_root=tmp_path / "sessions",
        agent_app=app,
    )
    frontend.start_new_session("default")
    return frontend, app, config


@pytest.mark.asyncio
async def test_production_slash_dispatch_uses_secret_manual_continuation(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        frontend, app, _config_path = _frontend(
            tmp_path,
            issuer,
            callback_port=_free_port(),
        )
        output: list[str] = []
        manual_values: list[str] = []

        def prompt(request: dict[str, Any]) -> str:
            assert request["secret"] is True
            wrapper = app._app_plugins["anthropic_auth"]
            lifecycle = wrapper.state["_lifecycle"]
            active = lifecycle.attempts.active_status()
            assert active is not None
            authorization_url = lifecycle.attempts.authorization_url(active.login_id)
            state = parse_qs(urlparse(authorization_url).query)["state"][0]
            value = f"slash-code-canary#{state}"
            manual_values.append(value)
            return value

        try:
            await terminal._handle_slash_command(
                frontend,
                "/login anthropic method=manual",
                output.append,
                {"action_prompt": prompt},
            )
            assert issuer.requests[0]["code"] == "slash-code-canary"
            rendered = "\n".join(output)
            assert "slash-code-canary" not in rendered
            assert manual_values[0] not in rendered
            status = app.execute_application_action(
                "anthropic_auth",
                "check_status",
                {},
            )
            assert status["auth_status"]["state"] == "authenticated"
            await terminal._handle_slash_command(
                frontend,
                "/logout",
                output.append,
                {},
            )
            status = app.execute_application_action(
                "anthropic_auth",
                "check_status",
                {},
            )
            assert status["auth_status"]["state"] == "logged_out", "\n".join(output)
            assert not (tmp_path / "auth.json").exists()
        finally:
            frontend.close()


def test_public_session_callback_routes_to_backend_action(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        port = _free_port()
        frontend, app, _config_path = _frontend(
            tmp_path,
            issuer,
            callback_port=port,
        )
        try:
            started = app.execute_application_action(
                "anthropic_auth",
                "login_start",
                {
                    "method": "browser",
                    "redirect_uri": f"http://localhost:{port}/callback",
                },
            )
            authorization_url = started["authorization_url"]
            state = parse_qs(urlparse(authorization_url).query)["state"][0]
            lifecycle = app._app_plugins["anthropic_auth"].state["_lifecycle"]
            assert (
                lifecycle.listener_address(started["auth_status"]["login_id"]) is None
            )
            result = app.execute_session_action_callback(
                frontend.session_id,
                "anthropic_oauth_callback",
                f"http://localhost:{port}/callback?code=callback-code&state={state}",
                plugin_id="anthropic_auth",
            )
            assert result.result["auth_status"]["state"] == "authenticated"
            schema = app.get_session_application_ui_schema(frontend.session_id)
            browser = next(
                element
                for element in schema
                if element.get("ui_type") == "session_browser_auth"
            )
            assert browser["id"] == "anthropic_browser_login"
            assert browser["loopback_receiver"] == {
                "owner": "ui",
                "bind_host": "127.0.0.1",
                "advertised_host": "localhost",
                "ports": [port],
                "path": "/callback",
                "bind_before_start": True,
                "redirect_uri_param": "redirect_uri",
                "one_shot": True,
            }
        finally:
            frontend.close()


def test_cli_subprocess_completes_secret_manual_continuation(
    tmp_path: Path,
) -> None:
    if sys.platform == "win32":
        pytest.skip("pseudo-terminal subprocess coverage requires pexpect")
    pexpect = pytest.importorskip("pexpect")
    with token_server() as issuer:
        port = _free_port()
        config = _config(tmp_path, issuer, callback_port=port)
        env = os.environ.copy()
        repo_root = Path(__file__).resolve().parents[3]
        python_paths = [
            str(Path(__file__).resolve().parents[1]),
            str(repo_root / "core" / "python"),
            str(repo_root / "plugins" / "anthropic-auth-app" / "src"),
            str(Path(__file__).resolve().parent),
        ]
        if env.get("PYTHONPATH"):
            python_paths.append(env["PYTHONPATH"])
        env["PYTHONPATH"] = os.pathsep.join(python_paths)
        output = io.StringIO()
        child = pexpect.spawn(
            sys.executable,
            [
                "-m",
                "agent_terminal_app",
                "--config",
                str(config),
                "--sessions-dir",
                str(tmp_path / "cli-sessions"),
                "auth",
                "login",
                "anthropic",
                "--method",
                "manual",
                "--no-open",
            ],
            cwd=tmp_path,
            env=env,
            encoding="utf-8",
            timeout=30,
        )
        child.logfile_read = output
        try:
            child.expect(r"\[link\] Open Anthropic login: (http[^\r\n]+)")
            authorization_url = child.match.group(1)
            state = parse_qs(urlparse(authorization_url).query)["state"][0]
            secret = f"subprocess-code-canary#{state}"
            child.expect("Paste the callback URL or code#state: ")
            child.sendline(secret)
            child.expect(pexpect.EOF)
            child.close()
            rendered = output.getvalue()
            assert child.exitstatus == 0
            assert "subprocess-code-canary" not in rendered
            assert secret not in rendered
            assert "Anthropic subscription login is ready." in rendered
            assert issuer.requests[0]["code"] == "subprocess-code-canary"
        finally:
            if child.isalive():
                child.terminate(force=True)
