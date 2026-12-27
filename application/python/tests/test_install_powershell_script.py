from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
INSTALL_SCRIPT = ROOT / "application" / "python" / "scripts" / "install.ps1"


def test_powershell_installer_is_native_and_supports_both_windows_architectures() -> (
    None
):
    script = INSTALL_SCRIPT.read_text(encoding="utf-8")

    assert '"windows-amd64"' in script
    assert '"windows-arm64"' in script
    assert "System.Net.WebClient" in script
    # The archive is extracted entry by entry through .NET, by the long form
    # of each path. Nothing else is needed, and nothing is downloaded to get
    # it. (Windows' own tar is faster, but leaves out the files whose path is
    # too long for the machine and reports success: 9,385 of 28,583 on a
    # default Windows with a long account name, 2026-12-23.)
    assert (
        "[IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true)"
        in script
    )
    assert '"\\\\?\\$extractDirectory"' in script
    assert "Expand-Archive" not in script
    assert "& tar.exe" not in script
    assert "Scripts\\crystal-lattice.cmd" in script
    assert "bash" not in script.lower()
    assert "python -m" not in script.lower()


def test_powershell_installer_supports_public_and_deterministic_inputs() -> None:
    script = INSTALL_SCRIPT.read_text(encoding="utf-8")

    for name in (
        "CRYSTAL_LATTICE_DOWNLOAD_BASE_URL",
        "CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE",
        "DOWNLOAD_BASE_URL",
        "INSTALL_ROOT",
        "BIN_DIR",
        "COMMAND_NAME",
        "VERSION",
    ):
        assert f"$env:{name}" in script
    assert "latest.txt" in script
    assert "$DefaultDownloadBaseUrl" in script


def test_powershell_installer_uses_no_admin_user_path_fallback() -> None:
    script = INSTALL_SCRIPT.read_text(encoding="utf-8")

    assert 'Join-Path $localAppData "Programs\\Crystal Lattice\\bin"' in script
    assert '[Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")' in (
        script
    )
    assert 'SetEnvironmentVariable("Path", $newUserPath, "Machine")' not in script
    assert "RunAs" not in script
    assert "PowerShell profile" not in script


def test_powershell_installer_reports_all_progress_phases() -> None:
    script = INSTALL_SCRIPT.read_text(encoding="utf-8")

    assert "$LogStepTotal = 5" in script
    assert (
        sum(
            line.strip().startswith("Write-InstallStep ")
            for line in script.splitlines()
        )
        == 5
    )
    for phase in (
        "Checking installer prerequisites and command location",
        "Resolving the target platform and release",
        "Acquiring the bundled-Python archive",
        "Installing the runtime and command",
        "Verifying the installed command",
    ):
        assert phase in script


def test_powershell_installer_handles_long_paths_and_refuses_a_nested_install() -> None:
    """A Python runtime reaches paths past MAX_PATH under a long user name.

    Found on a Windows ARM64 machine with a 17-character user name (2026-12-22):
    the .NET zip extraction failed there, and a reinstall over an existing
    version moved the new version *inside* the old one, silently, because the
    removal of the old one had failed silently first.
    """

    script = INSTALL_SCRIPT.read_text(encoding="utf-8")

    # Extracted beside the versions, entry by entry by the long form of each
    # path, and counted: a file that could not be written is an error, not a
    # runtime that is quietly missing parts.
    assert 'Join-Path $InstallRoot (".extract-"' in script
    assert "could not be extracted completely" in script
    assert "$written -ne $expected" in script
    # Removed with the long-path prefix, then by robocopy, which ships with
    # Windows and has no limit on the length of a path; what still stands is
    # an error.
    assert '[IO.Directory]::Delete("\\\\?\\$Path", $true)' in script
    assert "& robocopy.exe $empty $Path /MIR" in script
    assert "a previous installation could not be removed" in script
    assert "the previous installation is still in place" in script
