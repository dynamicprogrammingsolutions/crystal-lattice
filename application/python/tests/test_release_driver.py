"""The release side of the release command: the plan, the driver, releasing
a stored commit, and publishing it.

GitHub and AWS are replaced by ``fixtures/fake_gh_release.py`` and
``fixtures/fake_aws_store.py``; the repository, its tags, its bare remote,
the archives and the digests are real.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "application" / "python" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_store  # type: ignore[import-not-found]  # noqa: E402
import release_base  # type: ignore[import-not-found]  # noqa: E402
import release_cli  # type: ignore[import-not-found]  # noqa: E402

from test_build_store import BUCKET, Store, build_fake  # noqa: E402

TAG = "crystal-lattice-cli-v0.2.5"
COMMIT_FULL = "b289b181d23315dfcbf35e015aa44959e952d8d7"
COMMIT12 = COMMIT_FULL[:12]
EVERY_TARGET = tuple(release_base.TARGETS)
SLUG = "example/crystal-lattice"


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Release Test",
            "-c",
            "user.email=release@test.invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def fake_executable(bin_dir: Path, name: str, module: str) -> None:
    (bin_dir / name).write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT / 'application' / 'python' / 'tests' / 'fixtures')!r})\n"
        f"import {module}\n"
        f"sys.exit({module}.main(sys.argv[1:]))\n"
    )
    os.chmod(bin_dir / name, 0o755)


class Hub(Store):
    """The fake bucket, a fake GitHub, and a repository with a version, the
    real presets, and a bare ``origin``."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        super().__init__(tmp_path, monkeypatch)
        # The command's default repository is this one, never the checkout
        # the tests run in: nothing a test does may touch its build directory.
        monkeypatch.setattr(release_cli, "ROOT", self.repo)
        # This repository has no origin to ask: its commit counts as pushed
        # (GitHub builds it there); a test of the guard says otherwise.
        monkeypatch.setattr(
            release_cli, "commit_is_on_origin", lambda repo, commit: True
        )
        self.state = tmp_path / "gh-state.json"
        self.gh_log = tmp_path / "gh.log"
        fake_executable(tmp_path / "bin", "gh", "fake_gh_release")
        monkeypatch.setenv("FAKE_GH_STATE", str(self.state))
        monkeypatch.setenv("FAKE_GH_LOG", str(self.gh_log))
        monkeypatch.setenv("GITHUB_REPOSITORY", SLUG)
        # The plan looks at the download domain; the tests point it at a
        # loopback port nothing listens on, so the look reports a domain
        # that does not answer and no test reaches the network.
        monkeypatch.setenv("CLI_DOWNLOADS_BASE_URL", "http://127.0.0.1:9")
        monkeypatch.setenv("MANAGE_DOWNLOADS_BASE_URL", "http://127.0.0.1:9")
        # No machine named in the developer's shell is probed by a plan.
        for name in list(os.environ):
            if name.startswith("CRYSTAL_LATTICE_") and "_BUILD_" in name:
                monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(release_cli.time, "sleep", lambda seconds: None)

        (self.repo / "application" / "python").mkdir(parents=True)
        (self.repo / "application" / "python" / "pyproject.toml").write_text(
            '[project]\nname = "crystal-lattice-cli"\nversion = "0.2.5"\n'
            '[tool.crystal-lattice]\nversion = "0.2.5"\nbuild = 1\n'
        )
        shutil.copytree(ROOT / "release-presets", self.repo / "release-presets")
        git(self.repo, "-c", "init.defaultBranch=main", "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "One commit")
        self.remote = tmp_path / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        git(self.repo, "remote", "add", "origin", str(self.remote))
        self.commit = git(self.repo, "rev-parse", "HEAD")

    def gh_calls(self) -> list[str]:
        """Every GitHub call as one line, without ``gh``."""

        if not self.gh_log.exists():
            return []
        return [
            " ".join(json.loads(line)) for line in self.gh_log.read_text().splitlines()
        ]

    def store_everything(self) -> None:
        for target in EVERY_TARGET:
            build_fake(self.repo, self.commit, target, target.encode())
        build_store.put(self.repo, self.commit, bucket=BUCKET)

    def preset(self, name: str, local: tuple[str, ...], rest: str = "github") -> None:
        """A preset: the targets of ``local`` here, every other target on
        ``rest``."""

        (self.repo / "release-presets" / "cli" / f"{name}.json").write_text(
            json.dumps(
                {
                    "description": "Written by a test.",
                    "targets": {
                        target: (
                            {"where": "local"} if target in local else {"where": rest}
                        )
                        for target in EVERY_TARGET
                    },
                }
            )
        )


@pytest.fixture
def hub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Hub:
    return Hub(tmp_path, monkeypatch)


def command(hub: Hub, *args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = release_cli.main([*args, "--repo", str(hub.repo)])
    return code, out.getvalue(), err.getvalue()


def last_json(output: str) -> dict[str, Any]:
    lines = [line for line in output.splitlines() if line.startswith("{")]
    assert lines, output
    return json.loads(lines[-1])


def test_the_plan_says_where_each_target_is_built_and_what_is_stored(
    hub: Hub,
) -> None:
    build_fake(hub.repo, hub.commit, "linux-amd64")
    build_store.put(hub.repo, hub.commit, bucket=BUCKET)

    code, out, err = command(hub, "plan", "--bucket", BUCKET)

    assert code == 0, err
    plan = last_json(out)
    assert plan["commit"] == hub.commit
    assert plan["version"] == "0.2.5"
    assert plan["preset"]["name"] == "default"
    assert plan["targets"]["darwin-amd64"] == {
        "where": "local",
        "via": "rosetta",
        "available": True,
        "stored": False,
        "built_here": False,
    }
    assert plan["targets"]["linux-amd64"]["stored"] is True
    assert plan["targets"]["linux-amd64"]["built_here"] is True
    assert plan["targets"]["windows-arm64"]["where"] == "machine"
    assert plan["targets"]["windows-arm64"]["available"] is True

    code, out, err = command(hub, "plan", "--targets", "linux-amd64", "--without-store")
    assert code == 0, err
    assert sorted(last_json(out)["targets"]) == ["linux-amd64"]


def test_the_plan_says_whether_the_commit_can_be_released(hub: Hub) -> None:
    """``release`` in the plan: what stops a release (the store), what this
    machine could build (a machine that is not named), and that a complete
    store with a free tag is ready."""

    code, out, err = command(hub, "plan", "--bucket", BUCKET)
    assert code == 0, err
    report = last_json(out)["release"]
    assert report["ready"] is False and len(report["blocking"]) == 1
    assert "darwin-arm64 (missing)" in report["blocking"][0]
    # The repository's tests are not a build's to run or record (2026-12-29).
    assert "tests" not in report["blocking"][0]
    # What is left to build elsewhere is looked at; it stops no release.
    assert report["buildable_now"] is False
    machine = next(
        check
        for check in report["checks"]
        if check["name"] == "this machine can build windows-arm64 (machine)"
    )
    assert machine["ok"] is False
    assert "no machine is named for windows-arm64" in machine["detail"]
    assert report["checks"][1]["detail"] == (
        "[project] version says 0.2.5, as the declared release spells it"
    )
    assert report["checks"][2]["detail"] == "crystal-lattice-cli-v0.2.5 is free"
    assert report["checks"][3]["ok"] is None  # the loopback port does not answer

    hub.store_everything()

    code, out, err = command(hub, "plan", "--bucket", BUCKET)
    report = last_json(out)["release"]
    assert report["ready"] is True and report["blocking"] == []
    assert report["buildable_now"] is True

    code, out, err = command(hub, "plan", "--bucket", BUCKET, "--without-store")
    assert code == 0, err
    assert last_json(out)["release"] is None


def test_the_status_names_what_is_stored_and_what_is_built_here(hub: Hub) -> None:
    hub.store_everything()

    code, out, err = command(hub, "status", "--bucket", BUCKET)

    assert code == 0, err
    report = last_json(out)
    assert report["version"] == "0.2.5"
    assert report["store"]["complete"] is True
    assert sorted(report["built_here"]) == sorted(EVERY_TARGET)


@pytest.fixture
def release_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Apple key is named, as a release build here requires (RBC-130);
    the tests that use it build through a stand-in."""

    for name in (
        "CRYSTAL_APPLE_KEY_ID",
        "CRYSTAL_APPLE_ISSUER_ID",
        "CRYSTAL_APPLE_KEY_PATH",
    ):
        monkeypatch.setenv(name, "stand-in")


def test_a_dry_run_prints_what_the_driver_would_do_and_does_nothing(
    hub: Hub,
) -> None:
    # The default preset names a machine for Windows ARM64: without one
    # named, the driver says which target waits for it.
    code, out, err = command(hub, "run", "--bucket", BUCKET, "--dry-run")
    assert code == 1
    assert "windows-arm64 is built on a machine: give --machine user@host" in err

    code, out, err = command(
        hub, "run", "--bucket", BUCKET, "--dry-run", "--machine", "builder@vm.example"
    )
    assert code == 0, err
    assert "darwin-arm64: would build here" in out
    assert "darwin-amd64: would build here" in out
    workspace = "C:\\crystal-lattice-build\\cli-" + hub.commit[:12]
    machine_lines = [
        line
        for line in out.splitlines()
        if "vm.example" in line and not line.startswith("{")
    ]
    assert machine_lines == [
        f'ssh builder@vm.example: if exist "{workspace}" rmdir /s /q …; mkdir',
        f"git archive {hub.commit[:12]} | ssh builder@vm.example tar -xf - -C "
        f'"{workspace}"',
        f"the command's files | ssh builder@vm.example tar -xf - -C " f'"{workspace}"',
        "ssh builder@vm.example powershell: python "
        "application/python/scripts/release_cli.py build --target windows-arm64 "
        f"--sha {hub.commit} --source . --environment machine",
        f'ssh builder@vm.example: tar -C "{workspace}\\build\\release" -cf - '
        f"{hub.commit[:12]}/windows-arm64",
    ]
    assert last_json(out)["machines"] == {
        "windows-arm64": {
            "machine": "builder@vm.example",
            "workspace": workspace,
        }
    }
    assert hub.gh_calls() == []

    hub.preset("here", local=("darwin-arm64", "darwin-amd64"))
    code, out, err = command(
        hub, "run", "--bucket", BUCKET, "--dry-run", "--preset", "here"
    )

    assert code == 0, err
    assert "darwin-arm64: would build here" in out
    assert "darwin-amd64: would build here" in out
    dispatched = [
        line for line in out.splitlines() if line.startswith("gh workflow run")
    ]
    assert dispatched == [
        f"gh workflow run {release_cli.BUILD_WORKFLOW} --repo {SLUG} "
        f"--ref {release_cli.TOOLING_REF} -f sha={hub.commit} -f preset=here "
        "-f targets=linux-amd64,linux-arm64,windows-amd64,windows-arm64"
    ]
    assert hub.gh_calls() == []
    assert last_json(out)["workflow"]["dispatched"] is False


def test_the_driver_builds_here_dispatches_the_rest_and_reports_the_store(
    hub: Hub, monkeypatch: pytest.MonkeyPatch, release_key: None
) -> None:
    built: list[str] = []

    def recording(args: Any) -> dict[str, Any]:
        built.append(args.target)
        assert args.environment == "local"
        assert args.sha == hub.commit
        # Every option of the build command is there: the driver once passed a
        # hand-made namespace that lacked one the build reads.
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="command")
        release_cli.add_build_parser(commands)
        options = vars(commands.choices["build"].parse_args(["--target", args.target]))
        assert options.keys() <= vars(args).keys()
        build_fake(hub.repo, hub.commit, args.target)
        return {}

    monkeypatch.setattr(release_cli, "build", recording)
    hub.preset("here", local=("darwin-arm64",))
    # Already stored: not built again.
    build_fake(hub.repo, hub.commit, "linux-amd64")
    build_store.put(hub.repo, hub.commit, bucket=BUCKET, targets=["linux-amd64"])

    code, out, err = command(hub, "run", "--bucket", BUCKET, "--preset", "here")

    assert code == 0, err
    result = last_json(out)
    assert built == ["darwin-arm64"]
    assert result["stored"] == ["darwin-arm64"]
    # What was built here is in the store, as GitHub's targets will be.
    assert result["store"]["targets"]["darwin-arm64"]["state"] == "stored"
    assert result["workflow"] == {"dispatched": True, "run_id": "1"}
    calls = hub.gh_calls()
    # What is already stored is not built again; the run is found by what
    # appeared since the list before the dispatch.
    assert calls[0].startswith(
        f"run list --repo {SLUG} --workflow {release_cli.BUILD_WORKFLOW}"
    )
    assert (
        f"workflow run {release_cli.BUILD_WORKFLOW} --repo {SLUG} "
        f"--ref {release_cli.TOOLING_REF} -f sha={hub.commit} -f preset=here "
        # darwin-amd64 is a GitHub target of this preset; linux-amd64 is stored.
        "-f targets=linux-arm64,darwin-amd64,windows-amd64,windows-arm64" in calls
    )
    assert f"run watch 1 --repo {SLUG} --exit-status" in calls
    assert len(calls) == 4
    assert result["store"]["targets"]["linux-amd64"]["state"] == "stored"
    assert result["store"]["complete"] is False


def test_release_refuses_a_commit_that_is_not_completely_in_the_store(
    hub: Hub,
) -> None:
    build_fake(hub.repo, hub.commit, "darwin-arm64")
    build_store.put(hub.repo, hub.commit, bucket=BUCKET)

    code, out, err = command(hub, "release", "--bucket", BUCKET)

    assert code == 1
    assert "does not hold a complete build" in err
    assert "linux-amd64 (missing)" in err
    assert "tests" not in err
    assert hub.gh_calls() == []


def test_a_python_spelling_edited_by_hand_stops_plan_and_release(hub: Hub) -> None:
    """RBC-134: `[project] version` is generated from the declared pair. A
    commit whose field was edited by hand would ship a program whose
    --version lies, so the plan names the stale spelling among the checks
    that stop a release, and the release refuses with the same words —
    the store being complete."""

    pyproject = hub.repo / "application" / "python" / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text(encoding="utf-8").replace(
            '[project]\nname = "crystal-lattice-cli"\nversion = "0.2.5"\n',
            '[project]\nname = "crystal-lattice-cli"\nversion = "0.2.5.post2"\n',
        ),
        encoding="utf-8",
    )
    git(hub.repo, "commit", "-q", "-am", "A stale spelling")
    hub.commit = git(hub.repo, "rev-parse", "HEAD")
    hub.store_everything()

    code, out, err = command(hub, "plan", "--bucket", BUCKET)
    assert code == 0, err
    report = last_json(out)["release"]
    assert report["ready"] is False
    assert len(report["blocking"]) == 1
    assert "the Python spelling is stale" in report["blocking"][0]
    assert "[project] version says '0.2.5.post2'" in report["blocking"][0]
    assert "the declared release 0.2.5 spells it 0.2.5" in report["blocking"][0]
    assert "npm run cli:release:version" in report["blocking"][0]

    code, out, err = command(hub, "release", "--bucket", BUCKET)
    assert code == 1
    assert "the Python spelling is stale" in err
    assert hub.gh_calls() == []


def test_release_of_a_tag_that_exists_starts_the_release_workflow(hub: Hub) -> None:
    hub.store_everything()
    git(hub.repo, "tag", TAG, hub.commit)
    # Existing means on the origin: that is where the workflow's checkout
    # looks for it.
    git(hub.repo, "push", "origin", f"refs/tags/{TAG}")

    code, out, err = command(hub, "release", "--bucket", BUCKET)

    assert code == 0, err
    result = last_json(out)
    assert result["existed"] is True
    assert result["workflow"] == {"dispatched": True, "run_id": "1"}
    calls = hub.gh_calls()
    assert calls[0].startswith(
        f"run list --repo {SLUG} --workflow {release_cli.RELEASE_WORKFLOW}"
    )
    assert (
        f"workflow run {release_cli.RELEASE_WORKFLOW} --repo {SLUG} "
        f"--ref {release_cli.TOOLING_REF} -f tag={TAG}" in calls
    )
    assert f"run watch 1 --repo {SLUG} --exit-status" in calls
    assert len(calls) == 4


def test_release_of_a_tag_that_is_only_local_pushes_it(hub: Hub) -> None:
    # A tag made for a rehearsal is not on the origin; the first real release
    # dispatched a run for it, and the workflow's checkout found no tag.
    hub.store_everything()
    git(hub.repo, "tag", TAG, hub.commit)
    assert release_cli.remote_tag(hub.repo, TAG) is None
    # The run the tag's push starts on GitHub, as it will appear.
    hub.state.write_text(
        json.dumps(
            {
                "releases": {},
                "runs": [
                    {
                        "databaseId": "7",
                        "workflow": release_cli.RELEASE_WORKFLOW,
                        "event": "push",
                        "commit": hub.commit,
                        "inputs": {},
                    }
                ],
            }
        )
    )

    code, out, err = command(hub, "release", "--bucket", BUCKET)

    assert code == 0, err
    assert release_cli.remote_tag(hub.repo, TAG) == hub.commit
    assert last_json(out)["existed"] is False
    assert not any(call.startswith("workflow run") for call in hub.gh_calls())


def test_release_refuses_a_local_tag_that_names_another_commit(hub: Hub) -> None:
    hub.store_everything()
    git(hub.repo, "commit", "--allow-empty", "-m", "another commit")
    git(hub.repo, "tag", TAG, "HEAD")

    code, out, err = command(hub, "release", "--bucket", BUCKET, "--sha", hub.commit)

    assert code == 1
    assert "names another commit" in err
    assert release_cli.remote_tag(hub.repo, TAG) is None


def test_release_of_a_commit_without_a_tag_tags_and_pushes_it(hub: Hub) -> None:
    hub.store_everything()
    # The run the tag's push starts on GitHub, as it will appear.
    hub.state.write_text(
        json.dumps(
            {
                "releases": {},
                "runs": [
                    {
                        "databaseId": "7",
                        "workflow": release_cli.RELEASE_WORKFLOW,
                        "event": "push",
                        "commit": hub.commit,
                        "inputs": {},
                    }
                ],
            }
        )
    )

    code, out, err = command(hub, "release", "--bucket", BUCKET)

    assert code == 0, err
    assert git(hub.remote, "tag", "-l") == TAG
    assert git(hub.repo, "rev-parse", f"{TAG}^{{commit}}") == hub.commit
    assert last_json(out)["workflow"] == {"dispatched": True, "run_id": "7"}
    assert [call for call in hub.gh_calls() if call.startswith("workflow run")] == []
    assert f"run watch 7 --repo {SLUG} --exit-status" in hub.gh_calls()


def test_release_refuses_when_an_archive_declares_another_version_than_the_commit(
    hub: Hub,
) -> None:
    hub.store_everything()
    # A record that says another version than the commit declares.
    folder = release_base.release_dir(hub.repo, hub.commit) / "linux-amd64"
    record = release_base.read_json(folder / "record.json")
    record["version"] = "9.9.9"
    release_base.write_json(folder / "record.json", record)
    build_store.upload(
        BUCKET,
        hub.commit,
        "linux-amd64",
        "record.json",
        path=folder / "record.json",
        content_type="application/json",
    )

    code, out, err = command(hub, "release", "--bucket", BUCKET)

    assert code == 1
    assert "declare version 9.9.9, the commit declares 0.2.5" in err
    assert hub.gh_calls() == []


def test_a_publish_dry_run_takes_the_archives_and_the_installers_from_the_store_and_prints_the_rest(
    hub: Hub,
) -> None:
    hub.store_everything()
    git(hub.repo, "tag", TAG, hub.commit)

    code, out, err = command(
        hub, "publish-from-store", "--bucket", BUCKET, "--tag", TAG, "--dry-run"
    )

    assert code == 0, err
    result = last_json(out)
    assets = Path(result["assets"])
    assert sorted(path.name for path in assets.iterdir()) == (
        release_cli.expected_assets("0.2.5")
    )
    assert all(path.read_bytes() for path in assets.iterdir())
    commands = result["github"]["commands"]
    assert [
        "release",
        "create",
        TAG,
        "--repo",
        SLUG,
        "--verify-tag",
        "--draft",
        "--generate-notes",
    ] in commands
    upload = next(
        command for command in commands if command[:2] == ["release", "upload"]
    )
    assert upload[2] == TAG
    assert upload[-3:] == ["--repo", SLUG, "--clobber"]
    assert sorted(
        Path(path).name for path in upload[3:-3]
    ) == release_cli.expected_assets("0.2.5")
    assert [command[:2] for command in commands].count(["release", "upload"]) == 1
    assert [
        "release",
        "edit",
        TAG,
        "--repo",
        SLUG,
        "--draft=false",
        "--latest",
    ] in commands
    publisher = [
        line
        for line in out.splitlines()
        if line.startswith("bash ") and "publish-assets.sh" in line
    ]
    assert len(publisher) == 1
    assert "--assets-dir " + str(assets) in publisher[0]
    assert publisher[0].split(" --assets-dir ")[0].endswith("--version 0.2.5")
    assert publisher[0].endswith("--profile prod")
    # The commit's sources were checked out for the installers, and removed.
    assert not (hub.repo / "tmp" / f"release-src-{hub.commit[:12]}").exists()
    # Only the look-up of the release, which changes nothing.
    assert hub.gh_calls() == [f"release view {TAG} --repo {SLUG}"]


def test_a_draft_publish_stops_before_the_release_and_the_domain(hub: Hub) -> None:
    hub.store_everything()
    git(hub.repo, "tag", TAG, hub.commit)

    code, out, err = command(
        hub,
        "publish-from-store",
        "--bucket",
        BUCKET,
        "--tag",
        TAG,
        "--draft",
        "--dry-run",
    )

    assert code == 0, err
    result = last_json(out)
    assert result["github"]["draft"] is True
    assert not any(
        command[:2] == ["release", "edit"] for command in result["github"]["commands"]
    )
    assert "publish-assets.sh" not in out
    assert hub.gh_calls() == [f"release view {TAG} --repo {SLUG}"]


def test_publish_refuses_a_tag_whose_version_the_commit_does_not_declare(
    hub: Hub,
) -> None:
    hub.store_everything()
    git(hub.repo, "tag", "crystal-lattice-cli-v9.9.9", hub.commit)

    code, out, err = command(
        hub,
        "publish-from-store",
        "--bucket",
        BUCKET,
        "--tag",
        "crystal-lattice-cli-v9.9.9",
        "--dry-run",
    )

    assert code == 1
    assert "the tag names version 9.9.9, the commit declares 0.2.5" in err
    assert hub.gh_calls() == []


def test_a_repeated_release_leaves_the_assets_it_uploaded_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub names the assets it holds with their sizes; those that are
    there with the same size are not sent again."""

    assets = tmp_path / "assets"
    assets.mkdir()
    names = ["a.tar.gz", "b.tar.gz", "c.tar.gz"]
    for index, name in enumerate(names):
        (assets / name).write_bytes(b"x" * (index + 1))

    def answering(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        assert args[:5] == ("release", "view", "v1", "--repo", "o/r") or args[:2] == (
            "release",
            "view",
        ), args
        held = [
            {"name": "a.tar.gz", "size": 1},
            {"name": "b.tar.gz", "size": 9},  # another size than the file's
        ]
        return subprocess.CompletedProcess(args, 0, json.dumps({"assets": held}), "")

    monkeypatch.setattr(release_cli, "gh", answering)

    assert release_cli.assets_to_send("v1", assets, names, "o/r", dry_run=False) == [
        "b.tar.gz",
        "c.tar.gz",
    ]
    assert release_cli.assets_to_send("v1", assets, names, "o/r", dry_run=True) == names


def test_the_github_release_is_created_filled_checked_and_published(
    hub: Hub, tmp_path: Path
) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    expected = release_cli.expected_assets("0.2.5")
    for name in expected:
        (assets / name).write_bytes(b"archive")

    done = release_cli.release_on_github(TAG, assets, SLUG, draft=False, dry_run=False)

    state = json.loads(hub.state.read_text())
    assert done["draft"] is False
    assert state["releases"][TAG] == {"draft": False, "assets": expected}
    calls = hub.gh_calls()
    assert sum(call.startswith("release create") for call in calls) == 1
    assert f"release edit {TAG} --repo {SLUG} --draft=false --latest" in calls

    # A second run uploads over the same release and creates none.
    release_cli.release_on_github(TAG, assets, SLUG, draft=True, dry_run=False)
    assert sum(call.startswith("release create") for call in hub.gh_calls()) == 1

    (assets / expected[0]).unlink()
    with pytest.raises(release_base.ReleaseError) as short:
        release_cli.release_on_github(TAG, assets, SLUG, draft=False, dry_run=False)
    assert "not the six archives and the two installers of the tag" in str(short.value)


def test_the_publisher_is_given_the_domains_variables_or_reads_the_profile(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    assets = tmp_path / "assets"
    here = release_cli.downloads_command(
        source, assets, "0.2.5", profile="test", environ={}
    )
    assert here[-2:] == ["--profile", "test"]
    assert here[:2] == [
        "bash",
        str(source / "deploy" / "aws-cli-downloads" / "publish-assets.sh"),
    ]

    variables = {
        "CLI_DOWNLOADS_BUCKET": "bucket",
        "CLI_DOWNLOADS_PREFIX": "crystal-lattice-cli",
        "CLI_DOWNLOADS_BASE_URL": "https://downloads.example.invalid",
        "CLI_DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID": "E123",
        "AWS_REGION": "eu-west-1",
    }
    workflow = release_cli.downloads_command(
        source, assets, "0.2.5", profile="prod", environ=variables
    )
    assert "--profile" not in workflow
    assert workflow[workflow.index("--bucket") + 1] == "bucket"
    assert workflow[workflow.index("--distribution-id") + 1] == "E123"
    assert (
        workflow[workflow.index("--base-url") + 1]
        == "https://downloads.example.invalid"
    )


def test_a_machine_is_named_by_an_option_or_by_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in list(os.environ):
        if name.startswith("CRYSTAL_LATTICE_"):
            monkeypatch.delenv(name)
    target = release_base.TARGETS["windows-arm64"]

    by_option = release_cli.machine_for_target(
        target, argparse.Namespace(machine="builder@vm.example:2222", known_hosts=None)
    )
    assert by_option is not None
    assert (by_option.user, by_option.host, by_option.port) == (
        "builder",
        "vm.example",
        2222,
    )
    assert by_option.system == "windows"
    assert by_option.workspace == "C:\\crystal-lattice-build"
    assert by_option.path("cli-abc123") == "C:\\crystal-lattice-build\\cli-abc123"
    assert release_cli.machine_workspace(by_option, "abc123") == (
        "C:\\crystal-lattice-build\\cli-abc123"
    )

    unnamed = argparse.Namespace(machine=None, known_hosts="keys")
    assert release_cli.machine_for_target(target, unnamed) is None
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST", "vm.internal")
    monkeypatch.setenv("CRYSTAL_LATTICE_WINDOWS_BUILD_USER", "builder")
    monkeypatch.setenv("CRYSTAL_LATTICE_BUILD_MACHINE", "anyone@anywhere")
    by_environment = release_cli.machine_for_target(target, unnamed)
    assert by_environment is not None
    # The system's own variables win over the one for any system.
    assert (by_environment.user, by_environment.host) == ("builder", "vm.internal")
    assert by_environment.known_hosts == "keys"
    linux = release_cli.machine_for_target(release_base.TARGETS["linux-amd64"], unnamed)
    assert linux is not None and (linux.user, linux.host) == ("anyone", "anywhere")
    # Linux's workspace is an expression of its shell, as the application's.
    assert linux.path("cli-abc123") == "$HOME/crystal-lattice-build/cli-abc123"

    with pytest.raises(release_base.ReleaseError, match="user and a host"):
        release_cli.machine_for_target(
            target, argparse.Namespace(machine="no-at-sign", known_hosts=None)
        )


def test_the_probe_of_a_machine_runs_no_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first real plan with a Windows machine to build on called it "not
    answering": the probe ran `true`, which cmd.exe does not have. A login
    with no command asks only whether SSH admits the account."""

    log = tmp_path / "ssh.log"
    (tmp_path / "bin").mkdir()
    ssh = tmp_path / "bin" / "ssh"
    ssh.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$@" >> "{log}"\n'
        'if [ -n "$FAKE_SSH_REFUSES" ]; then echo "Permission denied." >&2; exit 255; fi\n'
        "exit 0\n"
    )
    ssh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("FAKE_SSH_REFUSES", raising=False)
    machine = release_cli.Machine(user="builder", host="vm.example", port=2222)

    assert release_cli.machine_answers(machine) is None
    asked = log.read_text().splitlines()
    assert asked[-1] in ("ConnectTimeout=5", "BatchMode=yes"), asked
    assert not any(word in asked for word in ("true", "echo", "exit")), asked

    monkeypatch.setenv("FAKE_SSH_REFUSES", "1")
    complaint = release_cli.machine_answers(machine)
    assert complaint is not None
    assert "does not answer (Permission denied.)" in complaint
    assert "vm.example" not in complaint, "the address is not in the complaint"


def test_what_a_machine_streams_lands_where_builds_are_kept_and_is_checked(
    tmp_path: Path,
) -> None:
    """The machine's stream names the result from the root of the results
    (`<commit>/<target>/…`); unpacking it into the commit's own folder put it
    one level too deep on the first real build."""

    import hashlib
    import io
    import tarfile

    target = release_base.TARGETS["windows-arm64"]
    content = b"the archive as the machine built it"
    name = "crystal-lattice-python-runtime-v0.2.5-windows-arm64.zip"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for path, data in (
            (f"{COMMIT12}/windows-arm64/{name}", content),
            (
                f"{COMMIT12}/windows-arm64/record.json",
                json.dumps(
                    {
                        "schema": 1,
                        "target": "windows-arm64",
                        "commit": COMMIT_FULL,
                        "version": "0.2.5",
                        "archive": {
                            "name": name,
                            "sha256": hashlib.sha256(content).hexdigest(),
                            "bytes": len(content),
                        },
                        "builder": {"environment": "machine"},
                        "scenarios": [],
                    }
                ).encode(),
            ),
        ):
            info = tarfile.TarInfo(path)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    item = release_cli.receive_result(
        tmp_path, COMMIT_FULL, target, io.BytesIO(buffer.getvalue())
    )

    expected = release_base.release_dir(tmp_path, COMMIT_FULL) / "windows-arm64"
    assert item.archive == expected / name
    assert item.archive.read_bytes() == content
    assert item.sha256 == hashlib.sha256(content).hexdigest()
    assert not (expected / COMMIT12).exists()

    # A record that does not describe the archive it came with is refused.
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for path, data in (
            (f"{COMMIT12}/windows-arm64/{name}", b"something else"),
            (f"{COMMIT12}/windows-arm64/record.json", b"{}"),
        ):
            info = tarfile.TarInfo(path)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    with pytest.raises(release_base.ReleaseError, match="describes"):
        release_cli.receive_result(
            tmp_path / "elsewhere", COMMIT_FULL, target, io.BytesIO(buffer.getvalue())
        )


def test_the_machine_way_brings_the_result_back_from_the_commit_s_own_folder(
    hub: Hub, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real machine builds of 2026-12-25 and 2026-12-28 built the archive
    on the machine and then asked for it under the machine's default
    workspace twice (`Machine.path` put it in front of the finished
    workspace), so the fetch found nothing."""

    import hashlib
    import io
    import tarfile

    for member in release_cli.TOOLING:
        destination = hub.repo / member
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / member, destination)
    log = tmp_path / "ssh.log"
    received = tmp_path / "ssh-received.txt"
    asked = tmp_path / "ssh-asked-from.txt"
    result = tmp_path / "machine-result.tar"
    fake_executable(tmp_path / "bin", "ssh", "fake_ssh")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    for name, value in (
        ("FAKE_SSH_LOG", str(log)),
        ("FAKE_SSH_RECEIVED", str(received)),
        ("FAKE_SSH_FETCHED_FROM", str(asked)),
        ("FAKE_SSH_RESULT", str(result)),
        ("FAKE_SSH_EXIT", "0"),
    ):
        monkeypatch.setenv(name, value)

    # What the machine built, as its tar names it from the results' root.
    inside = tmp_path / "inside-the-machine"
    shutil.rmtree(inside, ignore_errors=True)
    content = b"built on the machine"
    name = "crystal-lattice-python-runtime-v0.2.5-windows-arm64.zip"
    folder = build_fake(inside, hub.commit, "windows-arm64", content).parent
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        tar.add(folder, arcname=f"{hub.commit[:12]}/{folder.name}")
    result.write_bytes(buffer.getvalue())

    built = release_cli.build_on_machine(
        hub.repo,
        hub.commit,
        release_base.TARGETS["windows-arm64"],
        release_cli.Machine(
            user="builder",
            host="vm.example",
            workspace=r"C:\crystal-lattice-build",
            system="windows",
        ),
    )

    workspace = f"C:\\crystal-lattice-build\\cli-{hub.commit[:12]}"
    assert asked.read_text() == workspace + "\\build\\release"
    assert asked.read_text().count("crystal-lattice-build") == 1, "not twice"
    assert Path(built["archive"]).read_bytes() == content
    assert built["record"]["archive"]["sha256"] == hashlib.sha256(content).hexdigest()

    calls = [json.loads(line)[-1] for line in log.read_text().splitlines()]
    # Two sessions only asked whether the machine answers: before anything is
    # prepared, and before the archive is fetched.
    assert calls.count("exit 0") == 2
    calls = [call for call in calls if call != "exit 0"]
    assert calls[0].startswith(f'if exist "{workspace}" rmdir /s /q')
    assert calls[1].startswith(f'if not exist "{workspace}" mkdir')
    assert [call for call in calls if call.startswith("tar -xf - -C ")] == [
        f'tar -xf - -C "{workspace}"'
    ] * 2
    assert calls[-1] == (
        f'tar -C "{workspace}\\build\\release" -cf - {hub.commit[:12]}/windows-arm64'
    )
    # The build itself, and the two PATH scripts, go through PowerShell.
    argvs = [json.loads(line) for line in log.read_text().splitlines()]
    through_powershell = [
        argv for argv in argvs if any("powershell" in part.lower() for part in argv)
    ]
    assert len(through_powershell) == 3
    the_build = [argv for argv in through_powershell if "-EncodedCommand" in argv]
    assert len(the_build) == 3
    import base64

    decoded = [base64.b64decode(argv[-1]).decode("utf-16-le") for argv in the_build]
    assert any(
        "release_cli.py build --target windows-arm64 "
        f"--sha {hub.commit} --source . --environment machine" in script
        for script in decoded
    )
    tree, tooling = [line.split(" ") for line in received.read_text().splitlines()]
    assert "application/python/pyproject.toml" in tree
    assert sorted(tooling) == sorted(release_cli.TOOLING)


def test_the_driver_refuses_to_let_github_build_a_commit_that_is_not_on_the_origin(
    hub: Hub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub fetches the commit from the origin: one that was built before
    it was pushed failed the build's checkout with "not our ref" (run
    52362856511, 2026-12-28). The plan says it, and the driver stops."""

    monkeypatch.setattr(release_cli, "commit_is_on_origin", lambda repo, commit: False)
    plan = last_json(
        command(hub, "plan", "--bucket", BUCKET, "--targets", "linux-amd64")[1]
    )["release"]
    assert plan["ready"] is False
    # The store comes first in what blocks; the origin is named with it.
    assert plan["blocking"][-1] == (
        f"{hub.commit[:12]} is not on the origin: push it before building"
    )
    with pytest.raises(
        release_cli.ReleaseError, match="push the commit before building"
    ):
        with contextlib.redirect_stdout(io.StringIO()):
            release_cli.run(
                release_cli.argparse.Namespace(
                    repo=hub.repo,
                    sha=None,
                    bucket=BUCKET,
                    profile=None,
                    preset="default",
                    targets="linux-amd64",
                    dry_run=False,
                    no_wait=True,
                    machine=None,
                    known_hosts=None,
                )
            )
    # A dry run only says what it would do: the dispatch it would start.
    code, out, _ = command(
        hub, "run", "--dry-run", "--bucket", BUCKET, "--targets", "linux-amd64"
    )
    assert code == 0 and "build-crystal-lattice-cli.yml" in out


def test_a_target_filter_names_what_every_environment_builds(hub: Hub) -> None:
    """``--target`` (repeatable) selects targets; every environment builds
    only those (RBC-129). ``--targets`` stays as the comma-separated form."""

    code, out, err = command(
        hub,
        "plan",
        "--bucket",
        BUCKET,
        "--target",
        "windows-amd64",
        "--target",
        "windows-arm64",
    )
    assert code == 0, err
    assert sorted(last_json(out)["targets"]) == ["windows-amd64", "windows-arm64"]
    # The matrix names the GitHub target of the selection only.
    assert [item["target"] for item in last_json(out)["matrix"]["include"]] == [
        "windows-amd64"
    ]

    code, out, err = command(
        hub,
        "plan",
        "--bucket",
        BUCKET,
        "--target",
        "linux-amd64",
        "--targets",
        "linux-arm64",
    )
    assert code == 0, err
    assert sorted(last_json(out)["targets"]) == ["linux-amd64", "linux-arm64"]

    # A run plans the same selection: the local lane, the container and the
    # machine each get what is theirs among the selected targets.
    code, out, err = command(
        hub,
        "run",
        "--dry-run",
        "--bucket",
        BUCKET,
        "--target",
        "darwin-arm64",
        "--target",
        "linux-amd64",
    )
    assert code == 0, err
    planned = last_json(out)["planned"]["targets"]
    assert sorted(planned) == ["darwin-arm64", "linux-amd64"]
    assert "windows" not in json.dumps(last_json(out)["machines"])
    # GitHub's lane gets the selection's GitHub target alone.
    workflow = json.dumps(last_json(out)["workflow"])
    assert "linux-amd64" in workflow and "windows" not in workflow

    code, out, err = command(hub, "plan", "--bucket", BUCKET, "--target", "windows-x64")
    assert code == 1
    assert "unknown target(s) in --target: windows-x64" in err


def test_a_run_without_what_it_needs_complains_before_building(
    hub: Hub, monkeypatch: pytest.MonkeyPatch, release_key: None
) -> None:
    """A release build needs the Apple key for a form signed here and the
    machine's address for a target built on it; a run without them stops
    before anything is built, naming what is missing and where it goes
    (RBC-130). The key is named here; the machine is not."""

    built: list[str] = []
    monkeypatch.setattr(release_cli, "build", lambda args: built.append(args.target))
    monkeypatch.setattr(
        release_cli, "build_on_machine", lambda *a, **k: pytest.fail("built")
    )

    code, out, err = command(hub, "run", "--bucket", BUCKET)

    assert code == 1
    assert (
        "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST, CRYSTAL_LATTICE_WINDOWS_BUILD_USER are not set"
        in err
    )
    assert "windows-arm64 is built on your machine over SSH (or give --machine)" in err
    assert "cli-release.env" in err
    assert built == []


def test_publishing_without_making_current_and_making_current_later(
    hub: Hub,
) -> None:
    hub.store_everything()
    git(hub.repo, "tag", TAG, hub.commit)

    code, out, err = command(
        hub,
        "publish-from-store",
        "--bucket",
        BUCKET,
        "--tag",
        TAG,
        "--dry-run",
        "--no-current",
    )
    assert code == 0, err
    publisher = next(line for line in out.splitlines() if "publish-assets.sh" in line)
    assert "--keep-current" in publisher.split()
    assert last_json(out)["current"] is False

    code, out, err = command(hub, "current", "--version", "0.2.5", "--dry-run")
    assert code == 0, err
    printed = [
        line
        for line in out.splitlines()
        if "publish-assets.sh" in line and line.startswith("bash ")
    ]
    assert printed == [
        "bash <the released commit's tree>/deploy/aws-cli-downloads/"
        "publish-assets.sh --version 0.2.5 --current-only --profile prod"
    ]
    assert last_json(out)["made_current"] is False
    assert not (hub.repo / "tmp" / f"release-src-{hub.commit[:12]}").exists()

    code, out, err = command(hub, "current", "--version", "9.9.9", "--dry-run")
    assert code == 1
    assert "has no tag crystal-lattice-cli-v9.9.9" in err


def test_a_run_that_could_not_be_followed_is_not_said_to_have_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On 2026-12-28 this Mac lost its network while it followed a build's
    run; the run went on to succeed, and the driver said it had failed. The
    run is asked now, and the answer or its absence is reported as what it
    is."""

    def watch(argv: list[str], **kwargs: object) -> object:
        return type("Watched", (), {"returncode": 1, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(release_cli.subprocess, "run", watch)

    def answer(stdout: str, returncode: int = 0) -> object:
        return type(
            "Asked", (), {"stdout": stdout, "stderr": "", "returncode": returncode}
        )()

    monkeypatch.setattr(release_cli, "gh", lambda *a, **k: answer("", 1))
    with pytest.raises(
        release_cli.ReleaseError, match="could not be followed.*build again"
    ):
        release_cli.watch_run("example/crystal-lattice", "w.yml", "123")

    monkeypatch.setattr(
        release_cli, "gh", lambda *a, **k: answer('{"conclusion": "success"}')
    )
    release_cli.watch_run("example/crystal-lattice", "w.yml", "123")

    monkeypatch.setattr(
        release_cli, "gh", lambda *a, **k: answer('{"conclusion": "failure"}')
    )
    with pytest.raises(release_cli.ReleaseError, match="ended with a failure"):
        release_cli.watch_run("example/crystal-lattice", "w.yml", "123")


def test_a_session_that_fails_itself_is_tried_again_and_a_failure_is_explained(
    hub: Hub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The machine lane lost a tree once (2026-12-29): the session that was
    to make the workspace failed itself (the machine busy while other lanes
    built), nobody looked at its exit status, and the tree failed to arrive
    with a reason nobody saw. A session that fails itself is tried again;
    what the machine said is the error."""

    calls: list[int] = []
    answers = iter([255, 255, 0])

    def run(command, **options):
        calls.append(1)
        code = next(answers)
        return subprocess.CompletedProcess(
            command,
            code,
            stdout="",
            stderr="ssh: connect to host timed out\n" if code else "",
        )

    monkeypatch.setattr(release_cli.subprocess, "run", run)
    monkeypatch.setattr(release_cli.time, "sleep", lambda seconds: None)
    done = release_cli.on_machine(["ssh"], "mkdir x", capture=True)
    assert done.returncode == 0 and len(calls) == 3

    calls.clear()
    answers = iter([1])
    done = release_cli.on_machine(["ssh"], "mkdir x", capture=True)
    assert done.returncode == 1 and len(calls) == 1  # the command failed: not repeated

    # What an error keeps of the machine's answer.
    text = "** WARNING: connection is not using a post-quantum key exchange\n** This session may be vulnerable\ntar: could not chdir to 'C:\\x'\n"
    assert release_cli.said(text) == "tar: could not chdir to 'C:\\x'"

    # The workspace is prepared only by sessions that made it.
    machine = release_cli.Machine(
        user="builder",
        host="vm.example",
        system="windows",
        workspace=r"C:\crystal-lattice-build",
    )
    answers = iter([0])  # the machine answers
    monkeypatch.setattr(
        release_cli,
        "on_machine",
        lambda *a, **k: subprocess.CompletedProcess(
            (), 255, "", "ssh: connect to host timed out\n"
        ),
    )
    with pytest.raises(
        release_base.ReleaseError,
        match="the workspace could not be prepared on .*timed out",
    ):
        release_cli.build_on_machine(
            hub.repo, hub.commit, release_base.TARGETS["windows-arm64"], machine
        )


def test_a_machine_that_does_not_answer_at_first_is_waited_for(
    hub: Hub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On 2026-12-29 the lane gave up on the machine after 15 s ("No route to
    host") while the other lanes were still starting; the machine answered a
    few minutes later, with nothing wrong on it. The lane waits for it as long
    as the other lanes take to start, and a machine that stays silent is
    reported with SSH's words."""

    probes: list[str] = []
    answers = iter([255, 255, 0])
    unreachable = "ssh: connect to host 10.0.0.9 port 22: No route to host\n"

    def run(command, **options):
        probes.append(command[-1])
        code = next(answers)
        return subprocess.CompletedProcess(
            command, code, "", "" if code == 0 else unreachable
        )

    monkeypatch.setattr(release_cli.subprocess, "run", run)
    monkeypatch.setattr(release_cli.time, "sleep", lambda seconds: None)
    machine = release_cli.Machine(
        user="builder",
        host="vm.example",
        system="windows",
        workspace=r"C:\crystal-lattice-build",
    )
    release_cli.wait_for_machine(["ssh"], machine)
    assert probes == ["exit 0"] * 3

    probes.clear()
    answers = iter([255] * 30)
    with pytest.raises(
        release_base.ReleaseError,
        match=re.escape(
            "builder@vm.example did not answer for 120 s: "
            "ssh: connect to host 10.0.0.9 port 22: No route to host"
        ),
    ):
        release_cli.wait_for_machine(["ssh"], machine)
    assert len(probes) == 13  # two minutes, in steps of ten seconds

    # The lane waits before it prepares anything.
    prepared: list[str] = []

    def on_machine(ssh, command, **options):
        prepared.append(command)
        return subprocess.CompletedProcess((), 0, "", "")

    def silent(ssh, machine, **options):
        raise release_base.ReleaseError("silent")

    monkeypatch.setattr(release_cli, "on_machine", on_machine)
    monkeypatch.setattr(release_cli, "wait_for_machine", silent)
    with pytest.raises(release_base.ReleaseError, match="silent"):
        release_cli.build_on_machine(
            hub.repo, hub.commit, release_base.TARGETS["windows-arm64"], machine
        )
    assert prepared == []


def test_a_tree_that_does_not_arrive_says_why(hub: Hub) -> None:
    import sys

    refusing = [
        sys.executable,
        "-c",
        "import sys; sys.stderr.write('tar: could not chdir to C:\\\\nope\\n'); sys.exit(2)",
    ]
    with pytest.raises(
        release_base.ReleaseError,
        match=re.escape(
            "The commit's tree could not be sent to the machine: tar: could not chdir to C:\\nope"
        ),
    ):
        release_cli.stream_tree(
            hub.repo, hub.commit, lambda: refusing, where="the machine"
        )
