#!/usr/bin/env python3
"""Check built packages of Crystal Lattice Manage on a real system.

    python desktop/crystal-lattice-manage/scripts/package-check.py windows \
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/windows-arm64/app-with-cli \
        --cli-directory desktop/crystal-lattice-manage/build/release/0.2.4/windows-arm64/cli \
        --host <ip> --user "<Windows user>"
    python desktop/crystal-lattice-manage/scripts/package-check.py linux \
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/linux-arm64/app-with-cli
    python desktop/crystal-lattice-manage/scripts/package-check.py macos \
        --directory desktop/crystal-lattice-manage/build/release/0.0.0/macos/app-with-cli

Each check uses the real installers on its system: `package-checks/windows.ps1`
on the Windows machine (reached over SSH, as the service tests are, with the
artifacts sent beside it), `package-checks/linux.sh` in a container of the
build image, and `package-checks/macos.sh` on this Mac, in a home of its own.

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
IMAGE = "crystal-lattice-manage-build"
TARGET_OF = {
    "windows-arm64": "arm64",
    "windows-amd64": "amd64",
    "linux-arm64": "arm64",
    "linux-amd64": "amd64",
}


def ssh_command(args: argparse.Namespace) -> list[str]:
    command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
    if args.port:
        command += ["-p", str(args.port)]
    if args.key:
        command += ["-i", str(Path(args.key).expanduser())]
    return command + [f"{args.user}@{args.host}"]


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


def send(ssh: list[str], directories: list[tuple[Path, str]], workspace: str) -> None:
    """Stream directories to the Windows machine under `workspace`."""
    subprocess.run(
        [*ssh, f'if not exist "{workspace}" mkdir "{workspace}"'], capture_output=True
    )
    with subprocess.Popen(
        [*ssh, f'tar -xf - -C "{workspace}"'], stdin=subprocess.PIPE
    ) as sending:
        stream = sending.stdin
        assert stream is not None
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for directory, name in directories:
                tar.add(directory, arcname=name)
        stream.close()
        if sending.wait() != 0:
            raise SystemExit("The artifacts could not be sent to the Windows machine")


def check_windows(args: argparse.Namespace) -> int:
    directory = Path(args.directory).resolve()
    parts = [(CHECKS, "check")]
    remote = [
        f'"{args.workspace}\\check\\windows.ps1"',
        f'-Directory "{args.workspace}\\app"',
        f"-Form {args.form}",
    ]
    parts.append((directory, "app"))
    if args.upgrade_directory:
        parts.append((Path(args.upgrade_directory).resolve(), "upgrade"))
        remote.append(
            f'-UpgradeInstaller "{args.workspace}\\upgrade\\{installer_in(Path(args.upgrade_directory))}"'
        )
    if args.cli_directory:
        cli = Path(args.cli_directory).resolve()
        parts.append((cli, "cli"))
        remote.append(f'-CliInstaller "{args.workspace}\\cli\\{installer_in(cli)}"')
    if args.cli_upgrade_directory:
        parts.append((Path(args.cli_upgrade_directory).resolve(), "cli-upgrade"))
        remote.append(
            f'-CliUpgradeInstaller "{args.workspace}\\cli-upgrade\\{installer_in(Path(args.cli_upgrade_directory))}"'
        )
    ssh = ssh_command(args)
    print(f"== sending the packages to {args.user}@{args.host}", flush=True)
    send(ssh, parts, args.workspace)
    script = "& " + " ".join(remote) + "; exit $LASTEXITCODE"
    print("== checking on the Windows machine (several minutes)", flush=True)
    result = subprocess.run([*ssh, *powershell(script)])
    return result.returncode


def installer_in(directory: Path) -> str:
    installers = sorted(directory.glob("*-setup.exe"))
    if len(installers) != 1:
        raise SystemExit(
            f"Expected one installer in {directory}, found {[p.name for p in installers]}"
        )
    return installers[0].name


def check_linux(args: argparse.Namespace) -> int:
    directory = Path(args.directory).resolve()
    target = next((name for name in TARGET_OF if name in directory.parts), None)
    if target is None:
        raise SystemExit(f"The directory name does not say its target: {directory}")
    arch = TARGET_OF[target]
    sys.path.insert(0, str(PACKAGE / "scripts"))
    import build  # the sibling script: its image is the build's

    tag = build.ensure_image(arch, f"linux/{arch}")
    volumes = ["-v", f"{REPOSITORY}:/src", "-v", f"{directory}:/package:ro"]
    command = [
        "docker",
        "run",
        "--rm",
        "--platform",
        f"linux/{arch}",
        *volumes,
        "-w",
        "/src",
        tag,
        "sh",
        "/src/desktop/crystal-lattice-manage/scripts/package-checks/linux.sh",
        "/package",
    ]
    print(f"== checking in a Linux {arch} container", flush=True)
    return subprocess.run(command).returncode


def check_macos(args: argparse.Namespace) -> int:
    directory = Path(args.directory).resolve()
    print(
        "== checking on this Mac, in a home of its own (a window may show for some seconds)",
        flush=True,
    )
    return subprocess.run(["sh", str(CHECKS / "macos.sh"), str(directory)]).returncode


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="system", required=True)
    for system in ("windows", "linux", "macos"):
        check = commands.add_parser(system)
        check.add_argument(
            "--directory", required=True, help="one release directory with a manifest"
        )
        if system == "windows":
            check.add_argument("--form", default="app", choices=["app", "app-with-cli"])
            check.add_argument(
                "--host", default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST")
            )
            check.add_argument(
                "--user", default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_USER")
            )
            check.add_argument("--port", default=None)
            check.add_argument("--key", default=None)
            check.add_argument(
                "--workspace",
                default=os.environ.get(
                    "CRYSTAL_LATTICE_WINDOWS_BUILD_WORKSPACE",
                    r"C:\crystal-lattice-build",
                ),
            )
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
    args = parser.parse_args()
    if args.system == "windows" and not (args.host and args.user):
        parser.error(
            "--host and --user name the Windows machine (or CRYSTAL_LATTICE_WINDOWS_BUILD_HOST and _USER)"
        )
    return {"windows": check_windows, "linux": check_linux, "macos": check_macos}[
        args.system
    ](args)


if __name__ == "__main__":
    sys.exit(main())
