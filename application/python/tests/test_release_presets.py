"""Release presets: one file per style, read the same way by every product."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import release_presets  # type: ignore[import-not-found]  # noqa: E402

CLI_TARGETS = (
    "darwin-amd64",
    "darwin-arm64",
    "linux-amd64",
    "linux-arm64",
    "windows-amd64",
    "windows-arm64",
)


def write(repo: Path, product: str, name: str, document: object) -> None:
    path = repo / "release-presets" / product / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def placements(
    over: dict[str, str | dict[str, str]] | None = None,
    without: str | None = None,
) -> dict[str, dict[str, str]]:
    """Every CLI target on GitHub, except those replaced by ``over`` and
    the one left out by ``without``."""

    targets = {name: {"where": "github"} for name in CLI_TARGETS if name != without}
    for name, placement in (over or {}).items():
        targets[name] = (
            {"where": placement} if isinstance(placement, str) else placement
        )
    return targets


def test_the_default_preset_of_the_tool_is_mac_first() -> None:
    preset = release_presets.load("cli", CLI_TARGETS)
    assert preset.name == "default"
    assert preset.path == ROOT / "release-presets" / "cli" / "default.json"
    assert preset.where("local") == ("darwin-arm64", "darwin-amd64")
    assert preset.where("machine") == ("windows-arm64",)
    assert preset.where("github") == ("linux-amd64", "linux-arm64", "windows-amd64")
    assert preset.where("container") == ()
    assert preset.targets["darwin-amd64"] == release_presets.Placement(
        "local", "rosetta"
    )
    assert preset.description


def test_the_default_preset_of_the_application_names_its_five_targets() -> None:
    targets = ("macos", "windows-arm64", "windows-amd64", "linux-arm64", "linux-amd64")

    preset = release_presets.load("manage", targets)

    assert preset.path == ROOT / "release-presets" / "manage" / "default.json"
    assert preset.where("local") == ("macos",)
    assert preset.where("machine") == ("windows-arm64",)
    assert preset.where("container") == ("linux-arm64",)
    assert preset.where("github") == ("windows-amd64", "linux-amd64")
    assert sorted(preset.targets) == sorted(targets)


def test_the_container_preset_of_the_tool_builds_linux_in_the_container() -> None:
    """The preset that needs GitHub for one target only; the default keeps
    the Linux targets on GitHub (the user's choice, 2026-12-28)."""

    preset = release_presets.load("cli", CLI_TARGETS, name="container")
    assert preset.where("container") == ("linux-amd64", "linux-arm64")
    assert preset.where("github") == ("windows-amd64",)
    assert preset.where("local") == ("darwin-arm64", "darwin-amd64")
    assert preset.where("machine") == ("windows-arm64",)
    assert preset.description


def test_every_preset_of_the_tool_names_every_target_exactly_once() -> None:
    assert release_presets.names("cli") == ["default", "container", "github"]
    for name in release_presets.names("cli"):
        preset = release_presets.load("cli", CLI_TARGETS, name=name)
        assert sorted(preset.targets) == sorted(CLI_TARGETS)
    everywhere = release_presets.load("cli", CLI_TARGETS, name="github")
    assert sorted(everywhere.where("github")) == sorted(CLI_TARGETS)


def test_the_loader_is_the_same_for_another_product(tmp_path: Path) -> None:
    targets = ("macos", "linux", "windows")
    write(
        tmp_path,
        "manage",
        "default",
        {
            "description": "ARM and universal locally, x64 on GitHub.",
            "targets": {
                "macos": {"where": "local"},
                "linux": {"where": "container"},
                "windows": {"where": "machine"},
            },
        },
    )

    preset = release_presets.load("manage", targets, repo=tmp_path)

    assert preset.name == "default"
    assert preset.where("container") == ("linux",)
    assert release_presets.names("manage", repo=tmp_path) == ["default"]


REFUSED = [
    (
        {"targets": placements(without="linux-arm64")},
        "nothing says where linux-arm64 is built",
    ),
    (
        {"targets": placements({"freebsd-amd64": {"where": "github"}})},
        "freebsd-amd64 is not among the product's targets",
    ),
    (
        {"targets": placements({"windows-arm64": {"where": "utm"}})},
        "target \"windows-arm64\" names 'utm', which is not an environment",
    ),
    (
        {"targets": placements({"darwin-amd64": {"where": "local", "via": "qemu"}})},
        'target "darwin-amd64" says "via": \'qemu\'',
    ),
    (
        {"targets": placements({"linux-amd64": {"where": "github", "via": "rosetta"}})},
        'target "linux-amd64" is built on github, and only a local build has "via"',
    ),
    (
        {"targets": placements({"darwin-arm64": {"where": "local", "note": "here"}})},
        'target "darwin-arm64" has unknown key(s) note',
    ),
    ({"presets": placements()}, "unknown key(s) presets"),
    ({"description": "x", "targets": []}, '"targets" must be an object'),
    ({"description": 7, "targets": placements()}, '"description" must be text'),
]


@pytest.mark.parametrize(("document", "complaint"), REFUSED)
def test_a_preset_that_cannot_be_used_says_what_is_wrong(
    tmp_path: Path, document: object, complaint: str
) -> None:
    write(tmp_path, "cli", "broken", document)

    with pytest.raises(release_presets.PresetError) as refused:
        release_presets.load("cli", CLI_TARGETS, name="broken", repo=tmp_path)

    assert "release-presets/cli/broken.json" in str(refused.value)
    assert complaint in str(refused.value)


def test_a_target_that_appears_twice_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "release-presets" / "cli" / "twice.json"
    path.parent.mkdir(parents=True)
    document = json.dumps({"targets": placements()})
    first = document.index('"linux-arm64"')
    path.write_text(
        document[:first] + '"linux-arm64": {"where": "github"}, ' + document[first:],
        encoding="utf-8",
    )

    with pytest.raises(release_presets.PresetError) as refused:
        release_presets.load("cli", CLI_TARGETS, name="twice", repo=tmp_path)

    assert '"linux-arm64" appears twice' in str(refused.value)


def test_a_preset_that_is_not_json_names_the_line(tmp_path: Path) -> None:
    path = tmp_path / "release-presets" / "cli" / "broken.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"description": "x",\n "targets": }', encoding="utf-8")

    with pytest.raises(release_presets.PresetError) as refused:
        release_presets.load("cli", CLI_TARGETS, name="broken", repo=tmp_path)

    assert "not JSON (line 2" in str(refused.value)


def test_a_preset_that_does_not_exist_lists_the_ones_that_do() -> None:
    with pytest.raises(release_presets.PresetError) as refused:
        release_presets.load("cli", CLI_TARGETS, name="everywhere")

    assert "release-presets/cli/everywhere.json: no such preset for cli" in str(
        refused.value
    )
    assert "default, container, github" in str(refused.value)


def test_the_command_checks_and_prints_a_preset(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        tmp_path,
        "cli",
        "default",
        {"targets": placements({"darwin-arm64": "local"})},
    )

    assert (
        release_presets.main(
            [
                "cli",
                "--targets",
                *CLI_TARGETS,
                "--repo",
                str(tmp_path),
            ]
        )
        == 0
    )
    printed = json.loads(capsys.readouterr().out)
    assert printed["name"] == "default"
    assert printed["targets"]["darwin-arm64"] == {"where": "local", "via": None}

    assert (
        release_presets.main(
            ["cli", "missing", "--targets", *CLI_TARGETS, "--repo", str(tmp_path)]
        )
        == 1
    )
    assert "no such preset" in capsys.readouterr().err


def test_the_command_runs_as_a_script() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "release_presets.py"),
            "cli",
            "--targets",
            *CLI_TARGETS,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    printed = json.loads(result.stdout)
    assert printed["targets"]["windows-arm64"] == {"where": "machine", "via": None}


