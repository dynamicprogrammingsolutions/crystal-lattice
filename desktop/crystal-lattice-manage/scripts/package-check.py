#!/usr/bin/env python3
"""Check built packages of Crystal Lattice Manage on a real system.

    python desktop/crystal-lattice-manage/scripts/package-check.py windows \\
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/windows-arm64/app-with-cli \\
        --cli-directory desktop/crystal-lattice-manage/build/release/0.2.4/windows-arm64/cli \\
        --host <ip> --user "<Windows user>"
    python desktop/crystal-lattice-manage/scripts/package-check.py linux \\
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/linux-arm64/app-with-cli
    python desktop/crystal-lattice-manage/scripts/package-check.py linux \\
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/linux-amd64/app-with-cli \\
        --host <host> --user <user>
    python desktop/crystal-lattice-manage/scripts/package-check.py macos \\
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/macos/app-with-cli

Each check uses the real installers on its system: `package-checks/windows.ps1`
on the Windows machine (reached over SSH, as the service tests are, with the
artifacts sent beside it), `package-checks/linux.sh` in a container of the
build image or, when a machine is named, on a Linux machine reached over SSH
(a cloud machine, which has no container to build in), and
`package-checks/macos.sh` on this Mac, in a home of its own.

A machine is named by `--host` and `--user` (with `--port`, `--key`, and
`--workspace`), or by the environment of its system:
`CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`, or the same with `LINUX`.
`--in-container` checks a Linux package in the local container even when a
Linux machine is named.

What needs clicks in the window (the first run) is the acceptance walkthrough,
not this check. The exit code is the number of failures, cut off at 100.
"""

from __future__ import annotations

import argparse
import base64
import os
import subprocess
import sys
import tarfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
REPOSITORY = PACKAGE.parents[1]
CHECKS = PACKAGE / "scripts" / "package-checks"
sys.path.insert(0, str(PACKAGE / "scripts"))
import build  # noqa: E402 - the sibling script: its image and its SSH command

TARGET_OF = {
    "windows-arm64": "arm64",
    "windows-amd64": "amd64",
    "linux-arm64": "arm64",
    "linux-amd64": "amd64",
}


def machine(args: argparse.Namespace) -> build.Machine:
    """The machine named by the options, or by the environment of its system."""
    prefix = f"CRYSTAL_LATTICE_{args.system.upper()}_BUILD_"
    options = {
        name: getattr(args, name) or os.environ.get(prefix + name.upper())
        for name in ("host", "user", "port", "key", "workspace")
    }
    known_hosts = args.known_hosts or os.environ.get(
        "CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS"
    )
    if not (options["host"] and options["user"]):
        raise SystemExit(
            f"--host and --user name the {args.system.capitalize()} machine "
            f"(or {prefix}HOST and _USER)"
        )
    port = options["port"]
    return build.Machine(
        user=options["user"],
        host=options["host"],
        port=int(port) if port else None,
        key=options["key"],
        workspace=options["workspace"] or build.default_workspace(args.system),
        known_hosts=known_hosts,
    )


def powershell(script: str) -> list[str]:
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    return [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-EncodedCommand",
        encoded,
    ]


def send(
    ssh: list[str], directories: list[tuple[Path, str]], target: build.Machine
) -> None:
    """Stream directories to the machine under its workspace. Each
    destination is cleared first: a file left by an earlier check must never
    be the one checked."""
    if target.workspace.startswith("$"):
        cleared = "; ".join(
            f'rm -rf "{target.workspace}/{name}"' for _, name in directories
        )
        make_directory = f'{cleared}; mkdir -p "{target.workspace}"'
    else:
        cleared = " & ".join(
            f'if exist "{target.workspace}\\{name}" rmdir /s /q "{target.workspace}\\{name}"'
            for _, name in directories
        )
        make_directory = (
            f'{cleared} & if not exist "{target.workspace}" mkdir "{target.workspace}"'
        )
    subprocess.run([*ssh, make_directory], capture_output=True)
    with subprocess.Popen(
        [*ssh, f'tar -xf - -C "{target.workspace}"'], stdin=subprocess.PIPE
    ) as sending:
        stream = sending.stdin
        assert stream is not None
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for directory, name in directories:
                tar.add(directory, arcname=name)
        stream.close()
        if sending.wait() != 0:
            raise SystemExit("The artifacts could not be sent to the machine")


def installer_in(directory: Path) -> str:
    installers = sorted(directory.glob("*-setup.exe"))
    if len(installers) != 1:
        raise SystemExit(
            f"Expected one installer in {directory}, found {[p.name for p in installers]}"
        )
    return installers[0].name


