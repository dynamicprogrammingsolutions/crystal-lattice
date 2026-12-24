"""Native Windows service lifecycle test against the real Task Scheduler.

Runs the shared lifecycle body through real ``crystal-lattice service``
subprocesses against the current user's Task Scheduler: install → health →
status → forced crash → Task Scheduler restart → stop → start → uninstall.

Isolation: a unique service name, a temporary ``HOME``/``USERPROFILE`` for
the application (plugin-free config, isolated ``projects.json``) and a
temporary services root. The task lives under ``Crystal Lattice\\<name>``;
teardown deletes it when a test fails.

Marked ``integration`` and ``service``. Run with::

    pytest application/python/tests/test_service_windows_integration.py -m 'integration and service' -q

From macOS this is driven through a Windows VM by
``application/python/scripts/service_vm_test.py``.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import service_harness as harness
from agent_terminal_app.service.backends.task_scheduler import (
    _NAMESPACE,
    task_path,
)

pytestmark = [pytest.mark.integration, pytest.mark.service]

NAME_PREFIX = "cl-svc-test-"
NS = {"t": _NAMESPACE}


def _task_scheduler_available() -> str | None:
    if sys.platform != "win32":
        return "Task Scheduler backend is Windows only"
    if shutil.which("schtasks") is None:
        return "schtasks is not available"
    return None


def _cleanup(name: str) -> None:
    subprocess.run(
        ["schtasks", "/end", "/tn", task_path(name)],
        capture_output=True,
        check=False,
        timeout=60,
    )
    subprocess.run(
        ["schtasks", "/delete", "/tn", task_path(name), "/f"],
        capture_output=True,
        check=False,
        timeout=60,
    )


@pytest.fixture
def workspace(tmp_path: Path) -> dict[str, Path | str]:
    reason = _task_scheduler_available()
    if reason is not None:
        pytest.skip(reason)
    home = tmp_path / "home"
    services = tmp_path / "services"
    project = harness.make_project_dir(tmp_path, "project")
    harness.make_env(home, services)
    harness.write_minimal_config(home)
    name = f"{NAME_PREFIX}{uuid.uuid4().hex[:10]}"
    context: dict[str, Path | str] = {
        "home": home,
        "services": services,
        "project": project,
        "name": name,
    }
    yield context
    _cleanup(name)


def _run_cli(context: dict[str, Path | str], *args: str) -> harness.CliResult:
    env = harness.make_env(context["home"], context["services"])  # type: ignore[arg-type]
    return harness.subprocess_runner(env)(list(args))


def test_task_scheduler_service_lifecycle(workspace: dict[str, Path | str]) -> None:
    name = str(workspace["name"])
    port = harness.reserve_port()

    def assert_unit() -> None:
        exported = subprocess.run(
            ["schtasks", "/query", "/tn", task_path(name), "/xml"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert exported.returncode == 0, exported.stdout + exported.stderr
        root = ET.fromstring(exported.stdout.lstrip("\ufeff"))
        # Logon trigger for this user, restart on failure, runs the supervisor.
        assert root.find("t:Triggers/t:LogonTrigger", NS) is not None
        # The export omits <Enabled> when it has the default value (true).
        assert root.findtext("t:Triggers/t:LogonTrigger/t:Enabled", namespaces=NS) in (
            None,
            "true",
        )
        assert root.findtext("t:Settings/t:RestartOnFailure/t:Interval", namespaces=NS)
        arguments = root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=NS) or ""
        assert f"service run --name {name}" in arguments
        assert root.findtext(
            "t:Actions/t:Exec/t:WorkingDirectory", namespaces=NS
        ) == str(workspace["project"])

    harness.run_lifecycle(
        lambda args: _run_cli(workspace, *args),
        name=name,
        project_dir=workspace["project"],  # type: ignore[arg-type]
        port=port,
        services_dir=workspace["services"],  # type: ignore[arg-type]
        home_dir=workspace["home"],  # type: ignore[arg-type]
        on_installed=assert_unit,
    )

    gone = subprocess.run(
        ["schtasks", "/query", "/tn", task_path(name)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert gone.returncode != 0


def test_task_scheduler_slow_start(workspace: dict[str, Path | str]) -> None:
    """A first start that installs a slow plugin stays `starting`, however long it takes, and `install` waits."""
    harness.run_slow_start(
        lambda args: _run_cli(workspace, *args),
        name=str(workspace["name"]),
        project_dir=workspace["project"],  # type: ignore[arg-type]
        port=harness.reserve_port(),
        services_dir=workspace["services"],  # type: ignore[arg-type]
        home_dir=workspace["home"],  # type: ignore[arg-type]
    )
