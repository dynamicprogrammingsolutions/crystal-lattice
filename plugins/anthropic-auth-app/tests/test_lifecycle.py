from __future__ import annotations

from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import threading
import time
from typing import Any, Iterator
from urllib.parse import parse_qs, urlparse

import pytest

from agent_app.application_future import AgentApplication
from agent_app.events import InMemoryEventStore
from anthropic_auth_app import (
    CredentialStore,
    LoginLifecycle,
    LoginLifecycleConfig,
    LoginLifecycleError,
    OAuthProtocolClient,
    OAuthProtocolConfig,
)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class _TokenServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _TokenHandler)
        self.requests: list[dict[str, Any]] = []
        self.responses: list[tuple[int, dict[str, Any]]] = []
        self.request_started: threading.Event | None = None
        self.release_response: threading.Event | None = None


class _TokenHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        server = self.server
        assert isinstance(server, _TokenServer)
        length = int(self.headers.get("Content-Length") or "0")
        body = self.rfile.read(length)
        server.requests.append(
            {
                "path": self.path,
                "headers": dict(self.headers.items()),
                "json": json.loads(body.decode("utf-8")),
            }
        )
        if server.request_started is not None:
            server.request_started.set()
        if server.release_response is not None:
            assert server.release_response.wait(timeout=5)
        status, payload = (
            server.responses.pop(0)
            if server.responses
            else (
                200,
                {
                    "access_token": "access-default",
                    "refresh_token": "refresh-default",
                    "expires_in": 3600,
                },
            )
        )
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        _ = (format, args)


@contextmanager
def token_server(
    responses: list[tuple[int, dict[str, Any]]] | None = None,
) -> Iterator[_TokenServer]:
    server = _TokenServer()
    server.responses.extend(responses or [])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _lifecycle(
    tmp_path: Path,
    issuer: _TokenServer,
    *,
    callback_port: int | None = None,
    timeout_seconds: int = 10,
) -> LoginLifecycle:
    port = callback_port or _free_port()
    redirect_uri = f"http://localhost:{port}/callback"
    protocol = OAuthProtocolClient(
        OAuthProtocolConfig(
            client_id="fixture-client",
            scopes=("scope:one", "scope:two"),
            authorize_endpoint=f"http://127.0.0.1:{issuer.server_port}/authorize",
            token_endpoint=f"http://127.0.0.1:{issuer.server_port}/token",
            redirect_uri=redirect_uri,
            timeout_seconds=2,
        )
    )
    return LoginLifecycle(
        tmp_path / "auth.json",
        protocol=protocol,
        config=LoginLifecycleConfig(
            callback_port=port,
            login_timeout_seconds=timeout_seconds,
        ),
    )


def _state(authorization_url: str) -> str:
    values = parse_qs(urlparse(authorization_url).query)
    return values["state"][0]


