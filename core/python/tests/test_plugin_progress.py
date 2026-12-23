"""Progress events of plugin preparation and installation.

The events are the one source for what the log holds, what the terminal shows,
and what ``crystal-lattice service status`` reports during a start.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List

import pytest

from agent_app.plugin_manager import PluginManager, display_spec
from agent_app.plugin_sources.install import (
    InstallRequest,
    PipTargetInstallStrategy,
    PluginInstallError,
)

ECHO = "plugins.echo_openai_like_provider.EchoOpenAILikeProvider"


class Recorder:
    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []

    def __call__(self, event: str, fields: Dict[str, Any]) -> None:
        self.events.append({"event": event, **fields})

    def names(self) -> List[str]:
        return [event["event"] for event in self.events]


def _manager(tmp_path: Path, recorder: Recorder) -> PluginManager:
    return PluginManager(cache_dir=tmp_path / "plugins", progress=recorder)


def _tiny_package(parent: Path) -> Path:
    """A wheel written by hand: installing it needs no build tools and no network."""
    import zipfile

    package = parent / "tiny_plugin-0.0.1-py3-none-any.whl"
    with zipfile.ZipFile(package, "w") as wheel:
        wheel.writestr("tiny_plugin/__init__.py", "")
        wheel.writestr(
            "tiny_plugin-0.0.1.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: tiny-plugin\nVersion: 0.0.1\n",
        )
        wheel.writestr(
            "tiny_plugin-0.0.1.dist-info/WHEEL",
            "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        wheel.writestr("tiny_plugin-0.0.1.dist-info/RECORD", "")
    return package


def _install_request(parent: Path, project_dir: Path) -> InstallRequest:
    # No dependencies: the installation stays offline.
    return InstallRequest(
        cache_dir=parent / "cache",
        safe_id="tiny",
        revision="r1",
        project_dir=project_dir,
        policy={"python_executable": sys.executable, "install_deps": False},
        metadata={"id": "tiny"},
    )


def test_each_plugin_is_reported_with_its_place(tmp_path: Path) -> None:
    recorder = Recorder()
    resolution = _manager(tmp_path, recorder).resolve_all([ECHO, ECHO], position=(3, 12))
    assert len(resolution.classes) == 2 and resolution.errors == []
    assert recorder.names() == [
        "plugin_resolve_started",
        "plugin_resolve_finished",
        "plugin_resolve_started",
        "plugin_resolve_finished",
    ]
    assert recorder.events[0]["plugin"] == ECHO
    assert (recorder.events[0]["index"], recorder.events[0]["total"]) == (3, 12)
    assert (recorder.events[2]["index"], recorder.events[2]["total"]) == (4, 12)
    assert all(
        "duration_s" in event for event in recorder.events if event["event"].endswith("finished")
    )


def test_without_a_place_the_plugins_are_counted_from_one(tmp_path: Path) -> None:
    recorder = Recorder()
    _manager(tmp_path, recorder).resolve_all([ECHO])
    assert [(event["index"], event["total"]) for event in recorder.events] == [(1, 1), (1, 1)]


def test_an_installation_is_reported_with_the_plugins_place(tmp_path: Path) -> None:
    # The installer knows the plugin, not its place; the manager adds the place.
    from agent_app.plugin_sources.types import PluginResolution

    wheel = _tiny_package(tmp_path)
    cache = tmp_path / "cache"

    class Source:
        def supports(self, spec: Any) -> bool:
            return True

        def resolve(self, spec: Any, ctx: Any) -> PluginResolution:
            PipTargetInstallStrategy().ensure_installed(
                InstallRequest(
                    cache_dir=cache,
                    safe_id="tiny",
                    revision="r1",
                    project_dir=wheel,
                    policy={"python_executable": sys.executable, "install_deps": False},
                    metadata={"id": "tiny"},
                    report=ctx.progress,
                )
            )
            return PluginResolution(classes=[], errors=[])

    recorder = Recorder()
    manager = PluginManager(cache_dir=tmp_path / "plugins", sources=[Source()], progress=recorder)
    manager.resolve_all({"wheel": wheel.name}, position=(4, 9))
    started = [event for event in recorder.events if event["event"] == "plugin_install_started"]
    assert len(started) == 1
    # The plugin is called by the installer's name, at the manager's place.
    assert (started[0]["plugin"], started[0]["index"], started[0]["total"]) == ("tiny", 4, 9)
    output = [event for event in recorder.events if event["event"] == "plugin_install_output"]
    assert output and all((e["index"], e["total"]) == (4, 9) for e in output)


def test_a_spec_no_source_supports_is_reported_as_failed(tmp_path: Path) -> None:
    recorder = Recorder()
    resolution = _manager(tmp_path, recorder).resolve_all({"unsupported": {"spec": True}})
    assert resolution.classes == []
    assert [error["type"] for error in resolution.errors] == ["plugin_path_invalid"]
    assert recorder.names() == ["plugin_resolve_started", "plugin_resolve_failed"]
    failed = recorder.events[1]
    assert failed["errors"][0]["type"] == "plugin_path_invalid"


def test_events_are_logged_when_no_one_listens(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    from agent_core import utils

    log_file = tmp_path / "crystal.log"
    utils.configure_logging(colors=False, log_file_path=str(log_file))
    try:
        PluginManager(cache_dir=tmp_path / "plugins").resolve_all([ECHO])
    finally:
        structlog_reset()
    console = capsys.readouterr()
    text = log_file.read_text()
    # The default console level of the application hides these; the log has them.
    assert "plugin_resolve_started" not in console.out
    assert "plugin_resolve_started" in text and "plugin_resolve_finished" in text


@pytest.fixture(autouse=True)
def _leave_logging_for_the_next_test() -> Iterator[None]:
    """Every test leaves logging unconfigured.

    A test that lets logging configure itself under pytest's capture leaves
    the console bound to a capture object that is closed when the test ends;
    without this, the next test that logs would print into it.
    """
    yield
    structlog_reset()


def structlog_reset() -> None:
    import structlog

    from agent_core import utils

    structlog.reset_defaults()
    utils._logging_configured = False
    utils._file_logging = None


def test_a_pip_installation_reports_itself_and_keeps_its_output_off_the_console(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    recorder = Recorder()
    request = _install_request(tmp_path, _tiny_package(tmp_path))
    request = dataclasses.replace(request, report=recorder)

    install_dir = PipTargetInstallStrategy().ensure_installed(request)

    assert install_dir.is_dir()
    assert (install_dir / "tiny_plugin" / "__init__.py").is_file()
    names = recorder.names()
    assert names[0] == "plugin_install_started"
    assert names[-1] == "plugin_install_finished"
    assert "plugin_install_output" in names
    started, finished = recorder.events[0], recorder.events[-1]
    assert started["plugin"] == "tiny" and started["tool"] == "pip" and started["revision"] == "r1"
    assert finished["plugin"] == "tiny" and isinstance(finished["duration_s"], float)
    captured = capsys.readouterr()
    # pip's output is in the events, and nowhere on the console.
    assert captured.out == "" and captured.err == ""


def test_a_failed_pip_installation_reports_the_output_and_names_the_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    recorder = Recorder()
    empty_project = tmp_path / "not_a_wheel.whl"
    empty_project.write_text("this is not a wheel", encoding="utf-8")
    request = _install_request(tmp_path, empty_project)
    request = dataclasses.replace(request, report=recorder)

    with pytest.raises(PluginInstallError) as raised:
        PipTargetInstallStrategy().ensure_installed(request)

    failed = [event for event in recorder.events if event["event"] == "plugin_install_failed"]
    assert len(failed) == 1
    assert failed[0]["plugin"] == "tiny" and failed[0]["tool"] == "pip"
    assert "ERROR" in failed[0]["output_tail"]
    assert raised.value.detail.startswith("pip install failed (exit status 1): ")
    # The reason is pip's error, not its notice about upgrading itself.
    assert "ERROR" in raised.value.detail
    assert "[notice]" not in raised.value.detail
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert not (tmp_path / "cache" / "tiny@r1").exists()


def test_a_plugin_name_is_short_and_readable() -> None:
    assert display_spec({"path": "/Users/me/Dev/plugin"}) == "/Users/me/Dev/plugin"
    assert display_spec({"url": "https://example.com/plugin.git", "ref": "v1"}) == (
        "https://example.com/plugin.git"
    )
    assert display_spec("a.b.C") == "a.b.C"
    assert display_spec(12345) == "12345"
    long = display_spec("x" * 300)
    assert len(long) == 120 and long.endswith("…")
