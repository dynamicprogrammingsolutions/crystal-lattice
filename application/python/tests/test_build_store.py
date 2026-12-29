"""The build store: what was built from a commit, kept by commit.

The AWS CLI is replaced by ``fixtures/fake_aws_store.py``, which keeps the
bucket as a directory; the archives, records, refusals and digests are real.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "application" / "python" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_store  # type: ignore[import-not-found]  # noqa: E402
import release_base  # type: ignore[import-not-found]  # noqa: E402
import release_cli  # type: ignore[import-not-found]  # noqa: E402

COMMIT = "b289b181d23315dfcbf35e015aa44959e952d8d7"
BUCKET = "crystal-lattice-builds-test"
THREE = ("darwin-arm64", "darwin-amd64", "windows-arm64")


class Store:
    """A fake bucket with a log of what was asked of it."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.repo = tmp_path / "repo"
        # The command's default repository is this one, never the checkout
        # the tests run in: nothing a test does may touch its build directory.
        monkeypatch.setattr(release_cli, "ROOT", self.repo)
        self.root = tmp_path / "s3"
        self.root.mkdir()
        self.log = tmp_path / "aws.log"
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "aws").write_text(
            f"#!{sys.executable}\n"
            "import sys\n"
            f"sys.path.insert(0, {str(ROOT / 'application' / 'python' / 'tests' / 'fixtures')!r})\n"
            "import fake_aws_store\n"
            "sys.exit(fake_aws_store.main(sys.argv[1:]))\n"
        )
        os.chmod(bin_dir / "aws", 0o755)
        monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
        monkeypatch.setenv("FAKE_AWS_ROOT", str(self.root))
        monkeypatch.setenv("FAKE_AWS_LOG", str(self.log))
        monkeypatch.delenv("FAKE_STACK_BUCKET", raising=False)
        monkeypatch.delenv("CLI_BUILD_STORE_BUCKET", raising=False)

    def object(self, key: str) -> Path:
        return self.root / BUCKET / key

    def calls(self) -> list[list[str]]:
        """Every call without the global flags, e.g. ``["s3", "cp", ...]``."""

        if not self.log.exists():
            return []
        calls: list[list[str]] = []
        for line in self.log.read_text().splitlines():
            call = json.loads(line)
            while call and call[0] in ("--output", "--region"):
                del call[: 2 if call[0] in ("--output", "--region") else 1]
            calls.append(call)
        return calls

    def uploads(self) -> list[list[str]]:
        """The ``s3 cp`` calls that wrote to the bucket."""

        return [
            call
            for call in self.calls()
            if call[:2] == ["s3", "cp"] and call[3].startswith("s3://")
        ]


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Store:
    return Store(tmp_path, monkeypatch)


def build_fake(
    repo: Path,
    commit: str,
    target: str,
    content: bytes = b"archive",
    *,
    installer: bool = True,
) -> Path:
    """What ``release_cli.py build`` leaves behind, for one target: its
    archive and record, and for a Windows target its installer too (as every
    build from 0.2.8 does; ``installer=False`` stands in for an older one)."""

    version = "0.2.5"
    target_info = release_base.TARGETS[target]
    name = f"crystal-lattice-python-runtime-v{version}-{target}{target_info.suffix}"
    folder = release_base.release_dir(repo, commit) / target
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / name
    archive.write_bytes(content)
    installer_entry = {}
    if installer and target_info.platform == "windows":
        from windows_installer import installer_name

        setup = folder / installer_name(version, target_info)
        setup.write_bytes(b"installer")
        installer_entry = {
            "installer": {
                "name": setup.name,
                "sha256": hashlib.sha256(b"installer").hexdigest(),
                "bytes": len(b"installer"),
            }
        }
    release_base.write_json(
        folder / "record.json",
        {
            "schema": 1,
            "target": target,
            "commit": commit,
            "version": version,
            "archive": {
                "name": name,
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
            },
            **installer_entry,
            "builder": {"environment": "local", "via": None},
            "built_at": "2026-12-24T23:19:27+00:00",
            "scenarios": [{"name": "archive", "result": "passed", "seconds": 1.0}],
        },
    )
    return archive


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def test_what_counts_as_built_is_stored_with_its_record(store: Store) -> None:
    for target in THREE:
        build_fake(store.repo, COMMIT, target, target.encode())

    result = build_store.put(store.repo, COMMIT, bucket=BUCKET)

    assert result == {
        "commit": COMMIT,
        "bucket": BUCKET,
        "stored": {target: digest(target.encode()) for target in THREE},
    }
    stored = build_store.stored_record(BUCKET, COMMIT, "darwin-arm64")
    assert stored is not None and stored["target"] == "darwin-arm64"
    archive = store.object(
        f"crystal-lattice-cli/{COMMIT}/darwin-arm64/"
        "crystal-lattice-python-runtime-v0.2.5-darwin-arm64.tar.gz"
    )
    assert archive.read_bytes() == b"darwin-arm64"
    # Version 1 of the CLI, which a workflow installs, knows no pager option.
    assert "--no-cli-pager" not in store.log.read_text()
    uploads = store.uploads()
    # Each archive with its record, and the Windows target's installer.
    assert len(uploads) == 2 * len(THREE) + 1
    assert all("--metadata" in call for call in uploads)
    types = {
        path.name: json.loads(path.read_text())["content_type"]
        for path in (
            store.root / ".meta" / BUCKET / f"crystal-lattice-cli/{COMMIT}/darwin-arm64"
        ).iterdir()
    }
    assert types == {
        "crystal-lattice-python-runtime-v0.2.5-darwin-arm64.tar.gz": "application/octet-stream",
        "record.json": "application/json",
    }


