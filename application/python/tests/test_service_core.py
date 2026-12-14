"""Unit tests for the platform-independent service core.

Covers service names, the definition store, environment capture, backend
selection, combined-state evaluation, the health check, the ``service``
argument parser, and the ``install``/``uninstall``/``list`` semantics with an
injected recording backend. The supervisor and real server are covered in
``test_service_runner.py``.
"""

from __future__ import annotations

import http.server
import json
import os
import socket
import threading
from pathlib import Path
from typing import Any

import pytest

from agent_terminal_app.project_profile import ProjectPortUnavailableError
from agent_terminal_app.server_flags import server_args_from_namespace
from agent_terminal_app.service import (
    BackendState,
    ServiceBackend,
    ServiceDefinition,
    ServiceNameError,
    ServiceNotFoundError,
    UnsupportedBackend,
    UnsupportedBackendError,
    backend_for_platform,
    capture_environment,
    slugify_name,
    validate_name,
)
from agent_terminal_app.service import backend as backend_module
from agent_terminal_app.service.cli import (
    build_parser,
    run_service_command,
)
from agent_terminal_app.service.definition import (
    definition_path,
    list_definitions,
    load_definition,
    services_root,
)
from agent_terminal_app.service.status import (
    STATE_DEGRADED,
    STATE_FAILED,
    STATE_NOT_INSTALLED,
    STATE_RUNNING,
    STATE_STARTING,
    STATE_STOPPED,
    check_health,
    evaluate_state,
    pid_alive,
)

# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("iocharts", "iocharts"),
        ("Crystal Lattice", "crystal-lattice"),
        ("  My_Project!!  ", "my-project"),
        ("ai-agent-platform", "ai-agent-platform"),
        ("--lead-and-trail--", "lead-and-trail"),
        ("...", "project"),
        ("", "project"),
    ],
)
def test_slugify_name(raw: str, expected: str) -> None:
    assert slugify_name(raw) == expected


def test_slugify_name_truncates_long_names() -> None:
    assert len(slugify_name("x" * 100)) == 64


@pytest.mark.parametrize(
    "name",
    [
        "",
        "Upper",
        "-abc",
        "abc-",
        "a b",
        "a/b",
        "a\\b",
        "a:b",
        ".abc",
        "x" * 65,
        "a\nb",
    ],
)
def test_validate_name_rejects_invalid_names(name: str) -> None:
    with pytest.raises(ServiceNameError):
        validate_name(name)


def test_validate_name_accepts_valid_names() -> None:
    assert validate_name("crystal-lattice") == "crystal-lattice"
    assert validate_name("a") == "a"
    assert validate_name("v1.2-beta") == "v1.2-beta"


# ---------------------------------------------------------------------------
# Definition store
# ---------------------------------------------------------------------------


def _definition(name: str = "demo", **overrides: Any) -> ServiceDefinition:
    values: dict[str, Any] = dict(
        name=name,
        project_dir=Path("/srv/demo"),
        launch_command=("/usr/bin/python3", "-m", "agent_terminal_app"),
        server_args=("--port", "8123", "--enable-bridge"),
        port=8123,
        backend="test",
        created_at=1.5,
        environment={"PATH": "/usr/bin"},
    )
    values.update(overrides)
    return ServiceDefinition(**values)


def test_definition_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    services = tmp_path / "services"
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(services))
    from agent_terminal_app.service import save_definition

    path = save_definition(_definition())
    assert path == services / "demo" / "definition.json"
    data = json.loads(path.read_text())
    assert data["schema_version"] == 1
    assert data["project_dir"] == "/srv/demo"
    assert data["server_args"] == ["--port", "8123", "--enable-bridge"]

    loaded = load_definition("demo")
    assert loaded == _definition()
    assert loaded.log_file == services / "demo" / "service.log"
    assert loaded.run_state_file == services / "demo" / "run.json"


