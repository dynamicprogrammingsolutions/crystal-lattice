from __future__ import annotations

from typing import Iterator

import re
from typing import Any

import pytest

from agent_core.core_context import CoreContext
from agent_core.plugin.context_helper import (
    merge_context_layers,
    reset_reported_clashes,
)


@pytest.fixture(autouse=True)
def _fresh_clash_memory() -> Iterator[None]:
    """Each test reports the clashes it causes as a first occurrence."""
    reset_reported_clashes()
    yield
    reset_reported_clashes()



def _strip_ansi(value: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", value)


def test_equal_external_value_is_quiet_and_owned_value_wins(
    capsys: pytest.CaptureFixture[str],
) -> None:
    owned_config = {"model": "test-model"}

    result = merge_context_layers(
        builder="test",
        call_path="equal",
        generic_layer={},
        specific_layer={"config": owned_config},
        extra={"config": {"model": "test-model"}, "custom": "kept"},
    )

    assert result["config"] is owned_config
    assert result["custom"] == "kept"
    assert "context_reserved_key_clash_external" not in capsys.readouterr().out


def test_different_external_value_warns_and_owned_value_wins(
    capsys: pytest.CaptureFixture[str],
) -> None:
    owned_config = {"model": "owned-model"}

    result = merge_context_layers(
        builder="test",
        call_path="different",
        generic_layer={},
        specific_layer={"config": owned_config},
        extra={"config": {"model": "caller-model"}},
    )

    assert result["config"] is owned_config
    captured = _strip_ansi(capsys.readouterr().out)
    assert "context_reserved_key_clash_external" in captured
    assert "builder=test" in captured
    assert "call_path=different" in captured
    assert "key=config" in captured
    assert "winning_layer=specific" in captured


def test_unusual_equality_cannot_interrupt_context_merge(
    capsys: pytest.CaptureFixture[str],
) -> None:
    class _RaisesOnEquality:
        def __eq__(self, other: Any) -> bool:
            raise RuntimeError("comparison is unavailable")

    owned = _RaisesOnEquality()

    result = merge_context_layers(
        builder="test",
        call_path="unusual_equality",
        generic_layer={},
        specific_layer={"value": owned},
        extra={"value": _RaisesOnEquality()},
    )

    assert result["value"] is owned
    assert "context_reserved_key_clash_external" in capsys.readouterr().out


def test_specific_layer_still_overrides_generic_layer(
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = merge_context_layers(
        builder="test",
        call_path="internal_precedence",
        generic_layer={"value": "generic"},
        specific_layer={"value": "specific"},
        extra=None,
    )

    assert result["value"] == "specific"
    assert "context_reserved_key_clash_internal" in capsys.readouterr().out


def test_rebuild_accepts_request_id_without_same_config_warning(
    capsys: pytest.CaptureFixture[str],
) -> None:
    core_context = CoreContext(core=object())
    config = {"model": "test-model"}

    result = core_context.build_rebuild_context(
        config=config,
        plugin_context={
            "core": object(),
            "config": config,
            "request_id": None,
            "plugin_value": "kept",
        },
        extra={
            "config": {"model": "test-model"},
            "request_id": "request-123",
            "custom": "kept",
        },
    )

    assert result["config"] == config
    assert result["request_id"] == "request-123"
    assert result["plugin_value"] == "kept"
    assert result["custom"] == "kept"
    assert "context_reserved_key_clash_external" not in capsys.readouterr().out

    context_without_request = core_context.build_rebuild_context(
        config=config,
        plugin_context={"request_id": None},
    )
    assert context_without_request["request_id"] is None


# ---------------------------------------------------------------------------
# A clash is reported once
# ---------------------------------------------------------------------------


def _logged(tmp_path, action):
    """Run *action* with both destinations captured: console and a log file."""
    import structlog

    from agent_core import utils

    log_file = tmp_path / "crystal.log"
    structlog.reset_defaults()
    utils._logging_configured = False
    utils._file_logging = None
    monkey = pytest.MonkeyPatch()
    monkey.setenv("LOG_LEVEL", "DEBUG")
    try:
        utils.configure_logging(colors=False, log_file_path=str(log_file))
        action()
    finally:
        structlog.reset_defaults()
        utils._logging_configured = False
        utils._file_logging = None
        monkey.undo()
    return log_file.read_text(encoding="utf-8")


def _clash() -> None:
    merge_context_layers(
        builder="b",
        call_path="c",
        generic_layer={"config": {"model": "owned"}},
        specific_layer={},
        extra={"config": {"model": "other"}},
    )


def test_a_clash_is_a_warning_once_and_debug_afterwards(tmp_path) -> None:
    reset_reported_clashes()

    def twice() -> None:
        _clash()
        _clash()
        _clash()

    text = _logged(tmp_path, twice)
    lines = [line for line in text.splitlines() if "context_reserved_key_clash_external" in line]
    assert len(lines) == 3
    assert "[warning  ]" in lines[0]
    assert "[debug    ]" in lines[1] and "[debug    ]" in lines[2]
    assert "key=config" in lines[0] and "builder=b" in lines[0]


def test_another_clash_is_a_warning_again(tmp_path) -> None:
    reset_reported_clashes()

    def other_key() -> None:
        _clash()
        merge_context_layers(
            builder="b",
            call_path="c",
            generic_layer={"other": 1},
            specific_layer={},
            extra={"other": 2},
        )

    text = _logged(tmp_path, other_key)
    warnings = [
        line for line in text.splitlines() if "context_reserved_key_clash_external" in line and "[warning" in line
    ]
    assert len(warnings) == 2


def test_the_session_list_diagnostic_is_a_warning_once_and_debug_afterwards() -> None:
    import threading

    from agent_app import session_listing
    from agent_app.session_listing import SessionListDiagnostic, SessionListService

    class Logger:
        def __init__(self) -> None:
            self.events: list[tuple[str, str, str | None]] = []

        def warning(self, event: str, **fields) -> None:
            self.events.append(("warning", event, fields.get("code")))

        def debug(self, event: str, **fields) -> None:
            self.events.append(("debug", event, fields.get("code")))

    service = type(
        "Service",
        (),
        {"_lock": threading.Lock(), "_last_diagnostics": (), "_logger": Logger()},
    )()
    session_listing.reset_reported_diagnostics()
    diagnostic = SessionListDiagnostic(code="missing_field", message="m", plugin_id="p", action_id="a")
    for _ in range(3):
        SessionListService._publish_diagnostics(service, [diagnostic])
    assert service._logger.events == [
        ("warning", "session list contract diagnostic", "missing_field"),
        ("debug", "session list contract diagnostic", "missing_field"),
        ("debug", "session list contract diagnostic", "missing_field"),
    ]
    assert service._last_diagnostics == (diagnostic,)
    # Another plugin failing the same way is told too.
    SessionListService._publish_diagnostics(
        service, [SessionListDiagnostic(code="missing_field", message="m", plugin_id="q")]
    )
    assert service._logger.events[-1] == ("warning", "session list contract diagnostic", "missing_field")
