"""Opt-in source imports for application tests that exercise plugins directly."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from importlib.util import find_spec
from pathlib import Path

import pytest
from agent_app.plugin_sources.install import PipTargetInstallStrategy

PLUGINS = Path(__file__).resolve().parents[4] / "plugins"


@contextmanager
def _scoped_modules(packages: set[str], *, fresh: bool = False) -> Iterator[None]:
    """Restore just the selected top-level packages, including their submodules."""

    def package_modules() -> list[str]:
        return [
            name for name in tuple(sys.modules) if name.partition(".")[0] in packages
        ]

    previous = {name: sys.modules[name] for name in package_modules()}
    if fresh:
        for name in previous:
            del sys.modules[name]
    try:
        yield
    finally:
        for name in package_modules():
            sys.modules.pop(name, None)
        sys.modules.update(previous)
        importlib.invalidate_caches()


@contextmanager
def plugin_sources(*directories: Path) -> Iterator[None]:
    """Use checkout packages for one test, restoring any prior module identities."""
    packages = {
        child.name
        for directory in directories
        for child in directory.iterdir()
        if (child / "__init__.py").is_file()
    }
    with _scoped_modules(packages, fresh=True), pytest.MonkeyPatch.context() as patch:
        for directory in directories:
            patch.syspath_prepend(str(directory))
        yield


@contextmanager
def plugin_install_scope() -> Iterator[None]:
    """Undo import changes from real path-plugin installs, including dependencies.

    The installer evicts existing modules on activation. Capture their identities
    before that happens so other tests retain the same classes as their imports.
    """
    activate = PipTargetInstallStrategy._activate_sys_path
    tracked: set[str] = set()
    with ExitStack() as stack, pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys, "path", sys.path[:])

        def activate_scoped(
            installer: PipTargetInstallStrategy, install_dir: Path
        ) -> None:
            names = installer._top_level_modules_for_install_dir(install_dir) - tracked
            if names:
                stack.enter_context(_scoped_modules(names))
                tracked.update(names)
            activate(installer, install_dir)

        patch.setattr(PipTargetInstallStrategy, "_activate_sys_path", activate_scoped)
        yield


@pytest.fixture
def isolated_plugin_installs() -> Iterator[None]:
    with plugin_install_scope():
        yield


@pytest.fixture
def system_message_plugin() -> Iterator[None]:
    with plugin_sources(PLUGINS / "feature-system-message/src"):
        yield


@pytest.fixture
def claude_bash_plugin() -> Iterator[None]:
    with plugin_sources(
        PLUGINS / "claude-tools/src", PLUGINS / "tool-compat-shared/src"
    ):
        yield


@pytest.fixture
def openai_responses_plugin(tmp_path: Path) -> Iterator[None]:
    """Only a selected live round trip can require the SDK and its dependencies."""
    with ExitStack() as stack:
        if find_spec("openai") is None:
            from plugin_provision import provision_plugin

            target = tmp_path / "openai_responses_plugin"
            provision_plugin(PLUGINS / "openai_responses", target)
            # Keep the host's already-imported dependencies intact. Only the
            # missing SDK and its extra dependencies need this temporary path.
            names = PipTargetInstallStrategy()._top_level_modules_for_install_dir(
                target
            )
            stack.enter_context(_scoped_modules(names))
            patch = stack.enter_context(pytest.MonkeyPatch.context())
            patch.syspath_prepend(str(target))
        with plugin_sources(
            PLUGINS / "feature-system-message/src", PLUGINS / "openai_responses/src"
        ):
            yield
