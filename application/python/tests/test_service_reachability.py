"""What ``crystal-lattice service status`` says about reaching a workspace.

The options a service was installed with say what holds whether or not it
runs; the record of the running server says what holds now. The address for
this network is the one the command-line tool prints at startup.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
from pathlib import Path
from typing import Any, Iterator

import pytest

from agent_terminal_app import server as server_mod
from agent_terminal_app.bridge_client import BridgeClient, BridgeConfig
from agent_terminal_app.connection_record import (
    BRIDGE_CONNECTED,
    BRIDGE_CONNECTING,
    BRIDGE_DISCONNECTED,
    BRIDGE_ERROR,
    BRIDGE_SIGN_IN_REQUIRED,
    ConnectionRecorder,
)
from agent_terminal_app.service.backend import BackendState
from agent_terminal_app.service.definition import (
    ServiceDefinition,
    connection_record_path,
    save_definition,
    write_run_state,
)
from agent_terminal_app.service.status import (
    BRIDGE_NOT_CONFIGURED,
    bind_host,
    evaluate_state,
    port_is_in_use,
    reachability,
    status_document,
)

HOME: Path  # set by the fixture; isolated so no test reaches the user's files


@pytest.fixture(autouse=True)
def _own_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    global HOME
    HOME = tmp_path / "home"
    HOME.mkdir()
    monkeypatch.setenv("HOME", str(HOME))
    monkeypatch.setenv("USERPROFILE", str(HOME))
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(tmp_path / "services"))


def _definition(
    project: Path, *server_args: str, port: int = 8123
) -> ServiceDefinition:
    return ServiceDefinition(
        name="demo",
        project_dir=project,
        launch_command=("/usr/bin/python3", "-m", "agent_terminal_app"),
        server_args=("--port", str(port), *server_args),
        port=port,
        backend="test",
        created_at=1.5,
    )


def _project(tmp_path: Path, name: str = "iocharts") -> Path:
    project = tmp_path / name
    project.mkdir()
    return project


def _profile_entry(project: Path, **values: Any) -> None:
    """Record a workspace in the user's projects file, as the resolver would."""
    path = HOME / ".crystal" / "projects.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    document = json.loads(path.read_text()) if path.is_file() else {"projects": {}}
    document.setdefault("projects", {})[str(project)] = values
    path.write_text(json.dumps(document))


def _user_config(application: dict[str, Any]) -> None:
    path = HOME / ".crystal" / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"application": application}))


def _network_ip(address: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "agent_terminal_app.service.status.get_local_ip", lambda: address
    )


# ---------------------------------------------------------------------------
# Reading the installed options
# ---------------------------------------------------------------------------


def test_a_workspace_on_loopback_is_for_this_computer_only(tmp_path: Path) -> None:
    reach = reachability(_definition(_project(tmp_path)), None)
    assert reach["address"] == {
        "host": "127.0.0.1",
        "port": 8123,
        "network": False,
        "local_url": "http://127.0.0.1:8123",
        "network_url": None,
    }
    assert reach["discovery"] == {"enabled": False, "name": None}
    assert reach["bridge"] == {
        "enabled": False,
        "url": None,
        "name": None,
        "server_id": None,
        "state": None,
    }


def test_a_workspace_for_the_network_shows_the_address_the_tool_prints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path)
    _network_ip("192.168.1.20", monkeypatch)
    reach = reachability(_definition(project, "--host", "0.0.0.0"), None)
    assert reach["address"]["network"] is True
    assert reach["address"]["network_url"] == "http://192.168.1.20:8123"
    assert reach["address"]["local_url"] == "http://127.0.0.1:8123"


