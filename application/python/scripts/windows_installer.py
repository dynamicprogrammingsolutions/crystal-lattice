#!/usr/bin/env python3
"""The Windows installer of the command-line tool: the released archive and
the script installer (``install.ps1``) in one ``setup.exe``, compiled with
NSIS on the Windows host that built the archive, as part of the tool's
build. One code path installs the tool, whether a user downloads a script
or runs this installer.

The installer is the tool's own (it was the management application's build
that made it until 2026-12-29: a form of that application's Windows
targets, published by hand, and no release built it after that application
moved to its release by commit).

    python windows_installer.py <archive.zip> --output <folder>

Writes ``crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe``
beside the archive's record, and prints its name.
"""

from __future__ import annotations

import argparse
import os
import shutil
import struct
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from release_base import ARCHIVE_PACKAGE, ReleaseError, Target, version_of

SCRIPTS = Path(__file__).resolve().parent
#: The installer's sources: the NSIS script, the uninstaller and the runner
#: it embeds, and its icon.
INSTALLER = SCRIPTS / "windows-installer"
#: How an architecture is written in a published name (as the first
#: installers were named, in 0.2.5).
IN_NAME = {"amd64": "x64", "arm64": "arm64"}
#: Where NSIS is installed for every user (the machine's setup, GitHub's
#: runners).
WINDOWS_INSTALLS = (
    r"C:\Program Files (x86)\NSIS\makensis.exe",
    r"C:\Program Files\NSIS\makensis.exe",
)
#: The machine type of a PE file, by the name it is known by. NSIS makes
#: an x86 program, which every Windows runs, ARM64 included; the archive
#: inside is the target's.
PE_MACHINE = {0x014C: "x86", 0x8664: "x64", 0xAA64: "arm64"}


def installer_name(version: str, target: Target) -> str:
    return f"crystal-lattice-cli-v{version}-windows-{IN_NAME[target.arch]}-setup.exe"


def find_makensis() -> str:
    """The NSIS compiler: on the PATH, where the bundler keeps its copy, or
    where it is installed for every user."""

    candidates = [
        shutil.which("makensis"),
        os.path.expandvars(r"%LOCALAPPDATA%\tauri\NSIS\makensis.exe"),
        str(Path.home() / "Library" / "Caches" / "tauri" / "NSIS" / "makensis"),
        *WINDOWS_INSTALLS,
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise ReleaseError(
        "makensis (NSIS) is not installed, and the Windows installer of the "
        "tool cannot be built: `choco install nsis` on Windows"
    )


def pe_architecture(path: Path) -> str | None:
    """The architecture a Windows program is made for, or None when the
    file is not one."""

    with path.open("rb") as handle:
        header = handle.read(4096)
    if len(header) < 0x40 or header[:2] != b"MZ":
        return None
    offset = struct.unpack_from("<I", header, 0x3C)[0]
    if offset + 6 > len(header) or header[offset : offset + 4] != b"PE\0\0":
        return None
    machine = struct.unpack_from("<H", header, offset + 4)[0]
    return PE_MACHINE.get(machine, "other")


def build_installer(
    archive: Path,
    *,
    target: Target,
    source: Path,
    output: Path,
    log: Callable[[str], None] = print,
) -> Path:
    """Compile the installer of ``archive`` (the tool's released archive for
    ``target``) with the commit's own installer sources under ``source``,
    into ``output``; the file is checked to be a program of the target's
    architecture. Returns its path."""

    if target.platform != "windows":
        raise ReleaseError(f"{target.name} is not a Windows target")
    version = version_of(archive)
    scripts = source / "application" / "python" / "scripts"
    installer_sources = scripts / "windows-installer"
    installer = output / installer_name(version, target)
    # Options with a dash (on macOS a slash is a path), and the defines
    # before the script, as makensis reads them.
    defines = {
        "VERSION": version,
        "ARCH": target.arch,
        "ARCHIVE": str(archive),
        "ARCHIVE_NAME": archive.name,
        "STEM": archive.name.removesuffix(".zip"),
        # The installed directory's name: the archive's without the
        # package's prefix, as the installer script names it.
        "FOLDER": archive.name.removesuffix(".zip")[len(ARCHIVE_PACKAGE) + 1 :],
        "ICON": str(installer_sources / "icon.ico"),
        "INSTALL_PS1": str(scripts / "install.ps1"),
        "UNINSTALL_PS1": str(installer_sources / "uninstall-cli.ps1"),
        "RUNNER_PS1": str(installer_sources / "run-script-with-log.ps1"),
        "OUTPUT": str(installer),
    }
    log(f"compiling the Windows installer of {target.name} with NSIS")
    compiled = subprocess.run(
        [
            find_makensis(),
            "-V2",
            *(f"-D{name}={value}" for name, value in defines.items()),
            str(installer_sources / "cli-installer.nsi"),
        ],
        cwd=source,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if compiled.returncode != 0:
        raise ReleaseError(
            "makensis did not make the Windows installer (exit code "
            f"{compiled.returncode}): {compiled.stdout.strip()[-600:]}"
        )
    if not installer.is_file():
        raise ReleaseError(f"makensis wrote no installer: {installer}")
    architecture = pe_architecture(installer)
    if architecture is None:
        raise ReleaseError(f"{installer.name} is not a Windows program")
    log(f"the Windows installer: {installer.name} ({installer.stat().st_size} bytes)")
    return installer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile the Windows installer of the command-line tool from its archive."
    )
    parser.add_argument("archive", type=Path)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        from release_base import TARGETS

        built = build_installer(
            arguments.archive.resolve(),
            target=TARGETS[arguments.target],
            source=SCRIPTS.parents[2],
            output=arguments.output.resolve(),
        )
    except ReleaseError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(built.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
