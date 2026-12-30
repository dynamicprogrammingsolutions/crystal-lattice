"""A release is declared as a version and a build and spelled per system
(RBC-132 to RBC-135): the pair is stored once, the file spelling is what
names carry (`X.Y.Z-N`, RBC-128), Python's and semver's follow, and the
released 0.2.7-2 keeps its published names."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "application" / "python" / "scripts"))

import release_base  # type: ignore[import-not-found]  # noqa: E402
import release_cli  # type: ignore[import-not-found]  # noqa: E402
import windows_installer  # type: ignore[import-not-found]  # noqa: E402

PYPROJECT = ROOT / "application" / "python" / "pyproject.toml"


def test_a_version_is_parsed_with_its_build() -> None:
    assert release_base.parse_version("0.2.7") == (0, 2, 7, 1)
    assert release_base.parse_version("0.2.7-2") == (0, 2, 7, 2)
    assert release_base.build_number("0.2.7") == 1
    assert release_base.build_number("0.2.7-12") == 12
    assert release_base.base_version("0.2.7-12") == "0.2.7"
    assert release_base.file_version((0, 2, 7, 1)) == "0.2.7"
    assert release_base.file_version((0, 2, 7, 2)) == "0.2.7-2"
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


def test_each_system_reads_its_own_spelling_of_the_declared_release() -> None:
    """RBC-133: files `X.Y.Z-N`, Python `X.Y.Z.postN`, semver `X.Y.Z+N`; a
    first build carries no number anywhere."""

    spellings = (
        release_base.file_version,
        release_base.python_version,
        release_base.semver_version,
    )
    assert [spell((0, 2, 7, 1)) for spell in spellings] == ["0.2.7", "0.2.7", "0.2.7"]
    assert [spell((0, 2, 7, 2)) for spell in spellings] == [
        "0.2.7-2",
        "0.2.7.post2",
        "0.2.7+2",
    ]
    assert [spell((1, 0, 0, 12)) for spell in spellings] == [
        "1.0.0-12",
        "1.0.0.post12",
        "1.0.0+12",
    ]


def test_the_release_is_stored_once_as_a_pair() -> None:
    """RBC-132: the `[tool.crystal-lattice]` table holds the version and the
    build; the `[project] version` is the Python spelling of that pair, and
    the file spelling is stored nowhere."""

    text = PYPROJECT.read_text(encoding="utf-8")
    numbers = release_base.stored_version(text)
    assert numbers[3] >= 1
    assert release_base.python_declared(text) == release_base.python_version(numbers)
    assert f'version = "{release_base.file_version(numbers)}"' not in text
    # A first build may leave its number out; comments are fine.
    assert release_base.stored_version(
        '[tool.crystal-lattice]\nversion = "9.8.7"\n'
    ) == (9, 8, 7, 1)
    assert release_base.stored_version(
        '# a comment\n[tool.crystal-lattice]\nversion = "9.8.7"\nbuild = 3  # later\n'
    ) == (9, 8, 7, 3)


def test_a_declaration_that_is_not_a_pair_is_refused() -> None:
    for text, complaint in [
        ('[project]\nversion = "0.2.7"\n', "declares no release"),
        ("[tool.crystal-lattice]\nbuild = 2\n", "declares no release"),
        ('[tool.crystal-lattice]\nversion = "0.2.7-2"\n', "not a declared version"),
        ('[tool.crystal-lattice]\nversion = "0.2.7"\nbuild = 0\n', "not a positive"),
        ('[tool.crystal-lattice]\nversion = "0.2.7"\nbuild = "2"\n', "not a positive"),
        ('[project\nversion = "0.2.7"\n', "could not be read"),
    ]:
        with pytest.raises(release_base.ReleaseError, match=complaint):
            release_base.stored_version(text)


def test_the_released_pair_keeps_its_published_names() -> None:
    """RBC-135: 0.2.7 build 2 was released as `0.2.7-2` (tag, archives,
    installers, `latest.txt`, the website's document) and its program says
    `0.2.7.post2`; the derived spellings are exactly those."""

    numbers = release_base.stored_version(
        '[tool.crystal-lattice]\nversion = "0.2.7"\nbuild = 2\n'
    )
    shown = release_base.file_version(numbers)
    assert shown == "0.2.7-2"
    assert release_cli.tag_of(shown) == "crystal-lattice-cli-v0.2.7-2"
    assert release_base.python_version(numbers) == "0.2.7.post2"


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
    (2026-12-29, run 52625233027) — and the file spelling's constant is
    ``-``: the grammar, the text and the names follow it. Python and semver
    keep their own spellings, which no file name carries."""

    assert release_base.BUILD_SEPARATOR == "-"
    assert release_base.VERSION_RE.pattern.startswith(r"^(\d+)\.(\d+)\.(\d+)(?:-")
    assert (
        windows_installer.installer_name(
            "0.2.7-2", release_base.TARGETS["windows-amd64"]
        )
        == "crystal-lattice-cli-v0.2.7-2-windows-x64-setup.exe"
    )