def test_storing_again_is_quiet_for_the_same_digest_and_refuses_another(
    store: Store,
) -> None:
    build_fake(store.repo, COMMIT, "darwin-arm64", b"first")

    first = build_store.put(store.repo, COMMIT, bucket=BUCKET)
    again = build_store.put(store.repo, COMMIT, bucket=BUCKET)
    assert first == again
    assert len(store.uploads()) == 2

    build_fake(store.repo, COMMIT, "darwin-arm64", b"second")
    with pytest.raises(release_base.ReleaseError) as refused:
        build_store.put(store.repo, COMMIT, bucket=BUCKET)
    assert "another digest" in str(refused.value)

    replaced = build_store.put(store.repo, COMMIT, bucket=BUCKET, replace=True)
    assert replaced["stored"] == {"darwin-arm64": digest(b"second")}
    assert build_store.stored_record(BUCKET, COMMIT, "darwin-arm64") is not None
    assert (
        store.object(
            f"crystal-lattice-cli/{COMMIT}/darwin-arm64/"
            "crystal-lattice-python-runtime-v0.2.5-darwin-arm64.tar.gz"
        ).read_bytes()
        == b"second"
    )


def test_nothing_counts_as_built_without_a_matching_record(store: Store) -> None:
    archive = build_fake(store.repo, COMMIT, "darwin-arm64")
    archive.write_bytes(b"changed after the record")
    with pytest.raises(release_base.ReleaseError) as changed:
        build_store.put(store.repo, COMMIT, bucket=BUCKET)
    assert "not the archive its record describes" in str(changed.value)

    (archive.parent / "record.json").unlink()
    with pytest.raises(release_base.ReleaseError) as unrecorded:
        build_store.put(store.repo, COMMIT, bucket=BUCKET, targets=["darwin-arm64"])
    assert "nothing counts as built" in str(unrecorded.value)
    assert store.calls() == []
    # Asked for nothing in particular, there is nothing to store.
    assert build_store.put(store.repo, COMMIT, bucket=BUCKET)["stored"] == {}
    assert store.calls() == []


def test_a_dry_run_touches_nothing_and_says_what_it_would_do(store: Store) -> None:
    build_fake(store.repo, COMMIT, "darwin-arm64")
    said: list[str] = []

    build_store.put(store.repo, COMMIT, bucket=BUCKET, dry_run=True, log=said.append)

    assert store.calls() == []
    assert said == [
        "darwin-arm64: would store "
        "crystal-lattice-python-runtime-v0.2.5-darwin-arm64.tar.gz "
        f"({digest(b'archive')[:12]}...)"
    ]


def test_only_the_targets_asked_for_are_stored(store: Store) -> None:
    for target in THREE:
        build_fake(store.repo, COMMIT, target)

    result = build_store.put(
        store.repo, COMMIT, bucket=BUCKET, targets=["windows-arm64", "darwin-amd64"]
    )

    assert list(result["stored"]) == ["darwin-amd64", "windows-arm64"]
    assert not store.object(f"crystal-lattice-cli/{COMMIT}/darwin-arm64").exists()


def test_what_is_fetched_is_verified_and_what_is_missing_is_named(
    store: Store, tmp_path: Path
) -> None:
    for target in THREE:
        build_fake(store.repo, COMMIT, target)
    build_store.put(store.repo, COMMIT, bucket=BUCKET)

    fetched = tmp_path / "fetched"
    missing = build_store.get(COMMIT, fetched, bucket=BUCKET, targets=THREE)

    assert missing == []
    assert build_store.verify_fetched(fetched, COMMIT, THREE) == {
        "version": "0.2.5",
        "targets": list(THREE),
    }
    assert (fetched / "windows-arm64" / "record.json").is_file()
    assert build_store.get(
        COMMIT, tmp_path / "elsewhere", bucket=BUCKET, targets=THREE + ("linux-amd64",)
    ) == ["linux-amd64"]
    with pytest.raises(release_base.ReleaseError) as tampered:
        (fetched / "darwin-arm64").joinpath(
            "crystal-lattice-python-runtime-v0.2.5-darwin-arm64.tar.gz"
        ).write_bytes(b"something else")
        build_store.verify_fetched(fetched, COMMIT, THREE)
    assert "darwin-arm64" in str(tampered.value)


