"""The Windows installer of the command-line tool
(`application/python/scripts/windows_installer.py`): the archive and
`install.ps1` as one `setup.exe`, compiled with NSIS on the Windows host
that built the archive, as part of the tool's build. Both the one-line
PowerShell installer and the setup.exe are offered, and both made when the
tool is released (the user, 2026-12-29; until then the management
application's build made the installer, by hand, and no release built it).
"""

from __future__ import annotations

import json
import os
import struct
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "application" / "python" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import release_base  # type: ignore[import-not-found]  # noqa: E402
import windows_installer  # type: ignore[import-not-found]  # noqa: E402

TARGETS = release_base.TARGETS


def program(machine: int) -> bytes:
    """A Windows program's first bytes: MZ, and the PE signature with its
    machine type."""

    header = bytearray(0x80)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 0x3C, 0x40)
    header[0x40:0x44] = b"PE\0\0"
    struct.pack_into("<H", header, 0x44, machine)
    return bytes(header)


class Compiler(NamedTuple):
    calls: Path
    outcome: Path

    def asked(self) -> list[list[str]]:
        if not self.calls.exists():
            return []
        return [json.loads(line) for line in self.calls.read_text().splitlines()]


@pytest.fixture
def makensis(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Compiler:
    """A stand-in for the NSIS compiler on the PATH: it writes a program to
    ``-DOUTPUT=…`` and keeps its arguments. It fails, writes no program, or
    writes no program when its outcome file says so."""

    outcome = tmp_path / "outcome"
    compiler = tmp_path / "bin" / "makensis"
    compiler.parent.mkdir(parents=True)
    compiler.write_text(
        f"#!{sys.executable}\n"
        "import os, sys\n"
        "from pathlib import Path\n"
        "with open(os.environ['MAKENSIS_CALLS'], 'a') as log:\n"
        "    log.write(__import__('json').dumps(sys.argv[1:]) + '\\n')\n"
        "outcome = Path(os.environ['MAKENSIS_OUTCOME'])\n"
        "mode = outcome.read_text() if outcome.exists() else ''\n"
        "if mode == 'fail':\n"
        "    print('Output: \"install.ps1\" -> no such file'); sys.exit(1)\n"
        "defines = dict(a[2:].split('=', 1) for a in sys.argv[1:] if a.startswith('-D'))\n"
        "if mode != 'nothing':\n"
        "    body = b'not a program' if mode == 'garbage' else bytes.fromhex(os.environ['PROGRAM'])\n"
        "    Path(defines['OUTPUT']).write_bytes(body)\n"
    )
    os.chmod(compiler, 0o755)
    monkeypatch.setenv(
        "PATH", f"{compiler.parent}{os.pathsep}{os.environ.get('PATH', '')}"
    )
    monkeypatch.setenv("MAKENSIS_CALLS", str(tmp_path / "calls.jsonl"))
    monkeypatch.setenv("MAKENSIS_OUTCOME", str(outcome))
    monkeypatch.setenv("PROGRAM", program(0x014C).hex())
    return Compiler(calls=tmp_path / "calls.jsonl", outcome=outcome)


def archive_of(target: str, output: Path, version: str = "0.2.8") -> Path:
    output.mkdir(parents=True, exist_ok=True)
    archive = output / (
        f"crystal-lattice-python-runtime-v{version}-{target}{TARGETS[target].suffix}"
    )
    archive.write_bytes(b"the released archive")
    return archive


def test_the_installer_is_named_as_the_first_ones_were() -> None:
    """0.2.5's installers said x64 for the amd64 target; a link that named
    one still names one."""

    assert windows_installer.installer_name("0.2.8", TARGETS["windows-amd64"]) == (
        "crystal-lattice-cli-v0.2.8-windows-x64-setup.exe"
    )
    assert windows_installer.installer_name("0.2.8", TARGETS["windows-arm64"]) == (
        "crystal-lattice-cli-v0.2.8-windows-arm64-setup.exe"
    )


def test_a_windows_program_is_told_by_its_bytes(tmp_path: Path) -> None:
    thing = tmp_path / "x.exe"
    for machine, name in ((0x014C, "x86"), (0x8664, "x64"), (0xAA64, "arm64")):
        thing.write_bytes(program(machine))
        assert windows_installer.pe_architecture(thing) == name
    thing.write_bytes(b"PK\3\4 an archive")
    assert windows_installer.pe_architecture(thing) is None
    thing.write_bytes(program(0x014C)[:0x20])
    assert windows_installer.pe_architecture(thing) is None


def test_the_installer_is_compiled_from_the_archive_and_the_commit_s_own_sources(
    tmp_path: Path, makensis: Compiler
) -> None:
    """The compiler is given the archive beside the installer, and the
    installer script, the script installer, the uninstaller, the runner and
    the icon of the commit being built; the installed folder is named the
    way the installer script names it."""

    output = tmp_path / "out"
    archive = archive_of("windows-amd64", output)
    said: list[str] = []
    built = windows_installer.build_installer(
        archive,
        target=TARGETS["windows-amd64"],
        source=ROOT,
        output=output,
        log=said.append,
    )
    assert built == output / "crystal-lattice-cli-v0.2.8-windows-x64-setup.exe"
    assert built.read_bytes() == program(0x014C)
    (call,) = makensis.asked()
    assert call[0] == "-V2"
    defines = dict(a[2:].split("=", 1) for a in call if a.startswith("-D"))
    assert defines["VERSION"] == "0.2.8"
    assert defines["ARCH"] == "amd64"
    assert Path(defines["ARCHIVE"]) == archive
    assert defines["ARCHIVE_NAME"] == archive.name
    assert defines["STEM"] == archive.name.removesuffix(".zip")
    assert defines["FOLDER"] == "v0.2.8-windows-amd64"
    assert Path(defines["OUTPUT"]) == built
    for name in ("ICON", "INSTALL_PS1", "UNINSTALL_PS1", "RUNNER_PS1"):
        assert Path(defines[name]).is_file(), name
    assert defines["INSTALL_PS1"].endswith("application/python/scripts/install.ps1")
    assert "/windows-installer/uninstall-cli.ps1" in defines["UNINSTALL_PS1"]
    assert call[-1].endswith("/windows-installer/cli-installer.nsi")
    assert said[0] == "compiling the Windows installer of windows-amd64 with NSIS"
    assert said[1].startswith("the Windows installer: crystal-lattice-cli-v0.2.8")


def test_a_compiler_that_fails_writes_nothing_or_no_program_stops_the_build(
    tmp_path: Path, makensis: Compiler
) -> None:
    output = tmp_path / "out"
    archive = archive_of("windows-arm64", output)
    outcome = makensis.outcome
    for mode, words in (
        ("fail", "did not make the Windows installer"),
        ("nothing", "wrote no installer"),
        ("garbage", "is not a Windows program"),
    ):
        outcome.write_text(mode)
        with pytest.raises(release_base.ReleaseError, match=words):
            windows_installer.build_installer(
                archive, target=TARGETS["windows-arm64"], source=ROOT, output=output
            )
    outcome.unlink()
    # Then a good compile makes it.
    built = windows_installer.build_installer(
        archive, target=TARGETS["windows-arm64"], source=ROOT, output=output
    )
    assert built.name == "crystal-lattice-cli-v0.2.8-windows-arm64-setup.exe"


def test_without_the_compiler_the_build_says_what_to_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(windows_installer.shutil, "which", lambda name: None)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "nowhere"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "nowhere"))
    with pytest.raises(release_base.ReleaseError, match="choco install nsis"):
        windows_installer.find_makensis()


