"""Events that are meant for the application log only.

A log call may pass ``log_only=True``. The event reaches the application log
and comes to the console only at debug level. The reason is the core's own
default: a console at INFO on standard output, where a program that prints
machine-readable output, such as a script that resolves plugins, must not
find progress events (found on a clean machine on 2026-12-23: the plugin
manager's events broke four tests there that passed only with
``LOG_LEVEL=WARNING`` in the environment).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from agent_core import utils


@pytest.fixture(autouse=True)
def _leave_logging_for_the_next_test():
    yield
    _reset()


def _reset() -> None:
    import structlog

    structlog.reset_defaults()
    utils._logging_configured = False
    utils._file_logging = None


def test_a_log_only_event_reaches_the_log_and_not_the_console(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    logger = utils.get_logger("PluginManager")
    logger.info("plugin_resolve_started", index=1, log_only=True)
    logger.error("plugin_resolve_failed", index=1, log_only=False)
    console = capsys.readouterr()
    text = log_file.read_text(encoding="utf-8")
    assert "plugin_resolve_started" in text
    assert "plugin_resolve_started" not in console.out
    # The mark is not a field of the event in the log.
    assert "log_only" not in text
    # A failure is what a person needs to see.
    assert "plugin_resolve_failed" in console.out


def test_without_a_log_file_a_log_only_event_is_not_on_the_console(
    capsys: pytest.CaptureFixture[str],
) -> None:
    utils.configure_logging(colors=False)
    utils.get_logger("PluginManager").info("plugin_resolve_started", log_only=True)
    console = capsys.readouterr()
    assert "plugin_resolve_started" not in console.out


def test_at_debug_level_the_console_shows_a_log_only_event(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import os

    previous = os.environ.get("LOG_LEVEL")
    os.environ["LOG_LEVEL"] = "DEBUG"
    try:
        utils.configure_logging(colors=False, log_file_path=str(tmp_path / "crystal.log"))
    finally:
        if previous is None:
            del os.environ["LOG_LEVEL"]
        else:
            os.environ["LOG_LEVEL"] = previous
    assert utils._console_level == logging.DEBUG
    utils.get_logger("PluginManager").info("plugin_resolve_started", log_only=True)
    console = capsys.readouterr()
    assert "plugin_resolve_started" in console.out


def test_resolving_plugins_keeps_standard_output_clean(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """The regression itself: a script that resolves plugins under the
    core's default logging (INFO on standard output) prints no event."""
    import textwrap

    from agent_app.plugin_manager import PluginManager

    repo = tmp_path / "repo"
    package = repo / "myplugins"
    package.mkdir(parents=True)
    (repo / "setup.py").write_text(
        "from setuptools import setup\nsetup(name='myplugins', version='0.0.1', "
        "packages=['myplugins'])\n",
        encoding="utf-8",
    )
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "provider_mod.py").write_text(
        textwrap.dedent(
            """
            class DevProvider:
                name = "dev_provider"

                def init(self, config):
                    return {}

                def call_api(self, native_messages, state):
                    return [], [], [], state
            """
        ),
        encoding="utf-8",
    )
    utils.configure_logging(colors=False)
    spec = {"path": str(repo), "entry": "myplugins.provider_mod.DevProvider"}
    result = PluginManager(cache_dir=tmp_path / "cache").resolve_all([spec])
    assert result.errors == []
    output = capfd.readouterr()
    assert "plugin_" not in output.out, output.out


def test_the_console_is_the_standard_output_of_the_moment() -> None:
    """Logging set up once, standard output replaced afterwards: the console
    is where standard output is then, not the object it was (a test's
    capture or a terminal's patched output closes the old one)."""
    import contextlib
    import io

    utils.configure_logging(colors=False)
    logger = utils.get_logger("PluginManager")
    first = io.StringIO()
    with contextlib.redirect_stdout(first):
        logger.error("plugin_resolve_failed")
    assert "plugin_resolve_failed" in first.getvalue()
    second = io.StringIO()
    with contextlib.redirect_stdout(second):
        logger.error("plugin_resolve_failed")
    assert "plugin_resolve_failed" in second.getvalue()
