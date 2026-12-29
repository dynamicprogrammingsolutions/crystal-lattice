"""The release command of the command-line tool: builds by commit.

Every command here is faked at its boundary: the runtime, the packer and
the scenario runner are replaced by files and scripts under ``tmp_path``;
the scratch checkout, the record and the refusals are real.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import types
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "application" / "python" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_base  # type: ignore[import-not-found]  # noqa: E402
import release_cli  # type: ignore[import-not-found]  # noqa: E402

import code_signing  # type: ignore[import-not-found]  # noqa: E402  # the repository's scripts, on the path after release_cli

NATIVE_TARGETS = (
    "darwin-amd64",
    "darwin-arm64",
    "linux-amd64",
    "linux-arm64",
    "windows-amd64",
    "windows-arm64",
)
PACKER = Path("scripts") / "build_crystal_lattice_python_runtime_package.py"
RUNNER = Path("application") / "python" / "scripts" / "run_distribution_smoke.py"


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Release Test",
            "-c",
            "user.email=release@test.invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with one commit. Its scenario runner writes what it was
    asked and the archive it was given; its packer is a marker file."""

    repo = tmp_path / "repo"
    scripts = repo / "application" / "python" / "scripts"
    scripts.mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / PACKER).write_text("the packer of the commit\n")
    (scripts / "run_distribution_smoke.py").write_text(
        "import os, sys\n"
        "with open(os.environ['INTERPRETER_LOG'], 'a') as log:\n"
        "    log.write(sys.executable + '\\n')\n"
        "with open(os.environ['SCENARIO_LOG'], 'a') as log:\n"
        "    log.write(sys.argv[1] + ' ' + "
        "os.environ['CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE'] + '\\n')\n"
        "failed = os.environ.get('FAILING_SCENARIO')\n"
        "sys.exit(3 if failed and sys.argv[1] == failed else 0)\n"
    )
    git(repo, "-c", "init.defaultBranch=main", "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "One commit")
    return repo


@pytest.fixture
def boundaries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The runtime is a directory that answers like an ARM64 Mac's; the
    packer writes an archive holding the commit's own packer file."""

    runtime = tmp_path / "runtime" / "cpython-3.11.9-test-aarch64-none"
    (runtime / "bin").mkdir(parents=True)
    # The runtime's interpreter: it answers like an ARM64 Mac's when asked
    # what it is, and is this Python for everything else (the scenarios),
    # leaving a line for each start.
    interpreter = runtime / "bin" / "python3"
    interpreter.write_text(
        f"#!{sys.executable}\n"
        "import os, sys\n"
        "if sys.argv[1:2] == ['-c'] and 'platform.machine()' in sys.argv[2]:\n"
        "    print('aarch64'); print('3.11.9'); raise SystemExit(0)\n"
        "with open(os.environ['INTERPRETER_LOG'], 'a') as log:\n"
        "    log.write(sys.argv[0] + '\\n')\n"
        f"os.execv({str(sys.executable)!r}, [{str(sys.executable)!r}, *sys.argv[1:]])\n"
    )
    os.chmod(interpreter, 0o755)
    seen: dict[str, Any] = {"runtime": runtime, "interpreter": interpreter}

    def build_with_runtime(
        prepared: Path,
        args: Any,
        *,
        temp_dir: Path,
        progress: Any,
        root: Path,
        pip_cache: Path,
        signing_identity: str | None = None,
    ) -> None:
        seen["root"] = root
        seen["pip_cache"] = pip_cache
        seen["signing_identity"] = signing_identity
        name = f"crystal-lattice-python-runtime-v9.9.9-{args.platform_name}-{args.arch}"
        archive = args.output / (
            name + (".zip" if args.platform_name == "windows" else ".tar.gz")
        )
        archive.write_bytes(b"archive of: " + (root / PACKER).read_bytes())

    monkeypatch.setattr(
        release_cli, "provision_runtime", lambda request, cache, progress: runtime
    )
    monkeypatch.setattr(release_cli, "build_with_runtime", build_with_runtime)
    return seen


def build(repo: Path, target: str = "darwin-arm64", /, *extra: str) -> int:
    return release_cli.main(["build", "--target", target, "--repo", str(repo), *extra])


def output_dir(repo: Path, target: str) -> Path:
    commit = git(repo, "rev-parse", "HEAD")
    return repo / "build" / "release" / commit[:12] / target


def result_json(stdout: str) -> dict[str, Any]:
    lines = [line for line in stdout.splitlines() if line.startswith("{")]
    assert len(lines) == 1, stdout
    return json.loads(lines[0])


def test_the_six_native_targets_carry_their_scenarios() -> None:
    assert sorted(release_cli.TARGETS) == sorted(NATIVE_TARGETS)
    for name, target in release_cli.TARGETS.items():
        assert f"{target.platform}-{target.arch}" == name
        assert target.suffix == (".zip" if target.platform == "windows" else ".tar.gz")
        scenarios = list(target.scenarios)
        assert scenarios[0] == "archive"
        assert ("powershell-install" in scenarios) == (target.platform == "windows")
        assert ("default-install" in scenarios) == (name != "windows-arm64")
    # The Intel Mac runtime is named, so that an Intel machine and a Mac
    # under Rosetta build with the same one.
    assert (
        release_cli.TARGETS["darwin-amd64"].python == "cpython-3.11-macos-x86_64-none"
    )
    assert release_cli.TARGETS["windows-arm64"].python.endswith("windows-aarch64-none")


def test_the_targets_command_prints_the_table(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert release_cli.main(["targets"]) == 0
    table = json.loads(capsys.readouterr().out)
    assert sorted(table) == sorted(NATIVE_TARGETS)
    assert table["windows-arm64"]["scenarios"] == ["archive", "powershell-install"]
    assert table["darwin-amd64"]["python"] == "cpython-3.11-macos-x86_64-none"


def test_a_build_records_the_archive_after_its_scenarios_passed(
    repo: Path,
    tmp_path: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    log = tmp_path / "scenarios.log"
    interpreters = tmp_path / "interpreters.log"
    monkeypatch.setenv("SCENARIO_LOG", str(log))
    monkeypatch.setenv("INTERPRETER_LOG", str(interpreters))
    monkeypatch.setenv("FAILING_SCENARIO", "")
    commit = git(repo, "rev-parse", "HEAD")

    assert build(repo, "darwin-arm64", "--environment", "machine") == 0

    output = output_dir(repo, "darwin-arm64")
    archive = output / "crystal-lattice-python-runtime-v9.9.9-darwin-arm64.tar.gz"
    record = json.loads((output / "record.json").read_text())
    assert record["commit"] == commit
    assert record["target"] == "darwin-arm64"
    assert record["version"] == "9.9.9"
    assert record["archive"] == {
        "name": archive.name,
        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "bytes": archive.stat().st_size,
    }
    assert record["builder"]["environment"] == "machine"
    assert record["builder"]["via"] is None
    assert record["builder"]["python_runtime"] == "cpython-3.11.9-test-aarch64-none"
    assert record["scenarios"] == [
        {
            "name": "archive",
            "result": "passed",
            "seconds": record["scenarios"][0]["seconds"],
        },
        {
            "name": "default-install",
            "result": "passed",
            "seconds": record["scenarios"][1]["seconds"],
        },
    ]
    # The sources were the commit's own, in a scratch checkout since removed.
    checkout = repo / "tmp" / f"release-src-{commit[:12]}"
    assert boundaries["root"] == checkout
    assert archive.read_bytes() == b"archive of: the packer of the commit\n"
    assert not checkout.exists()
    assert "release-src-" not in git(repo, "worktree", "list")
    # The scenarios ran from the commit's sources against that archive.
    # With the runtime's own interpreter, which reports the target.
    assert log.read_text().splitlines() == [
        f"archive {archive}",
        f"default-install {archive}",
    ]
    started = interpreters.read_text().splitlines()
    assert started.count(str(boundaries["interpreter"])) == 2
    assert result_json(capsys.readouterr().out)["record"] == record


def test_a_failing_scenario_leaves_no_record(
    repo: Path,
    tmp_path: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SCENARIO_LOG", str(tmp_path / "scenarios.log"))
    monkeypatch.setenv("INTERPRETER_LOG", str(tmp_path / "interpreters.log"))
    monkeypatch.setenv("FAILING_SCENARIO", "default-install")

    assert build(repo) == 1

    output = output_dir(repo, "darwin-arm64")
    assert (
        output / "crystal-lattice-python-runtime-v9.9.9-darwin-arm64.tar.gz"
    ).exists()
    assert not (output / "record.json").exists()
    assert "Scenario default-install failed" in capsys.readouterr().err
    assert "release-src-" not in git(repo, "worktree", "list")


def test_skipping_the_scenarios_writes_no_record(
    repo: Path,
    tmp_path: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    log = tmp_path / "scenarios.log"
    monkeypatch.setenv("SCENARIO_LOG", str(log))

    assert build(repo, "darwin-arm64", "--skip-scenarios") == 0

    assert not (output_dir(repo, "darwin-arm64") / "record.json").exists()
    assert not log.exists()
    assert result_json(capsys.readouterr().out)["record"] is None


def test_a_stale_record_does_not_outlive_a_failed_rebuild(
    repo: Path, boundaries: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SCENARIO_LOG", str(repo / "scenarios.log"))
    monkeypatch.setenv("INTERPRETER_LOG", str(repo / "interpreters.log"))
    monkeypatch.setenv("FAILING_SCENARIO", "")
    assert build(repo) == 0
    record = output_dir(repo, "darwin-arm64") / "record.json"
    assert record.exists()

    def failing(*args: Any, **kwargs: Any) -> None:
        raise release_cli.ReleaseError("the packer failed")

    monkeypatch.setattr(release_cli, "build_with_runtime", failing)
    assert build(repo) == 1
    assert not record.exists()


def test_a_commit_the_repository_does_not_have_is_refused(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert build(repo, "linux-amd64", "--sha", "0000000") == 1
    assert "has no commit '0000000'" in capsys.readouterr().err
    assert not (repo / "tmp").exists()


def test_the_runtime_is_installed_once_and_reused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fake ``uv`` stands in for the download: it records its calls and
    makes the directory the real one would."""

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "uv-calls"
    (bin_dir / "uv").write_text(
        "#!/bin/sh\n"
        f'echo "$(pwd) $*" >> "{calls}"\n'
        "while [ $# -gt 0 ]; do\n"
        '  if [ "$1" = "--install-dir" ]; then shift; install="$1"; fi\n'
        "  shift\n"
        "done\n"
        'mkdir -p "$install/cpython-3.11.17-test-aarch64-none"\n'
    )
    os.chmod(bin_dir / "uv", 0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    cache = tmp_path / "cache"
    progress = release_cli.StepLogger(total_steps=1)

    first = release_cli.provision_runtime("cpython-3.11-test-aarch64", cache, progress)
    second = release_cli.provision_runtime("cpython-3.11-test-aarch64", cache, progress)

    assert first == second
    assert first.name == "cpython-3.11.17-test-aarch64-none"
    recorded = calls.read_text()
    assert len(recorded.splitlines()) == 1
    assert "only-managed" in recorded
    assert "--no-bin" in recorded
    # Never from the cache itself: a directory there is named after the
    # request, and uv would read the request as that path.
    assert not recorded.startswith(f"{cache} ")
    # A directory named like the request, created before the request is read
    # (as uv itself does), does not change the next call.
    assert (
        release_cli.provision_runtime(
            "cpython-3.11-test-aarch64", cache, release_cli.StepLogger(total_steps=1)
        )
        == first
    )
    # On Windows the runtime is not registered in the user's registry. (Only
    # what the command sees is changed: ``shutil.which`` of this Mac would
    # ask for ``.exe`` under a ``win32`` ``sys.platform``.)
    calls.write_text("")
    seen = types.SimpleNamespace(platform="win32", executable=sys.executable)
    monkeypatch.setattr(release_cli, "sys", seen)
    release_cli.provision_runtime(
        "cpython-3.11-test-win32", cache, release_cli.StepLogger(total_steps=1)
    )
    assert "--no-registry --no-bin" in calls.read_text()
    calls.write_text("")
    seen.platform = "darwin"
    release_cli.provision_runtime(
        "cpython-3.11-test-darwin", cache, release_cli.StepLogger(total_steps=1)
    )
    assert "--no-registry" not in calls.read_text()


def test_the_package_s_code_is_signed_before_it_is_archived_on_a_mac_with_the_key_named(
    repo: Path,
    tmp_path: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An application that carries the tool's archive is notarized as a
    whole, and Apple's service looks inside the archive (2026-12-28: three
    unsigned Tcl libraries in the amd64 archive refused the application).
    On a Mac where the release's key is named, the code in the package is
    signed with the keychain's identity before the archive is made; the
    record names the identity."""

    import code_signing

    monkeypatch.setenv("SCENARIO_LOG", str(tmp_path / "scenarios.log"))
    monkeypatch.setenv("INTERPRETER_LOG", str(tmp_path / "interpreters.log"))
    monkeypatch.setenv("FAILING_SCENARIO", "")
    key = tmp_path / "AuthKey_TESTKEY.p8"
    key.write_bytes(b"-----BEGIN PRIVATE KEY-----\n")
    for name, value in (
        ("CRYSTAL_APPLE_KEY_ID", "TESTKEY"),
        ("CRYSTAL_APPLE_ISSUER_ID", "00000000-0000-0000-0000-000000000000"),
        ("CRYSTAL_APPLE_KEY_PATH", str(key)),
    ):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(code_signing, "developer_id_identity", lambda: "A" * 40)

    if sys.platform != "darwin":
        # Not a Mac: nothing is signed, whatever the key says.
        assert build(repo, "darwin-arm64", "--environment", "local") == 0
        assert boundaries["signing_identity"] is None
        assert (
            "runtime_signing_identity"
            not in json.loads(
                (output_dir(repo, "darwin-arm64") / "record.json").read_text()
            )["builder"]
        )
        return

    assert build(repo, "darwin-arm64", "--environment", "local") == 0
    assert boundaries["signing_identity"] == "A" * 40
    record = json.loads((output_dir(repo, "darwin-arm64") / "record.json").read_text())
    assert record["builder"]["runtime_signing_identity"] == "A" * 40

    # Only the tool's Mac archives: another target takes no identity along.
    boundaries["signing_identity"] = "unset"
    assert build(repo, "linux-arm64", "--skip-scenarios") == 0
    assert boundaries["signing_identity"] is None


def test_without_the_key_named_nothing_is_signed_and_a_half_named_key_stops_the_build(
    repo: Path,
    tmp_path: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SCENARIO_LOG", str(tmp_path / "scenarios.log"))
    monkeypatch.setenv("INTERPRETER_LOG", str(tmp_path / "interpreters.log"))
    monkeypatch.setenv("FAILING_SCENARIO", "")
    for name in code_signing.APPLE_KEY_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    assert build(repo, "darwin-arm64", "--environment", "local") == 0
    assert boundaries["signing_identity"] is None

    monkeypatch.setenv("CRYSTAL_APPLE_KEY_ID", "TESTKEY")
    if sys.platform != "darwin":
        # Not a Mac: the key is not asked for at all (GitHub's runners build
        # the Mac archives unsigned), so a half-named one changes nothing.
        assert build(repo, "darwin-arm64", "--environment", "local") == 0
        assert boundaries["signing_identity"] is None
        return
    assert build(repo, "darwin-arm64", "--environment", "local") == 1
    assert (
        "missing: CRYSTAL_APPLE_ISSUER_ID, CRYSTAL_APPLE_KEY_PATH"
        in capsys.readouterr().err
    )


@pytest.mark.parametrize(
    ("interpreter_machine", "via"),
    [("aarch64", None), ("x86_64", "rosetta")],
)
def test_the_builder_is_described_without_the_machine_name(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    interpreter_machine: str,
    via: str | None,
) -> None:
    def answering(
        command: list[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        if "--version" in command:
            return subprocess.CompletedProcess(command, 0, stdout="uv 0.12.22 (test)\n")
        return subprocess.CompletedProcess(
            command, 0, stdout=f"{interpreter_machine}\n3.11.17\n"
        )

    monkeypatch.setattr(release_cli.subprocess, "run", answering)
    monkeypatch.setattr(release_cli.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(release_cli.platform, "machine", lambda: "arm64")

    runtime = tmp_path / "cpython-3.11.17-test"
    (runtime / "bin").mkdir(parents=True)
    (runtime / "bin" / "python3").write_text("")
    described = release_cli.describe_builder(runtime, "local")

    assert described == {
        "environment": "local",
        "host_system": "Darwin",
        "host_machine": "arm64",
        "interpreter_machine": interpreter_machine,
        "interpreter_version": "3.11.17",
        "via": via,
        "python_runtime": "cpython-3.11.17-test",
        "uv": "uv 0.12.22 (test)",
    }


def test_a_runtime_that_cannot_run_here_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refusing(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise OSError("exec format error")

    monkeypatch.setattr(release_cli.subprocess, "run", refusing)
    monkeypatch.setattr(release_cli.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(release_cli.platform, "machine", lambda: "arm64")

    runtime = tmp_path / "cpython-3.11-windows-aarch64-none"
    runtime.mkdir()
    (runtime / "python.exe").write_text("")
    with pytest.raises(release_cli.ReleaseError) as refused:
        release_cli.describe_builder(runtime, "local")

    assert "cannot run on this machine" in str(refused.value)


def test_an_archive_count_that_is_not_one_is_refused(tmp_path: Path) -> None:
    target = release_cli.TARGETS["linux-amd64"]
    with pytest.raises(release_cli.ReleaseError) as missing:
        release_cli.locate_archive(tmp_path, target)
    assert "<none>" in str(missing.value)

    for version in ("1.0.0", "2.0.0"):
        name = f"crystal-lattice-python-runtime-v{version}-linux-amd64.tar.gz"
        (tmp_path / name).write_bytes(b"x")
    with pytest.raises(release_cli.ReleaseError) as doubled:
        release_cli.locate_archive(tmp_path, target)
    assert "1.0.0" in str(doubled.value)
    assert "2.0.0" in str(doubled.value)


def test_the_command_runs_as_a_script() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "release_cli.py"), "targets"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert sorted(json.loads(result.stdout)) == sorted(NATIVE_TARGETS)


def test_a_link_beside_the_runtime_is_not_a_second_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows uv adds a junction named after the request beside the
    runtime it installed; a junction is not reported as a symlink there."""

    import build_runtime_archive

    install_dir = tmp_path / "uv-python"
    (install_dir / "cpython-3.11.18-test-aarch64-none").mkdir(parents=True)
    alias = install_dir / "cpython-3.11-test-aarch64"
    alias.mkdir()
    (install_dir / ".lock").write_text("")
    real_stat = os.stat

    def with_reparse_point(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        result = real_stat(path, *args, **kwargs)
        if Path(path) == alias and not kwargs.get("follow_symlinks", True):
            return fake_attributes(result)
        return result

    def fake_attributes(result: os.stat_result) -> Any:
        # What a junction's own stat carries on Windows.
        carried = {}
        for name in dir(result):
            if name.startswith("st_"):
                try:
                    carried[name] = getattr(result, name)
                except AttributeError:
                    pass
        carried["st_file_attributes"] = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT
        return types.SimpleNamespace(**carried)

    # Scoped to these calls: pytest itself must not run with another stat.
    with monkeypatch.context() as scoped:
        scoped.setattr(build_runtime_archive.sys, "platform", "win32")
        scoped.setattr(build_runtime_archive.os, "stat", with_reparse_point)
        assert build_runtime_archive.is_link(alias)
        assert not build_runtime_archive.is_link(
            install_dir / "cpython-3.11.18-test-aarch64-none"
        )
        found = build_runtime_archive.find_managed_runtime(install_dir)

    assert found.name == "cpython-3.11.18-test-aarch64-none"
    (tmp_path / "elsewhere").mkdir()
    with pytest.raises(RuntimeError, match="found: <none>"):
        build_runtime_archive.find_managed_runtime(tmp_path / "elsewhere")


def test_the_runtime_interpreter_is_found_where_each_kind_keeps_it(
    tmp_path: Path,
) -> None:
    venv_like = tmp_path / "venv-like"
    (venv_like / "bin").mkdir(parents=True)
    (venv_like / "bin" / "python3").write_text("")
    standalone = tmp_path / "standalone"
    standalone.mkdir()
    (standalone / "python.exe").write_text("")

    assert release_cli.runtime_python(venv_like) == venv_like / "bin" / "python3"
    assert release_cli.runtime_python(standalone) == standalone / "python.exe"
    with pytest.raises(release_cli.ReleaseError, match="has no interpreter"):
        release_cli.runtime_python(tmp_path / "nothing")


def test_a_windows_target_s_build_makes_its_installer_beside_the_archive(
    repo: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Both the one-line PowerShell installer and the setup.exe are offered,
    and both made when the tool is released: the build of a Windows target
    compiles the installer from the archive it just made, on the host that
    made it, and the record names it (the user, 2026-12-29). A target of
    another system gets none."""

    asked: list[dict[str, Any]] = []

    def build_installer(
        archive: Path, *, target: Any, source: Path, output: Path, log: Any
    ) -> Path:
        installer = output / release_cli.installer_name("9.9.9", target)
        installer.write_bytes(b"setup.exe of " + archive.read_bytes())
        # The scratch checkout is gone by the time the build returns: what
        # it held is noted now.
        asked.append(
            {
                "archive": archive,
                "target": target.name,
                "source": source.name,
                "packer_there": (source / PACKER).is_file(),
                "output": output,
            }
        )
        log("made")
        return installer

    monkeypatch.setattr(release_cli, "build_installer", build_installer)
    monkeypatch.setenv("CRYSTAL_RELEASE_WORKTREES", str(tmp_path / "worktrees"))
    monkeypatch.setenv("SCENARIO_LOG", str(tmp_path / "scenarios.log"))
    monkeypatch.setenv("INTERPRETER_LOG", str(tmp_path / "interpreters.log"))
    for name in list(os.environ):
        if name.startswith("CRYSTAL_LATTICE_") and "_BUILD_" in name:
            monkeypatch.delenv(name, raising=False)

    assert build(repo, "windows-amd64") == 0
    (call,) = asked
    folder = (
        release_base.release_dir(repo, git(repo, "rev-parse", "HEAD")) / "windows-amd64"
    )
    assert call["output"] == folder
    assert call["archive"].parent == folder
    assert (
        call["archive"].read_bytes().startswith(b"archive of: the packer of the commit")
    )
    assert call["source"].startswith("release-src-") and call["packer_there"] is True
    record = json.loads((folder / "record.json").read_text())
    installer = folder / "crystal-lattice-cli-v9.9.9-windows-x64-setup.exe"
    assert record["installer"] == {
        "name": installer.name,
        "sha256": hashlib.sha256(installer.read_bytes()).hexdigest(),
        "bytes": installer.stat().st_size,
    }
    assert record["archive"]["name"].endswith("windows-amd64.zip")

    asked.clear()
    assert build(repo, "darwin-arm64") == 0
    assert asked == []
    record = json.loads(
        (
            release_base.release_dir(repo, git(repo, "rev-parse", "HEAD"))
            / "darwin-arm64"
            / "record.json"
        ).read_text()
    )
    assert "installer" not in record


def test_a_build_that_fails_to_make_the_installer_writes_no_record(
    repo: Path,
    boundaries: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def build_installer(archive: Path, **given: Any) -> Path:
        raise release_base.ReleaseError("makensis did not make the Windows installer")

    monkeypatch.setattr(release_cli, "build_installer", build_installer)
    monkeypatch.setenv("CRYSTAL_RELEASE_WORKTREES", str(tmp_path / "worktrees"))
    monkeypatch.setenv("SCENARIO_LOG", str(tmp_path / "scenarios.log"))
    monkeypatch.setenv("INTERPRETER_LOG", str(tmp_path / "interpreters.log"))
    assert build(repo, "windows-arm64") == 1
    folder = (
        release_base.release_dir(repo, git(repo, "rev-parse", "HEAD")) / "windows-arm64"
    )
    assert not (folder / "record.json").exists()
