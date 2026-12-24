"""``crystal-lattice service reinstall``.

A service is installed again from its own definition with the tool in use.
Only what the request names changes; the environment, the log level, and
any recorded option the application does not show survive.
"""

from __future__ import annotations

import json
import socket
import sys
from pathlib import Path
from typing import Any

import pytest

from agent_terminal_app.service import (
    ReinstallChanges,
    ReinstallError,
    ServiceDefinition,
    apply_changes,
    load_definition,
    save_definition,
)
from agent_terminal_app.service.backend import BackendState, ServiceBackend
from agent_terminal_app.service.cli import run_service_command
from agent_terminal_app.service.definition import remove_run_state  # noqa: F401

RECORDED = [
    "--port",
    "8000",
    "--host",
    "127.0.0.1",
    "--enable-bridge",
    "--bridge-url",
    "wss://old.example/ws/websocket",
    "--bridge-display-name",
    "Old name",
    "--bridge-location",
    "Office",
    "--log-level",
    "DEBUG",
    "--no-tty",
]


# ---------------------------------------------------------------------------
# Editing the recorded arguments
# ---------------------------------------------------------------------------


def test_nothing_asked_changes_nothing() -> None:
    assert apply_changes(RECORDED, ReinstallChanges()) == RECORDED
    assert ReinstallChanges().requested() == []


def test_the_network_turns_on_and_off_without_touching_the_rest() -> None:
    assert apply_changes(RECORDED, ReinstallChanges(network=True)) == [
        "--port",
        "8000",
        "--host",
        "0.0.0.0",
        *RECORDED[4:],
    ]
    assert apply_changes(["--port", "8000"], ReinstallChanges(network=False)) == [
        "--port",
        "8000",
    ]
    assert apply_changes(
        ["--host=0.0.0.0", "--port", "8000"], ReinstallChanges(network=False)
    ) == [
        "--port",
        "8000",
    ]


def test_turning_the_bridge_off_removes_every_bridge_option() -> None:
    assert apply_changes(RECORDED, ReinstallChanges(bridge=False)) == [
        "--port",
        "8000",
        "--host",
        "127.0.0.1",
        "--log-level",
        "DEBUG",
        "--no-tty",
    ]


def test_turning_advertising_off_removes_its_name_and_port() -> None:
    recorded = [
        "--enable-bonjour",
        "--bonjour-port",
        "9000",
        "--bonjour-service-name",
        "Charts",
    ]
    assert apply_changes(recorded, ReinstallChanges(bonjour=False)) == []


def test_turning_things_on_adds_the_flag_and_keeps_the_rest() -> None:
    assert apply_changes(
        ["--port", "1"], ReinstallChanges(bonjour=True, bridge=True)
    ) == [
        "--port",
        "1",
        "--enable-bonjour",
        "--enable-bridge",
    ]
    # Turning on what is already on does not duplicate it.
    assert apply_changes(
        ["--enable-bridge", "--bridge-url", "wss://x/ws/websocket"],
        ReinstallChanges(bridge=True),
    ) == ["--bridge-url", "wss://x/ws/websocket", "--enable-bridge"]


def test_names_are_set_replaced_and_cleared() -> None:
    assert apply_changes(RECORDED, ReinstallChanges(bridge_display_name="New")) == [
        *RECORDED[:8],
        "New",
        *RECORDED[9:],
    ]
    assert apply_changes(RECORDED, ReinstallChanges(bridge_display_name="")) == [
        *RECORDED[:7],
        *RECORDED[9:],
    ]
    assert apply_changes(RECORDED, ReinstallChanges(bonjour_service_name="Charts")) == [
        *RECORDED,
        "--bonjour-service-name",
        "Charts",
    ]
    assert (
        apply_changes(
            ["--bonjour-service-name=Charts"], ReinstallChanges(bonjour_service_name="")
        )
        == []
    )


def test_the_bridge_address_is_replaced_or_left_to_the_configuration() -> None:
    assert (
        apply_changes(
            RECORDED, ReinstallChanges(bridge_url="wss://new.example/ws/websocket")
        )[6]
        == "wss://new.example/ws/websocket"
    )
    without = apply_changes(RECORDED, ReinstallChanges(bridge_url=""))
    assert "--bridge-url" not in without
    assert "--enable-bridge" in without


def test_the_port_is_replaced() -> None:
    assert apply_changes(RECORDED, ReinstallChanges(port=9001))[1] == "9001"
    assert apply_changes(["--port=8000"], ReinstallChanges(port=9001)) == [
        "--port=9001"
    ]