def test_services_root_defaults_to_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CRYSTAL_SERVICES_DIR", raising=False)
    monkeypatch.setenv("HOME", "/home/tester")
    expected = Path("/home/tester/.crystal/services")
    assert (
        services_root() == expected or services_root().resolve() == expected.resolve()
    )


def test_load_missing_definition_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(tmp_path))
    with pytest.raises(ServiceNotFoundError) as excinfo:
        load_definition("absent")
    assert "absent" in str(excinfo.value)


def test_load_definition_rejects_schema_and_name_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(tmp_path))
    from agent_terminal_app.service import save_definition

    save_definition(_definition())
    path = definition_path("demo")
    data = json.loads(path.read_text())
    path.write_text(json.dumps({**data, "schema_version": 99}))
    with pytest.raises(Exception, match="schema version"):
        load_definition("demo")
    path.write_text(json.dumps({**data, "name": "other"}))
    with pytest.raises(Exception, match="declares name"):
        load_definition("demo")
    path.write_text(json.dumps({**data, "port": "8123"}))
    with pytest.raises(Exception, match="invalid port"):
        load_definition("demo")


def test_list_definitions_skips_unreadable_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(tmp_path))
    from agent_terminal_app.service import save_definition

    save_definition(_definition("b"))
    save_definition(_definition("a"))
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "definition.json").write_text("{not json")
    (tmp_path / "not-a-service").mkdir()
    assert [item.name for item in list_definitions()] == ["a", "b"]


# ---------------------------------------------------------------------------
# Environment capture
# ---------------------------------------------------------------------------


def test_capture_environment_keeps_allowlisted_values_and_drops_secrets() -> None:
    environ = {
        "PATH": "/usr/local/bin:/usr/bin",
        "LANG": "en_US.UTF-8",
        "TMPDIR": "/tmp",
        "PYTHONPATH": "/opt/app:/opt/core",
        "CRYSTAL_RUNTIME_LAYOUT": "/opt/app/runtime_layout.json",
        "CRYSTAL_SERVICES_DIR": "/tmp/services",
        "SSL_CERT_FILE": "/etc/ssl/cert.pem",
        "NO_PROXY": "localhost",
        "HTTPS_PROXY": "http://proxy.example:3128",
        "http_proxy": "http://user:pass@proxy.example:3128",
        "OPENAI_API_KEY": "sk-test",
        "ANTHROPIC_AUTH_TOKEN": "secret",
        "CLOUD_ORCHESTRATOR_TOKEN": "secret",
        "MY_DATABASE_PASSWORD": "secret",
        "SSH_PRIVATE_KEY": "secret",
        "UNRELATED": "ignored",
        "EMPTY_PATH": "",
    }
    captured = capture_environment(environ)
    assert captured["PATH"] == environ["PATH"]
    assert captured["LANG"] == environ["LANG"]
    assert captured["TMPDIR"] == environ["TMPDIR"]
    assert captured["PYTHONPATH"] == environ["PYTHONPATH"]
    assert captured["CRYSTAL_RUNTIME_LAYOUT"] == environ["CRYSTAL_RUNTIME_LAYOUT"]
    assert captured["CRYSTAL_SERVICES_DIR"] == environ["CRYSTAL_SERVICES_DIR"]
    assert captured["SSL_CERT_FILE"] == environ["SSL_CERT_FILE"]
    assert captured["NO_PROXY"] == environ["NO_PROXY"]
    # Proxies without credentials are kept; the one with credentials is dropped.
    assert captured["HTTPS_PROXY"] == environ["HTTPS_PROXY"]
    assert "http_proxy" not in captured
    for secret in (
        "OPENAI_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "CLOUD_ORCHESTRATOR_TOKEN",
        "MY_DATABASE_PASSWORD",
        "SSH_PRIVATE_KEY",
    ):
        assert secret not in captured
        assert "secret" not in json.dumps(captured)
        assert "sk-test" not in json.dumps(captured)
    assert "UNRELATED" not in captured