def test_a_copy_that_fails_once_is_tried_again_and_one_that_keeps_failing_names_its_reason(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A copy from the store fails now and then for no reason the store
    gives: it is tried again, and nothing is reported. One that keeps failing
    is named with its reason, not as an archive the store lacks."""

    build_fake(store.repo, COMMIT, "linux-amd64")
    build_store.put(store.repo, COMMIT, bucket=BUCKET)
    monkeypatch.setattr(build_store.time, "sleep", lambda seconds: None)
    real = build_store.aws
    failures = {"linux-amd64": 1}

    def flaky(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        if args[:2] == ("s3", "cp") and args[3].rstrip("/").endswith("/linux-amd64"):
            if failures["linux-amd64"] > 0:
                failures["linux-amd64"] -= 1
                return subprocess.CompletedProcess(
                    args, 1, "", "download failed: … An error occurred (RequestTimeout)"
                )
        return real(*args, check=check)

    monkeypatch.setattr(build_store, "aws", flaky)

    fetched = tmp_path / "fetched"
    assert (
        build_store.get(COMMIT, fetched, bucket=BUCKET, targets=("linux-amd64",)) == []
    )
    assert (fetched / "linux-amd64" / "record.json").is_file()

    failures["linux-amd64"] = build_store.FETCH_ATTEMPTS + 1
    missing = build_store.get(
        COMMIT, tmp_path / "again", bucket=BUCKET, targets=("linux-amd64",)
    )
    assert missing == [
        "linux-amd64 (could not be fetched: download failed: … An error occurred (RequestTimeout))"
    ]


def test_status_is_complete_only_with_every_archive_and_the_tests(
    store: Store,
) -> None:
    build_fake(store.repo, COMMIT, "darwin-arm64")
    build_store.put(store.repo, COMMIT, bucket=BUCKET)

    partial = build_store.status(COMMIT, bucket=BUCKET, targets=THREE)
    assert partial["complete"] is False
    assert partial["tests"] is None
    assert partial["targets"]["darwin-arm64"]["state"] == "stored"
    assert partial["targets"]["darwin-arm64"]["version"] == "0.2.5"
    assert partial["targets"]["darwin-amd64"] == {"state": "missing"}

    for target in THREE[1:]:
        build_fake(store.repo, COMMIT, target)
        build_store.put(store.repo, COMMIT, bucket=BUCKET)
    almost = build_store.status(COMMIT, bucket=BUCKET, targets=THREE)
    assert almost["complete"] is False

    recorded = build_store.put_tests(
        COMMIT, {"result": "passed", "workflow": {"run_id": "42"}}, bucket=BUCKET
    )
    assert recorded["commit"] == COMMIT
    complete = build_store.status(COMMIT, bucket=BUCKET, targets=THREE)
    assert complete["complete"] is True
    assert complete["tests"] == {
        "schema": 1,
        "commit": COMMIT,
        "result": "passed",
        "workflow": {"run_id": "42"},
    }

    # A record whose archive is gone does not count.
    store.object(
        f"crystal-lattice-cli/{COMMIT}/darwin-amd64/"
        "crystal-lattice-python-runtime-v0.2.5-darwin-amd64.tar.gz"
    ).unlink()
    damaged = build_store.status(COMMIT, bucket=BUCKET, targets=THREE)
    assert damaged["targets"]["darwin-amd64"]["state"] == "record only"
    assert damaged["complete"] is False


def test_the_bucket_comes_from_the_option_the_variable_then_the_stack(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    environ: dict[str, str] = {}

    assert build_store.resolve_bucket("named", "prod", environ) == "named"

    environ[build_store.BUCKET_VARIABLE] = "from-the-variable"
    assert build_store.resolve_bucket(None, "prod", environ) == "from-the-variable"

    with pytest.raises(release_base.ReleaseError) as no_stack:
        build_store.resolve_bucket(None, "test", {})
    assert "the stack of the test profile cannot be read" in str(no_stack.value)

    monkeypatch.setenv("FAKE_STACK_BUCKET", "from-the-stack")
    assert build_store.resolve_bucket(None, "test", {}) == "from-the-stack"
    asked = [call for call in store.calls() if call[0] == "cloudformation"]
    assert asked[-1][asked[-1].index("--stack-name") + 1] == (
        "crystal-lattice-cli-downloads-test"
    )


def test_the_command_stores_fetches_and_reports(
    store: Store, capsys: pytest.CaptureFixture[str]
) -> None:
    build_fake(store.repo, COMMIT, "darwin-arm64")

    assert (
        release_cli.main(
            [
                "store",
                "put",
                "--repo",
                str(store.repo),
                "--sha",
                COMMIT,
                "--bucket",
                BUCKET,
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["stored"] == {
        "darwin-arm64": digest(b"archive")
    }

    assert (
        # A full commit id is asked of the store without a repository.
        release_cli.main(["store", "status", "--sha", COMMIT, "--bucket", BUCKET])
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["commit"] == COMMIT
    assert report["complete"] is False

    assert release_cli.main(["store", "get", "--sha", COMMIT, "--bucket", BUCKET]) == 0
    fetched = json.loads(capsys.readouterr().out.splitlines()[-1])
    # Without --repo the command works on the test's repository, never on the
    # checkout the tests run in.
    assert fetched["directory"] == str(release_base.release_dir(store.repo, COMMIT))
    assert fetched["missing"] == [
        "linux-amd64",
        "linux-arm64",
        "darwin-amd64",
        "windows-amd64",
        "windows-arm64",
    ]
    assert fetched["verified"] is None

    assert (
        release_cli.main(
            [
                "store",
                "status",
                "--sha",
                COMMIT,
                "--bucket",
                BUCKET,
                "--targets",
                "nope",
            ]
        )
        == 1
    )
    assert "unknown target(s)" in capsys.readouterr().err


def test_a_full_commit_id_the_repository_does_not_have_can_be_asked_of_the_store(
    store: Store,
) -> None:
    assert release_base.commit_of(store.repo, COMMIT) == COMMIT
    with pytest.raises(release_base.ReleaseError) as refused:
        release_base.commit_of(store.repo, "abcdef0")
    assert "has no commit 'abcdef0'" in str(refused.value)


def test_a_commit_with_nothing_in_the_store_is_only_missing(store: Store) -> None:
    """The first question about a new commit meets an empty store; version 1
    of the AWS CLI answers an empty prefix without "Contents"."""

    report = build_store.status(COMMIT, bucket=BUCKET)

    assert report["complete"] is False
    assert report["tests"] is None
    assert all(state == {"state": "missing"} for state in report["targets"].values())
    assert len(report["targets"]) == 6


def test_a_windows_target_is_stored_with_its_installer_and_checked_against_it(
    store: Store,
) -> None:
    """The installer is the archive's sibling (from 0.2.8): it is stored
    with the archive, a store that lacks it holds the archive only, and one
    that is not the file the record describes cannot count as built."""

    build_fake(store.repo, COMMIT, "windows-arm64")
    build_store.put(store.repo, COMMIT, bucket=BUCKET)
    stored = build_store.stored_record(BUCKET, COMMIT, "windows-arm64")
    assert stored is not None and "installer" in stored
    installer = store.object(
        f"crystal-lattice-cli/{COMMIT}/windows-arm64/"
        "crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe"
    )
    assert installer.read_bytes() == b"installer"
    report = build_store.status(COMMIT, bucket=BUCKET)
    assert report["targets"]["windows-arm64"]["state"] == "stored"
    assert report["targets"]["windows-arm64"]["installer"]["name"] == installer.name

    installer.unlink()
    report = build_store.status(COMMIT, bucket=BUCKET)
    assert report["targets"]["windows-arm64"]["state"] == "archive only"
    assert report["complete"] is False
    assert [
        item
        for item in release_cli.missing_of(report)
        if item.startswith("windows-arm64")
    ] == ["windows-arm64 (archive only)"]

    # The local file is what is checked before a store takes it.
    (
        release_base.release_dir(store.repo, COMMIT) / "windows-arm64" / installer.name
    ).write_bytes(b"another program")
    with pytest.raises(
        release_base.ReleaseError, match="is not the installer its record describes"
    ):
        build_store.built_in(
            release_base.release_dir(store.repo, COMMIT) / "windows-arm64",
            COMMIT,
            "windows-arm64",
        )


def test_a_windows_target_built_without_its_installer_is_not_released(
    store: Store,
) -> None:
    """A commit built before the installers were the tool's own (0.2.7)
    stays in the store as it was, and is named as not releaseable."""

    build_fake(store.repo, COMMIT, "windows-amd64", installer=False)
    build_store.put(store.repo, COMMIT, bucket=BUCKET)
    report = build_store.status(COMMIT, bucket=BUCKET)
    assert report["targets"]["windows-amd64"] == {
        "state": "stored without its installer",
        "archive": report["targets"]["windows-amd64"]["archive"],
        "builder": report["targets"]["windows-amd64"]["builder"],
        "version": "0.2.5",
    }
    assert report["complete"] is False
    assert [
        item
        for item in release_cli.missing_of(report)
        if item.startswith("windows-amd64")
    ] == ["windows-amd64 (stored without its installer)"]