def test_a_preset_says_whether_the_environments_build_together(tmp_path: Path) -> None:
    """The environments that share nothing — GitHub, each machine, each
    container — may build at the same time as the local targets and as each
    other (the user's question of 2026-12-28); the preset says so, and
    silence means one after another."""

    document = {
        "description": "Written by a test.",
        "targets": placements({"windows-arm64": "machine", "linux-arm64": "container"}),
    }
    write(tmp_path, "cli", "quiet", document)
    quiet = release_presets.load(
        "cli", CLI_TARGETS, name="quiet", repo=tmp_path
    )
    assert quiet.parallel is False

    write(tmp_path, "cli", "together", {**document, "parallel": True})
    together = release_presets.load("cli", CLI_TARGETS, name="together", repo=tmp_path)
    assert together.parallel is True
    assert together.where("machine") == ("windows-arm64",)

    write(tmp_path, "cli", "wrong", {**document, "parallel": "yes"})
    with pytest.raises(release_presets.PresetError, match='"parallel" must be true or false'):
        release_presets.load("cli", CLI_TARGETS, name="wrong", repo=tmp_path)


def test_the_default_presets_build_their_environments_together() -> None:
    for product, targets in (("cli", CLI_TARGETS), ("manage", MANAGE_TARGETS)):
        assert release_presets.load(product, targets).parallel is True, product


MANAGE_TARGETS = (
    "linux-amd64",
    "linux-arm64",
    "macos",
    "windows-amd64",
    "windows-arm64",
)