def test_capture_environment_drops_allowlisted_names_that_look_secret() -> None:
    captured = capture_environment({"PATH_AUTH_KEY": "x", "PATH": "/bin"})
    assert captured == {"PATH": "/bin"}


# ---------------------------------------------------------------------------
# Backend selection
# ---------------------------------------------------------------------------


def test_unknown_platform_is_unsupported() -> None:
    backend = backend_for_platform("openbsd7")
    assert isinstance(backend, UnsupportedBackend)
    with pytest.raises(UnsupportedBackendError) as excinfo:
        backend.install(_definition())
    assert "not available on openbsd7" in str(excinfo.value)
    assert "openbsd7" in str(excinfo.value)
    # Nothing was ever registered; uninstall is a no-op and inspect reports it.
    assert backend.uninstall(_definition()) is None
    state = backend.inspect(_definition())
    assert state.installed is False and state.unit_present is False


def test_missing_backend_module_is_reported_as_not_included(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        backend_module, "_PLATFORM_BACKENDS", {"darwin": "does_not_exist"}
    )
    backend = backend_for_platform("darwin")
    assert isinstance(backend, UnsupportedBackend)
    with pytest.raises(UnsupportedBackendError) as excinfo:
        backend.start(_definition())
    assert "not yet available on macOS" in str(excinfo.value)
    assert "does_not_exist" in str(excinfo.value)


def test_every_known_platform_maps_to_a_module_name() -> None:
    assert set(backend_module._PLATFORM_BACKENDS) == {"darwin", "linux", "win32"}


# ---------------------------------------------------------------------------
# Combined state
# ---------------------------------------------------------------------------


def _backend_state(**overrides: Any) -> BackendState:
    values: dict[str, Any] = dict(
        backend="test", installed=True, unit_present=True, running=False
    )
    values.update(overrides)
    return BackendState(**values)


def test_state_running_when_healthy() -> None:
    state, _ = evaluate_state(
        definition_present=True,
        backend_state=_backend_state(),
        supervisor_alive=False,
        server_alive=False,
        healthy=True,
        started_at=None,
        now=100.0,
    )
    assert state == STATE_RUNNING


def test_state_not_installed_with_and_without_orphan_unit() -> None:
    state, detail = evaluate_state(
        definition_present=False,
        backend_state=_backend_state(unit_present=False),
        supervisor_alive=False,
        server_alive=False,
        healthy=False,
        started_at=None,
        now=100.0,
    )
    assert state == STATE_NOT_INSTALLED and "no service definition" in detail
    state, detail = evaluate_state(
        definition_present=False,
        backend_state=_backend_state(unit_present=True),
        supervisor_alive=False,
        server_alive=False,
        healthy=False,
        started_at=None,
        now=100.0,
    )
    assert state == STATE_NOT_INSTALLED and "without a service definition" in detail


def test_state_starting_then_degraded() -> None:
    kwargs: dict[str, Any] = dict(
        definition_present=True,
        backend_state=_backend_state(running=True),
        supervisor_alive=True,
        server_alive=True,
        healthy=False,
    )
    assert evaluate_state(**kwargs, started_at=90.0, now=100.0)[0] == STATE_STARTING
    assert evaluate_state(**kwargs, started_at=10.0, now=100.0)[0] == STATE_DEGRADED
    assert evaluate_state(**kwargs, started_at=None, now=100.0)[0] == STATE_DEGRADED


def test_state_failed_vs_stopped() -> None:
    kwargs: dict[str, Any] = dict(
        definition_present=True,
        supervisor_alive=False,
        server_alive=False,
        healthy=False,
        started_at=None,
        now=100.0,
    )
    state, detail = evaluate_state(
        backend_state=_backend_state(last_exit_status=137), **kwargs
    )
    assert state == STATE_FAILED and "137" in detail
    state, _ = evaluate_state(
        backend_state=_backend_state(last_exit_status=0), **kwargs
    )
    assert state == STATE_STOPPED
    state, _ = evaluate_state(backend_state=_backend_state(running=None), **kwargs)
    assert state == STATE_STOPPED


