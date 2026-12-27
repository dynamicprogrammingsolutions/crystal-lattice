"""The two runners that take the service lifecycle tests to a machine.

They are scripts beside the package; this reads them as modules and checks
what decides whether they reach the right machine: the options, the
variables of the build lab, and the host key.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def no_machine_in_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for system in ("WINDOWS", "LINUX"):
        for name in ("HOST", "USER", "PORT", "KEY"):
            monkeypatch.delenv(f"CRYSTAL_LATTICE_{system}_BUILD_{name}", raising=False)
    monkeypatch.delenv("CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS", raising=False)


def test_the_windows_runner_takes_the_machine_from_the_build_lab(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = load("service_vm_test")
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST", "localhost")
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_USER", "Administrator")
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_PORT", "2222")
    monkeypatch.setenv("CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS", "/keys/windows")
    args = runner.build_parser().parse_args(["run"])
    assert (args.host, args.user, args.port, args.known_hosts) == (
        "localhost",
        "Administrator",
        2222,
        "/keys/windows",
    )
    command = runner._ssh_base(args)
    assert command[-1] == "Administrator@localhost"
    assert command[command.index("-o") + 1] == "BatchMode=yes"
    assert "UserKnownHostsFile=/keys/windows" in command
    # An option wins over the lab's variables.
    named = runner.build_parser().parse_args(
        ["run", "--host", "10.0.0.1", "--user", "tester"]
    )
    assert (named.host, named.user, named.known_hosts) == (
        "10.0.0.1",
        "tester",
        "/keys/windows",
    )


def test_the_windows_runner_quotes_the_python_it_is_told(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = load("service_vm_test")
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST", "localhost")
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_USER", "Administrator")
    args = runner.build_parser().parse_args(
        [
            "run",
            "--python",
            "C:\\Program Files\\Python312\\python.exe",
            "--skip-install",
        ]
    )
    sent: list[str] = []

    def remote(args, command, *, timeout):  # type: ignore[no-untyped-def]
        sent.append(command)
        return ""

    monkeypatch.setattr(runner, "_remote", remote)
    runner.install_cli(args)
    assert sent == [], "nothing is installed when the venv is reused"
    args.skip_install = False
    runner.install_cli(args)
    assert '"C:\\Program Files\\Python312\\python.exe" -m venv' in sent[0]


def test_the_linux_runner_takes_the_machine_from_the_build_lab(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = load("service_machine_test")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST", "localhost")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_USER", "root")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_PORT", "2223")
    monkeypatch.setenv("CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS", "/keys/linux")
    args = runner.build_parser().parse_args(["run"])
    assert (args.host, args.user, args.port, args.known_hosts) == (
        "localhost",
        "root",
        2223,
        "/keys/linux",
    )
    assert "UserKnownHostsFile=/keys/linux" in runner._ssh_base(args)
    assert runner.INNER_TEST.endswith("test_service_linux_integration.py")


@pytest.mark.parametrize("name", ["service_vm_test", "service_machine_test"])
def test_a_runner_without_a_machine_says_how_to_name_one(name: str) -> None:
    runner = load(name)
    with pytest.raises(SystemExit, match="--host and --user"):
        runner.main(["run"])
