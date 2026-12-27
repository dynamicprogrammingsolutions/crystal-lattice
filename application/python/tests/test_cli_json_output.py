"""``--json`` for commands that a program reads.

The management application follows a waiting command, such as the bridge
sign-in, through its command line. Every result the person would see is one
JSON line on stdout, flushed as it happens; notes and logs stay on stderr.
"""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from agent_app.command_ui import CommandCatalogError, normalize_command_element
from agent_terminal_app.__main__ import (
    _parse_command_ui_args,
    _render_command_result,
    _run_standalone_command_element,
)


def _command(**overrides: Any) -> dict[str, Any]:
    command: dict[str, Any] = {
        "ui_type": "cli_command",
        "plugin": "bridge_auth",
        "id": "login",
        "label": "Log in to bridge",
        "path": ["auth", "login", "bridge"],
        "scope": "application",
        "action_id": "login_start",
        "dialog": {"kind": "none"},
        "json_output": True,
        "browser": {"auto_open_local": True},
        "foreground": {
            "attempt_id_path": "auth_status.login_id",
            "state_path": "auth_status.state",
            "pending_states": ["pending"],
            "success_states": ["authenticated"],
            "failure_states": ["failed"],
            "cancelled_states": ["canceled"],
            "expired_states": ["expired"],
            "poll_interval_seconds": 0.1,
            "status": {"action_id": "check_status", "attempt_param": "login_id"},
            "cancel": {"action_id": "cancel_login", "attempt_param": "login_id"},
        },
    }
    command.update(overrides)
    return command


def test_the_flag_is_offered_only_when_the_command_declares_it() -> None:
    action = {"inputs": {}}
    params = _parse_command_ui_args(_command(), action, ["--no-open", "--json"])
    assert params["_terminal_json"] is True
    assert params["_terminal_no_open"] is True
    assert "_terminal_json" not in _parse_command_ui_args(
        _command(json_output=False), action, []
    )
    with pytest.raises(SystemExit):
        _parse_command_ui_args(_command(json_output=False), action, ["--json"])


def test_a_command_that_declares_the_flag_must_be_a_cli_command() -> None:
    assert normalize_command_element(_command())["json_output"] is True
    with pytest.raises(CommandCatalogError, match="json_output must be a boolean"):
        normalize_command_element(_command(json_output="yes"))
    with pytest.raises(
        CommandCatalogError, match="json_output must be a boolean on a cli_command"
    ):
        normalize_command_element(_command(ui_type="slash_command"))


def test_each_result_is_one_json_line_with_sensitive_values_redacted() -> None:
    output = io.StringIO()
    result = {
        "status": "ok",
        "auth_status": {
            "state": "pending",
            "user_code": "ABCD-EFGH",
            "verification_url": "https://idp.example/dev",
        },
        "display": {"body": "Complete sign-in in the system browser."},
    }
    _render_command_result(result, json_output=True, output=output)
    assert json.loads(output.getvalue()) == result
    assert output.getvalue().endswith("\n")

    output = io.StringIO()
    _render_command_result(
        {
            "status": "ok",
            "secret": "hunter2",
            "nested": ["x", {"token": "hunter2"}],
            "display": {},
        },
        sensitive_values=["hunter2"],
        json_output=True,
        output=output,
    )
    assert json.loads(output.getvalue()) == {
        "status": "ok",
        "secret": "[redacted]",
        "nested": ["x", {"token": "[redacted]"}],
        "display": {},
    }

    # A structured session command has its data under ``data``.
    output = io.StringIO()
    _render_command_result(
        {"data": {"a": 1}, "display": {}}, json_output=True, output=output
    )
    assert json.loads(output.getvalue()) == {"a": 1}


def test_the_text_form_is_unchanged() -> None:
    output = io.StringIO()
    _render_command_result(
        {
            "status": "ok",
            "auth_status": {"state": "authenticated"},
            "display": {"body": "hello"},
        },
        output=output,
    )
    assert "hello" in output.getvalue()
    assert '{"' not in output.getvalue()


class _Executed:
    def __init__(self, result: dict[str, Any]) -> None:
        self.result = result


class WaitingApp:
    """Answers the actions of a waiting command from a script."""

    def __init__(self, script: dict[tuple[str, str], list[dict[str, Any]]]) -> None:
        self.script = script
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def execute_action_with_metadata(
        self, plugin: str, action_id: str, params: dict[str, Any], **_: Any
    ) -> _Executed:
        self.calls.append((plugin, action_id, dict(params)))
        return _Executed(self.script[(plugin, action_id)].pop(0))


def _status(state: str, **extra: Any) -> dict[str, Any]:
    """What the plugin's action returns: the status beside its display."""
    status = {"state": state, "login_id": "login-1", "error": None, **extra}
    return {
        "status": "ok",
        "auth_status": status,
        "display": {"body": f"state {state}"},
    }


def test_a_program_can_follow_a_waiting_command_to_its_end(capsys) -> None:
    app = WaitingApp(
        {
            ("bridge_auth", "login_start"): [
                _status(
                    "pending",
                    verification_url="https://idp.example/x",
                    user_code="ABCD-EFGH",
                )
            ],
            ("bridge_auth", "check_status"): [
                _status("pending"),
                _status("authenticated"),
            ],
        }
    )
    output = io.StringIO()
    _run_standalone_command_element(
        app,
        _command(),
        {"_terminal_json": True, "_terminal_no_open": True},
        output=output,
    )
    lines = output.getvalue().splitlines()
    assert [json.loads(line)["auth_status"]["state"] for line in lines] == [
        "pending",
        "authenticated",
    ]
    first = json.loads(lines[0])
    assert first["auth_status"]["verification_url"] == "https://idp.example/x"
    assert first["auth_status"]["user_code"] == "ABCD-EFGH"
    # An unchanged state is not printed again; nothing else reaches stdout.
    assert [call[:2] for call in app.calls] == [
        ("bridge_auth", "login_start"),
        ("bridge_auth", "check_status"),
        ("bridge_auth", "check_status"),
    ]
    assert app.calls[1][2] == {"login_id": "login-1"}
    assert capsys.readouterr().out == ""


def test_the_text_form_still_renders_for_a_person(capsys) -> None:
    app = WaitingApp({("bridge_auth", "login_start"): [_status("authenticated")]})
    _run_standalone_command_element(app, _command(), {})
    captured = capsys.readouterr()
    assert "state authenticated" in captured.out
    assert '{"' not in captured.out


def test_a_disabled_command_says_why() -> None:
    with pytest.raises(RuntimeError, match="Configure application.bridge_url"):
        _run_standalone_command_element(
            WaitingApp({}),
            _command(disabled=True, disabled_reason="Configure application.bridge_url"),
            {},
        )