def check_windows(args: argparse.Namespace) -> int:
    directory = Path(args.directory).resolve()
    target = machine(args)
    workspace = target.workspace
    parts = [(CHECKS, "check", None)]
    remote = [
        f'"{workspace}\\check\\windows.ps1"',
        f'-Directory "{workspace}\\app"',
        f"-Form {args.form}",
    ]
    parts.append((directory, "app", None))
    for option, name, parameter in (
        ("upgrade_directory", "upgrade", "-UpgradeInstaller"),
        ("cli_directory", "cli", "-CliInstaller"),
        ("cli_upgrade_directory", "cli-upgrade", "-CliUpgradeInstaller"),
    ):
        given = getattr(args, option)
        if given:
            older = Path(given).resolve()
            parts.append((older, name, None))
            remote.append(f'{parameter} "{workspace}\\{name}\\{installer_in(older)}"')
    ssh = build.ssh_command(target)
    print(f"== sending the packages to {target.user}@{target.host}", flush=True)
    send(ssh, [(path, name) for path, name, _ in parts], target)
    script = "& " + " ".join(remote) + "; exit $LASTEXITCODE"
    print(
        f"== checking on the Windows machine {target.host} (several minutes)",
        flush=True,
    )
    result = subprocess.run([*ssh, *powershell(script)])
    return result.returncode


def check_linux(args: argparse.Namespace) -> int:
    directory = Path(args.directory).resolve()
    prefix = "CRYSTAL_LATTICE_LINUX_BUILD_"
    named = (args.host or os.environ.get(prefix + "HOST")) and (
        args.user or os.environ.get(prefix + "USER")
    )
    if named and not args.in_container:
        return check_linux_on_machine(args, directory)
    return check_linux_in_container(directory)


def check_linux_in_container(directory: Path) -> int:
    target = next((name for name in TARGET_OF if name in directory.parts), None)
    if target is None:
        raise SystemExit(f"The directory name does not say its target: {directory}")
    arch = TARGET_OF[target]
    tag = build.ensure_image(arch, f"linux/{arch}")
    command = [
        "docker",
        "run",
        "--rm",
        "--platform",
        f"linux/{arch}",
        "-v",
        f"{REPOSITORY}:/src",
        "-v",
        f"{directory}:/package:ro",
        "-w",
        "/src",
        tag,
        "sh",
        "/src/desktop/crystal-lattice-manage/scripts/package-checks/linux.sh",
        "/package",
    ]
    print(f"== checking in a Linux {arch} container", flush=True)
    return subprocess.run(command).returncode


def check_linux_on_machine(args: argparse.Namespace, directory: Path) -> int:
    """The check on a Linux machine, as root: the packages it installs are the system's."""
    target = machine(args)
    ssh = build.ssh_command(target)
    print(f"== sending the packages to {target.user}@{target.host}", flush=True)
    send(ssh, [(CHECKS, "check"), (directory, "app")], target)
    script = (
        f'cd "{target.workspace}" && '
        'if [ "$(id -u)" = 0 ]; then sh check/linux.sh app; '
        "else sudo sh check/linux.sh app; fi"
    )
    print(
        f"== checking on the Linux machine {target.host} (several minutes)", flush=True
    )
    return subprocess.run([*ssh, script]).returncode


def check_macos(args: argparse.Namespace) -> int:
    directory = Path(args.directory).resolve()
    print(
        "== checking on this Mac, in a home of its own (a window may show for some seconds)",
        flush=True,
    )
    return subprocess.run(["sh", str(CHECKS / "macos.sh"), str(directory)]).returncode


def make_parser() -> argparse.ArgumentParser:
    """The options of the command, as the command reads them."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="system", required=True)
    for system in ("windows", "linux", "macos"):
        check = commands.add_parser(system)
        check.add_argument(
            "--directory", required=True, help="one release directory with a manifest"
        )
        if system == "macos":
            continue
        prefix = f"CRYSTAL_LATTICE_{system.upper()}_BUILD_"
        check.add_argument("--host", default=os.environ.get(prefix + "HOST"))
        check.add_argument("--user", default=os.environ.get(prefix + "USER"))
        check.add_argument("--port", default=os.environ.get(prefix + "PORT"))
        check.add_argument("--key", default=os.environ.get(prefix + "KEY"))
        check.add_argument("--workspace", default=os.environ.get(prefix + "WORKSPACE"))
        check.add_argument(
            "--known-hosts",
            help="a file with the machine's host keys, for a machine whose keys are new each time",
        )
        if system == "linux":
            check.add_argument(
                "--in-container",
                action="store_true",
                help="check in the local container even when a Linux machine is named",
            )
            continue
        check.add_argument("--form", default="app", choices=["app", "app-with-cli"])
        check.add_argument(
            "--upgrade-directory", help="an older build, to install over"
        )
        check.add_argument(
            "--cli-directory", help="the tool's installer, to install the tool too"
        )
        check.add_argument(
            "--cli-upgrade-directory",
            help="another tool installer, to install over the kept version",
        )
    return parser


def main() -> int:
    args = make_parser().parse_args()
    return {"windows": check_windows, "linux": check_linux, "macos": check_macos}[
        args.system
    ](args)


if __name__ == "__main__":
    sys.exit(main())
