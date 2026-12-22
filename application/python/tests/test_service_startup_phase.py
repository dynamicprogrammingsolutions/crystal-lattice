"""The startup phase of a service, the wait for it, the log level, and the log's rotation.

Covers what the server writes while it prepares, what ``service status``
makes of it, how long ``install``/``start``/``restart`` wait and when they
stop waiting early, a Python that no longer exists, the log level of a
service, and the service log that is moved aside when it grew too large.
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

from agent_terminal_app.service import (
    BackendState,
    ServiceBackend,
    ServiceDefinition,
    ServiceDefinitionError,
)
from agent_terminal_app.service import runner as runner_module
from agent_terminal_app.service import status as status_module
from agent_terminal_app.service.cli import (
    MAX_STARTS_DURING_WAIT,
    _wait_for_ready,
    run_service_command,
)
from agent_terminal_app.service.definition import (
    LOG_LEVELS,
    ServiceNotFoundError,
    load_definition,
    set_log_level,
    validate_log_level,
    write_run_state,
)
from agent_terminal_app.service.status import (
    STATE_DEGRADED,
    STATE_STARTING,
    STATE_STOPPED,
    live_startup_record,
    missing_runtime_path,
    read_startup_record,
    status_document,
)
from agent_terminal_app.startup_phase import (
    ACTION_CHECK,
    ACTION_INSTALL,
    PHASE_PREPARING_PLUGINS,
    PHASE_STARTING,
    StartupPhaseRecorder,
    StartupProgress,
    recorder_from_environment,
    startup_phase_detail,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _definition(tmp_path: Path, **overrides: Any) -> ServiceDefinition:
    fields: dict[str, Any] = {
        "name": "demo",
        "project_dir": tmp_path / "project",
        "launch_command": (str(Path(os.sys.executable)), "-m", "agent_terminal_app"),
        "server_args": (),
        "port": _closed_port(),
        "backend": "recording",
        "created_at": 0.0,
    }
    fields.update(overrides)
    return ServiceDefinition(**fields)


def _backend(**overrides: Any) -> BackendState:
    fields: dict[str, Any] = {
        "backend": "recording",
        "installed": True,
        "unit_present": True,
        "running": False,
        "last_exit_status": 0,
    }
    fields.update(overrides)
    return BackendState(**fields)


@pytest.fixture
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    home = tmp_path / "home"
    services = tmp_path / "services"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(services))
    return {"home": home, "services": services}


class RecordingBackend:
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
        return _backend()


def _run(argv: list[str], backend: RecordingBackend) -> tuple[int, list[Any]]:
    lines: list[Any] = []
    code = run_service_command(
        [*argv, "--json"],
        backend=backend,
        stdout=lines.append,
        health_wait=0.2,
    )
    documents = [json.loads(line) for line in lines]
    return code, documents


# ---------------------------------------------------------------------------
# The phase in words
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (
            {"phase": PHASE_PREPARING_PLUGINS, "plugin": "/dev/plugin", "index": 3, "total": 12, "action": ACTION_CHECK},
            "preparing plugins: /dev/plugin (3 of 12)",
        ),
        (
            {"phase": PHASE_PREPARING_PLUGINS, "plugin": "git+https://x/y", "index": 1, "total": 1, "action": ACTION_INSTALL},
            "installing plugin: git+https://x/y (1 of 1)",
        ),
        ({"phase": PHASE_PREPARING_PLUGINS, "plugin": "/dev/plugin"}, "preparing plugins: /dev/plugin"),
        ({"phase": PHASE_PREPARING_PLUGINS}, "preparing plugins: plugins"),
        ({"phase": PHASE_STARTING}, "starting; health check pending"),
        ({}, ""),
    ],
)
def test_the_phase_in_words(record: dict[str, Any], expected: str) -> None:
    assert startup_phase_detail(record) == expected


def test_the_recorder_writes_its_own_pid_and_is_found_from_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "services" / "demo" / "startup.json"
    recorder = StartupPhaseRecorder(path)
    recorder.preparing_plugins(plugin="p", index=2, total=5, action=ACTION_INSTALL)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["phase"] == PHASE_PREPARING_PLUGINS
    assert (record["plugin"], record["index"], record["total"], record["action"]) == ("p", 2, 5, ACTION_INSTALL)
    assert record["pid"] == os.getpid() and isinstance(record["updated_at"], float)
    recorder.starting()
    assert json.loads(path.read_text(encoding="utf-8"))["phase"] == PHASE_STARTING
    recorder.clear()
    assert not path.exists()

    monkeypatch.delenv("CRYSTAL_SERVICE_STARTUP_RECORD", raising=False)
    assert recorder_from_environment() is None
    monkeypatch.setenv("CRYSTAL_SERVICE_STARTUP_RECORD", str(path))
    found = recorder_from_environment()
    assert found is not None
    found.starting()
    assert path.exists()


def test_a_record_that_cannot_be_written_is_skipped(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where a directory is needed", encoding="utf-8")
    recorder = StartupPhaseRecorder(blocker / "services" / "demo" / "startup.json")
    recorder.preparing_plugins(plugin="p", index=1, total=1, action=ACTION_CHECK)
    recorder.starting()
    recorder.clear()


def test_the_progress_callback_keeps_the_record_and_shows_one_line_per_plugin(
    tmp_path: Path,
) -> None:
    recorder = StartupPhaseRecorder(tmp_path / "startup.json")
    shown: list[str] = []

    class Console:
        def write(self, text: str) -> None:
            shown.append(text)

        def flush(self) -> None:
            pass

    progress = StartupProgress(recorder=recorder, console=Console())  # type: ignore[arg-type]
    progress("plugin_resolve_started", {"plugin": "/dev/a", "index": 1, "total": 3})
    record = json.loads((tmp_path / "startup.json").read_text(encoding="utf-8"))
    assert (record["plugin"], record["action"]) == ("/dev/a", ACTION_CHECK)
    progress("plugin_install_started", {"plugin": "/dev/a", "tool": "pip"})
    record = json.loads((tmp_path / "startup.json").read_text(encoding="utf-8"))
    assert record["action"] == ACTION_INSTALL
    progress("plugin_install_output", {"plugin": "/dev/a", "line": "not recorded"})
    progress("plugin_resolve_finished", {"plugin": "/dev/a", "index": 1, "total": 3})
    progress("plugin_resolve_started", {"plugin": "/dev/b", "index": 2, "total": 3})
    record = json.loads((tmp_path / "startup.json").read_text(encoding="utf-8"))
    assert (record["plugin"], record["index"], record["action"]) == ("/dev/b", 2, ACTION_CHECK)
    # One line per plugin on the console; the output of pip is not shown.
    assert [line.strip() for line in shown if line.strip()] == [
        "Preparing plugin: /dev/a (1 of 3)",
        "Preparing plugin: /dev/b (2 of 3)",
    ]
    progress.starting()
    assert json.loads((tmp_path / "startup.json").read_text(encoding="utf-8"))["phase"] == PHASE_STARTING
    progress.finished()
    assert not (tmp_path / "startup.json").exists()


def test_without_a_recorder_or_a_console_the_progress_callback_is_quiet() -> None:
    progress = StartupProgress()
    progress("plugin_resolve_started", {"plugin": "p", "index": 1, "total": 1})
    progress.starting()
    progress.finished()


# ---------------------------------------------------------------------------
# What status makes of the record
# ---------------------------------------------------------------------------


def test_only_the_running_servers_own_record_counts() -> None:
    assert live_startup_record(None, 1, True) is None
    assert live_startup_record({"pid": 1}, 1, False) is None
    assert live_startup_record({"pid": 2}, 1, True) is None
    assert live_startup_record({"pid": 2}, True, True) is None
    assert live_startup_record({"pid": 7, "phase": "starting"}, 7, True) == {
        "pid": 7,
        "phase": "starting",
    }


def test_a_record_names_the_supervisor_that_started_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "startup.json"
    monkeypatch.setenv("CRYSTAL_SERVICE_SUPERVISOR_PID", "4242")
    StartupPhaseRecorder(path).starting()
    assert json.loads(path.read_text(encoding="utf-8"))["supervisor_pid"] == 4242
    path.unlink()
    monkeypatch.delenv("CRYSTAL_SERVICE_SUPERVISOR_PID")
    StartupPhaseRecorder(path).starting()
    assert "supervisor_pid" not in json.loads(path.read_text(encoding="utf-8"))


def test_a_server_started_through_a_launcher_is_recognized_by_its_supervisor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On Windows a venv's python.exe starts the interpreter as its child.

    Measured on Windows ARM64: the process the supervisor started was
    6312; the interpreter that ran the server was its child, 4816.
    """
    started, interpreter, supervisor, other = 6312, 4816, 99, 100
    record = {"pid": interpreter, "phase": "preparing_plugins", "supervisor_pid": supervisor}
    monkeypatch.setattr(
        status_module, "pid_alive", lambda pid: pid in {started, interpreter, supervisor}
    )
    # By pid alone the record is a stranger: that was the defect.
    assert live_startup_record(record, started, True) is None
    # Named by the running supervisor, with its writer alive, it counts.
    assert live_startup_record(record, started, True, supervisor) == record
    assert live_startup_record(record, started, True, other) is None
    assert live_startup_record(record, started, False, supervisor) is None
    gone = {"pid": 5, "phase": "starting", "supervisor_pid": supervisor}
    assert live_startup_record(gone, started, True, supervisor) is None
    own = {"pid": 7, "phase": "starting", "supervisor_pid": other}
    assert live_startup_record(own, 7, True, supervisor) == own
    assert live_startup_record({"pid": 7, "phase": "starting"}, 7, True) == {
        "pid": 7,
        "phase": "starting",
    }