def test_without_an_address_on_the_network_none_is_invented(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _network_ip("127.0.0.1", monkeypatch)
    reach = reachability(_definition(_project(tmp_path), "--host", "0.0.0.0"), None)
    assert reach["address"]["network"] is True
    assert reach["address"]["network_url"] is None


def test_advertising_implies_the_network_by_the_servers_own_rule(
    tmp_path: Path,
) -> None:
    assert bind_host(("--enable-bonjour",)) == "0.0.0.0"
    assert bind_host(()) == "127.0.0.1"
    assert bind_host(("--host", "192.168.1.5", "--enable-bonjour")) == "192.168.1.5"
    assert bind_host(("--host=127.0.0.1",)) == "127.0.0.1"
    reach = reachability(_definition(_project(tmp_path), "--enable-bonjour"), None)
    assert reach["address"]["host"] == "0.0.0.0"
    assert reach["address"]["network"] is True


def test_the_advertised_name_is_the_flag_then_the_workspace_profile(
    tmp_path: Path,
) -> None:
    project = _project(tmp_path)
    _profile_entry(project, name="iocharts")
    reach = reachability(_definition(project, "--enable-bonjour"), None)
    assert reach["discovery"] == {"enabled": True, "name": "iocharts"}
    reach = reachability(
        _definition(project, "--enable-bonjour", "--bonjour-service-name", "Charts"),
        None,
    )
    assert reach["discovery"]["name"] == "Charts"
    assert "registered" not in reach["discovery"]


def test_a_workspace_without_a_profile_has_no_advertised_name(tmp_path: Path) -> None:
    reach = reachability(_definition(_project(tmp_path), "--enable-bonjour"), None)
    assert reach["discovery"] == {"enabled": True, "name": None}


def test_a_reading_never_creates_a_profile(tmp_path: Path) -> None:
    project = _project(tmp_path)
    reachability(_definition(project, "--enable-bonjour", "--enable-bridge"), None)
    assert not (HOME / ".crystal" / "projects.json").exists()
    assert not (project / ".crystal").exists()


def test_the_bridge_address_comes_from_the_flag_the_profile_then_the_configuration(
    tmp_path: Path,
) -> None:
    project = _project(tmp_path)
    _user_config({"bridge_url": "wss://config.example/ws/websocket"})
    reach = reachability(_definition(project, "--enable-bridge"), None)
    assert reach["bridge"] == {
        "enabled": True,
        "url": "wss://config.example/ws/websocket",
        "name": None,
        "server_id": None,
        "state": None,
    }

    _profile_entry(
        project,
        name="iocharts",
        bridge_server_id="server-1",
        bridge_url="wss://profile.example/x",
    )
    reach = reachability(_definition(project, "--enable-bridge"), None)
    assert reach["bridge"]["url"] == "wss://profile.example/x"
    assert reach["bridge"]["name"] == "iocharts"
    assert reach["bridge"]["server_id"] == "server-1"

    reach = reachability(
        _definition(
            project,
            "--enable-bridge",
            "--bridge-url",
            "wss://flag.example/ws/websocket",
        ),
        None,
    )
    assert reach["bridge"]["url"] == "wss://flag.example/ws/websocket"
    assert reach["bridge"]["name"] == "iocharts"
    reach = reachability(
        _definition(
            project, "--enable-bridge", "--bridge-display-name", "Charts at the bridge"
        ),
        None,
    )
    assert reach["bridge"]["name"] == "Charts at the bridge"


def test_the_workspace_configuration_wins_over_the_users(tmp_path: Path) -> None:
    project = _project(tmp_path)
    (project / ".crystal").mkdir()
    (project / ".crystal" / "config.json").write_text(
        json.dumps(
            {"application": {"bridge_url": "wss://project.example/ws/websocket"}}
        )
    )
    _user_config({"bridge_url": "wss://user.example/ws/websocket"})
    reach = reachability(_definition(project, "--enable-bridge"), None)
    assert reach["bridge"]["url"] == "wss://project.example/ws/websocket"


def test_the_bridge_without_any_address_says_so(tmp_path: Path) -> None:
    reach = reachability(_definition(_project(tmp_path), "--enable-bridge"), None)
    assert reach["bridge"]["enabled"] is True
    assert reach["bridge"]["url"] is None
    assert reach["bridge"]["state"] == BRIDGE_NOT_CONFIGURED


def test_the_record_of_the_running_server_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path)
    _network_ip("10.0.0.7", monkeypatch)
    record = {
        "pid": os.getpid(),
        "host": "0.0.0.0",
        "port": 9001,
        "network": True,
        "discovery": {"enabled": True, "name": "iocharts", "registered": True},
        "bridge": {
            "enabled": True,
            "url": "wss://live.example/ws/websocket",
            "name": "iocharts",
            "server_id": "server-9",
            "state": "connected",
        },
    }
    reach = reachability(_definition(project), record)
    assert reach["address"] == {
        "host": "0.0.0.0",
        "port": 9001,
        "network": True,
        "local_url": "http://127.0.0.1:9001",
        "network_url": "http://10.0.0.7:9001",
    }
    assert reach["discovery"] == {
        "enabled": True,
        "name": "iocharts",
        "registered": True,
    }
    assert reach["bridge"]["state"] == "connected"
    assert reach["bridge"]["server_id"] == "server-9"


# ---------------------------------------------------------------------------
# The status document
# ---------------------------------------------------------------------------


