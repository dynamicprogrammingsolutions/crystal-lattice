"""Tests of the build and package-check commands of Crystal Lattice Manage.

    python -m pytest desktop/crystal-lattice-manage/scripts/tests -q

They read the commands and the files of the environments; nothing here
builds, downloads, or reaches a machine.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
PACKAGE = SCRIPTS.parent
REPOSITORY = PACKAGE.parents[1]
sys.path.insert(0, str(SCRIPTS))
build = importlib.import_module("build")
import code_signing  # noqa: E402  # the repository's scripts, on the path after build

spec = importlib.util.spec_from_file_location(
    "package_check", SCRIPTS / "package-check.py"
)
assert spec is not None and spec.loader is not None
package_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package_check)

ENVIRONMENT_OF_MACHINES = (
    "CRYSTAL_LATTICE_BUILD_MACHINE",
    "CRYSTAL_LATTICE_BUILD_KEY",
    "CRYSTAL_LATTICE_BUILD_WORKSPACE",
    *(
        f"CRYSTAL_LATTICE_{system}_BUILD_{name}"
        for system in ("WINDOWS", "LINUX")
        for name in ("HOST", "USER", "PORT", "KEY", "WORKSPACE")
    ),
)


@pytest.fixture(autouse=True)
def no_machine_in_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """What a machine is named by comes from the options of each test alone."""
    for name in ENVIRONMENT_OF_MACHINES:
        monkeypatch.delenv(name, raising=False)


def options(*arguments: str) -> argparse.Namespace:
    """The options of a build; the form is `app` unless the test names one."""
    form = [] if "--form" in arguments else ["--form", "app"]
    return build.make_parser().parse_args(["build", *form, *arguments])


def text(name: str) -> str:
    return (PACKAGE / name).read_text()


# ---------------------------------------------------------------------------
# One toolchain, read by every environment from the same files
# ---------------------------------------------------------------------------


def test_the_toolchain_is_read_from_the_same_files_by_every_environment() -> None:
    node = (PACKAGE / ".node-version").read_text().strip()
    rust = next(
        line.split('"')[1]
        for line in text("src-tauri/rust-toolchain.toml").splitlines()
        if line.startswith("channel")
    )
    assert node.count(".") == 2 and rust[0].isdigit()
    assert build.pinned_node_version() == node
    # No environment keeps a version of its own.
    for name in (
        "scripts/build.py",
        "scripts/linux.Dockerfile",
        "scripts/setup-windows-build-vm.ps1",
        "scripts/setup-linux-build-machine.sh",
    ):
        assert node not in text(name), name
        assert rust not in text(name), name
    workflow = (
        REPOSITORY / ".github/workflows/build-crystal-lattice-manage.yml"
    ).read_text()
    assert node not in workflow and rust not in workflow
    # The tools only a Windows machine needs are pinned the same way.
    tools = text("scripts/windows-tools.txt")
    for name in ("python", "llvm"):
        version = next(
            line.split("=")[1]
            for line in tools.splitlines()
            if line.startswith(name + "=")
        )
        assert version.count(".") == 2, version
        assert version not in text("scripts/setup-windows-build-vm.ps1"), name
        assert version not in text("scripts/build.py"), name
    assert "windows-tools.txt" in text("scripts/setup-windows-build-vm.ps1")
    # Each reads the files instead.
    assert "COPY .node-version" in text("scripts/linux.Dockerfile")
    assert "COPY src-tauri/rust-toolchain.toml" in text("scripts/linux.Dockerfile")
    for name in (
        "scripts/setup-windows-build-vm.ps1",
        "scripts/setup-linux-build-machine.sh",
    ):
        assert ".node-version" in text(name) and "rust-toolchain.toml" in text(
            name
        ), name
    assert "node-version-file" in workflow and "rust-toolchain.toml" in workflow


def test_the_linux_packages_are_one_list() -> None:
    packages = [
        line.strip()
        for line in text("scripts/linux-packages.txt").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    # What the build needs, and what the package check needs.
    for needed in (
        "build-essential",
        "python3",
        "libwebkit2gtk-4.1-dev",
        "patchelf",
        "libfuse2",
        "xvfb",
        "dbus",
        "procps",
    ):
        assert needed in packages, needed
    assert len(packages) == len(set(packages)), "a package is listed twice"
    assert "linux-packages.txt" in text("scripts/linux.Dockerfile")
    assert "linux-packages.txt" in text("scripts/setup-linux-build-machine.sh")
    workflow = (
        REPOSITORY / ".github/workflows/build-crystal-lattice-manage.yml"
    ).read_text()
    assert "linux-packages.txt" in workflow
    assert (
        "libwebkit2gtk-4.1-dev" not in workflow
    ), "the workflow keeps a list of its own"
    # The list has comments: each reader takes the other lines as the names.
    for reader in (
        text("scripts/linux.Dockerfile"),
        text("scripts/setup-linux-build-machine.sh"),
        workflow,
    ):
        assert "grep -v '^#'" in reader


def test_the_image_follows_the_dockerfile_and_the_package_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "linux.Dockerfile").write_text("FROM x\n")
    (scripts / "linux-packages.txt").write_text("a\n")
    monkeypatch.setattr(build, "PACKAGE", tmp_path)
    before = build.image_source_digest()
    (scripts / "linux-packages.txt").write_text("a\nb\n")
    assert (
        build.image_source_digest() != before
    ), "a changed package list rebuilds the image"


def test_the_linux_setup_dry_run_names_what_it_would_install() -> None:
    script = text("scripts/setup-linux-build-machine.sh")
    assert "linux-packages.txt" in script
    assert "--default-toolchain" in script and "rustup" in script
    assert "/opt/node" in script, "where the build looks for Node.js"
    assert "$HOME/.cargo/bin" in script


# ---------------------------------------------------------------------------
# The machine that builds a target of another system
# ---------------------------------------------------------------------------


def test_nothing_is_named_by_default() -> None:
    assert (
        build.machine_for(
            build.TARGETS["windows-arm64"], options("--target", "windows-arm64")
        )
        is None
    )
    assert (
        build.machine_for(
            build.TARGETS["linux-amd64"], options("--target", "linux-amd64")
        )
        is None
    )


def test_a_machine_is_a_user_and_a_host() -> None:
    args = options("--target", "linux-amd64", "--machine", "ubuntu@10.0.0.1")
    machine = build.machine_for(build.TARGETS["linux-amd64"], args)
    assert machine is not None
    assert (machine.user, machine.host, machine.port, machine.key) == (
        "ubuntu",
        "10.0.0.1",
        None,
        None,
    )
    assert machine.workspace == "$HOME/crystal-lattice-build"
    assert build.ssh_command(machine) == [
        "ssh",
        *build.SSH_OPTIONS,
        "ubuntu@10.0.0.1",
    ]


def test_a_machine_can_have_a_port_a_key_and_a_folder() -> None:
    args = options(
        "--target",
        "windows-arm64",
        "--machine",
        "builder@10.0.0.2:2222",
        "--key",
        "~/.ssh/id_build",
        "--workspace",
        "D:\\builds\\crystal",
    )
    machine = build.machine_for(build.TARGETS["windows-arm64"], args)
    assert machine is not None
    assert machine.port == 2222
    assert machine.workspace == "D:\\builds\\crystal"
    command = build.ssh_command(machine)
    assert command[command.index("-p") + 1] == "2222"
    assert command[command.index("-i") + 1] == str(Path("~/.ssh/id_build").expanduser())
    assert command[-1] == "builder@10.0.0.2"


def test_the_host_keys_of_a_machine_can_be_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plain = build.machine_for(
        build.TARGETS["linux-amd64"],
        options("--target", "linux-amd64", "--machine", "u@h"),
    )
    assert plain is not None and plain.known_hosts is None
    assert not any("UserKnownHostsFile" in part for part in build.ssh_command(plain))
    monkeypatch.setenv("CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS", "/keys/cloud")
    named = build.machine_for(
        build.TARGETS["linux-amd64"],
        options("--target", "linux-amd64", "--machine", "u@h"),
    )
    assert named is not None
    command = build.ssh_command(named)
    assert "UserKnownHostsFile=/keys/cloud" in command
    # Batch mode stays: the command never asks, and never accepts an unknown
    # key on its own.
    assert "BatchMode=yes" in command
    assert not any(
        part.startswith(("StrictHostKeyChecking", "UserKnownHostsFile=/dev/null"))
        for part in command
    )
    by_option = build.machine_for(
        build.TARGETS["linux-amd64"],
        options(
            "--target",
            "linux-amd64",
            "--machine",
            "u@h",
            "--known-hosts",
            "/keys/other",
        ),
    )
    assert by_option is not None and by_option.known_hosts == "/keys/other"


def test_the_default_folder_is_the_s_of_its_system() -> None:
    assert build.default_workspace("windows") == "C:\\crystal-lattice-build"
    assert build.default_workspace("linux") == "$HOME/crystal-lattice-build"


def test_a_machine_without_a_user_is_refused() -> None:
    with pytest.raises(build.BuildError, match="user@host"):
        build.machine_for(
            build.TARGETS["linux-amd64"],
            options("--target", "linux-amd64", "--machine", "10.0.0.1"),
        )


def test_the_environment_of_a_system_names_its_machine_and_only_its_machine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST", "10.0.0.3")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_USER", "ec2-user")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_PORT", "2200")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_WORKSPACE", "/srv/build")
    linux = build.machine_for(
        build.TARGETS["linux-amd64"], options("--target", "linux-amd64")
    )
    assert linux is not None
    assert (linux.user, linux.host, linux.port, linux.workspace) == (
        "ec2-user",
        "10.0.0.3",
        2200,
        "/srv/build",
    )
    # A Windows target does not take its machine from the Linux environment.
    assert (
        build.machine_for(
            build.TARGETS["windows-arm64"], options("--target", "windows-arm64")
        )
        is None
    )


def test_an_option_wins_over_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CRYSTAL_LATTICE_BUILD_MACHINE", "nobody@10.0.0.4")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST", "10.0.0.5")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_USER", "ec2-user")
    machine = build.machine_for(
        build.TARGETS["linux-amd64"],
        options("--target", "linux-amd64", "--machine", "me@10.0.0.6"),
    )
    assert machine is not None and machine.host == "10.0.0.6"
    named_by_environment = build.machine_for(
        build.TARGETS["linux-arm64"], options("--target", "linux-arm64")
    )
    assert named_by_environment is not None and named_by_environment.host == "10.0.0.5"
    monkeypatch.delenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST")
    monkeypatch.delenv("CRYSTAL_LATTICE_LINUX_BUILD_USER")
    # Parsed with the generic variable in place: it must not count as an option.
    any_system = build.machine_for(
        build.TARGETS["linux-arm64"], options("--target", "linux-arm64")
    )
    assert any_system is not None and any_system.host == "10.0.0.4"
    # A key and a folder follow the same order.
    monkeypatch.setenv("CRYSTAL_LATTICE_BUILD_KEY", "/keys/any")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_KEY", "/keys/linux")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST", "10.0.0.5")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_USER", "ec2-user")
    ordered = build.machine_for(
        build.TARGETS["linux-arm64"], options("--target", "linux-arm64")
    )
    assert ordered is not None and ordered.key == "/keys/linux"
    named_key = build.machine_for(
        build.TARGETS["linux-arm64"],
        options("--target", "linux-arm64", "--key", "/keys/option"),
    )
    assert named_key is not None and named_key.key == "/keys/option"


def test_the_windows_options_that_existed_still_name_the_machine() -> None:
    args = options(
        "--target",
        "windows-arm64",
        "--windows-host",
        "10.0.0.7",
        "--windows-user",
        "builder",
    )
    machine = build.machine_for(build.TARGETS["windows-arm64"], args)
    assert machine is not None
    assert (machine.user, machine.host, machine.workspace) == (
        "builder",
        "10.0.0.7",
        "C:\\crystal-lattice-build",
    )


# ---------------------------------------------------------------------------
# Where a target is built when this machine is not its system
# ---------------------------------------------------------------------------


def recorder(calls: list[tuple[str, str]]):
    def record(target: build.Target, args, version, *rest) -> int:
        calls.append((target.name, args.form))
        return 0

    return record


def test_a_linux_target_is_built_in_the_container_unless_a_machine_is_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(build, "build_in_container", recorder(calls))
    monkeypatch.setattr(build, "build_on_machine", recorder(calls))
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST", "10.0.0.8")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_USER", "ec2-user")
    target = build.TARGETS["linux-amd64"]
    assert (
        build.build_elsewhere(
            target, options("--target", "linux-amd64", "--form", "app"), "1"
        )
        == 0
    )
    assert (
        build.build_elsewhere(
            target,
            options("--target", "linux-amd64", "--form", "app", "--in-container"),
            "1",
        )
        == 0
    )
    monkeypatch.delenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST")
    assert (
        build.build_elsewhere(
            target, options("--target", "linux-amd64", "--form", "app"), "1"
        )
        == 0
    )
    assert calls == [("linux-amd64", "app")] * 3
    assert len({name for name, _ in calls}) == 1


def test_a_windows_target_needs_a_windows_machine() -> None:
    target = build.TARGETS["windows-amd64"]
    with pytest.raises(
        build.BuildError, match="--machine user@host.*setup-windows-build-vm"
    ):
        build.build_elsewhere(
            target, options("--target", "windows-amd64", "--form", "app"), "1"
        )


# ---------------------------------------------------------------------------
# What the machine is told
# ---------------------------------------------------------------------------


def test_the_windows_machine_is_told_what_to_build_and_how_to_find_its_tools() -> None:
    target = build.TARGETS["windows-amd64"]
    args = options(
        "--target",
        "windows-amd64",
        "--form",
        "app-with-cli",
        "--machine",
        "builder@10.0.0.9",
        "--workspace",
        "D:\\b",
        "--cli-archive",
        "build/cli/windows-amd64/one.zip",
    )
    machine = build.machine_for(target, args)
    assert machine is not None
    script = build.windows_script(
        target,
        args,
        "1.2.3",
        machine,
        build.inside_command(target, args.form, "1.2.3", ["--cli-archive", "x"]),
    )
    # The C++ tools of the target's architecture, found through their environment.
    assert 'vcvarsall.bat" x64 >nul' in script
    arm = build.windows_script(
        build.TARGETS["windows-arm64"],
        args,
        "1.2.3",
        machine,
        build.inside_command(build.TARGETS["windows-arm64"], "app", "1.2.3", []),
    )
    assert 'vcvarsall.bat" arm64 >nul' in arm
    # Node.js in the pinned version, for the machine's own architecture,
    # where the setup put it: this account's profile, or the folders a cloud
    # machine names; Python for every account; Rust where CARGO_HOME says.
    assert "if ($env:CRYSTAL_LATTICE_BUILD_TOOLS)" in script
    assert "Join-Path $env:USERPROFILE 'tools'" in script
    assert "if ($env:CARGO_HOME)" in script
    assert 'Directory "$env:ProgramFiles\\Python3*"' in script
    assert "Sort-Object Name -Descending" in script
    assert f"node-v{build.pinned_node_version()}-win-$nodeArch" in script
    assert "OSArchitecture" in script
    assert "$cargo\\bin" in script and "LLVM\\bin" in script
    # The same build command, natively, in the folder that was named.
    assert "Set-Location D:\\b;" in script
    assert "npm ci --workspace desktop/crystal-lattice-manage;" in script
    assert (
        "python desktop/crystal-lattice-manage\\scripts\\build.py build --target windows-amd64 "
        "--form app-with-cli --version 1.2.3 --cli-archive x" in script
    )


def test_the_linux_machine_is_told_the_same_build_command() -> None:
    target = build.TARGETS["linux-amd64"]
    args = options(
        "--target", "linux-amd64", "--form", "app", "--machine", "ubuntu@10.0.0.10"
    )
    machine = build.machine_for(target, args)
    assert machine is not None
    script = build.linux_script(
        machine, build.inside_command(target, args.form, "1.2.3", [])
    )
    lines = script.splitlines()
    assert lines[0] == "set -eu"
    assert 'export PATH="$HOME/.cargo/bin:/opt/node/bin:$PATH"' in lines
    assert 'cd "$HOME/crystal-lattice-build"' in lines
    assert "npm ci --workspace desktop/crystal-lattice-manage" in lines
    assert lines[-1] == (
        "python3 desktop/crystal-lattice-manage/scripts/build.py build --target linux-amd64 "
        "--form app --version 1.2.3"
    )
    # A machine without its tools says which script installs them.
    assert "scripts/setup-linux-build-machine.sh" in script
    with_folder = build.linux_script(
        build.Machine(user="u", host="h", workspace="/srv/build"),
        build.inside_command(target, "app", "1.2.3", []),
    )
    assert 'cd "/srv/build"' in with_folder


# ---------------------------------------------------------------------------
# What travels to a machine
# ---------------------------------------------------------------------------


def test_only_what_a_build_needs_travel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "desktop" / "crystal-lattice-manage"
    kept = [
        package / "package.json",
        package / "src" / "App.tsx",
        package / "src-tauri" / "Cargo.toml",
        package / "scripts" / "build.py",
        package / "build" / "cli" / "linux-amd64" / "runtime-v1-linux-amd64.tar.gz",
    ]
    left_behind = [
        package / "src" / "node_modules" / "dep" / "index.js",
        package / "dist" / "out.js",
        package / "src-tauri" / "target" / "x" / "bin",
        package / "build" / "release" / "0.0.0" / "x" / "installer",
        package / "build" / "cli" / "windows-arm64" / "runtime-v1-windows-arm64.zip",
        package / "scripts" / "__pycache__" / "build.cpython-311.pyc",
        package / ".DS_Store",
        tmp_path / "notes.txt",
    ]
    for path in [*kept, *left_behind]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    (package / "link").symlink_to(package / "src")
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "package-lock.json").write_text("{}")
    installer = tmp_path / "application" / "python" / "scripts" / "install.ps1"
    installer.parent.mkdir(parents=True)
    installer.write_text("param()\n")
    monkeypatch.setattr(build, "PACKAGE", package)
    monkeypatch.setattr(build, "REPOSITORY", tmp_path)
    monkeypatch.setattr(build, "CLI_BUILD", package / "build" / "cli")

    members = build.sync_members(build.TARGETS["linux-amd64"])

    assert sorted(str(member) for member in members) == sorted(
        str(path.relative_to(tmp_path))
        for path in [
            *kept,
            tmp_path / "package.json",
            tmp_path / "package-lock.json",
            installer,
        ]
    )


def test_the_form_decides_what_the_bundler_is_told() -> None:
    target = build.TARGETS["linux-amd64"]
    assert json.loads(build.config_for(target, "app", "0.1.0")) == {"version": "0.1.0"}
    assert json.loads(build.config_for(target, "app-with-cli", "0.1.0")) == {
        "version": "0.1.0",
        "bundle": {"resources": {"../build/cli/linux-amd64/": "cli/"}},
    }


def test_an_archive_is_named_by_what_it_is() -> None:
    assert build.archive_name("0.2.4", "windows-arm64") == (
        "crystal-lattice-python-runtime-v0.2.4-windows-arm64.zip"
    )
    assert build.archive_name("0.2.4", "darwin-arm64").endswith(".tar.gz")
    assert (
        build.version_of_archive(
            "crystal-lattice-python-runtime-v0.2.4-linux-amd64.tar.gz", "linux-amd64"
        )
        == "0.2.4"
    )
    with pytest.raises(build.BuildError):
        build.version_of_archive(
            "crystal-lattice-python-runtime-v0.2.4-linux-amd64.zip", "linux-amd64"
        )


# ---------------------------------------------------------------------------
# The package check
# ---------------------------------------------------------------------------


def check_options(system: str, *arguments: str):
    return package_check.make_parser().parse_args(
        [system, "--directory", "somewhere", *arguments]
    )


def test_the_check_names_a_machine_the_same_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(SystemExit, match="CRYSTAL_LATTICE_LINUX_BUILD_HOST"):
        package_check.machine(check_options("linux"))
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_HOST", "10.0.0.11")
    monkeypatch.setenv("CRYSTAL_LATTICE_LINUX_BUILD_USER", "ec2-user")
    from_environment = package_check.machine(check_options("linux"))
    assert (from_environment.user, from_environment.host) == ("ec2-user", "10.0.0.11")
    assert from_environment.workspace == "$HOME/crystal-lattice-build"
    named = package_check.machine(
        check_options(
            "linux",
            "--host",
            "10.0.0.12",
            "--user",
            "me",
            "--port",
            "2200",
            "--workspace",
            "/srv/c",
        )
    )
    assert (named.user, named.host, named.port, named.workspace) == (
        "me",
        "10.0.0.12",
        2200,
        "/srv/c",
    )


def test_a_linux_package_is_checked_on_a_named_machine_or_in_the_container(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []
    monkeypatch.setattr(
        package_check,
        "check_linux_on_machine",
        lambda args, directory: seen.append("machine") or 0,
    )
    monkeypatch.setattr(
        package_check,
        "check_linux_in_container",
        lambda directory: seen.append("container") or 0,
    )
    assert package_check.check_linux(check_options("linux")) == 0
    named = check_options("linux", "--host", "10.0.0.13", "--user", "me")
    assert package_check.check_linux(named) == 0
    forced = check_options(
        "linux", "--host", "10.0.0.13", "--user", "me", "--in-container"
    )
    assert package_check.check_linux(forced) == 0
    assert seen == ["container", "machine", "container"]


def test_the_tree_sent_to_a_machine_carries_the_shared_machine_helpers() -> None:
    # Since the helpers moved to the repository's scripts, a machine's build
    # imports them from there: they travel with the tree. The first real
    # application build after `build.py` began importing `build_container`
    # failed on the Windows machine with "No module named 'build_container'"
    # (2026-12-28): every module the build takes from the repository's
    # scripts is checked here, not only the one that was missing once.
    imported = re.findall(r"^from (\w+) import", text("scripts/build.py"), re.M)
    shared = [
        Path("scripts") / f"{name}.py"
        for name in imported
        if (REPOSITORY / "scripts" / f"{name}.py").is_file()
    ]
    assert Path("scripts/build_machine.py") in shared
    assert Path("scripts/build_container.py") in shared
    for member in shared:
        assert member in build.OUTSIDE_PACKAGE, member


def test_only_the_version_s_bundles_are_collected(tmp_path: Path) -> None:
    bundles = tmp_path / "deb"
    bundles.mkdir()
    kept = bundles / "Crystal Lattice Manage_0.2.5_arm64.deb"
    kept.write_bytes(b"new")
    (bundles / "Crystal Lattice Manage_0.0.0_arm64.deb").write_bytes(b"old")
    (bundles / "crystal-lattice-manage_0.2.5_arm64.deb.sha256").write_bytes(b"digest")

    assert build.bundles_of(bundles, ".deb", "0.2.5") == [kept]

    # The application bundle is a directory without a version in its name.
    (bundles / "Crystal Lattice Manage.app").mkdir()
    (bundles / "rw.crystal-lattice-manage.dmg").write_bytes(b"leftover")
    image = bundles / "Crystal Lattice Manage_0.2.5_universal.dmg"
    image.write_bytes(b"image")
    macos = build.bundles_of(bundles, ".dmg", "0.2.5")
    app = build.bundles_of(bundles, ".app", "0.2.5")
    assert macos == [image]
    assert [path.name for path in app] == ["Crystal Lattice Manage.app"]


def test_the_check_sends_into_cleared_directories(tmp_path: Path) -> None:
    # A file left on the machine by an earlier check (an older installer of
    # the same product) was the one checked. Every destination goes first.
    log = tmp_path / "remote.log"
    stand_in = [
        sys.executable,
        "-c",
        "import sys; open(sys.argv[1], 'a').write(sys.argv[2] + chr(10))",
        str(log),
    ]
    machine = package_check.machine(
        check_options(
            "windows",
            "--host",
            "10.0.0.5",
            "--user",
            "builder",
            "--workspace",
            "C:\\ws",
        )
    )
    first_directory, second_directory = tmp_path / "a", tmp_path / "b"
    first_directory.mkdir()
    second_directory.mkdir()
    package_check.send(
        stand_in, [(first_directory, "check"), (second_directory, "app")], machine
    )
    first = log.read_text().splitlines()[0]
    assert 'rmdir /s /q "C:\\ws\\check"' in first
    assert 'rmdir /s /q "C:\\ws\\app"' in first
    assert first.index("rmdir") < first.index("mkdir")


def test_the_checks_run_the_files_the_manifest_names() -> None:
    # Neither the first installer nor the first package found in a directory:
    # the one the manifest describes.
    windows = (SCRIPTS / "package-checks" / "windows.ps1").read_text()
    assert '$manifest.artifacts | Where-Object { $_.kind -eq "installer" }' in windows
    assert "$installer.Length -eq $named.bytes" in windows
    assert '-Filter "$product*-setup.exe"' not in windows
    linux = (SCRIPTS / "package-checks" / "linux.sh").read_text()
    assert 'named="$(artifact_of .deb)"' in linux
    assert 'named="$(artifact_of .AppImage)"' in linux
    assert 'ls "$directory"/*.deb' not in linux
    assert 'ls "$directory"/*.AppImage' not in linux
    macos = (SCRIPTS / "package-checks" / "macos.sh").read_text()
    assert 'a["file"].endswith(".dmg")' in macos
    assert 'ls "$directory"/*.dmg' not in macos


def test_the_verification_names_the_checks_a_system_cannot_make(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A release is verified where it is published, on a Linux runner too:
    # the Mac's tools are not called there, and what they would check is
    # named as skipped.
    (tmp_path / "Manage.dmg").write_bytes(b"not really a disk image")

    def refused(command: list[str], *args: object, **kwargs: object) -> None:
        raise AssertionError(f"called {command}")

    monkeypatch.setattr(build.subprocess, "run", refused)
    monkeypatch.setattr(build.sys, "platform", "linux")
    notes = build.describe(
        {"file": "Manage.dmg", "kind": "disk-image"}, tmp_path, "linux-x64"
    )
    assert notes == ["signature and stapling not checked here: they need a Mac"]


def test_the_verification_of_a_release_directory_expects_only_its_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import json

    # A manifest names the bundle itself beside its files; a release keeps
    # the files only, and the bundle was read by its system's check.
    image = tmp_path / "Manage_0.2.5.dmg"
    image.write_bytes(b"a disk image")
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "product": "Crystal Lattice Manage",
                "version": "0.2.5",
                "target": "macos",
                "form": "app",
                "artifacts": [
                    {"file": "Crystal Lattice Manage.app", "kind": "application"},
                    {
                        "file": image.name,
                        "kind": "disk-image",
                        "bytes": image.stat().st_size,
                        "sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
                    },
                ],
            }
        )
    )
    monkeypatch.setattr(build, "describe", lambda *arguments: [])

    of_a_build = build.make_parser().parse_args(
        ["verify", "--directory", str(tmp_path)]
    )
    of_a_release = build.make_parser().parse_args(
        ["verify", "--directory", str(tmp_path), "--files-only"]
    )
    assert build.verify(of_a_build) == 1
    assert build.verify(of_a_release) == 0
    (tmp_path / image.name).write_bytes(b"changed")
    assert build.verify(of_a_release) == 1


# ---------------------------------------------------------------------------
# The version, in one place, bumped by one script (D-73-3)
# ---------------------------------------------------------------------------

bump_spec = importlib.util.spec_from_file_location(
    "bump_version", SCRIPTS / "bump_version.py"
)
assert bump_spec is not None and bump_spec.loader is not None
bump_version = importlib.util.module_from_spec(bump_spec)
bump_spec.loader.exec_module(bump_version)

PACKAGE_JSON = (
    '{\n  "name": "crystal-lattice-manage",\n  "version": "0.2.5",\n'
    '  "private": true\n}\n'
)
CARGO_TOML = '[package]\nname = "crystal-lattice-manage"\nversion = "0.2.5"\n'
#: Another crate carries the same number: it must not move.
CARGO_LOCK = (
    '[[package]]\nname = "crystal-lattice-manage"\nversion = "0.2.5"\n\n'
    '[[package]]\nname = "something-else"\nversion = "0.2.5"\n'
)


@pytest.fixture
def versioned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A package with its version in the place and in the carriers, and the
    publisher's page, under a temporary repository."""

    package = tmp_path / "desktop" / "crystal-lattice-manage"
    (package / "src-tauri").mkdir(parents=True)
    (package / "package.json").write_text(PACKAGE_JSON)
    (package / "src-tauri" / "Cargo.toml").write_text(CARGO_TOML)
    (package / "src-tauri" / "Cargo.lock").write_text(CARGO_LOCK)
    (package / "src-tauri" / "tauri.conf.json").write_text(
        '{\n  "version": "0.2.5",\n  "identifier": "dev.crystallattice.manage"\n}\n'
    )
    examples = tmp_path / "deploy" / "aws-manage-downloads" / "README.md"
    examples.parent.mkdir(parents=True)
    examples.write_text(
        "crystal-lattice-manage-v0.2.5-macos-universal.dmg\n"
        '  "version": "0.2.5",\n'
        '  "cli_version": "0.2.5",\n'
        "crystal-lattice-cli/crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe\n"
    )
    monkeypatch.setattr(bump_version, "REPOSITORY", tmp_path)
    monkeypatch.setattr(bump_version, "PACKAGE", package)
    monkeypatch.setattr(bump_version, "PLACE", package / "package.json")
    monkeypatch.setattr(
        bump_version,
        "CARRIERS",
        (
            (package / "src-tauri" / "tauri.conf.json", bump_version.CARRIERS[0][1]),
            (package / "src-tauri" / "Cargo.toml", bump_version.CARRIERS[1][1]),
            (package / "src-tauri" / "Cargo.lock", bump_version.CARRIERS[2][1]),
        ),
    )
    monkeypatch.setattr(bump_version, "EXAMPLES", examples)
    return package


