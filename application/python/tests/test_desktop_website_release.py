"""The website's document for Crystal Lattice Desktop is written by the
desktop publisher from the release's metadata and fetched by the website's
build, like the tool's and the application's (it was edited by hand and
committed until 2026-12-29, which the decision on the website through the
domain had left out)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WRITER = ROOT / "deploy" / "aws-desktop-downloads" / "write-website-release.py"
PUBLISHER = ROOT / "deploy" / "aws-desktop-downloads" / "publish-assets.sh"
COMMITTED = ROOT / "landing_page" / "src" / "content" / "releases" / "desktop.yaml"
BASE = "https://download.crystallattice.dev/crystal-lattice-desktop"

spec = importlib.util.spec_from_file_location("write_website_release", WRITER)
write_website_release = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(write_website_release)

from test_cli_download_release_scripts import FAKE_AWS  # noqa: E402

VERSION = "0.2.7"
COMMIT = "c" * 40
DMG = f"Crystal-Lattice-Desktop-v{VERSION}-universal.dmg"


def metadata_of(digest: str) -> dict:
    """What the release lane writes (`release-metadata.json`)."""

    return {
        "product": "Crystal Lattice Desktop",
        "bundle_id": "com.dynamicprogrammingsolutions.crystallatticecontrol.macos",
        "marketing_version": VERSION,
        "build_number": 1,
        "architectures": ["arm64", "x86_64"],
        "minimum_macos": "14.0",
        "source_commit": COMMIT,
        "source_tree_clean": True,
        "notarization_id": "00000000-0000-4000-8000-000000000001",
        "notarization_status": "Accepted",
        "dmg": DMG,
        "sha256": digest,
    }


def test_the_document_is_the_shape_the_page_reads_and_says_what_the_release_says() -> (
    None
):
    document = write_website_release.document_of(metadata_of("a" * 64), BASE)
    write_website_release.check(document)
    parsed = yaml.safe_load(write_website_release.render(document))
    # The same keys, in the same order, as the document that was edited by hand.
    assert list(parsed) == list(yaml.safe_load(COMMITTED.read_text()))
    assert list(parsed["dmg"]) == ["filename", "url", "sha256"]
    assert parsed == {
        "product": "Crystal Lattice Desktop",
        "version": VERSION,
        "buildNumber": 1,
        "minimumMacos": "14.0",
        "architectures": ["arm64", "x86_64"],
        "dmg": {"filename": DMG, "url": f"{BASE}/{DMG}", "sha256": "a" * 64},
    }


def test_metadata_that_lacks_what_the_website_needs_is_refused(tmp_path: Path) -> None:
    for broken, words in (
        ({**metadata_of("a" * 64), "sha256": "short"}, "not a SHA-256"),
        ({**metadata_of("a" * 64), "build_number": 0}, "positive integer"),
        ({**metadata_of("a" * 64), "dmg": "x.zip"}, "not a disk image"),
        ({**metadata_of("a" * 64), "architectures": []}, "no architecture"),
        (
            {
                k: v
                for k, v in metadata_of("a" * 64).items()
                if k != "marketing_version"
            },
            "marketing_version",
        ),
    ):
        path = tmp_path / "release-metadata.json"
        path.write_text(json.dumps(broken), encoding="utf-8")
        done = subprocess.run(
            [
                sys.executable,
                str(WRITER),
                "--metadata",
                str(path),
                "--base-url",
                BASE,
                "--output",
                str(tmp_path / "out.yaml"),
            ],
            text=True,
            capture_output=True,
        )
        assert done.returncode == 1, broken
        assert words in done.stderr, done.stderr


def candidate(tmp_path: Path) -> Path:
    """A verified release candidate, as the release lane leaves it."""

    folder = tmp_path / "candidate"
    folder.mkdir()
    (folder / DMG).write_bytes(b"the disk image")
    digest = hashlib.sha256(b"the disk image").hexdigest()
    (folder / f"{DMG}.sha256").write_text(f"{digest}  {DMG}\n", encoding="utf-8")
    (folder / "release-metadata.json").write_text(
        json.dumps(metadata_of(digest)), encoding="utf-8"
    )
    (folder / "notarization.json").write_text(
        json.dumps(
            {"id": "00000000-0000-4000-8000-000000000001", "status": "Accepted"}
        ),
        encoding="utf-8",
    )
    return folder


@pytest.fixture
def fake_aws(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "aws").write_text(FAKE_AWS, encoding="utf-8")
    (bin_dir / "aws").chmod(0o755)
    (bin_dir / "curl").write_text(
        "#!/bin/sh\nexit 7\n"
    )  # the domain serves nothing before
    (bin_dir / "curl").chmod(0o755)
    return {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "USERPROFILE": str(tmp_path / "home"),
        "AWS_REGION": "us-east-1",
        "AWS_PAGER": "",
        "FAKE_LOG": str(tmp_path / "aws.log"),
        "FAKE_EXISTING": str(tmp_path / "none"),
        "FAKE_STORE": str(tmp_path / "store"),
    }


def publish(
    folder: Path, env: dict[str, str], *options: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "bash",
            str(PUBLISHER),
            "--assets-dir",
            str(folder),
            "--version",
            VERSION,
            "--source-commit",
            COMMIT,
            "--region",
            "us-east-1",
            "--bucket",
            "example-bucket",
            "--prefix",
            "crystal-lattice-desktop",
            "--base-url",
            BASE,
            "--distribution-id",
            "DISTEXAMPLE",
            *options,
        ],
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
    )


def test_the_publication_publishes_the_website_s_document_with_the_download(
    tmp_path: Path, fake_aws: dict[str, str]
) -> None:
    folder = candidate(tmp_path)
    Path(fake_aws["FAKE_LOG"]).write_text("", encoding="utf-8")
    done = publish(folder, {**fake_aws, "ALLOW_AWS_DEPLOY": "1"})
    assert done.returncode == 0, done.stderr
    assert "The website's desktop document: changed" in done.stdout, done.stdout
    sent = Path(fake_aws["FAKE_LOG"]).read_text().splitlines()
    assert "cp crystal-lattice-desktop/website-release.yaml" in sent, sent
    assert sent.index("cp crystal-lattice-desktop/website-release.yaml") > sent.index(
        f"cp crystal-lattice-desktop/{DMG}"
    )


def test_a_dry_run_writes_the_document_and_sends_nothing(
    tmp_path: Path, fake_aws: dict[str, str]
) -> None:
    folder = candidate(tmp_path)
    Path(fake_aws["FAKE_LOG"]).write_text("", encoding="utf-8")
    done = publish(folder, fake_aws, "--dry-run")
    assert done.returncode == 0, done.stderr
    assert "website-release.yaml" in done.stdout, done.stdout
    assert (
        "The website's desktop document: written; a dry run sends nothing"
        in done.stdout
    )
    assert Path(fake_aws["FAKE_LOG"]).read_text() == "", "nothing was sent"


def test_the_publication_is_gated_like_every_deployment(
    tmp_path: Path, fake_aws: dict[str, str]
) -> None:
    folder = candidate(tmp_path)
    Path(fake_aws["FAKE_LOG"]).write_text("", encoding="utf-8")
    done = publish(folder, fake_aws)
    assert done.returncode == 2, done.stderr
    assert "ALLOW_AWS_DEPLOY" in done.stderr
    assert Path(fake_aws["FAKE_LOG"]).read_text() == ""