def test_advertising_cannot_stay_on_a_loopback_only_server() -> None:
    with pytest.raises(ReinstallError, match="pass --no-bonjour as well"):
        apply_changes(["--enable-bonjour"], ReinstallChanges(network=False))
    assert (
        apply_changes(
            [
                "--enable-bonjour",
                "--bonjour-service-name",
                "Charts",
                "--host",
                "0.0.0.0",
            ],
            ReinstallChanges(network=False, bonjour=False),
        )
        == []
    )


def test_the_requested_changes_are_named_in_order() -> None:
    changes = ReinstallChanges(
        network=True, bridge=False, port=9001, bonjour_service_name=""
    )
    assert changes.requested() == ["network", "bridge", "bonjour_service_name", "port"]


# ---------------------------------------------------------------------------
# The verb
# ---------------------------------------------------------------------------


class RecordingBackend(ServiceBackend):
    kind = "recording"

    def __init__(self, running: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self.running = running
        self.installed: list[ServiceDefinition] = []

    def install(self, definition: ServiceDefinition) -> None:
        self.calls.append(("install", definition.name))
        self.installed.append(definition)

    def start(self, definition: ServiceDefinition) -> None:
        self.calls.append(("start", definition.name))

    def stop(self, definition: ServiceDefinition) -> None:
        self.calls.append(("stop", definition.name))

    def restart(self, definition: ServiceDefinition) -> None:
        self.calls.append(("restart", definition.name))

    def uninstall(self, definition: ServiceDefinition) -> None:
        self.calls.append(("uninstall", definition.name))

    def inspect(self, definition: ServiceDefinition) -> BackendState:
        return BackendState(
            backend=self.kind,
            installed=True,
            unit_present=True,
            running=self.running,
            last_exit_status=0,
        )


@pytest.fixture()
def services(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("CRYSTAL_SERVICES_DIR", str(tmp_path / "services"))
    return tmp_path / "services"


def _saved(name: str = "demo", **overrides: Any) -> ServiceDefinition:
    values: dict[str, Any] = dict(
        name=name,
        project_dir=Path("/srv/demo"),
        launch_command=("/old/python", "-m", "agent_terminal_app"),
        server_args=tuple(RECORDED),
        port=8000,
        backend="launchd",
        created_at=1.5,
        environment={"PATH": "/usr/bin", "MY_VARIABLE": "kept"},
        log_level="DEBUG",
    )
    values.update(overrides)
    definition = ServiceDefinition(**values)
    save_definition(definition)
    return definition


def _run(argv: list[str], backend: RecordingBackend) -> tuple[int, dict[str, Any], str]:
    lines: list[str] = []
    code = run_service_command(
        [*argv, "--json"], backend=backend, stdout=lines.append, health_wait=0.1
    )
    text = "\n".join(lines)
    return code, json.loads(text), text


def test_a_reinstall_changes_the_tool_and_keeps_everything_else(services: Path) -> None:
    _saved()
    backend = RecordingBackend()
    code, document, text = _run(["reinstall", "--name", "demo"], backend)
    assert code == 0, text
    assert document["action"] == "reinstall"
    assert document["changes"] == []
    after = load_definition("demo")
    assert list(after.launch_command) == [
        str(Path(sys.executable).absolute()),
        "-m",
        "agent_terminal_app",
    ]
    assert list(after.server_args) == RECORDED
    assert after.environment == {"PATH": "/usr/bin", "MY_VARIABLE": "kept"}
    assert after.log_level == "DEBUG"
    assert after.created_at == 1.5
    assert after.backend == "recording"
    assert backend.calls == [("uninstall", "demo"), ("install", "demo")]
    # A service that was not running is not started.
    assert ("start", "demo") not in backend.calls


def test_a_running_service_is_stopped_and_started_again(
    services: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _saved()
    backend = RecordingBackend(running=True)
    monkeypatch.setattr(
        "agent_terminal_app.service.cli.check_health", lambda port: True
    )
    monkeypatch.setattr(
        "agent_terminal_app.service.cli._wait_for_ready",
        lambda definition, timeout, announce: (True, None),
    )
    code, document, text = _run(
        ["reinstall", "--name", "demo", "--network", "--no-bridge"], backend
    )
    assert code == 0, text
    assert document["changes"] == ["network", "bridge"]
    assert document["success"] is True
    assert backend.calls == [
        ("stop", "demo"),
        ("uninstall", "demo"),
        ("install", "demo"),
        ("start", "demo"),
    ]
    after = load_definition("demo")
    assert "--enable-bridge" not in after.server_args
    assert list(after.server_args) == [
        "--port",
        "8000",
        "--host",
        "0.0.0.0",
        "--log-level",
        "DEBUG",
        "--no-tty",
    ]
    assert after.environment == {"PATH": "/usr/bin", "MY_VARIABLE": "kept"}


def test_a_port_that_is_taken_leaves_the_service_as_it_was(services: Path) -> None:
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    taken = holder.getsockname()[1]
    try:
        before = _saved()
        backend = RecordingBackend()
        code, document, text = _run(
            ["reinstall", "--name", "demo", "--port", str(taken)], backend
        )
    finally:
        holder.close()
    assert code == 2, text
    assert document["success"] is False
    assert (
        f"Port {taken}" in document["error"] and "already in use" in document["error"]
    )
    assert load_definition("demo") == before
    assert backend.calls == []


def test_a_running_service_whose_new_port_is_taken_is_put_back(
    services: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    taken = holder.getsockname()[1]
    try:
        before = _saved()
        backend = RecordingBackend(running=True)
        monkeypatch.setattr(
            "agent_terminal_app.service.cli.check_health", lambda port: True
        )
        code, document, text = _run(
            ["reinstall", "--name", "demo", "--port", str(taken)], backend
        )
    finally:
        holder.close()
    assert code == 2, text
    assert backend.calls == [("stop", "demo"), ("start", "demo")]
    assert load_definition("demo") == before


def test_a_contradiction_is_refused_before_anything_changes(services: Path) -> None:
    before = _saved(server_args=("--port", "8000", "--enable-bonjour"))
    backend = RecordingBackend()
    code, document, text = _run(
        ["reinstall", "--name", "demo", "--local-only"], backend
    )
    assert code == 1, text
    assert "pass --no-bonjour as well" in document["error"]
    assert load_definition("demo") == before
    assert backend.calls == []


def test_reinstall_of_an_unknown_service_says_so(services: Path) -> None:
    code, document, text = _run(["reinstall", "--name", "nope"], RecordingBackend())
    assert code == 1
    assert "No service named 'nope'" in document["error"]


def test_the_short_flags_are_not_mistaken_for_prefixes_of_longer_ones(
    services: Path,
) -> None:
    """``--bonjour`` must not be ambiguous with ``--bonjour-port`` and the like."""
    _saved()
    backend = RecordingBackend()
    code, document, text = _run(
        ["reinstall", "--name", "demo", "--network", "--advertise", "--use-bridge"],
        backend,
    )
    assert code == 0, text
    assert document["changes"] == ["network", "bonjour", "bridge"]
    after = load_definition("demo")
    assert "--enable-bonjour" in after.server_args
    assert "--enable-bridge" in after.server_args
    code, document, text = _run(
        [
            "reinstall",
            "--name",
            "demo",
            "--local-only",
            "--no-advertise",
            "--no-bridge",
        ],
        backend,
    )
    assert code == 0, text
    after = load_definition("demo")
    assert "--enable-bonjour" not in after.server_args
    assert "--enable-bridge" not in after.server_args
    assert "--host" not in after.server_args


def test_every_option_reaches_the_verb_through_the_real_command(
    services: Path, tmp_path: Path
) -> None:
    """The top-level command collects what follows ``service`` but still
    reads each option-looking token, so an option that is a prefix matching
    several of its own (``--bonjour`` next to ``--bonjour-port``) was an
    error. Every option of the verb must go through untouched."""
    import os
    import subprocess

    _saved()
    env = {
        **os.environ,
        "HOME": os.environ["HOME"],
        "CRYSTAL_SERVICES_DIR": str(services),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
    }
    for options in (
        ["--network", "--advertise", "--use-bridge"],
        ["--local-only", "--no-advertise", "--no-bridge"],
        [
            "--bonjour-service-name",
            "Charts",
            "--bridge-display-name",
            "At the bridge",
            "--port",
            "9000",
        ],
        ["--bridge-url", "", "--no-bridge"],
    ):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "agent_terminal_app",
                "service",
                "reinstall",
                "--name",
                "demo",
                *options,
                "--json",
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert completed.returncode == 0, (
            completed.stderr[-500:] + completed.stdout[-500:]
        )
        document = json.loads(completed.stdout)
        assert document["action"] == "reinstall"
        assert "error" not in document


def test_the_text_output_names_the_action_and_the_changes(services: Path) -> None:
    _saved()
    lines: list[str] = []
    code = run_service_command(
        ["reinstall", "--name", "demo", "--network"],
        backend=RecordingBackend(),
        stdout=lines.append,
        health_wait=0.1,
    )
    assert code == 0
    text = "\n".join(lines)
    assert "action: reinstall" in text
    assert "changes:" in text and "network" in text
    assert "address: http://127.0.0.1:8000 (this computer)" in text
    remove_run_state("demo")