def test_a_server_preparing_plugins_is_starting_however_long_it_takes() -> None:
    from agent_terminal_app.service.status import evaluate_state

    state, detail = evaluate_state(
        definition_present=True,
        backend_state=_backend(running=True),
        supervisor_alive=True,
        server_alive=True,
        healthy=False,
        started_at=0.0,
        now=100_000.0,
        startup_phase=PHASE_PREPARING_PLUGINS,
        startup_detail="installing plugin: x (3 of 12)",
        startup_updated_at=99_990.0,
    )
    assert (state, detail) == (STATE_STARTING, "installing plugin: x (3 of 12)")


def test_the_starting_window_counts_from_the_last_change_of_phase() -> None:
    from agent_terminal_app.service.status import STARTING_WINDOW_SECONDS, evaluate_state

    common: dict[str, Any] = {
        "definition_present": True,
        "backend_state": _backend(running=True),
        "supervisor_alive": True,
        "server_alive": True,
        "healthy": False,
        "now": 1000.0,
    }
    # The process started long ago and left no record: too old to be starting.
    assert evaluate_state(started_at=0.0, **common) == (
        STATE_DEGRADED,
        "processes are up but the HTTP health check fails",
    )
    # It says it finished preparing ten seconds ago: it is starting.
    state, detail = evaluate_state(
        started_at=0.0,
        startup_phase=PHASE_STARTING,
        startup_updated_at=1000.0 - 10.0,
        **common,
    )
    assert state == STATE_STARTING and "health check pending (10s)" in detail
    # The phase changed a long time ago and it still does not answer.
    state, _ = evaluate_state(
        started_at=0.0,
        startup_phase=PHASE_STARTING,
        startup_updated_at=1000.0 - STARTING_WINDOW_SECONDS - 1.0,
        **common,
    )
    assert state == STATE_DEGRADED