def _stopped_backend(**overrides: Any) -> BackendState:
    values: dict[str, Any] = dict(
        backend="test", installed=True, unit_present=True, running=False
    )
    values.update(overrides)
    return BackendState(**values)


def test_a_stopped_workspace_reports_how_it_can_be_reached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path)
    _network_ip("192.168.1.20", monkeypatch)
    _profile_entry(project, name="iocharts")
    definition = _definition(
        project, "--host", "0.0.0.0", "--enable-bonjour", "--enable-bridge"
    )
    save_definition(definition)
    document = status_document(definition, _stopped_backend(), now=100.0)
    assert document["state"] == "stopped"
    assert document["port_in_use"] is False
    assert document["address"]["network_url"] == "http://192.168.1.20:8123"
    assert document["discovery"]["name"] == "iocharts"
    assert document["bridge"] == {
        "enabled": True,
        "url": None,
        "name": "iocharts",
        "server_id": None,
        "state": BRIDGE_NOT_CONFIGURED,
    }


def test_the_live_record_is_read_only_while_its_server_runs(tmp_path: Path) -> None:
    project = _project(tmp_path)
    definition = _definition(project, "--enable-bridge")
    save_definition(definition)
    write_run_state("demo", supervisor_pid=os.getpid(), server_pid=os.getpid())
    connection_record_path("demo").write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "host": "0.0.0.0",
                "port": 8123,
                "bridge": {
                    "enabled": True,
                    "url": "wss://live.example/x",
                    "state": "connected",
                },
            }
        )
    )
    document = status_document(definition, _stopped_backend(running=True), now=100.0)
    assert document["address"]["host"] == "0.0.0.0"
    assert document["bridge"]["state"] == "connected"

    # A record of a server that is gone says nothing.
    connection_record_path("demo").write_text(
        json.dumps({"pid": os.getpid() + 1, "host": "10.1.1.1", "port": 8123})
    )
    document = status_document(definition, _stopped_backend(running=True), now=100.0)
    assert document["address"]["host"] == "127.0.0.1"


@pytest.fixture()
def busy_port() -> Iterator[int]:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(16)
    try:
        yield server.getsockname()[1]
    finally:
        server.close()


def test_a_port_held_by_another_program_is_reported_when_nothing_runs(
    tmp_path: Path, busy_port: int
) -> None:
    assert port_is_in_use(busy_port) is True
    assert port_is_in_use(busy_port, "0.0.0.0") is True
    definition = _definition(_project(tmp_path), port=busy_port)
    save_definition(definition)
    document = status_document(definition, _stopped_backend(), now=100.0)
    assert document["port_in_use"] is True
    assert document["state"] == "stopped"
    assert (
        document["detail"]
        == f"no process is running; port {busy_port} is in use by another program"
    )

    document = status_document(
        definition, _stopped_backend(last_exit_status=1), now=100.0
    )
    assert document["state"] == "failed"
    assert (
        f"last exit status 1; port {busy_port} is in use by another program"
        in document["detail"]
    )


def test_the_port_is_not_judged_while_the_services_own_processes_are_up(
    tmp_path: Path, busy_port: int
) -> None:
    definition = _definition(_project(tmp_path), port=busy_port)
    save_definition(definition)
    write_run_state("demo", supervisor_pid=os.getpid(), server_pid=os.getpid())
    document = status_document(definition, _stopped_backend(), now=100.0)
    assert document["port_in_use"] is False
    assert document["state"] == "starting"


def test_a_free_port_is_not_reported_as_in_use(tmp_path: Path) -> None:
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    free = probe.getsockname()[1]
    probe.close()
    assert port_is_in_use(free) is False
    assert port_is_in_use(0) is False


def test_evaluate_state_explains_a_busy_port() -> None:
    state, detail = evaluate_state(
        definition_present=True,
        backend_state=_stopped_backend(),
        supervisor_alive=False,
        server_alive=False,
        healthy=False,
        started_at=None,
        now=100.0,
        port_in_use=True,
        port=8000,
    )
    assert (state, detail) == (
        "stopped",
        "no process is running; port 8000 is in use by another program",
    )


# ---------------------------------------------------------------------------
# The server's record
# ---------------------------------------------------------------------------