def test_pid_alive() -> None:
    assert pid_alive(os.getpid()) is True
    assert pid_alive(None) is False
    assert pid_alive(0) is False
    assert pid_alive(True) is False
    assert pid_alive(-1) is False
    # A pid that is alive but not ours may exist; only assert on an improbable one.
    assert pid_alive(2_000_000_000) is False


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


class _Handler(http.server.BaseHTTPRequestHandler):
    payload = b'{"status": "ok"}'
    status = 200

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        if self.path != "/api/health":
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.payload)

    def log_message(self, *args: Any) -> None:
        return


def _serve(handler: type[_Handler]) -> tuple[int, http.server.ThreadingHTTPServer]:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server.server_address[1], server


def test_check_health_against_real_http_server() -> None:
    port, server = _serve(_Handler)
    try:
        assert check_health(port) is True
    finally:
        server.shutdown()
        server.server_close()
    assert check_health(port) is False


def test_check_health_rejects_wrong_payload_and_status() -> None:
    class Wrong(_Handler):
        payload = b'{"status": "starting"}'

    class Error(_Handler):
        status = 503

    for handler in (Wrong, Error):
        port, server = _serve(handler)
        try:
            assert check_health(port) is False
        finally:
            server.shutdown()
            server.server_close()


def test_check_health_rejects_invalid_port() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        closed = sock.getsockname()[1]
    assert check_health(closed, timeout=0.2) is False
    assert check_health(0) is False
    assert check_health(-1) is False


# ---------------------------------------------------------------------------
# Argument parser and recorded server flags
# ---------------------------------------------------------------------------


def _install_args(*argv: str) -> Any:
    return build_parser().parse_args(["install", *argv])


def test_install_requires_explicit_project_directory() -> None:
    with pytest.raises(SystemExit) as excinfo:
        build_parser().parse_args(["install"])
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit):
        build_parser().parse_args(["install", "--project-dir", "/x", "--here"])
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_json_flag_is_accepted_after_the_verb() -> None:
    for argv in (
        ["list", "--json"],
        ["status", "--json"],
        ["install", "--here", "--json"],
    ):
        assert build_parser().parse_args(argv).json is True
    with pytest.raises(SystemExit):
        build_parser().parse_args(["run", "--json"])


def test_server_args_from_namespace_records_only_explicit_flags() -> None:
    assert server_args_from_namespace(_install_args("--here")) == []
    args = _install_args(
        "--here",
        "--port",
        "8123",
        "--host",
        "0.0.0.0",
        "--enable-bonjour",
        "--enable-bridge",
        "--bridge-url",
        "ws://bridge:4000/ws/websocket",
        "--bridge-local-guard",
        "--bonjour-service-name",
        "Desk",
    )
    assert server_args_from_namespace(args) == [
        "--host",
        "0.0.0.0",
        "--port",
        "8123",
        "--enable-bonjour",
        "--bonjour-service-name",
        "Desk",
        "--enable-bridge",
        "--bridge-url",
        "ws://bridge:4000/ws/websocket",
        "--bridge-local-guard",
    ]


# ---------------------------------------------------------------------------
# install / uninstall / list semantics with an injected backend
# ---------------------------------------------------------------------------


class RecordingBackend:
    """Backend that records calls but never starts a process."""

    kind = "recording"

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def install(self, definition: ServiceBackend) -> None:
        self.calls.append(("install", definition.name))

    def start(self, definition: ServiceBackend) -> None:
        self.calls.append(("start", definition.name))

    def stop(self, definition: ServiceBackend) -> None:
        self.calls.append(("stop", definition.name))

    def restart(self, definition: ServiceBackend) -> None:
        self.calls.append(("restart", definition.name))

    def uninstall(self, definition: ServiceBackend) -> None:
        self.calls.append(("uninstall", definition.name))

    def inspect(self, definition: ServiceBackend) -> BackendState:
        return BackendState(
            backend=self.kind,
            installed=True,
            unit_present=True,
            running=False,
            last_exit_status=0,
        )


