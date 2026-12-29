"""A version of the tool carries its build, `X.Y.Z-N` (RBC-128): the
grammar, the ordering (a later build is newer), and the names it makes."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "application" / "python" / "scripts"))

import release_base  # type: ignore[import-not-found]  # noqa: E402
import release_cli  # type: ignore[import-not-found]  # noqa: E402
import windows_installer  # type: ignore[import-not-found]  # noqa: E402


def test_a_version_is_parsed_with_its_build() -> None:
    assert release_base.parse_version("0.2.7") == (0, 2, 7, 1)
    assert release_base.parse_version("0.2.7-2") == (0, 2, 7, 2)
    assert release_base.build_number("0.2.7") == 1
    assert release_base.build_number("0.2.7-12") == 12
    assert release_base.base_version("0.2.7-12") == "0.2.7"
    assert release_base.version_text((0, 2, 7, 1)) == "0.2.7"
    assert release_base.version_text((0, 2, 7, 2)) == "0.2.7-2"
    for other in ("0.2", "v0.2.7", "0.2.7-", "0.2.7+2", "0.2.7-rc1", ""):
        with pytest.raises(release_base.ReleaseError, match="is not a version"):
            release_base.parse_version(other)


def test_a_later_build_of_a_version_is_newer() -> None:
    key = release_base.version_key
    assert key("0.2.7-2") > key("0.2.7")
    assert key("0.2.7-3") > key("0.2.7-2")
    assert key("0.2.8") > key("0.2.7-9")
    assert key("0.2.7") == key("0.2.7-1")
    # The build is not read as part of the patch: 0.2.7-2 is not 0.2.72.
    assert key("0.2.7-2") < key("0.2.8")


def test_the_tag_the_archives_and_the_installers_carry_the_build() -> None:
    version = "0.2.7-2"
    assert release_cli.tag_of(version) == "crystal-lattice-cli-v0.2.7-2"
    assert release_cli.expected_archives(version) == sorted(
        f"crystal-lattice-python-runtime-v0.2.7-2-{name}{target.suffix}"
        for name, target in release_base.TARGETS.items()
    )
    assert release_cli.expected_installers(version) == [
        "crystal-lattice-cli-v0.2.7-2-windows-arm64-setup.exe",
        "crystal-lattice-cli-v0.2.7-2-windows-x64-setup.exe",
    ]
    assert len(release_cli.expected_assets(version)) == 8
    # The archive's name tells its version again, with the build.
    archive = Path("crystal-lattice-python-runtime-v0.2.7-2-linux-amd64.tar.gz")
    assert release_base.version_of(archive) == "0.2.7-2"
    archive = Path("crystal-lattice-python-runtime-v0.2.7-windows-amd64.zip")
    assert release_base.version_of(archive) == "0.2.7"


def test_the_separator_is_one_constant() -> None:
    """``+`` troubled a URL — the download domain answered 403 for it
    (2026-12-29, run 52625233027) — and the constant is ``-``: the grammar,
    the text and the names follow it."""

    assert release_base.BUILD_SEPARATOR == "-"
    assert release_base.VERSION_RE.pattern.startswith(r"^(\d+)\.(\d+)\.(\d+)(?:-")
    assert (
        windows_installer.installer_name(
            "0.2.7-2", release_base.TARGETS["windows-amd64"]
        )
        == "crystal-lattice-cli-v0.2.7-2-windows-x64-setup.exe"
    )
