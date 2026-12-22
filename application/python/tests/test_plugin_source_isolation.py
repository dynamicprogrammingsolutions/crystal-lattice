"""Guard the application suite's test-local plugin import boundary."""

from __future__ import annotations

import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType

import pytest
from agent_app.plugin_sources.install import PipTargetInstallStrategy
from fixtures.plugin_sources import PLUGINS, plugin_install_scope, plugin_sources


def test_source_scope_restores_existing_and_new_modules_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    package = "feature_system_message"
    child = package + ".system_message_feature"
    original = ModuleType(package)
    original_child = ModuleType(child)
    monkeypatch.setitem(sys.modules, package, original)
    monkeypatch.setitem(sys.modules, child, original_child)
    monkeypatch.delitem(sys.modules, "claude_tools.instructions", raising=False)
    before = sys.path[:]
    with pytest.raises(RuntimeError, match="test failure"):
        with plugin_sources(
            PLUGINS / "feature-system-message/src", PLUGINS / "claude-tools/src"
        ):
            feature = import_module(child)
            assert feature.SystemMessageFeature.name == "system_message"
            assert feature.__file__ is not None
            assert Path(feature.__file__).is_relative_to(
                PLUGINS / "feature-system-message/src"
            )
            import_module("claude_tools.instructions")
            raise RuntimeError("test failure")
    assert sys.path == before
    assert sys.modules[package] is original
    assert sys.modules[child] is original_child
    assert "claude_tools.instructions" not in sys.modules


def test_plugin_install_restores_host_dependency_and_path(tmp_path: Path) -> None:
    # A cached plugin dependency can define different exception classes with
    # the same names. Verify the installer still activates it in scope.
    package = "example_host_dependency"
    host = tmp_path / "host"
    installed = tmp_path / "installed"
    for directory in (host, installed):
        (directory / package).mkdir(parents=True)
        (directory / package / "__init__.py").write_text("")
        (directory / package / "errors.py").write_text(
            "class Closed(Exception): pass\n"
        )
    before = sys.path[:]
    with plugin_sources(host):
        module = import_module(package + ".errors")
        host_path = sys.path[:]
        with plugin_install_scope():
            PipTargetInstallStrategy()._activate_sys_path(installed)
            replacement = import_module(package + ".errors")
            assert replacement.Closed is not module.Closed
        assert sys.path == host_path
        assert import_module(package + ".errors").Closed is module.Closed
    assert sys.path == before
    assert package not in sys.modules
    assert package + ".errors" not in sys.modules
