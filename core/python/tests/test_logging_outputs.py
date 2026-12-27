"""The two destinations of logging: the console and the application log."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import structlog

from agent_core import utils

_ENVIRONMENT = (
    "LOG_LEVEL",
    "LOG_FILE_LEVEL",
    "LOG_FILE",
    "LOG_SCOPE",
    "LOG_DATA",
    "LOG_FILTER",
    "LOG_POS",
    "LOG_COLORS",
)


def _strip_ansi(value: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", value)


@pytest.fixture(autouse=True)
def clean_logging(monkeypatch: pytest.MonkeyPatch):
    for name in _ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)
    _reset()
    yield
    _reset()


def _reset() -> None:
    structlog.reset_defaults()
    utils._logging_configured = False
    utils._file_logging = None


def _fail() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        utils.get_logger("T").exception("failed_event")


def test_the_file_holds_what_the_console_leaves_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=True, log_file_path=str(log_file))

    log = utils.get_logger("T")
    log.info("informative", key=1)
    log.debug("detail")
    log.warning("warned")

    console = _strip_ansi(capsys.readouterr().out)
    text = log_file.read_text()
    assert "informative" not in console
    assert "detail" not in console
    assert "warned" in console
    assert "informative" in text
    assert "key=1" in text
    assert "warned" in text
    assert "detail" not in text
    # The file is read with tools as well as eyes: no color codes in it.
    assert "\x1b" not in text


def test_an_exception_reaches_both_with_its_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    _fail()
    console = capsys.readouterr().out
    text = log_file.read_text()
    for output in (console, text):
        assert "failed_event" in output
        assert "Traceback (most recent call last)" in output
        assert "ValueError: boom" in output


def test_a_console_level_below_the_file_default_lowers_the_file_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    utils.get_logger("T").debug("detail")
    assert "detail" in log_file.read_text()
    assert "detail" in capsys.readouterr().out


def test_an_explicit_file_level_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("LOG_FILE_LEVEL", "INFO")
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    utils.get_logger("T").debug("detail")
    assert "detail" in capsys.readouterr().out
    assert "detail" not in log_file.read_text()


def test_the_level_argument_wins_over_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("LOG_FILE_LEVEL", "DEBUG")
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file), log_file_level="ERROR")
    utils.get_logger("T").warning("warned")
    utils.get_logger("T").error("broken")
    assert "warned" in capsys.readouterr().out
    text = log_file.read_text()
    assert "warned" not in text
    assert "broken" in text


def test_bound_context_reaches_both(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    log = utils.get_logger("T").bind(request="r1")
    log.info("kept")
    log.bind(extra=2).info("more")
    log.try_unbind("request").info("unbound")
    console = capsys.readouterr().out
    text = log_file.read_text()
    for output in (console, text):
        kept, more, unbound = (line for line in output.splitlines() if "T]" in line)
        assert "request=r1" in kept and "extra" not in kept
        assert "request=r1" in more and "extra=2" in more
        assert "request" not in unbound


def test_the_log_rotates_by_size(tmp_path: Path) -> None:
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(
        colors=False,
        log_file_path=str(log_file),
        log_file_max_bytes=1500,
        log_file_backup_count=2,
    )
    log = utils.get_logger("T")
    for number in range(200):
        log.info("line", number=number)
    sizes = sorted(
        path.stat().st_size for path in tmp_path.iterdir() if path.name.startswith("crystal.log")
    )
    # The current file and two kept ones, none far above the limit.
    assert [path.name for path in sorted(tmp_path.iterdir())] == [
        "crystal.log",
        "crystal.log.1",
        "crystal.log.2",
    ]
    assert all(size <= 1500 + 200 for size in sizes), sizes
    assert "number=199" in log_file.read_text()


def test_without_a_log_file_the_logger_is_the_console_logger(
    capsys: pytest.CaptureFixture,
) -> None:
    utils.configure_logging(colors=False)
    log = utils.get_logger("T")
    assert isinstance(log, structlog.BoundLoggerBase)
    log.info("informative")
    assert "informative" in capsys.readouterr().out


def test_a_log_file_that_cannot_be_written_leaves_the_console_working(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where a directory would be needed")
    utils.configure_logging(colors=False, log_file_path=str(blocker / "crystal.log"))
    log = utils.get_logger("T")
    assert isinstance(log, structlog.BoundLoggerBase)
    log.warning("warned")
    assert "warned" in capsys.readouterr().out


def test_the_logger_defaults_to_the_file_for_the_default_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The core's own default console level is INFO; the file is INFO too.
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    assert utils._file_logging is not None
    utils.get_logger("T").info("informative")
    assert "informative" in log_file.read_text()


def test_capture_logs_still_see_events_with_a_log_file(tmp_path: Path) -> None:
    utils.configure_logging(colors=False, log_file_path=str(tmp_path / "crystal.log"))
    with structlog.testing.capture_logs() as captured:
        utils.get_logger("T").info("informative", key=1)
    assert [event["event"] for event in captured] == ["informative"]


def test_the_scope_filter_applies_to_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("LOG_SCOPE", "core")
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    utils.get_logger("core.x").warning("kept")
    utils.get_logger("other").warning("dropped")
    console = capsys.readouterr().out
    text = log_file.read_text()
    assert "kept" in console and "dropped" not in console
    assert "kept" in text and "dropped" not in text


def test_the_file_handler_is_shared_and_rotates_with_the_log(tmp_path: Path) -> None:
    import logging

    log_file = tmp_path / "crystal.log"
    utils.configure_logging(
        colors=False,
        log_file_path=str(log_file),
        log_file_level="WARNING",
        log_file_max_bytes=1500,
        log_file_backup_count=1,
    )
    handler = utils.log_file_handler()
    assert handler is not None
    assert logging.getLevelName(handler.level) == "WARNING"
    # A standard-library logger through the same handler, with the same rotation.
    handler.setFormatter(logging.Formatter("%(message)s"))
    stdlib = logging.getLogger("stdlib_test")
    stdlib.setLevel(logging.INFO)
    stdlib.addHandler(handler)
    stdlib.propagate = False
    utils.get_logger("T").warning("structured_line")
    stdlib.warning("library_line")
    stdlib.info("dropped_line")
    text = log_file.read_text()
    assert "structured_line" in text and "library_line" in text
    assert "dropped_line" not in text


def test_without_a_log_file_there_is_no_handler() -> None:
    utils.configure_logging(colors=False)
    assert utils.log_file_handler() is None