@pytest.fixture
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    home = tmp_path / "home"
    services = tmp_path / "services"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(services))
    monkeypatch.setenv("PATH", os.environ.get("PATH", "/usr/bin"))
    return {"home": home, "services": services, "tmp": tmp_path}


def _run(
    argv: list[str], backend: ServiceBackend, tmp_path: Path
) -> tuple[int, Any, str]:
    lines: list[str] = []
    code = run_service_command(
        [*argv, "--json"], backend=backend, stdout=lines.append, health_wait=0.2
    )
    text = "\n".join(lines)
    return code, json.loads(text), text


def _reserve_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _make_project(
    tmp_path: Path, name: str = "demo-project", port: int | None = None
) -> Path:
    project = tmp_path / name
    (project / ".crystal").mkdir(parents=True)
    if port is not None:
        (project / ".crystal" / "profile.json").write_text(
            json.dumps({"name": name, "port": port})
        )
    return project


def test_install_records_definition_with_default_name(
    isolated: dict[str, Path],
) -> None:
    tmp_path = isolated["tmp"]
    project = _make_project(tmp_path, port=_reserve_port())
    backend = RecordingBackend()

    code, document, text = _run(
        ["install", "--project-dir", str(project)], backend, tmp_path
    )

    assert code == 1  # nothing is serving, so install reports not healthy
    assert document["success"] is False
    assert "did not become healthy" in document["error"]
    definition = load_definition("demo-project")
    assert definition.project_dir == project.resolve()
    assert (
        definition.port
        == json.loads((project / ".crystal" / "profile.json").read_text())["port"]
    )
    assert definition.backend == "recording"
    assert definition.server_args == ()
    assert definition.launch_command[1:] == ("-m", "agent_terminal_app")
    assert Path(definition.launch_command[0]).is_absolute()
    assert definition.environment.get("CRYSTAL_SERVICES_DIR") == str(
        isolated["services"]
    )
    assert "PATH" in definition.environment
    assert backend.calls[:2] == [("install", "demo-project"), ("start", "demo-project")]
    assert document["name"] == "demo-project"
    assert "Traceback" not in text


def test_install_with_name_override_and_server_flags(isolated: dict[str, Path]) -> None:
    tmp_path = isolated["tmp"]
    project = _make_project(tmp_path)
    port = _reserve_port()
    backend = RecordingBackend()

    _run(
        [
            "install",
            "--project-dir",
            str(project),
            "--name",
            "desk-server",
            "--port",
            str(port),
            "--host",
            "0.0.0.0",
            "--enable-bridge",
        ],
        backend,
        tmp_path,
    )

    definition = load_definition("desk-server")
    assert definition.port == port
    assert definition.server_args == (
        "--host",
        "0.0.0.0",
        "--port",
        str(port),
        "--enable-bridge",
    )