def test_the_compiler_is_found_where_the_machine_s_setup_puts_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The machine's setup (`setup-windows-build-vm.ps1`) and GitHub's
    runners have makensis under Program Files (x86); Tauri keeps a copy for
    the application's bundler; the PATH is asked first."""

    monkeypatch.setattr(windows_installer.shutil, "which", lambda name: None)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "nowhere"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "nowhere"))
    tauris = tmp_path / "nowhere" / "tauri" / "NSIS" / "makensis.exe"
    installed = tmp_path / "Program Files (x86)" / "NSIS" / "makensis.exe"
    installed.parent.mkdir(parents=True)
    installed.write_bytes(b"x")
    monkeypatch.setattr(windows_installer, "WINDOWS_INSTALLS", (str(installed),))
    assert windows_installer.find_makensis() == str(installed)
    tauris.parent.mkdir(parents=True)
    tauris.write_bytes(b"x")
    # `%LOCALAPPDATA%\tauri\NSIS\makensis.exe`: what the module asks of
    # the environment, answered with the copy Tauri keeps.
    monkeypatch.setattr(
        windows_installer,
        "os",
        SimpleNamespace(path=SimpleNamespace(expandvars=lambda text: str(tauris))),
    )
    assert windows_installer.find_makensis() == str(tauris)


def test_only_a_windows_target_gets_an_installer(tmp_path: Path) -> None:
    output = tmp_path / "out"
    archive = archive_of("darwin-arm64", output)
    with pytest.raises(release_base.ReleaseError, match="not a Windows target"):
        windows_installer.build_installer(
            archive, target=TARGETS["darwin-arm64"], source=ROOT, output=output
        )
