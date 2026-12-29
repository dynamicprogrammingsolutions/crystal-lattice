"""The release environment: one file per program under
``~/.config/crystal-lattice``, loaded by the program's release commands,
which complain before doing anything when a value they need is missing
(RBC-130)."""

from __future__ import annotations

import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import release_environment as environment  # type: ignore[import-not-found]  # noqa: E402
from release_environment import ReleaseEnvironmentError  # noqa: E402


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The directory the files are read from, empty, with nothing of the
    names in the process."""

    where = tmp_path / "crystal-lattice"
    where.mkdir()
    monkeypatch.setenv("CRYSTAL_LATTICE_CONFIG_DIR", str(where))
    for name in (*environment.APPLE, *environment.WINDOWS_MACHINE):
        monkeypatch.delenv(name, raising=False)
    return where


def test_a_program_s_file_is_named_after_it() -> None:
    assert environment.file_of("cli").name == "cli-release.env"
    assert environment.file_of("manage").name == "manage-release.env"
    assert environment.file_of("desktop").name == "desktop-release.env"
    assert environment.file_of("cli").parent.name == "crystal-lattice"
    with pytest.raises(ReleaseEnvironmentError, match="not a program"):
        environment.file_of("something")


def test_without_a_file_nothing_is_loaded_and_nothing_is_complained(
    config: Path,
) -> None:
    assert environment.read("cli") == {}
    assert environment.load("cli") == {}
    assert environment.missing(environment.WINDOWS_MACHINE) == list(
        environment.WINDOWS_MACHINE
    )
    with pytest.raises(ReleaseEnvironmentError, match="AWS_REGION is not set"):
        environment.require("cli", environment.AWS, "the store is in AWS")


def test_the_file_s_values_are_read_as_a_shell_would(config: Path) -> None:
    (config / "windows-build.env").write_text(
        "# the Windows build machine\n"
        "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST=10.0.0.5  # a comment\n"
        'CRYSTAL_LATTICE_WINDOWS_BUILD_USER="builder"\n'
        "CRYSTAL_LATTICE_WINDOWS_BUILD_PORT='2222'\n"
    )
    (config / "cli-release.env").write_text(
        "# the tool's release environment\n"
        "\n"
        "AWS_REGION=us-east-1\n"
        '. "$CRYSTAL_LATTICE_CONFIG_DIR/windows-build.env"\n'
        'export CRYSTAL_APPLE_KEY_PATH="$HOME/.config/crystal-lattice/apple/AuthKey.p8"\n'
        "EMPTY=\n"
    )
    assert environment.read("cli") == {
        "AWS_REGION": "us-east-1",
        "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST": "10.0.0.5",
        "CRYSTAL_LATTICE_WINDOWS_BUILD_USER": "builder",
        "CRYSTAL_LATTICE_WINDOWS_BUILD_PORT": "2222",
        "CRYSTAL_APPLE_KEY_PATH": str(
            Path.home() / ".config/crystal-lattice/apple/AuthKey.p8"
        ),
        "EMPTY": "",
    }


def test_what_the_process_already_has_wins(config: Path) -> None:
    (config / "cli-release.env").write_text(
        "AWS_REGION=us-east-1\nCRYSTAL_LATTICE_WINDOWS_BUILD_HOST=from-the-file\n"
    )
    environ = {"AWS_REGION": "eu-west-1"}
    added = environment.load("cli", environ)
    # The file's region is not the process's; the rest is added.
    assert environ == {
        "AWS_REGION": "eu-west-1",
        "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST": "from-the-file",
    }
    assert added == {"CRYSTAL_LATTICE_WINDOWS_BUILD_HOST": "from-the-file"}


def test_an_empty_value_in_the_process_does_not_count_as_set(config: Path) -> None:
    (config / "cli-release.env").write_text(
        "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST=from-the-file\n"
    )
    environ = {"CRYSTAL_LATTICE_WINDOWS_BUILD_HOST": ""}
    environment.load("cli", environ)
    assert environ["CRYSTAL_LATTICE_WINDOWS_BUILD_HOST"] == "from-the-file"


def test_the_complaint_names_what_is_missing_and_where_it_goes(config: Path) -> None:
    message = environment.complaint(
        "cli",
        environment.missing(environment.APPLE),
        "darwin-arm64 is signed on this Mac",
    )
    assert message == (
        "CRYSTAL_APPLE_KEY_ID, CRYSTAL_APPLE_ISSUER_ID, CRYSTAL_APPLE_KEY_PATH are not set: "
        "darwin-arm64 is signed on this Mac. Put them in "
        f"{config / 'cli-release.env'} (the file may include another with `. file`), "
        "or export them for this command."
    )
    one = environment.complaint("cli", ["AWS_REGION"], "the store is in AWS")
    assert one.startswith("AWS_REGION is not set: the store is in AWS. Put it in ")
    assert one.endswith("or export it for this command.")
    assert environment.complaint("cli", [], "nothing") == ""


def test_a_requirement_stops_when_a_name_is_missing(config: Path) -> None:
    with pytest.raises(ReleaseEnvironmentError) as stopped:
        environment.require(
            "cli", environment.WINDOWS_MACHINE, "windows-arm64 is built on it"
        )
    assert "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST" in str(stopped.value)
    environ = {
        "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST": "h",
        "CRYSTAL_LATTICE_WINDOWS_BUILD_USER": "u",
    }
    environment.require(
        "cli", environment.WINDOWS_MACHINE, "windows-arm64 is built on it", environ
    )


def test_a_file_that_cannot_be_read_says_which_line(config: Path) -> None:
    (config / "cli-release.env").write_text("AWS_REGION us-east-1\n")
    with pytest.raises(
        ReleaseEnvironmentError, match=r"cli-release.env:1: neither an assignment"
    ):
        environment.read("cli")
    (config / "cli-release.env").write_text('CRYSTAL_APPLE_KEY_PATH="$HOME/a b\n')
    with pytest.raises(
        ReleaseEnvironmentError, match="a quote opens the value and does not close"
    ):
        environment.read("cli")
    (config / "cli-release.env").write_text("A=value with spaces\n")
    with pytest.raises(
        ReleaseEnvironmentError, match="a value with spaces goes in double quotes"
    ):
        environment.read("cli")


def test_an_included_file_that_does_not_exist_is_named(config: Path) -> None:
    (config / "cli-release.env").write_text(
        '. "$CRYSTAL_LATTICE_CONFIG_DIR/windows-build.env"\n'
    )
    with pytest.raises(ReleaseEnvironmentError) as lacking:
        environment.read("cli")
    assert "windows-build.env, included by" in str(lacking.value)
    assert "does not exist" in str(lacking.value)


def test_a_file_including_itself_is_refused(config: Path) -> None:
    (config / "cli-release.env").write_text(
        '. "$CRYSTAL_LATTICE_CONFIG_DIR/cli-release.env"\n'
    )
    with pytest.raises(ReleaseEnvironmentError, match="includes itself"):
        environment.read("cli")


def test_the_default_directory_is_the_user_s(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CRYSTAL_LATTICE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("HOME", "/users/someone")
    assert environment.config_directory() == Path(
        "/users/someone/.config/crystal-lattice"
    )
    monkeypatch.setenv("CRYSTAL_LATTICE_CONFIG_DIR", "/elsewhere")
    assert environment.config_directory() == Path("/elsewhere")


def test_the_entry_points_load_their_program_s_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each program's release command reads its own file at start: the
    tool's, the application's, and the desktop's launcher."""

    import contextlib
    import io

    where = tmp_path / "crystal-lattice"
    where.mkdir()
    monkeypatch.setenv("CRYSTAL_LATTICE_CONFIG_DIR", str(where))
    (where / "cli-release.env").write_text(
        "CRYSTAL_LATTICE_RELEASE_PROBE=from-the-tool-s-file\n"
    )
    (where / "manage-release.env").write_text(
        "CRYSTAL_LATTICE_RELEASE_PROBE=from-the-application-s-file\n"
    )
    monkeypatch.delenv("CRYSTAL_LATTICE_RELEASE_PROBE", raising=False)

    sys.path.insert(0, str(ROOT / "application" / "python" / "scripts"))
    import release_cli  # type: ignore[import-not-found]

    with contextlib.redirect_stdout(io.StringIO()):
        code = release_cli.main(["targets"])
    assert code == 0
    assert os.environ["CRYSTAL_LATTICE_RELEASE_PROBE"] == "from-the-tool-s-file"
    monkeypatch.delenv("CRYSTAL_LATTICE_RELEASE_PROBE", raising=False)

    sys.path.insert(0, str(ROOT / "desktop" / "crystal-lattice-manage" / "scripts"))
    import release as manage  # type: ignore[import-not-found]

    with contextlib.redirect_stdout(io.StringIO()):
        code = manage.main(["targets"])
    assert code == 0
    assert os.environ["CRYSTAL_LATTICE_RELEASE_PROBE"] == "from-the-application-s-file"


