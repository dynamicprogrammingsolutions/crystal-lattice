"""The two destinations of the terminal application's logging.

The console is for the person: warnings and errors by default. The
application log is for diagnosis: information and above by default, and
everything the console shows. Records of the standard library's loggers take
both, in the same rendering as the structured log.
"""

from __future__ import annotations

import io
import json
import logging
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Iterator

import pytest
import structlog

from agent_terminal_app.__main__ import (
    _cli_version,
    _configure_logging,
    _configure_fastapi_logging,
    _resolve_log_levels,
)

_LEVELS = ("LOG_LEVEL", "LOG_FILE_LEVEL", "LOG_FILE")


@pytest.fixture(autouse=True)
def clean_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in _LEVELS:
        monkeypatch.delenv(name, raising=False)
    _reset()
    yield
    _reset()


def _reset() -> None:
    from agent_core import utils

    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()
    root.setLevel(logging.WARNING)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi", "starlette"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    structlog.reset_defaults()
    utils._logging_configured = False
    utils._file_logging = None


def _levels(**overrides: str) -> tuple[int, int]:
    return _resolve_log_levels(overrides.get("log_level"), overrides.get("log_file_level"))


def test_the_console_warns_and_the_file_informs_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _levels() == (logging.WARNING, logging.INFO)
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    assert _levels() == (logging.DEBUG, logging.DEBUG)
    monkeypatch.setenv("LOG_FILE_LEVEL", "INFO")
    # A file level that was set explicitly is kept.
    assert _levels() == (logging.DEBUG, logging.INFO)
    assert _levels(log_file_level="ERROR") == (logging.DEBUG, logging.ERROR)
    assert _levels(log_level="info", log_file_level="debug") == (logging.INFO, logging.DEBUG)


def test_an_unknown_level_falls_back_to_the_defaults() -> None:
    assert _levels(log_level="LOUD", log_file_level="QUIET") == (logging.WARNING, logging.INFO)


def test_the_file_holds_what_the_console_leaves_out(tmp_path: Path) -> None:
    from agent_core.utils import get_logger

    log_file = tmp_path / "crystal.log"
    console = io.StringIO()
    _configure_logging(
        str(log_file), disable_structlog_colors=False, structlog_output_stream=console
    )
    logger = get_logger("T")
    logger.info("informative")
    logger.warning("warned")
    logging.getLogger("agent_terminal_app.bridge_client").error("bridge failed")
    logging.getLogger("agent_terminal_app.bridge_client").info("bridge detail")

    shown = console.getvalue()
    written = log_file.read_text()
    assert "informative" not in shown
    assert "warned" in shown and "bridge failed" in shown
    assert "bridge detail" not in shown
    for expected in ("informative", "warned", "bridge failed", "bridge detail"):
        assert expected in written
    # Library records are rendered like the structured ones.
    assert "] bridge failed logger=agent_terminal_app.bridge_client" in written
    assert "\x1b" not in written
    assert os.environ["LOG_LEVEL"] == "WARNING"
    assert os.environ["LOG_FILE_LEVEL"] == "INFO"


def test_a_debug_console_level_gives_a_debug_file(tmp_path: Path) -> None:
    from agent_core.utils import get_logger

    log_file = tmp_path / "crystal.log"
    _configure_logging(str(log_file), log_level="DEBUG", disable_structlog_colors=False)
    get_logger("T").debug("detail")
    assert "detail" in log_file.read_text()
    assert os.environ["LOG_FILE_LEVEL"] == "DEBUG"


def test_a_file_level_argument_limits_the_file(tmp_path: Path) -> None:
    from agent_core.utils import get_logger

    log_file = tmp_path / "crystal.log"
    _configure_logging(
        str(log_file), log_file_level="ERROR", disable_structlog_colors=False
    )
    get_logger("T").warning("warned")
    assert "warned" not in log_file.read_text()
    assert os.environ["LOG_FILE_LEVEL"] == "ERROR"


def test_configuring_again_does_not_duplicate_output(tmp_path: Path) -> None:
    from agent_core.utils import get_logger

    log_file = tmp_path / "crystal.log"
    console = io.StringIO()
    for _ in range(2):
        _configure_logging(
            str(log_file), disable_structlog_colors=False, structlog_output_stream=console
        )
    get_logger("T").warning("warned")
    logging.getLogger("library").warning("library warned")
    assert console.getvalue().count("warned") == 2
    assert log_file.read_text().count("warned") == 2


def test_without_a_log_file_the_console_still_shows_warnings() -> None:
    from agent_core.utils import get_logger

    console = io.StringIO()
    _configure_logging(None, disable_structlog_colors=False, structlog_output_stream=console)
    get_logger("T").warning("warned")
    logging.getLogger("library").warning("library warned")
    shown = console.getvalue()
    assert "warned" in shown and "library warned" in shown


def test_the_web_servers_own_records_follow_the_console_level(tmp_path: Path) -> None:
    web_log = tmp_path / "web.log"
    _configure_logging(str(tmp_path / "crystal.log"), disable_structlog_colors=False)
    _configure_fastapi_logging(str(web_log))
    uvicorn = logging.getLogger("uvicorn.error")
    uvicorn.info("Uvicorn running on http://127.0.0.1:1")
    uvicorn.error("Application startup failed")
    text = web_log.read_text()
    assert "Uvicorn running" not in text
    assert "Application startup failed" in text
    assert "] Application startup failed logger=uvicorn.error" in text


def _run(*arguments: str) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "LOG_LEVEL": "WARNING", "LOG_FILE_LEVEL": "INFO"}
    return subprocess.run(
        [sys.executable, "-m", "agent_terminal_app", *arguments],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )


def test_the_launcher_reports_its_version() -> None:
    completed = _run("--version")
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == f"crystal-lattice {_cli_version()}"


def test_the_version_command_has_a_machine_readable_form() -> None:
    completed = _run("version", "--json")
    assert completed.returncode == 0, completed.stderr
    document = json.loads(completed.stdout)
    assert document["version"] == _cli_version()
    assert document["name"] == "crystal-lattice-cli"
    assert isinstance(document["layout"], str) and document["layout"]
    assert document["python"] == platform.python_version()
    assert document["platform"] == f"{sys.platform}-{platform.machine()}"
    shown = _run("version")
    assert shown.returncode == 0 and shown.stdout.startswith(f"crystal-lattice {_cli_version()}")