def test_a_missing_python_is_named(tmp_path: Path) -> None:
    gone = tmp_path / "gone" / "bin" / "python"
    assert missing_runtime_path(_definition(tmp_path, launch_command=(str(gone), "-m", "x"))) == str(gone)
    assert missing_runtime_path(_definition(tmp_path)) is None
    assert missing_runtime_path(_definition(tmp_path, launch_command=("python3", "-m", "x"))) is None

    from agent_terminal_app.service.status import evaluate_state

    state, detail = evaluate_state(
        definition_present=True,
        backend_state=_backend(),
        supervisor_alive=False,
        server_alive=False,
        healthy=False,
        started_at=None,
        now=0.0,
        runtime_missing_path=str(gone),
    )
    assert state == STATE_STOPPED
    assert "no longer exists" in detail and str(gone) in detail and "install the service again" in detail


def test_the_status_document_reports_the_phase_and_the_rest(
    isolated: dict[str, Path],
) -> None:
    definition = _definition(isolated["home"], log_level="DEBUG")
    write_run_state(definition.name, supervisor_pid=os.getpid(), server_pid=os.getpid())
    recorder = StartupPhaseRecorder(definition.startup_record_file)
    recorder.preparing_plugins(plugin="dev.plugin", index=4, total=9, action=ACTION_INSTALL)

    document = status_document(definition, _backend(running=True), now=1.0)

    assert document["state"] == STATE_STARTING
    assert document["detail"] == "installing plugin: dev.plugin (4 of 9)"
    assert document["startup_phase"] == PHASE_PREPARING_PLUGINS
    assert document["startup_detail"] == "installing plugin: dev.plugin (4 of 9)"
    assert (document["startup_plugin"], document["startup_index"], document["startup_total"]) == (
        "dev.plugin",
        4,
        9,
    )
    assert document["startup_action"] == ACTION_INSTALL
    assert document["log_level"] == "DEBUG"
    assert document["runtime_missing"] is False
    assert read_startup_record(definition.name) == read_startup_record(definition.name)
    assert isinstance(read_startup_record(definition.name), dict)


