"""The desktop app's version: in one place, bumped by one script
(`desktop/crystal-lattice-control-desktop-rn/scripts/bump_version.py`;
D-73-3 for the desktop app, 2026-12-29: its number follows the other
products', 0.2.7)."""

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = (
    ROOT
    / "desktop"
    / "crystal-lattice-control-desktop-rn"
    / "scripts"
    / "bump_version.py"
)
spec = importlib.util.spec_from_file_location("desktop_bump_version", SCRIPT)
bump_version = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(bump_version)


@pytest.fixture
def package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A stand-in package: the place, its carrier, and its example."""

    (tmp_path / "fastlane").mkdir()
    (tmp_path / "fastlane" / "Fastfile").write_text(
        'default_platform(:mac)\n\nDEFAULT_MARKETING_VERSION = "0.2.7"\n\nplatform :mac do\n'
    )
    project = tmp_path / "macos" / "CrystalLatticeControlDesktopRN.xcodeproj"
    project.mkdir(parents=True)
    (project / "project.pbxproj").write_text(
        "\t\t\t\tCURRENT_PROJECT_VERSION = 1;\n"
        "\t\t\t\tMARKETING_VERSION = 0.2.7;\n"
        "\t\t\t\tname = Debug;\n"
        "\t\t\t\tMARKETING_VERSION = 0.2.7;\n"
    )
    (tmp_path / "README.md").write_text(
        'open "build/macos-release/Crystal-Lattice-Desktop-v0.2.7-universal.dmg"\n'
    )
    monkeypatch.setattr(bump_version, "PACKAGE", tmp_path)
    monkeypatch.setattr(bump_version, "PLACE", tmp_path / "fastlane" / "Fastfile")
    monkeypatch.setattr(
        bump_version,
        "CARRIERS",
        {
            "the Xcode project": (
                project / "project.pbxproj",
                bump_version.CARRIERS["the Xcode project"][1],
            )
        },
    )
    monkeypatch.setattr(
        bump_version,
        "EXAMPLES",
        {"README.md": (tmp_path / "README.md", bump_version.EXAMPLES["README.md"][1])},
    )
    return tmp_path


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_a_bump_rewrites_the_place_what_follows_it_and_the_examples(
    package: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert bump_version.main(["0.2.8"]) == 0
    assert 'DEFAULT_MARKETING_VERSION = "0.2.8"' in read(
        package / "fastlane" / "Fastfile"
    )
    project = read(
        package
        / "macos"
        / "CrystalLatticeControlDesktopRN.xcodeproj"
        / "project.pbxproj"
    )
    assert re.findall(r"MARKETING_VERSION = ([^;]+);", project) == ["0.2.8", "0.2.8"]
    assert "CURRENT_PROJECT_VERSION = 1;" in project  # the build number is the lane's
    assert "Crystal-Lattice-Desktop-v0.2.8-universal.dmg" in read(package / "README.md")
    assert "0.2.7 -> 0.2.8" in capsys.readouterr().out


def test_without_an_argument_the_patch_goes_up(package: Path) -> None:
    assert bump_version.main([]) == 0
    assert bump_version.current_version() == "0.2.8"


def test_a_carrier_that_says_another_version_stops_the_bump_before_anything_is_written(
    package: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project_path = (
        package
        / "macos"
        / "CrystalLatticeControlDesktopRN.xcodeproj"
        / "project.pbxproj"
    )
    project_path.write_text(
        read(project_path).replace(
            "MARKETING_VERSION = 0.2.7;\n\t\t\t\tname",
            "MARKETING_VERSION = 0.9.0;\n\t\t\t\tname",
            1,
        )
    )
    before = read(package / "fastlane" / "Fastfile")
    assert bump_version.main(["0.2.8"]) == 1
    assert "the Xcode project says 0.9.0" in capsys.readouterr().err
    assert read(package / "fastlane" / "Fastfile") == before


def test_the_desktop_app_s_version_is_the_same_everywhere_and_names_the_other_products_number() -> (
    None
):
    """The place and the carrier agree in the repository, and the desktop app
    says 0.2.7, the version the user asked it to share with the other
    products (2026-12-29)."""

    assert bump_version.current_version() == "0.2.7"
    assert bump_version.carriers_of("0.2.7") == []
    for name, count in bump_version.examples_of("0.2.7").items():
        assert count >= 1, name