def _callback_request(
    port: int,
    target: str,
    *,
    method: str = "GET",
    host: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    connection.putrequest(method, target, skip_host=True)
    connection.putheader("Host", host or f"localhost:{port}")
    connection.endheaders()
    response = connection.getresponse()
    body = response.read()
    headers = {name.lower(): value for name, value in response.getheaders()}
    status = response.status
    connection.close()
    return status, headers, body


def _wait_until(predicate, *, timeout: float = 3) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("condition did not become true")


def test_manual_login_commit_refresh_and_logout(tmp_path: Path) -> None:
    with token_server(
        [
            (
                200,
                {
                    "access_token": "access-login",
                    "refresh_token": "refresh-login",
                    "expires_in": 3600,
                },
            ),
            (
                200,
                {
                    "access_token": "access-refreshed",
                    "refresh_token": "refresh-refreshed",
                    "expires_in": 7200,
                },
            ),
        ]
    ) as issuer:
        lifecycle = _lifecycle(tmp_path, issuer)
        started = lifecycle.start("manual")
        state = _state(started.authorization_url)

        status = lifecycle.complete_manual(
            started.status.login_id,
            f"authorization-code#{state}",
        )

        assert status.state == "authenticated"
        saved = CredentialStore(tmp_path / "auth.json").read()
        assert saved is not None
        assert saved.access_token == "access-login"
        assert saved.refresh_token == "refresh-login"
        assert saved.revision == 1
        exchange_body = issuer.requests[0]["json"]
        assert set(exchange_body) == {
            "grant_type",
            "client_id",
            "code",
            "state",
            "redirect_uri",
            "code_verifier",
        }
        assert exchange_body["grant_type"] == "authorization_code"
        assert exchange_body["client_id"] == "fixture-client"
        assert exchange_body["code"] == "authorization-code"
        assert exchange_body["state"] == state
        assert exchange_body["redirect_uri"] == lifecycle.config.redirect_uri
        assert isinstance(exchange_body["code_verifier"], str)
        assert exchange_body["code_verifier"]
        assert exchange_body["code_verifier"] != state

        refreshed = lifecycle.refresh()
        assert refreshed["state"] == "authenticated"
        assert refreshed["credential_revision"] == 2
        assert issuer.requests[1]["json"] == {
            "grant_type": "refresh_token",
            "client_id": "fixture-client",
            "refresh_token": "refresh-login",
        }
        assert lifecycle.logout()["state"] == "logged_out"
        assert CredentialStore(tmp_path / "auth.json").read() is None
        assert lifecycle.check_status()["state"] == "logged_out"
        lifecycle.close()


def test_manual_bare_code_fails_and_cleans_up(tmp_path: Path) -> None:
    with token_server() as issuer:
        lifecycle = _lifecycle(tmp_path, issuer)
        started = lifecycle.start("manual")

        status = lifecycle.complete_manual(
            started.status.login_id,
            "bare-authorization-code",
        )

        assert status.state == "failed"
        assert status.safe_error_code == "manual_bare_code_rejected"
        assert issuer.requests == []
        assert lifecycle.check_status(started.status.login_id)["state"] == "failed"
        assert CredentialStore(tmp_path / "auth.json").read() is None
        lifecycle.close()


def test_real_loopback_socket_is_strict_and_returns_fixed_safe_responses(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        port = _free_port()
        lifecycle = _lifecycle(tmp_path, issuer, callback_port=port)
        started = lifecycle.start("browser")
        state = _state(started.authorization_url)
        assert lifecycle.listener_address(started.status.login_id) == (
            "127.0.0.1",
            port,
        )

        assert (
            _callback_request(
                port, f"/callback?code=x&state={state}", host=f"127.0.0.1:{port}"
            )[0]
            == 400
        )
        assert _callback_request(port, f"/wrong?code=x&state={state}")[0] == 404
        assert (
            _callback_request(port, f"/callback?code=x&state={state}", method="POST")[0]
            == 405
        )
        assert (
            _callback_request(port, f"/callback?code=x&state={state}&extra=1")[0] == 400
        )
        assert _callback_request(port, "/callback?code=x&state=wrong")[0] == 400
        assert (
            lifecycle.check_status(started.status.login_id)["state"]
            == "pending_callback"
        )

        status, headers, body = _callback_request(
            port,
            f"/callback?code=socket-code&state={state}",
        )
        assert status == 200
        assert headers["cache-control"] == "no-store"
        assert headers["pragma"] == "no-cache"
        assert headers["content-security-policy"] == "default-src 'none'"
        assert body == b"Anthropic authentication completed. You can close this window."
        assert b"socket-code" not in body
        assert state.encode() not in body
        assert (
            lifecycle.check_status(started.status.login_id)["state"] == "authenticated"
        )
        assert lifecycle.listener_address(started.status.login_id) is None
        assert CredentialStore(tmp_path / "auth.json").read() is not None
        lifecycle.close()


def test_ui_owned_browser_callback_skips_plugin_listener(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        port = _free_port()
        lifecycle = _lifecycle(tmp_path, issuer, callback_port=port)
        redirect_uri = lifecycle.config.redirect_uri
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ui_listener:
            ui_listener.bind(("127.0.0.1", port))
            ui_listener.listen(1)

            started = lifecycle.start("browser", redirect_uri=redirect_uri)

        state = _state(started.authorization_url)
        assert started.status.state == "pending_callback"
        assert lifecycle.listener_address(started.status.login_id) is None
        assert parse_qs(urlparse(started.authorization_url).query)["redirect_uri"] == [
            redirect_uri
        ]

        completed = lifecycle.complete_callback_url(
            f"{redirect_uri}?code=ui-owned-code&state={state}",
            login_id=started.status.login_id,
        )

        assert completed.state == "authenticated"
        assert issuer.requests[0]["json"]["redirect_uri"] == redirect_uri
        assert CredentialStore(tmp_path / "auth.json").read() is not None
        lifecycle.close()


@pytest.mark.parametrize(
    ("method", "redirect_uri", "classification"),
    [
        (
            "browser",
            "http://localhost:53691/callback",
            "redirect_uri_not_allowed",
        ),
        (
            "manual",
            "http://localhost:53692/callback",
            "redirect_uri_requires_browser",
        ),
    ],
)
def test_ui_owned_redirect_is_exact_and_browser_only(
    tmp_path: Path,
    method: str,
    redirect_uri: str,
    classification: str,
) -> None:
    with token_server() as issuer:
        lifecycle = _lifecycle(tmp_path, issuer, callback_port=53692)

        with pytest.raises(LoginLifecycleError, match=classification):
            lifecycle.start(method, redirect_uri=redirect_uri)

        assert lifecycle.check_status()["state"] == "logged_out"
        lifecycle.close()


def test_provider_denial_and_exchange_error_are_terminal_and_safe(
    tmp_path: Path,
) -> None:
    with token_server([(400, {"error": "secret-provider-body"})]) as issuer:
        lifecycle = _lifecycle(tmp_path, issuer)
        denied = lifecycle.start("manual")
        denied_state = _state(denied.authorization_url)
        denied_status = lifecycle.complete_callback_url(
            f"{lifecycle.config.redirect_uri}?error=access_denied&state={denied_state}",
            login_id=denied.status.login_id,
        )
        assert denied_status.state == "failed"
        assert denied_status.safe_error_code == "authorization_denied"

        exchanged = lifecycle.start("manual")
        exchanged_state = _state(exchanged.authorization_url)
        exchange_status = lifecycle.complete_manual(
            exchanged.status.login_id,
            f"code#{exchanged_state}",
        )
        assert exchange_status.state == "failed"
        assert exchange_status.safe_error_code == "exchange_provider_rejected"
        assert "secret-provider-body" not in repr(exchange_status)
        assert CredentialStore(tmp_path / "auth.json").read() is None
        lifecycle.close()


def test_permanent_refresh_rejection_invalidates_saved_credentials(
    tmp_path: Path,
) -> None:
    with token_server(
        [
            (
                200,
                {
                    "access_token": "access-login",
                    "refresh_token": "refresh-login",
                    "expires_in": 3600,
                },
            ),
            (401, {"error": "invalid_grant", "secret": "provider-canary"}),
        ]
    ) as issuer:
        lifecycle = _lifecycle(tmp_path, issuer)
        started = lifecycle.start("manual")
        state = _state(started.authorization_url)
        assert (
            lifecycle.complete_manual(
                started.status.login_id,
                f"code#{state}",
            ).state
            == "authenticated"
        )

        refreshed = lifecycle.refresh()

        assert refreshed["state"] == "failed"
        assert refreshed["safe_error_code"] == "refresh_reauthentication_required"
        assert "provider-canary" not in repr(refreshed)
        assert CredentialStore(tmp_path / "auth.json").read() is None
        lifecycle.close()


def test_timeout_cancel_supersession_and_close_cleanup_listeners(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        port = _free_port()
        lifecycle = _lifecycle(
            tmp_path,
            issuer,
            callback_port=port,
            timeout_seconds=1,
        )
        first = lifecycle.start("browser")
        second = lifecycle.start("manual")
        assert lifecycle.check_status(first.status.login_id)["state"] == "superseded"
        assert lifecycle.listener_address(first.status.login_id) is None
        assert lifecycle.cancel(second.status.login_id).state == "canceled"

        expiring = lifecycle.start("browser")
        _wait_until(
            lambda: lifecycle.check_status(expiring.status.login_id)["state"]
            == "expired",
            timeout=2,
        )
        assert lifecycle.listener_address(expiring.status.login_id) is None

        closing = lifecycle.start("browser")
        lifecycle.close()
        assert lifecycle.check_status(closing.status.login_id)["state"] == "canceled"
        assert lifecycle.listener_address(closing.status.login_id) is None
        with pytest.raises(LoginLifecycleError, match="plugin_closed"):
            lifecycle.start("manual")


def test_supersession_during_exchange_cannot_commit_old_credentials(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        issuer.request_started = threading.Event()
        issuer.release_response = threading.Event()
        port = _free_port()
        lifecycle = _lifecycle(tmp_path, issuer, callback_port=port)
        first = lifecycle.start("browser")
        state = _state(first.authorization_url)
        callback_result: list[tuple[int, dict[str, str], bytes]] = []
        callback_thread = threading.Thread(
            target=lambda: callback_result.append(
                _callback_request(
                    port,
                    f"/callback?code=old-code&state={state}",
                )
            )
        )
        callback_thread.start()
        assert issuer.request_started.wait(timeout=2)

        second = lifecycle.start("manual")
        assert lifecycle.check_status(first.status.login_id)["state"] == "superseded"
        issuer.release_response.set()
        callback_thread.join(timeout=3)

        assert callback_result[0][0] == 400
        assert (
            lifecycle.check_status(second.status.login_id)["state"]
            == "manual_input_required"
        )
        assert CredentialStore(tmp_path / "auth.json").read() is None
        lifecycle.close()


def test_new_lifecycle_supersedes_same_process_attempt_for_credential_path(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        credential_path = tmp_path / "shared-auth.json"
        first = _lifecycle(tmp_path, issuer)
        second_protocol = OAuthProtocolClient(
            OAuthProtocolConfig(
                client_id="fixture-client",
                scopes=("scope:one",),
                authorize_endpoint=(f"http://127.0.0.1:{issuer.server_port}/authorize"),
                token_endpoint=f"http://127.0.0.1:{issuer.server_port}/token",
                redirect_uri=f"http://localhost:{_free_port()}/callback",
            )
        )
        second = LoginLifecycle(
            credential_path,
            protocol=second_protocol,
            config=LoginLifecycleConfig(
                callback_port=urlparse(second_protocol.config.redirect_uri).port
                or 53692
            ),
        )
        first = LoginLifecycle(
            credential_path,
            protocol=first.protocol,
            config=first.config,
        )
        try:
            first_started = first.start("manual")
            second_started = second.start("manual")
            assert (
                first.check_status(first_started.status.login_id)["state"]
                == "superseded"
            )
            assert (
                second.check_status(second_started.status.login_id)["state"]
                == "manual_input_required"
            )
            old_state = _state(first_started.authorization_url)
            stale = first.complete_manual(
                first_started.status.login_id,
                f"old-code#{old_state}",
            )
            assert stale.state == "superseded"
            assert CredentialStore(credential_path).read() is None
        finally:
            first.close()
            second.close()


def _application_config(
    tmp_path: Path,
    issuer: _TokenServer,
) -> Path:
    path = tmp_path / "config.json"
    callback_port = _free_port()
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "echo": {
                        "provider": "echo_openai_like",
                        "model": "test-model",
                    }
                },
                "plugins": [
                    "plugins.echo_openai_like_provider.EchoOpenAILikeProvider",
                    "anthropic_auth_app.AnthropicAuthAppPlugin",
                ],
                "agents": {"default": {"provider": "echo"}},
                "application": {
                    "anthropic_auth": {
                        "credentials_path": str(tmp_path / "application-auth.json"),
                        "login_timeout_seconds": 5,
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


def test_public_agent_application_actions_complete_manual_lifecycle(
    tmp_path: Path,
) -> None:
    with token_server() as issuer:
        config = _application_config(tmp_path, issuer)
        app = AgentApplication(
            config,
            tmp_path / "sessions",
            event_store=InMemoryEventStore(),
        )
        try:
            action_ids = {
                action["id"]
                for action in app.get_application_actions()
                if action.get("plugin") == "anthropic_auth"
            }
            assert action_ids == {
                "login_start",
                "complete_login_callback",
                "complete_manual_login",
                "check_status",
                "cancel_login",
                "refresh",
                "logout",
                "sync_auth_notification",
            }
            started = app.execute_application_action(
                "anthropic_auth",
                "login_start",
                {"method": "manual"},
            )
            login_id = started["auth_status"]["login_id"]
            state = _state(started["display"]["actions"][0]["url"])
            completed = app.execute_application_action(
                "anthropic_auth",
                "complete_manual_login",
                {
                    "login_id": login_id,
                    "manual_input": f"public-code#{state}",
                },
            )
            assert completed["auth_status"]["state"] == "authenticated"
            status = app.execute_application_action(
                "anthropic_auth",
                "check_status",
                {"login_id": login_id},
            )
            assert status["auth_status"]["state"] == "authenticated"
            logout = app.execute_application_action(
                "anthropic_auth",
                "logout",
                {},
            )
            assert logout["auth_status"]["state"] == "logged_out"
        finally:
            app.close()
