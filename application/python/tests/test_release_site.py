"""The website's document for the tool is written by the tool's own release,
from the released commit's records in the store (RBC-131), and carries the
version's build (RBC-128)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "application" / "python" / "scripts"))

import release_cli  # type: ignore[import-not-found]  # noqa: E402

BASE = "https://download.example/crystal-lattice-cli"
COMMIT = "a" * 40
ARCHIVE_TARGETS = (
    "darwin-arm64",
    "darwin-amd64",
    "linux-amd64",
    "linux-arm64",
    "windows-amd64",
    "windows-arm64",
)


def records_of(version: str, *, installers: bool = True) -> dict[str, Any]:
    """What the store reports for a released commit: each target's archive,
    and the Windows targets' installers from the tool's 0.2.8 on."""

    targets: dict[str, Any] = {}
    for target in ARCHIVE_TARGETS:
        suffix = ".zip" if target.startswith("windows") else ".tar.gz"
        targets[target] = {
            "state": "stored",
            "archive": {
                "name": f"crystal-lattice-python-runtime-v{version}-{target}{suffix}",
                "sha256": "c" * 64,
                "bytes": 1_000,
            },
        }
    if installers:
        for target, system in (("windows-amd64", "x64"), ("windows-arm64", "arm64")):
            targets[target]["installer"] = {
                "name": f"crystal-lattice-cli-v{version}-windows-{system}-setup.exe",
                "sha256": "b" * 64,
                "bytes": 8_000,
            }
    return {"targets": targets, "complete": True}


def served(
    monkeypatch: pytest.MonkeyPatch,
    version: str,
    records: dict[str, Any],
    asked: list[str] | None = None,
) -> None:
    """The domain names ``version`` current, and the store answers
    ``records`` for the commit its tag names (``COMMIT``); the commits the
    store is asked about are noted."""

    monkeypatch.setattr(
        release_cli,
        "fetch_text_with_error",
        lambda url: (f"crystal-lattice-cli-v{version}", None),
    )
    monkeypatch.setattr(release_cli, "commit_of_tag", lambda repo, tag: COMMIT)
    monkeypatch.setattr(
        release_cli,
        "store_report",
        lambda commit, bucket: (asked.append(commit) if asked is not None else None)
        or records,
    )
    monkeypatch.setattr(release_cli, "download_base_url", lambda args: BASE)


def site(tmp_path: Path, *extra: str) -> tuple[int, dict[str, Any], str]:
    import contextlib
    import io

    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = release_cli.main(
            [
                "site",
                "--repo",
                str(tmp_path),
                "--bucket",
                "bucket",
                "--output",
                str(tmp_path / "site"),
                *extra,
            ]
        )
    lines = [line for line in stdout.getvalue().splitlines() if line.startswith("{")]
    return code, (json.loads(lines[-1]) if lines else {}), stderr.getvalue()


def test_the_document_lists_the_archives_then_the_installers_with_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    served(monkeypatch, "0.2.7-2", records_of("0.2.7-2"), asked)

    code, result, err = site(tmp_path)

    assert code == 0, err
    assert asked == [COMMIT]
    written = result["written"]["cli"]
    assert written == {
        "path": str(tmp_path / "site" / "cli.yaml"),
        "version": "0.2.7-2",
        "buildNumber": 2,
        "files": 8,
    }
    document = yaml.safe_load((tmp_path / "site" / "cli.yaml").read_text())
    assert document["product"] == "Crystal Lattice CLI"
    assert document["version"] == "0.2.7-2"
    assert document["buildNumber"] == 2
    assert document["tag"] == "crystal-lattice-cli-v0.2.7-2"
    assert document["unsigned"] == []
    assert [file["form"] for file in document["files"]] == ["archive"] * 6 + [
        "installer"
    ] * 2
    assert [file["target"] for file in document["files"]] == list(ARCHIVE_TARGETS) + [
        "windows-amd64",
        "windows-arm64",
    ]
    installer = document["files"][6]
    assert installer == {
        "target": "windows-amd64",
        "form": "installer",
        "kind": "installer",
        "name": "crystal-lattice-cli-v0.2.7-2-windows-x64-setup.exe",
        "url": f"{BASE}/crystal-lattice-cli-v0.2.7-2-windows-x64-setup.exe",
        "bytes": 8_000,
        "sha256": "b" * 64,
    }


def test_a_first_build_is_written_without_a_build_number(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    served(monkeypatch, "0.2.7", records_of("0.2.7"))

    code, result, err = site(tmp_path)

    assert code == 0, err
    assert result["written"]["cli"] == {
        "path": str(tmp_path / "site" / "cli.yaml"),
        "version": "0.2.7",
        "buildNumber": 1,
        "files": 8,
    }
    text = (tmp_path / "site" / "cli.yaml").read_text()
    assert "buildNumber" not in text
    assert text.startswith(
        'product: "Crystal Lattice CLI"\nversion: "0.2.7"\ntag: "crystal-lattice-cli-v0.2.7"\n'
    )


def test_a_commit_built_before_the_installers_were_the_tool_s_own_lists_archives_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    served(monkeypatch, "0.2.7", records_of("0.2.7", installers=False))

    code, result, err = site(tmp_path)

    assert code == 0, err
    assert result["written"]["cli"]["files"] == 6
    document = yaml.safe_load((tmp_path / "site" / "cli.yaml").read_text())
    assert [file["form"] for file in document["files"]] == ["archive"] * 6


def test_a_dry_run_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    served(monkeypatch, "0.2.7-2", records_of("0.2.7-2"))

    code, result, err = site(tmp_path, "--dry-run")

    assert code == 0, err
    assert result["dry_run"] is True
    assert result["written"]["cli"]["files"] == 8
    assert not (tmp_path / "site").exists()


def test_a_current_version_no_tag_names_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    served(monkeypatch, "0.2.7-2", records_of("0.2.7-2"))
    monkeypatch.setattr(release_cli, "commit_of_tag", lambda repo, tag: None)

    code, _, err = site(tmp_path)

    assert code == 1
    assert "has no tag crystal-lattice-cli-v0.2.7-2" in err
    assert not (tmp_path / "site").exists()


def test_a_domain_that_names_no_current_version_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        release_cli, "fetch_text_with_error", lambda url: (None, "HTTP 403 Forbidden")
    )
    monkeypatch.setattr(release_cli.time, "sleep", lambda seconds: None)

    code, _, err = site(tmp_path)

    assert code == 1
    assert "names no current version: it could not be read (HTTP 403 Forbidden)" in err


def test_a_current_version_that_is_not_read_at_once_is_asked_for_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The release's own workflow reads `latest.txt` seconds after it was
    written (2026-12-29, run 52633018945): one read failed, and the step
    said the domain named no version. A read that fails is tried again."""

    reads: list[str | None] = []
    answers = iter(
        [
            (None, "HTTP 403 Forbidden"),
            ("", None),
            ("crystal-lattice-cli-v0.2.7-2\n", None),
        ]
    )

    def fetch(url: str) -> tuple[str | None, str | None]:
        reads.append(url)
        return next(answers)

    monkeypatch.setattr(release_cli, "fetch_text_with_error", fetch)
    monkeypatch.setattr(release_cli.time, "sleep", lambda seconds: None)
    served(monkeypatch, "0.2.7-2", records_of("0.2.7-2"))
    monkeypatch.setattr(release_cli, "fetch_text_with_error", fetch)

    code, result, err = site(tmp_path)

    assert code == 0, err
    assert result["written"]["cli"]["version"] == "0.2.7-2"
    assert len(reads) == 3 and reads[0].endswith("/crystal-lattice-cli/latest.txt")


def test_the_written_document_has_the_shape_of_the_committed_one() -> None:
    """The committed file is the website's fallback; a document written from
    its own files is the same text, key for key."""

    committed = yaml.safe_load(
        (ROOT / "landing_page/src/content/releases/cli.yaml").read_text()
    )
    files = {}
    for file in committed["files"]:
        files.setdefault(file["target"], {})
        files[file["target"]][file["form"]] = {
            "name": file["name"],
            "sha256": file["sha256"],
            "bytes": file["bytes"],
        }
    base = committed["files"][0]["url"].rsplit("/", 1)[0]
    document = release_cli.tool_document(committed["version"], base, {"targets": files})
    text = release_cli.release_yaml(document)
    assert text == (ROOT / "landing_page/src/content/releases/cli.yaml").read_text()
    assert document.get("buildNumber") is None
