"""Cross-origin access of the API server (task 037)."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from agent_terminal_app import cors
from test_cli_e2e import (  # the launcher of the command-line tests, reused
    _launch_cli,
    _make_workspace,
    _read_stdout,
    _reserve_port,
    _session_home,  # noqa: F401 - a fixture, brought into this module
    _terminate,
    _wait_for_server,
)

ORIGIN = "http://allowed.test:5173"
OTHER = "https://other.test"
AGENTS = "/agents"
PREFLIGHT = {
    "Access-Control-Request-Method": "GET",
    "Access-Control-Request-Headers": "content-type",
}
APP = "http://127.0.0.1:5173,https://app.crystallattice.dev"
SETTING = f"{ORIGIN},https://app.crystallattice.dev"


# The setting


def test_nothing_configured_gives_no_origins() -> None:
    assert cors.parse_cors_origins(None) == []
    assert cors.parse_cors_origins("") == []
    assert cors.parse_cors_origins(" , ") == []


def test_the_list_is_split_trimmed_and_kept_in_order() -> None:
    assert cors.parse_cors_origins(f" {APP} , http://127.0.0.1:5173 ") == APP.split(",")


def test_the_wildcard_is_read_only_as_written() -> None:
    assert cors.parse_cors_origins("*") == ["*"]
    assert cors.parse_cors_origins(" *, https://app.crystallattice.dev") == [
        "*",
        "https://app.crystallattice.dev",
    ]


@pytest.mark.parametrize(
    "entry",
    [
        "app.crystallattice.dev",
        "https://app.crystallattice.dev/",
        "https://app.crystallattice.dev/path",
        "https://app.crystallattice.dev?x=1",
        "ftp://app.crystallattice.dev",
        "https://user:secret@app.crystallattice.dev",
        "https://app.crystallattice.dev:port",
        "**",
    ],
)
def test_an_entry_that_is_not_an_origin_is_refused(entry: str) -> None:
    with pytest.raises(cors.CorsOriginError, match="is not an origin"):
        cors.parse_cors_origins(f"https://app.crystallattice.dev, {entry}")


def test_the_setting_is_read_from_the_environment() -> None:
    assert cors.cors_origins_from_environment({}) == []
    assert cors.cors_origins_from_environment(
        {cors.CORS_ORIGINS_ENV: APP}
    ) == APP.split(",")


def test_trusted_origins_are_those_configured_then_the_servers_own() -> None:
    own = "http://127.0.0.1:9000"
    assert cors.trusted_origins(APP.split(","), [own, APP.split(",")[0]]) == [
        *APP.split(","),
        own,
    ]


def test_the_middleware_is_given_the_origins_and_nothing_wider() -> None:
    app = FastAPI()
    cors.apply_cors(app, [ORIGIN, OTHER])
    [middleware] = app.user_middleware
    assert middleware.cls is CORSMiddleware
    assert middleware.kwargs == {
        "allow_origins": [ORIGIN, OTHER],
        "allow_credentials": False,
        "allow_methods": list(cors.ALLOWED_METHODS),
        "allow_headers": list(cors.ALLOWED_HEADERS),
        "allow_private_network": True,
    }
    assert set(cors.ALLOWED_METHODS) == {"DELETE", "GET", "PATCH", "POST", "PUT"}
    assert set(cors.ALLOWED_HEADERS) == {"Content-Type", "Idempotency-Key", "X-Trace"}


def test_with_no_origins_nothing_is_added() -> None:
    app = FastAPI()
    cors.apply_cors(app, [])
    assert app.user_middleware == []


def test_applying_twice_adds_one_middleware() -> None:
    app = FastAPI()
    cors.apply_cors(app, [ORIGIN])
    cors.apply_cors(app, [ORIGIN])
    assert len(app.user_middleware) == 1


def test_the_line_that_names_the_setting() -> None:
    assert cors.describe_cors_origins(APP.split(",")) == ", ".join(APP.split(","))
    assert "any origin" in cors.describe_cors_origins(["*"])
    assert "run tools" in cors.describe_cors_origins(["*"])


# The application, through its HTTP surface


def _fresh_server_module() -> ModuleType:
    """The real server module, loaded privately: its application is a new one,
    and the module the other tests share is left as it is."""
    import agent_terminal_app.server as shared

    name = "agent_terminal_app._cors_probe_server"
    spec = importlib.util.spec_from_file_location(name, shared.__file__)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    """The real application, imported as a runner imports it, with the setting
    in the environment."""

    def start(setting: str | None) -> TestClient:
        if setting is None:
            monkeypatch.delenv(cors.CORS_ORIGINS_ENV, raising=False)
        else:
            monkeypatch.setenv(cors.CORS_ORIGINS_ENV, setting)
        return TestClient(_fresh_server_module().app)

    return start


def test_without_the_setting_the_application_admits_no_origin(client) -> None:
    without = client(None)
    for answer in (
        without.options(AGENTS, headers={"Origin": ORIGIN, **PREFLIGHT}),
        without.get(AGENTS, headers={"Origin": ORIGIN}),
    ):
        assert "access-control-allow-origin" not in answer.headers


def test_an_allowed_origin_is_admitted(client) -> None:
    with_setting = client(SETTING)
    preflight = with_setting.options(AGENTS, headers={"Origin": ORIGIN, **PREFLIGHT})
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == ORIGIN
    admitted = {
        h.strip() for h in preflight.headers["access-control-allow-headers"].split(",")
    }
    assert set(cors.ALLOWED_HEADERS) <= admitted
    answer = with_setting.get(AGENTS, headers={"Origin": ORIGIN})
    assert answer.status_code == 200
    assert answer.headers["access-control-allow-origin"] == ORIGIN
    assert "access-control-allow-credentials" not in answer.headers


def test_another_origin_is_refused(client) -> None:
    with_setting = client(SETTING)
    preflight = with_setting.options(AGENTS, headers={"Origin": OTHER, **PREFLIGHT})
    assert preflight.status_code == 400
    answer = with_setting.get(AGENTS, headers={"Origin": OTHER})
    assert answer.status_code == 200
    assert "access-control-allow-origin" not in answer.headers


def test_a_header_the_client_does_not_use_is_refused(client) -> None:
    with_setting = client(SETTING)
    preflight = with_setting.options(
        AGENTS,
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-admin-secret",
        },
    )
    assert preflight.status_code == 400


def test_the_preflight_of_the_request_that_creates_a_session_is_answered(
    client,
) -> None:
    """The preflight as Chrome sends it (2026-12-21): the method, the three
    headers of the SDK, and its question about calling a local address."""
    with_setting = client(SETTING)
    asked = {
        "Origin": ORIGIN,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,idempotency-key,x-trace",
        "Access-Control-Request-Private-Network": "true",
    }
    preflight = with_setting.options("/sessions", headers=asked)
    assert preflight.status_code == 200, preflight.text
    assert preflight.headers["access-control-allow-origin"] == ORIGIN
    assert preflight.headers["access-control-allow-private-network"] == "true"
    assert preflight.headers["access-control-allow-methods"] == ", ".join(
        cors.ALLOWED_METHODS
    )
    admitted = {
        h.strip().lower()
        for h in preflight.headers["access-control-allow-headers"].split(",")
    }
    assert {"content-type", "idempotency-key", "x-trace"} <= admitted

    created = with_setting.post(
        "/sessions",
        headers={
            "Origin": ORIGIN,
            "Content-Type": "application/json",
            "Idempotency-Key": "cors-test-1",
            "X-Trace": "cors-test",
        },
        json={"agent_id": "no-such-agent"},
    )
    # The application's own answer: it refuses the agent it does not have,
    # which shows the request passed the cross-origin check and arrived.
    assert created.status_code == 404, created.text
    assert created.headers["access-control-allow-origin"] == ORIGIN


def test_a_method_the_client_does_not_use_is_refused(client) -> None:
    with_setting = client(SETTING)
    preflight = with_setting.options(
        AGENTS,
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "TRACE"},
    )
    assert preflight.status_code == 400


def test_the_application_can_enable_it_before_it_serves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The path of a console with a server: the application exists already."""
    monkeypatch.delenv(cors.CORS_ORIGINS_ENV, raising=False)
    server_mod = _fresh_server_module()
    assert server_mod.app.user_middleware == [] or all(
        m.cls is not CORSMiddleware for m in server_mod.app.user_middleware
    )
    server_mod.enable_cors([ORIGIN])
    # The framework keeps the most recently added middleware outermost, so a
    # preflight is answered before the application's operation gate.
    assert server_mod.app.user_middleware[0].cls is CORSMiddleware
    preflight = TestClient(server_mod.app).options(
        AGENTS, headers={"Origin": ORIGIN, **PREFLIGHT}
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == ORIGIN


# The server alone: the flag is published, and ``run_api`` applies the setting


def test_the_flag_is_published_for_the_application(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from agent_terminal_app.__main__ import _publish_cors_origins

    # The publication writes the real environment, as the server runner reads
    # it; an empty value makes the teardown return it to its absence.
    monkeypatch.setenv(cors.CORS_ORIGINS_ENV, "")
    assert _publish_cors_origins(argparse.Namespace()) == []
    assert os.environ[cors.CORS_ORIGINS_ENV] == ""
    assert "Cross-origin" not in capsys.readouterr().out

    origins = _publish_cors_origins(argparse.Namespace(cors_origins=SETTING))
    assert origins == SETTING.split(",")
    assert os.environ[cors.CORS_ORIGINS_ENV] == SETTING
    assert f"Cross-origin access: {ORIGIN}" in capsys.readouterr().out

    # The flag wins over the variable.
    monkeypatch.setenv(cors.CORS_ORIGINS_ENV, "https://from-the-environment.dev")
    assert _publish_cors_origins(
        argparse.Namespace(cors_origins=SETTING)
    ) == SETTING.split(",")

    with pytest.raises(SystemExit, match="is not an origin"):
        _publish_cors_origins(argparse.Namespace(cors_origins="app.crystallattice.dev"))


def test_the_server_alone_applies_the_setting_before_it_serves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import uvicorn

    monkeypatch.setenv(cors.CORS_ORIGINS_ENV, SETTING)
    started: dict[str, object] = {}
    monkeypatch.setattr(
        uvicorn, "run", lambda *args, **kwargs: started.update(kwargs), raising=True
    )
    server_mod = _fresh_server_module()
    # Loaded with the setting absent from its maker: the import alone applied
    # it; the path below is the one that matters, and it is idempotent.
    server_mod.run_api(host="127.0.0.1", port=9000)
    assert started.get("host") == "127.0.0.1"
    assert server_mod.app.user_middleware[0].cls is CORSMiddleware
    preflight = TestClient(server_mod.app).options(
        AGENTS, headers={"Origin": ORIGIN, **PREFLIGHT}
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == ORIGIN


# A server started on a port


@pytest.mark.integration
def test_a_started_server_admits_the_configured_origin_and_says_so(
    tmp_path: Path,
    _session_home,  # noqa: F811 - the fixture, as the launcher's other users take it
) -> None:
    workspace = _make_workspace(tmp_path)
    port = _reserve_port()
    base_url = f"http://127.0.0.1:{port}"
    process, stdout_file = _launch_cli(
        workspace, _session_home, port, "--cors-origins", ORIGIN
    )
    try:
        # A fresh workspace installs its first-run plugins from the package
        # index before the server starts; on a slow connection that took two
        # minutes (2026-12-20), so the wait is generous.
        _wait_for_server(base_url, process, timeout=240)
        admitted = urllib.request.Request(
            f"{base_url}{AGENTS}",
            method="OPTIONS",
            headers={"Origin": ORIGIN, **PREFLIGHT},
        )
        with urllib.request.urlopen(admitted, timeout=5) as response:
            assert response.headers["Access-Control-Allow-Origin"] == ORIGIN
        refused = urllib.request.Request(
            f"{base_url}{AGENTS}",
            method="OPTIONS",
            headers={"Origin": OTHER, **PREFLIGHT},
        )
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(refused, timeout=5)
        assert error.value.code == 400
    finally:
        _terminate(process, timeout=10)

    output = _read_stdout(stdout_file)
    assert f"Cross-origin access: {ORIGIN}" in output, output[-2000:]