def test_the_recorder_writes_the_facts_and_the_bridge_state(tmp_path: Path) -> None:
    path = tmp_path / "service" / "connection.json"
    recorder = ConnectionRecorder(path)
    recorder.update_bridge_state(
        "connected"
    )  # nothing was written yet: nothing to update
    assert not path.exists()
    recorder.write(
        {"host": "0.0.0.0", "port": 8123, "bridge": {"enabled": True}},
        bridge_state=BRIDGE_CONNECTING,
        discovery_registered=True,
    )
    record = json.loads(path.read_text())
    assert record["pid"] == os.getpid()
    assert record["bridge"]["state"] == BRIDGE_CONNECTING
    assert record["discovery"] == {"registered": True}
    recorder.update_bridge_state(BRIDGE_SIGN_IN_REQUIRED)
    assert json.loads(path.read_text())["bridge"]["state"] == BRIDGE_SIGN_IN_REQUIRED
    assert not path.with_name("connection.json.tmp").exists()
    recorder.clear()
    assert not path.exists()


def test_the_connection_record_names_the_supervisor_that_started_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "service" / "connection.json"
    monkeypatch.setenv("CRYSTAL_SERVICE_SUPERVISOR_PID", "4242")
    recorder = ConnectionRecorder(path)
    recorder.write({"host": "0.0.0.0", "port": 8123}, bridge_state=BRIDGE_CONNECTING)
    record = json.loads(path.read_text())
    assert (record["pid"], record["supervisor_pid"]) == (os.getpid(), 4242)
    recorder.update_bridge_state(BRIDGE_SIGN_IN_REQUIRED)
    assert json.loads(path.read_text())["supervisor_pid"] == 4242


def test_a_server_without_a_supervisor_writes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CRYSTAL_SERVICE_STARTUP_RECORD", raising=False)
    assert ConnectionRecorder.from_environment() is None
    monkeypatch.setenv("CRYSTAL_SERVICE_STARTUP_RECORD", "/svc/demo/startup.json")
    recorder = ConnectionRecorder.from_environment()
    assert recorder is not None and recorder.path == Path("/svc/demo/connection.json")


def test_the_server_records_how_it_can_be_reached_and_removes_it_on_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record = tmp_path / "svc" / "connection.json"
    monkeypatch.setenv(
        "CRYSTAL_SERVICE_STARTUP_RECORD", str(record.with_name("startup.json"))
    )
    server_mod.configure_integrations(
        server_mod.ServerIntegrationRuntimeConfig(
            connection=server_mod.ConnectionRuntimeConfig(
                host="0.0.0.0", port=8123, network=True
            )
        )
    )
    try:
        asyncio.run(server_mod._on_startup())
        document = json.loads(record.read_text())
        assert document["pid"] == os.getpid()
        assert document["host"] == "0.0.0.0" and document["port"] == 8123
        assert document["discovery"] == {"enabled": False, "name": None}
        assert document["bridge"]["state"] is None
        asyncio.run(server_mod._on_shutdown())
        assert not record.exists()
    finally:
        server_mod.configure_integrations(None)


def test_the_bridge_client_starts_with_or_without_a_supervisor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CRYSTAL_SERVICE_STARTUP_RECORD", raising=False)
    server_mod.configure_integrations(
        server_mod.ServerIntegrationRuntimeConfig(
            bridge=server_mod.bridge_mod.BridgeConfig(
                bridge_url="ws://127.0.0.1:1/ws/websocket",
                server_id="server-1",
                display_name="demo",
                computer_name="host",
                location=None,
                local_http_base="http://127.0.0.1:8123",
            ),
            connection=server_mod.ConnectionRuntimeConfig(
                host="127.0.0.1", port=8123, network=False, bridge_enabled=True
            ),
        )
    )

    async def scenario() -> None:
        try:
            await server_mod._on_startup()
            # Started regardless of a record: it serves the terminal too.
            assert server_mod._bridge_task is not None
            assert server_mod._connection_recorder is None
        finally:
            await server_mod._on_shutdown()

    try:
        asyncio.run(scenario())
    finally:
        server_mod.configure_integrations(None)


def test_the_client_reports_its_state_to_its_observer() -> None:
    client = BridgeClient(
        BridgeConfig(
            bridge_url="wss://bridge.example/ws/websocket",
            server_id="s",
            display_name="d",
            computer_name="h",
            location=None,
            local_http_base="http://127.0.0.1:9000",
        )
    )
    states: list[str] = []
    client.on_state = states.append
    client._report_failure("sign_in_required", 2.0)
    client._report_failure("bridge_unavailable", 2.0)
    client._report_failure("invalid_token", 2.0)
    client._report_state("connected")
    asyncio.run(client.stop())
    assert states == [
        BRIDGE_SIGN_IN_REQUIRED,
        BRIDGE_DISCONNECTED,
        BRIDGE_ERROR,
        BRIDGE_CONNECTED,
        BRIDGE_DISCONNECTED,
    ]