def test_install_here_uses_current_directory(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _make_project(isolated["tmp"], port=_reserve_port())
    monkeypatch.chdir(project)
    _run(["install", "--here"], RecordingBackend(), isolated["tmp"])
    assert load_definition("demo-project").project_dir == project.resolve()


def test_install_rejects_missing_directory(isolated: dict[str, Path]) -> None:
    code, document, _ = _run(
        ["install", "--project-dir", str(isolated["tmp"] / "missing")],
        RecordingBackend(),
        isolated["tmp"],
    )
    assert code == 1
    assert "does not exist" in document["error"]
    assert not isolated["services"].exists() or not any(isolated["services"].iterdir())


def test_install_rejects_busy_port_without_writing_definition(
    isolated: dict[str, Path],
) -> None:
    project = _make_project(isolated["tmp"])
    port = _reserve_port()
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    listener.listen(1)
    try:
        code, document, text = _run(
            ["install", "--project-dir", str(project), "--port", str(port)],
            RecordingBackend(),
            isolated["tmp"],
        )
    finally:
        listener.close()
    assert code == 2
    assert f"Port {port}" in document["error"]
    assert "--port" in document["error"]
    assert not (isolated["services"] / "demo-project").exists()


def test_install_rejects_existing_definition_for_same_directory(
    isolated: dict[str, Path],
) -> None:
    project = _make_project(isolated["tmp"], port=_reserve_port())
    _run(
        ["install", "--project-dir", str(project)], RecordingBackend(), isolated["tmp"]
    )
    code, document, _ = _run(
        ["install", "--project-dir", str(project)], RecordingBackend(), isolated["tmp"]
    )
    assert code == 1
    assert "already installed" in document["error"]
    assert "service uninstall --name demo-project" in document["error"]


def test_install_rejects_name_used_by_another_directory(
    isolated: dict[str, Path],
) -> None:
    first = _make_project(isolated["tmp"], "one", _reserve_port())
    second = _make_project(isolated["tmp"], "two", _reserve_port())
    _run(["install", "--project-dir", str(first)], RecordingBackend(), isolated["tmp"])
    code, document, _ = _run(
        ["install", "--project-dir", str(second), "--name", "one"],
        RecordingBackend(),
        isolated["tmp"],
    )
    assert code == 1
    assert "already exists" in document["error"]
    assert "--name" in document["error"]
    assert load_definition("one").project_dir == first.resolve()


def test_install_rejects_invalid_name(isolated: dict[str, Path]) -> None:
    project = _make_project(isolated["tmp"], port=_reserve_port())
    code, document, _ = _run(
        ["install", "--project-dir", str(project), "--name", "Bad Name"],
        RecordingBackend(),
        isolated["tmp"],
    )
    assert code == 1
    assert "Invalid service name" in document["error"]


def test_uninstall_removes_definition_and_keeps_workspace_configuration(
    isolated: dict[str, Path],
) -> None:
    tmp_path = isolated["tmp"]
    port = _reserve_port()
    project = _make_project(tmp_path, port=port)
    profile_file = project / ".crystal" / "profile.json"
    profile_before = profile_file.read_text()
    backend = RecordingBackend()
    _run(["install", "--project-dir", str(project)], backend, tmp_path)

    code, document, _ = _run(["uninstall", "--name", "demo-project"], backend, tmp_path)

    assert code == 0 and document["success"] is True
    assert backend.calls[-1] == ("uninstall", "demo-project")
    assert not (isolated["services"] / "demo-project").exists()
    assert profile_file.read_text() == profile_before
    with pytest.raises(ServiceNotFoundError):
        load_definition("demo-project")


def test_uninstall_unknown_service_is_an_error(isolated: dict[str, Path]) -> None:
    code, document, _ = _run(
        ["uninstall", "--name", "ghost"], RecordingBackend(), isolated["tmp"]
    )
    assert code == 1
    assert "No service named 'ghost'" in document["error"]


def test_list_and_status_without_name_show_every_service(
    isolated: dict[str, Path],
) -> None:
    tmp_path = isolated["tmp"]
    one = _make_project(tmp_path, "one", _reserve_port())
    two = _make_project(tmp_path, "two", _reserve_port())
    backend = RecordingBackend()
    _run(["install", "--project-dir", str(one)], backend, tmp_path)
    _run(["install", "--project-dir", str(two)], backend, tmp_path)

    code, document, _ = _run(["list"], backend, tmp_path)
    assert code == 0
    assert [item["name"] for item in document] == ["one", "two"]
    assert all(item["state"] == STATE_STOPPED for item in document)

    code, document, _ = _run(["status"], backend, tmp_path)
    assert code == 0 and [item["name"] for item in document] == ["one", "two"]

    code, document, _ = _run(["status", "--name", "one"], backend, tmp_path)
    assert code == 1  # not running
    assert document["state"] == STATE_STOPPED and document["success"] is True

    lines: list[str] = []
    run_service_command(["list"], backend=backend, stdout=lines.append, health_wait=0.1)
    assert lines[0].startswith("name: one")
    assert "state: stopped" in lines[0]


def test_list_empty(isolated: dict[str, Path]) -> None:
    lines: list[str] = []
    code = run_service_command(
        ["list"], backend=RecordingBackend(), stdout=lines.append
    )
    assert code == 0 and lines == ["No services installed."]


def test_control_verbs_drive_the_backend(isolated: dict[str, Path]) -> None:
    tmp_path = isolated["tmp"]
    project = _make_project(tmp_path, port=_reserve_port())
    backend = RecordingBackend()
    _run(["install", "--project-dir", str(project)], backend, tmp_path)
    backend.calls.clear()

    for verb in ("start", "restart", "stop"):
        code, document, _ = _run([verb, "--name", "demo-project"], backend, tmp_path)
        assert backend.calls[-1] == (verb, "demo-project")
        assert document["action"] == verb
        # start/restart report not healthy (no process); stop succeeds.
        assert code == (0 if verb == "stop" else 1)


def test_unsupported_backend_is_reported_before_anything_is_written(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend_module, "_PLATFORM_BACKENDS", {})
    project = _make_project(isolated["tmp"], port=_reserve_port())
    lines: list[str] = []
    code = run_service_command(
        ["install", "--project-dir", str(project), "--json"],
        stdout=lines.append,
        health_wait=0.1,
    )
    assert code == 1
    assert "not available on" in lines[0]
    assert (
        not any(isolated["services"].iterdir())
        if isolated["services"].exists()
        else True
    )
    code = run_service_command(["list", "--json"], stdout=lines.append)
    assert code == 0


def test_backend_failure_keeps_definition_and_reports_it(
    isolated: dict[str, Path],
) -> None:
    project = _make_project(isolated["tmp"], port=_reserve_port())

    class Failing(RecordingBackend):
        def install(self, definition: ServiceBackend) -> None:
            raise OSError("launchctl boom")

    code, document, text = _run(
        ["install", "--project-dir", str(project)], Failing(), isolated["tmp"]
    )
    assert code == 1
    assert "could not be registered" in document["error"]
    assert "launchctl boom" in document["error"]
    assert "Traceback" not in text
    assert definition_path("demo-project").is_file()


def test_logs_requires_definition_and_log_file(isolated: dict[str, Path]) -> None:
    project = _make_project(isolated["tmp"], port=_reserve_port())
    _run(
        ["install", "--project-dir", str(project)], RecordingBackend(), isolated["tmp"]
    )
    code = run_service_command(
        ["logs", "--name", "demo-project", "--json"],
        stdout=lambda _l: None,
        health_wait=0.1,
    )
    assert code == 1
    log = isolated["services"] / "demo-project" / "service.log"
    log.write_text("first\nsecond\nthird\n")
    lines: list[str] = []
    code = run_service_command(
        ["logs", "--name", "demo-project", "--lines", "2"], stdout=lines.append
    )
    assert code == 0 and lines == ["second", "third"]


def test_port_error_type_is_importable_from_profile_module() -> None:
    assert issubclass(ProjectPortUnavailableError, RuntimeError)


def test_run_without_streams_reports_early_failure_to_launcher_log(
    isolated: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Under Task Scheduler the supervisor is pythonw.exe: no stdout/stderr."""
    import sys

    with capsys.disabled():
        monkeypatch.setattr(sys, "stdout", None)
        monkeypatch.setattr(sys, "stderr", None)
        code = run_service_command(
            ["run", "--name", "ghost", "--services-dir", str(isolated["services"])]
        )
    assert code == 1
    log = isolated["services"] / "ghost" / "launcher.log"
    assert "No service named 'ghost'" in log.read_text()


def test_run_with_streams_reports_early_failure_on_stderr(
    isolated: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    code = run_service_command(["run", "--name", "ghost"])
    assert code == 1
    assert "No service named 'ghost'" in capsys.readouterr().err
    assert not (isolated["services"] / "ghost").exists()