def test_a_record_of_an_earlier_server_is_ignored(isolated: dict[str, Path]) -> None:
    definition = _definition(isolated["home"])
    write_run_state(definition.name, supervisor_pid=os.getpid(), server_pid=os.getpid())
    definition.startup_record_file.parent.mkdir(parents=True, exist_ok=True)
    definition.startup_record_file.write_text(
        json.dumps({"phase": PHASE_PREPARING_PLUGINS, "pid": os.getpid() + 1}) + "\n",
        encoding="utf-8",
    )
    document = status_document(definition, _backend(), now=1.0)
    # The record belongs to another pid: it says nothing. The live pid makes
    # the service "starting", as any young process without a record.
    assert "startup_phase" not in document
    assert document["state"] == STATE_STARTING


def test_the_application_log_of_a_service_is_found_from_its_flags(
    isolated: dict[str, Path],
) -> None:
    from agent_terminal_app.service.status import application_log_path

    project = isolated["home"] / "project"
    default = project / ".crystal" / "crystal.log"
    assert application_log_path(_definition(isolated["home"], project_dir=project)) == default
    assert application_log_path(_definition(isolated["home"], project_dir=project, server_args=("--no-log-file",))) is None
    assert application_log_path(
        _definition(isolated["home"], project_dir=project, server_args=("--log-file", "logs/app.log"))
    ) == project / "logs" / "app.log"
    assert application_log_path(
        _definition(isolated["home"], project_dir=project, server_args=("--log-file=/tmp/x.log",))
    ) == Path("/tmp/x.log")
    # An explicit file wins even next to --no-log-file, as it does for the server.
    assert application_log_path(
        _definition(isolated["home"], project_dir=project, server_args=("--no-log-file", "--log-file", "a.log"))
    ) == project / "a.log"
    definition = _definition(isolated["home"], project_dir=project)
    document = status_document(definition, _backend(), now=1.0)
    assert document["application_log_file"] == str(default)


# ---------------------------------------------------------------------------
# The wait
# ---------------------------------------------------------------------------


class _Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - http.server's name
        body = json.dumps({"status": "ok"}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        pass


def _serve_health() -> tuple[int, http.server.ThreadingHTTPServer]:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Health)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server.server_address[1], server


def test_the_wait_ends_when_the_server_answers(isolated: dict[str, Path]) -> None:
    port, server = _serve_health()
    try:
        assert _wait_for_ready(_definition(isolated["home"], port=port), timeout=5.0) == (True, None)
    finally:
        server.shutdown()