def test_the_version_is_in_one_place_and_the_carriers_agree() -> None:
    version = bump_version.current()
    bump_version.check_carriers(version), "the committed files are in step"


def test_a_bump_moves_the_place_the_carriers_and_the_examples(
    versioned: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert bump_version.main(["--dry-run"]) == 0
    assert "0.2.5 -> 0.2.6" in capsys.readouterr().out
    assert bump_version.current() == "0.2.5", "a dry run writes nothing"

    assert bump_version.main([]) == 0
    assert bump_version.current() == "0.2.6"
    cargo = (versioned / "src-tauri" / "Cargo.toml").read_text()
    assert 'version = "0.2.6"' in cargo
    bundle = json.loads((versioned / "src-tauri" / "tauri.conf.json").read_text())
    assert bundle["version"] == "0.2.6", "the bundle carries the number too"
    lock = (versioned / "src-tauri" / "Cargo.lock").read_text()
    assert 'name = "crystal-lattice-manage"\nversion = "0.2.6"' in lock
    assert 'name = "something-else"\nversion = "0.2.5"' in lock, "the other crate stays"
    examples = bump_version.EXAMPLES.read_text()
    assert "crystal-lattice-manage-v0.2.6-macos-universal.dmg" in examples
    assert (
        "crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe" in examples
    ), "the tool's files keep their own version"
    assert '  "version": "0.2.6",\n' in examples, "the metadata's version follows"
    assert '  "cli_version": "0.2.5",\n' in examples, "the tool's version does not"

    assert bump_version.main(["--version", "0.3.0"]) == 0
    assert bump_version.current() == "0.3.0"
    with pytest.raises(SystemExit, match="0.3.0 already"):
        bump_version.main(["--version", "0.3.0"])
    with pytest.raises(SystemExit, match="not of the form X.Y.Z"):
        bump_version.main(["--version", "not-a-version"])


def test_carriers_that_disagree_stop_the_bump_before_anything_changes(
    versioned: Path,
) -> None:
    (versioned / "src-tauri" / "Cargo.toml").write_text(
        CARGO_TOML.replace("0.2.5", "0.2.4")
    )
    with pytest.raises(SystemExit, match=r"Cargo.toml says \['0.2.4'\]"):
        bump_version.main([])
    assert bump_version.current() == "0.2.5", "the place did not move"

    (versioned / "src-tauri" / "Cargo.toml").write_text(CARGO_TOML)
    (versioned / "src-tauri" / "tauri.conf.json").write_text(
        '{\n  "version": "0.2.7",\n  "identifier": "dev.crystallattice.manage"\n}\n'
    )
    with pytest.raises(SystemExit, match=r"tauri.conf.json says \['0.2.7'\]"):
        bump_version.main([])
    assert bump_version.current() == "0.2.5"


# ---------------------------------------------------------------------------
# Signing and notarization of the macOS bundle (the user's decision of
# 2026-12-28: both macOS applications notarize, with one key)
# ---------------------------------------------------------------------------


def signing_env(tmp_path: Path, **overrides: str) -> dict[str, str]:
    key = tmp_path / "AuthKey_TESTKEYID.p8"
    key.write_bytes(b"-----BEGIN PRIVATE KEY-----\n")
    environ = {
        "CRYSTAL_APPLE_KEY_ID": "TESTKEYID",
        "CRYSTAL_APPLE_ISSUER_ID": "00000000-0000-0000-0000-000000000000",
        "CRYSTAL_APPLE_KEY_PATH": str(key),
    }
    environ.update(overrides)
    return {name: value for name, value in environ.items() if value != ""}


def test_without_the_release_key_the_macos_bundle_is_unsigned() -> None:
    assert build.signing_environment(build.TARGETS["macos"], {}) == {}


def test_the_release_key_is_mapped_to_what_tauri_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(code_signing, "developer_id_identity", lambda: "A" * 40)
    env = build.signing_environment(build.TARGETS["macos"], signing_env(tmp_path))
    assert env == {
        "APPLE_API_KEY": "TESTKEYID",
        "APPLE_API_ISSUER": "00000000-0000-0000-0000-000000000000",
        "APPLE_API_KEY_PATH": str(tmp_path / "AuthKey_TESTKEYID.p8"),
        "APPLE_SIGNING_IDENTITY": "A" * 40,
    }
    # An identity that is named is kept; the keychain is not asked.
    named = build.signing_environment(
        build.TARGETS["macos"], signing_env(tmp_path, APPLE_SIGNING_IDENTITY="Named")
    )
    assert named["APPLE_SIGNING_IDENTITY"] == "Named"


def test_a_half_named_key_or_a_missing_key_file_stops_the_build(
    tmp_path: Path,
) -> None:
    with pytest.raises(build.BuildError, match="missing: CRYSTAL_APPLE_ISSUER_ID"):
        build.signing_environment(
            build.TARGETS["macos"], signing_env(tmp_path, CRYSTAL_APPLE_ISSUER_ID="")
        )
    with pytest.raises(build.BuildError, match="names no file"):
        build.signing_environment(
            build.TARGETS["macos"],
            signing_env(tmp_path, CRYSTAL_APPLE_KEY_PATH="/nowhere.p8"),
        )


def test_without_a_developer_id_identity_the_build_says_how_to_give_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(code_signing, "developer_id_identity", lambda: None)
    with pytest.raises(build.BuildError, match="APPLE_SIGNING_IDENTITY"):
        build.signing_environment(build.TARGETS["macos"], signing_env(tmp_path))


def test_only_the_macos_bundle_signs(tmp_path: Path) -> None:
    for name in ("windows-arm64", "linux-arm64"):
        assert (
            build.signing_environment(build.TARGETS[name], signing_env(tmp_path)) == {}
        )


def test_the_macos_release_is_finished_after_the_bundler(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bundler notarizes the application it signed but staples nothing
    and does not notarize the disk image (found on 2026-12-28: Gatekeeper
    still said "Unnotarized Developer ID" after an accepted submission).
    The build staples the application, makes the image from it, signs,
    notarizes and staples the image."""

    target = build.TARGETS["macos"]
    bundle = tmp_path / "bundle"
    application = bundle / "macos" / "Crystal Lattice Manage.app"
    application.mkdir(parents=True)
    image = bundle / "dmg" / "Crystal Lattice Manage_0.2.6_universal.dmg"
    calls: list[str] = []

    def fake_disk_image_of(app: Path, name: str) -> Path:
        calls.append(f"image {app.name} -> {name}")
        image.parent.mkdir(parents=True, exist_ok=True)
        image.write_bytes(b"image")
        return image

    monkeypatch.setattr(build, "bundle_directory", lambda target: bundle)
    monkeypatch.setattr(
        build,
        "is_stapled",
        lambda path, **kw: calls.append(f"check {path.name}") or False,
    )
    monkeypatch.setattr(
        build, "staple", lambda path, **kw: calls.append(f"staple {path.name}")
    )
    monkeypatch.setattr(build, "disk_image_of", fake_disk_image_of)
    monkeypatch.setattr(
        build,
        "sign",
        lambda path, identity, **kw: calls.append(
            f"sign {path.name} with {identity} ({kw})"
        ),
    )
    monkeypatch.setattr(
        build,
        "notarize",
        lambda path, key, **kw: calls.append(
            f"notarize {path.name} with {key['key_id']}"
        ),
    )

    made = build.finish_macos_release(
        target,
        "0.2.6",
        identity="A" * 40,
        key={"key_id": "K", "issuer_id": "I", "key_path": "/k.p8"},
    )
    assert made == image
    assert calls == [
        "check Crystal Lattice Manage.app",
        "staple Crystal Lattice Manage.app",
        "image Crystal Lattice Manage.app -> Crystal Lattice Manage_0.2.6_universal.dmg",
        "sign Crystal Lattice Manage_0.2.6_universal.dmg with "
        + "A" * 40
        + " ({'executable': False})",
        "notarize Crystal Lattice Manage_0.2.6_universal.dmg with K",
        "staple Crystal Lattice Manage_0.2.6_universal.dmg",
    ]


def test_a_refusal_by_apple_stops_the_macos_build_naming_the_issues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = build.TARGETS["macos"]
    bundle = tmp_path / "bundle"
    (bundle / "macos" / "Crystal Lattice Manage.app").mkdir(parents=True)
    monkeypatch.setattr(build, "bundle_directory", lambda target: bundle)
    monkeypatch.setattr(build, "is_stapled", lambda path, **kw: True)

    def refused(path: Path, name: str) -> Path:
        raise code_signing.SigningError(
            "Apple did not notarize x.dmg: Invalid — The binary is not signed.: …/libtcl.dylib"
        )

    monkeypatch.setattr(build, "disk_image_of", refused)
    with pytest.raises(build.BuildError, match="Invalid — The binary is not signed."):
        build.finish_macos_release(target, "0.2.6", identity="A" * 40, key={})


def test_the_disk_image_is_made_from_the_application_without_finder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    application = tmp_path / "bundle" / "macos" / "Crystal Lattice Manage.app"
    (application / "Contents").mkdir(parents=True)
    (application / "Contents" / "Info.plist").write_text("plist")
    made: list[list[str]] = []

    def fake_run(
        argv: list[str], *, cwd: Path, env: dict[str, str] | None = None
    ) -> str:
        # The build's own signature: a call that leaves out what it requires
        # fails here first (2026-12-28: `cwd` was missing in the real build).
        assert cwd == build.PACKAGE
        made.append(list(argv))
        # What hdiutil is given: a folder with the application and the link.
        staging = Path(argv[argv.index("-srcfolder") + 1])
        made.append([str(p) for p in staging.iterdir()])
        # What hdiutil would leave: the image where it was told to.
        Path(argv[-1]).write_bytes(b"image")
        return ""

    monkeypatch.setattr(build, "run", fake_run)
    image = build.disk_image_of(
        application, "Crystal Lattice Manage_0.2.6_universal.dmg"
    )
    assert (
        image
        == tmp_path / "bundle" / "dmg" / "Crystal Lattice Manage_0.2.6_universal.dmg"
    )
    assert image.read_bytes() == b"image"
    command, held = made
    assert command[:3] == ["hdiutil", "create", "-quiet"]
    assert sorted(Path(name).name for name in held) == [
        "Applications",
        "Crystal Lattice Manage.app",
    ]
    for flag, value in (
        ("-volname", build.PRODUCT),
        ("-format", "UDZO"),
        ("-ov", None),
    ):
        if value is None:
            assert flag in command
        else:
            assert command[command.index(flag) + 1] == value
    staging = Path(command[command.index("-srcfolder") + 1])
    assert not staging.exists(), "the staging folder is removed"


def test_gatekeeper_is_asked_about_an_image_as_something_to_open(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Asked about a disk image as about a program (`--type execute`),
    Gatekeeper rejects every image, signed or not; a notarized and stapled
    image was reported "not notarized" beside its own "stapled" note
    (2026-12-28). An image is assessed as something to open."""

    asked: list[list[str]] = []

    def answering(argv: list[str], **kwargs: object) -> object:
        asked.append(list(argv))
        if argv[0] == "codesign" and "-dv" in argv:
            return type(
                "Shown",
                (),
                {
                    "stderr": "Authority=Developer ID Application: X\nTimestamp=t\n",
                    "returncode": 0,
                },
            )()
        return type("Done", (), {"stderr": "", "stdout": "", "returncode": 0})()

    monkeypatch.setattr(build.subprocess, "run", answering)
    image = build.macos_signature(Path("/ nowhere /X.dmg".replace(" ", "")))
    app = build.macos_signature(Path("/nowhere/X.app"))
    assert image == "signed by Developer ID Application: X; Gatekeeper accepts it"
    assert app == "signed by Developer ID Application: X; Gatekeeper accepts it"
    (image_ask,) = [
        argv for argv in asked if argv[0] == "spctl" and argv[-1].endswith(".dmg")
    ]
    (app_ask,) = [
        argv for argv in asked if argv[0] == "spctl" and argv[-1].endswith(".app")
    ]
    assert image_ask[1:7] == [
        "--assess",
        "-t",
        "open",
        "--context",
        "context:primary-signature",
        "-v",
    ]
    assert app_ask[1:5] == ["--assess", "--type", "execute", "-v"]