def test_the_desktop_s_launcher_loads_its_file_and_needs_what_is_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    where = tmp_path / "crystal-lattice"
    where.mkdir()
    monkeypatch.setenv("CRYSTAL_LATTICE_CONFIG_DIR", str(where))
    monkeypatch.delenv("MACOS_BUILD_NUMBER", raising=False)
    launcher = ROOT / "scripts" / "with_release_env.py"

    # Without the value the command is not run, and the complaint says where it goes.
    shown = subprocess.run(
        [
            sys.executable,
            str(launcher),
            "desktop",
            "--need",
            "MACOS_BUILD_NUMBER",
            "--why",
            "the candidate's build number",
            "--",
            sys.executable,
            "-c",
            "print('ran')",
        ],
        capture_output=True,
        text=True,
    )
    assert shown.returncode == 1
    assert "ran" not in shown.stdout
    assert "MACOS_BUILD_NUMBER is not set: the candidate's build number" in shown.stderr
    assert str(where / "desktop-release.env") in shown.stderr

    # With it in the file, the command runs with it.
    (where / "desktop-release.env").write_text("MACOS_BUILD_NUMBER=7\n")
    shown = subprocess.run(
        [
            sys.executable,
            str(launcher),
            "desktop",
            "--need",
            "MACOS_BUILD_NUMBER",
            "--",
            sys.executable,
            "-c",
            "import os; print(os.environ['MACOS_BUILD_NUMBER'])",
        ],
        capture_output=True,
        text=True,
    )
    assert shown.returncode == 0, shown.stderr
    assert shown.stdout.strip() == "7"

    # The process wins over the file.
    shown = subprocess.run(
        [
            sys.executable,
            str(launcher),
            "desktop",
            "--",
            sys.executable,
            "-c",
            "import os; print(os.environ['MACOS_BUILD_NUMBER'])",
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "MACOS_BUILD_NUMBER": "8"},
    )
    assert shown.stdout.strip() == "8"