def test_the_wait_gives_up_when_nothing_is_running(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    import agent_terminal_app.service.cli as cli_module

    monkeypatch.setattr(cli_module, "DEAD_GRACE_SECONDS", 0.3)
    began = __import__("time").monotonic()
    healthy, reason = _wait_for_ready(_definition(isolated["home"]), timeout=30.0)
    assert healthy is False
    assert reason is not None and reason.startswith("no process is running; see ")
    assert __import__("time").monotonic() - began < 10.0


def test_the_wait_gives_up_when_the_server_is_started_again_and_again(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    import agent_terminal_app.service.cli as cli_module

    definition = _definition(isolated["home"])
    started = {"at": 1.0}
    write_run_state(definition.name, supervisor_pid=os.getpid(), server_pid=os.getpid())

    def restart_every_time(_seconds: float) -> None:
        started["at"] += 1.0
        path = definition.run_state_file
        data = json.loads(path.read_text(encoding="utf-8"))
        data["started_at"] = started["at"]
        path.write_text(json.dumps(data) + "\n", encoding="utf-8")

    monkeypatch.setattr(cli_module.time, "sleep", restart_every_time)
    healthy, reason = _wait_for_ready(definition, timeout=30.0)
    assert healthy is False
    assert reason is not None
    assert reason.startswith(f"the server was started {MAX_STARTS_DURING_WAIT} times without answering")


def test_the_wait_announces_each_change(isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    import agent_terminal_app.service.cli as cli_module

    definition = _definition(isolated["home"])
    write_run_state(definition.name, supervisor_pid=os.getpid(), server_pid=os.getpid())
    recorder = StartupPhaseRecorder(definition.startup_record_file)
    recorder.preparing_plugins(plugin="first", index=1, total=2, action=ACTION_CHECK)
    announced: list[str] = []
    calls = {"count": 0}

    def advance(_seconds: float) -> None:
        calls["count"] += 1
        if calls["count"] == 3:
            recorder.preparing_plugins(plugin="second", index=2, total=2, action=ACTION_INSTALL)
        elif calls["count"] >= 5:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli_module.time, "sleep", advance)
    with pytest.raises(KeyboardInterrupt):
        _wait_for_ready(definition, timeout=30.0, announce=announced.append)
    assert announced == [
        "preparing plugins: first (1 of 2)",
        "installing plugin: second (2 of 2)",
    ]


def test_a_timeout_says_how_long_it_waited(isolated: dict[str, Path]) -> None:
    healthy, reason = _wait_for_ready(_definition(isolated["home"]), timeout=0.2)
    assert healthy is False
    assert reason is not None and "within 0s" in reason


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------


def test_install_stores_the_log_level(isolated: dict[str, Path]) -> None:
    project = isolated["home"] / "project"
    (project / ".crystal").mkdir(parents=True)
    backend = RecordingBackend()
    code, documents = _run(
        ["install", "--project-dir", str(project), "--name", "demo", "--port", str(_closed_port()), "--log-level", "INFO"],
        backend,
    )
    assert code == 1  # nothing answers the health check: the recording backend starts no process
    assert load_definition("demo").log_level == "INFO"
    assert documents[-1]["log_level"] == "INFO"


def test_set_log_level_changes_the_definition_and_says_when_it_applies(
    isolated: dict[str, Path],
) -> None:
    from agent_terminal_app.service.definition import save_definition

    save_definition(_definition(isolated["home"]))
    backend = RecordingBackend()
    code, documents = _run(["set-log-level", "--name", "demo", "--level", "debug"], backend)
    assert code == 0
    assert load_definition("demo").log_level == "DEBUG"
    assert documents == [
        {
            "success": True,
            "action": "set-log-level",
            "name": "demo",
            "log_level": "DEBUG",
            "note": "applies when the server starts again: crystal-lattice service restart --name demo",
        }
    ]
    code, documents = _run(["set-log-level", "--name", "demo", "--level", "default"], backend)
    assert code == 0 and load_definition("demo").log_level is None
    assert backend.calls == []  # the running server is not touched


def test_set_log_level_rejects_an_unknown_service_or_level(isolated: dict[str, Path]) -> None:
    backend = RecordingBackend()
    code, documents = _run(["set-log-level", "--name", "none", "--level", "debug"], backend)
    assert code == 1 and documents[0]["success"] is False
    with pytest.raises(SystemExit) as raised:
        run_service_command(["set-log-level", "--name", "none", "--level", "loud"], backend=backend)
    assert raised.value.code == 2


def test_ctrl_c_during_install_leaves_the_service_in_place(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    import agent_terminal_app.service.cli as cli_module

    project = isolated["home"] / "project"
    (project / ".crystal").mkdir(parents=True)

    def interrupted(*args: Any, **kwargs: Any) -> tuple[bool, None]:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli_module, "_wait_for_ready", interrupted)
    backend = RecordingBackend()
    code, documents = _run(
        ["install", "--project-dir", str(project), "--name", "demo", "--port", str(_closed_port())],
        backend,
    )
    assert code == 0
    assert documents[-1]["success"] is True
    assert documents[-1]["waiting"] == "interrupted"
    assert "service status --name demo" in documents[-1]["note"]
    assert "uninstall" not in [call[0] for call in backend.calls]
    assert load_definition("demo") is not None


def test_a_failed_wait_names_the_reason(isolated: dict[str, Path]) -> None:
    project = isolated["home"] / "project"
    (project / ".crystal").mkdir(parents=True)
    backend = RecordingBackend()
    code, documents = _run(
        ["install", "--project-dir", str(project), "--name", "demo", "--port", str(_closed_port())],
        backend,
    )
    assert code == 1
    error = documents[-1]["error"]
    assert error.startswith("the service did not become healthy within ")
    assert "unit was removed and the definition kept" in error


def test_the_parser_offers_the_log_level() -> None:
    from agent_terminal_app.service.cli import HEALTH_WAIT_SECONDS, build_parser

    assert HEALTH_WAIT_SECONDS >= 3600.0
    parser = build_parser()
    args = parser.parse_args(["install", "--here", "--log-level", "DEBUG"])
    assert args.log_level == "DEBUG"
    # Levels read the same in any case.
    args = parser.parse_args(["install", "--here", "--log-level", "info"])
    assert args.log_level == "INFO"
    args = parser.parse_args(["set-log-level", "--name", "demo", "--level", "default"])
    assert (args.verb, args.name, args.level) == ("set-log-level", "demo", "DEFAULT")


# ---------------------------------------------------------------------------
# The definition, the supervisor, and the log
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("level", [*LOG_LEVELS, "info", None])
def test_the_log_level_round_trips_through_the_definition(
    isolated: dict[str, Path], level: str | None
) -> None:
    from agent_terminal_app.service.definition import save_definition

    definition = _definition(isolated["home"], log_level=level)
    save_definition(definition)
    loaded = load_definition("demo")
    assert loaded.log_level == (level.upper() if level else None)
    data = json.loads((isolated["services"] / "demo" / "definition.json").read_text(encoding="utf-8"))
    assert data["log_level"] == loaded.log_level


def test_an_invalid_log_level_is_refused(isolated: dict[str, Path]) -> None:
    with pytest.raises(ServiceDefinitionError):
        validate_log_level("LOUD")
    assert validate_log_level(None) is None and validate_log_level(" debug ") == "DEBUG"


def test_set_log_level_on_a_missing_service_is_named(isolated: dict[str, Path]) -> None:
    with pytest.raises(ServiceNotFoundError):
        set_log_level("none", "DEBUG")


def test_a_definition_without_the_level_still_loads(isolated: dict[str, Path]) -> None:
    services = isolated["services"] / "demo"
    services.mkdir(parents=True)
    (services / "definition.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "name": "demo",
                "project_dir": str(isolated["home"]),
                "launch_command": ["python", "-m", "agent_terminal_app"],
                "server_args": [],
                "port": 8123,
                "backend": "launchd",
                "created_at": 0.0,
                "environment": {},
            }
        ),
        encoding="utf-8",
    )
    assert load_definition("demo").log_level is None


def test_the_supervisor_tells_the_server_where_to_write_and_what_to_log(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    definition = _definition(isolated["home"], log_level="DEBUG")
    environment = runner_module._child_environment(definition)
    assert environment["CRYSTAL_SERVICE_STARTUP_RECORD"] == str(definition.startup_record_file)
    assert environment["LOG_LEVEL"] == "DEBUG"
    assert environment["CRYSTAL_SERVICE_SUPERVISOR_PID"] == str(os.getpid())
    plain = runner_module._child_environment(_definition(isolated["home"]))
    assert "LOG_LEVEL" not in plain


def test_a_large_service_log_is_moved_aside_at_start(
    isolated: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner_module, "SERVICE_LOG_ROTATE_BYTES", 100)
    definition = _definition(isolated["home"])
    log = definition.log_file
    log.parent.mkdir(parents=True, exist_ok=True)
    assert runner_module._rotate_log(log) is None  # nothing there yet
    log.write_text("x" * 50, encoding="utf-8")
    assert runner_module._rotate_log(log) is None  # still small
    log.write_text("x" * 200, encoding="utf-8")
    kept = runner_module._rotate_log(log)
    assert kept is not None and kept.name == "service.log.1"
    assert kept.stat().st_size == 200 and not log.exists()
    log.write_text("y" * 200, encoding="utf-8")
    runner_module._rotate_log(log)
    assert kept.read_text(encoding="utf-8") == "y" * 200  # one kept log, replaced

