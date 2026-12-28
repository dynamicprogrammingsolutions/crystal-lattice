"""Tests of the application's release command with the tool's fakes.

``desktop/crystal-lattice-manage/scripts/release.py`` is the application's
part of the mechanism ``release_cli.py`` is for the tool. GitHub and AWS are
replaced by ``fixtures/fake_gh_release.py`` and ``fixtures/fake_aws_store.py``
(the same stand-ins as the tool's tests); the repository is a temporary one
with the application's version; the build, the checks and the publisher's
planner are replaced by a recorder. Nothing here builds, downloads, or
reaches a machine.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "desktop" / "crystal-lattice-manage" / "scripts"))

from test_release_driver import Hub, git, last_json  # noqa: E402
from test_build_store import BUCKET  # noqa: E402

import release as manage  # noqa: E402

TAG = "crystal-lattice-manage-v0.2.5"
#: The published name of every form, by the publisher's scheme.
PUBLISHED = {
    "macos/app": "crystal-lattice-manage-v0.2.5-macos-universal.dmg",
    "macos/app-with-cli": "crystal-lattice-manage-v0.2.5-macos-universal-with-cli.dmg",
    "windows-arm64/app": "crystal-lattice-manage-v0.2.5-windows-arm64-setup.exe",
    "windows-arm64/app-with-cli": (
        "crystal-lattice-manage-v0.2.5-windows-arm64-with-cli-setup.exe"
    ),
    "windows-amd64/app": "crystal-lattice-manage-v0.2.5-windows-x64-setup.exe",
    "windows-amd64/app-with-cli": (
        "crystal-lattice-manage-v0.2.5-windows-x64-with-cli-setup.exe"
    ),
    "linux-arm64/app": "crystal-lattice-manage-v0.2.5-linux-arm64.deb",
    "linux-arm64/app-with-cli": (
        "crystal-lattice-manage-v0.2.5-linux-arm64-with-cli.deb"
    ),
    "linux-amd64/app": "crystal-lattice-manage-v0.2.5-linux-x64.deb",
    "linux-amd64/app-with-cli": "crystal-lattice-manage-v0.2.5-linux-x64-with-cli.deb",
}
METADATA = "crystal-lattice-manage-v0.2.5-metadata.json"


class ManageHub(Hub):
    """The tool's fake bucket and GitHub around a repository that also holds
    the application, with a recorder in place of every step."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        super().__init__(tmp_path, monkeypatch)
        package = self.repo / manage.PACKAGE_NAME
        package.mkdir(parents=True)
        (package / "package.json").write_text(
            '{"name": "crystal-lattice-manage", "version": "0.2.5"}\n'
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "The application")
        self.commit = git(self.repo, "rev-parse", "HEAD")
        monkeypatch.setattr(manage, "PACKAGE", package)
        monkeypatch.setattr(manage, "REPOSITORY", self.repo)
        # This repository has no origin to ask: its commit counts as pushed.
        monkeypatch.setattr(manage, "commit_is_on_origin", lambda repo, commit: True)
        monkeypatch.setenv("CRYSTAL_RELEASE_WORKTREES", str(tmp_path / "worktrees"))
        # Where the tests run must not say how the command chooses its
        # checkout; one test sets it on purpose.
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.delenv("MANAGE_BUILD_STORE_BUCKET", raising=False)
        for name in manage.DOWNLOAD_VARIABLES:
            monkeypatch.delenv(name, raising=False)
        # The plan's look at the download domain does not leave the machine
        # the tests run on: a loopback port nothing listens on.
        monkeypatch.setattr(
            manage, "looked_up_base_url", lambda profile, environ: "http://127.0.0.1:9"
        )
        self.steps: list[tuple[list[str], Path | None, dict[str, str] | None]] = []
        self.fails_at: str | None = None
        monkeypatch.setattr(manage, "execute", self.execute)
        monkeypatch.setattr(manage, "planned", self.plan)

    # The recorder ---------------------------------------------------------

    def execute(
        self,
        command: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        self.steps.append((command, cwd, env))
        if self.fails_at and any(self.fails_at in part for part in command):
            raise manage.ReleaseError(
                f"the step failed with exit code 1: {self.fails_at}"
            )
        if command[:2] == ["npm", "ci"]:
            (Path(cwd or self.repo) / manage.PACKAGE_NAME / "node_modules").mkdir(
                parents=True, exist_ok=True
            )
        if (
            len(command) > 2
            and command[1].endswith("build.py")
            and command[2] == "build"
        ):
            target = command[command.index("--target") + 1]
            form = command[command.index("--form") + 1]
            out = Path(cwd or self.repo) / "build" / "release" / "0.2.5" / target / form
            out.mkdir(parents=True, exist_ok=True)
            name = f"built-{target}-{form}.bin"
            content = f"{target}/{form}".encode()
            (out / name).write_bytes(content)
            (out / "Some.app").mkdir(exist_ok=True)
            (out / "manifest.json").write_text(
                json.dumps(
                    {
                        "product": "Crystal Lattice Manage",
                        "version": "0.2.5",
                        "target": target,
                        "form": form,
                        "builtOn": "Test Platform",
                        "artifacts": [
                            {
                                "file": name,
                                "kind": "installer",
                                "bytes": len(content),
                                "sha256": hashlib.sha256(content).hexdigest(),
                            },
                            {
                                "file": "Some.app",
                                "kind": "application",
                                "bytes": None,
                                "sha256": None,
                            },
                        ],
                        "cliArchives": (
                            [{"file": "a.zip", "version": "0.2.5", "sha256": "0" * 64}]
                            if form == "app-with-cli"
                            else []
                        ),
                    }
                )
            )

    def plan(self, command: list[str]) -> dict[str, Any]:
        staging = Path(command[command.index("--staging") + 1])
        staging.mkdir(parents=True, exist_ok=True)
        files = []
        for name in PUBLISHED.values():
            (staging / name).write_bytes(name.encode())
            files.append(
                {
                    "name": name,
                    "source": str(staging / name),
                    "bytes": len(name),
                    "sha256": hashlib.sha256(name.encode()).hexdigest(),
                }
            )
            (staging / f"{name}.sha256").write_text("digest\n")
        (staging / METADATA).write_text("{}\n")
        for index in ("latest.json", "latest.txt"):
            (staging / index).write_text("{}\n")
        return {
            "kind": "manage",
            "version": "0.2.5",
            "files": files
            + [{"name": f"{name}.sha256", "source": ""} for name in PUBLISHED.values()]
            + [{"name": METADATA, "source": ""}],
            "indexes": [
                {"name": "latest.json", "source": ""},
                {"name": "latest.txt", "source": ""},
            ],
            "unsigned": ["macos-universal: unsigned"],
        }

    def step_commands(self) -> list[list[str]]:
        return [command for command, _cwd, _env in self.steps]

    # What is built --------------------------------------------------------

    def build(self, target: str, form: str, *extra: str) -> dict[str, Any]:
        code, out, err = command(
            self, "build", "--target", target, "--form", form, *extra
        )
        assert code == 0, err
        return last_json(out)

    def build_everything(self) -> None:
        for target in manage.TARGETS:
            for form in manage.FORMS:
                self.build(target, form)
        assert manage.store_put(self.commit, bucket=BUCKET)["stored"]


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ManageHub:
    return ManageHub(tmp_path, monkeypatch)


def command(hub: ManageHub, *args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = manage.main([*args, "--repo", str(hub.repo), "--bucket", BUCKET])
    return code, out.getvalue(), err.getvalue()


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------


def test_a_build_runs_the_three_steps_and_records_what_passed(app: ManageHub) -> None:
    result = app.build("macos", "app", "--fresh", "--sha", app.commit)

    commands = app.step_commands()
    npm, build, verify, check = commands
    assert npm[1:4] == ["ci", "--workspace", "desktop/crystal-lattice-manage"]
    assert build[1].endswith("build.py") and build[2:7] == [
        "build",
        "--target",
        "macos",
        "--form",
        "app",
    ]
    assert "--cli-version" not in build
    assert verify[1].endswith("build.py") and verify[2] == "verify"
    assert check[1].endswith("package-check.py") and check[2:3] == ["macos"]
    # The build ran in a scratch checkout of the commit, with one compiled
    # cache for every checkout.
    worktree = (
        Path(os.environ["CRYSTAL_RELEASE_WORKTREES"]) / f"release-src-{app.commit[:12]}"
    )
    package = worktree / "desktop" / "crystal-lattice-manage"
    assert Path(build[1]) == package / "scripts" / "build.py"
    assert app.steps[1][1] == package
    assert app.steps[1][2]["CARGO_TARGET_DIR"] == str(
        app.repo / "desktop" / "crystal-lattice-manage" / "build" / "cargo-target"
    )

    record = result["record"]
    assert record["commit"] == app.commit
    assert record["target"] == "macos" and record["form"] == "app"
    assert record["version"] == "0.2.5" and record["environment"] == "local"
    assert record["cli"] is None
    assert [check_["result"] for check_ in record["checks"]] == ["passed", "passed"]
    # Only files are kept: the application bundle is not a published file.
    assert [item["name"] for item in record["files"]] == ["built-macos-app.bin"]
    folder = manage.by_commit(app.commit) / "macos" / "app"
    assert sorted(path.name for path in folder.iterdir()) == [
        "built-macos-app.bin",
        "manifest.json",
        "record.json",
    ]


def test_only_a_runners_checkout_is_built_in_place(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A clean working tree at the commit is still not built in: it can change
    # under the build. A runner's checkout cannot.
    assert manage.source_of(app.repo, app.commit) != app.repo
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert manage.source_of(app.repo, app.commit) == app.repo
    (app.repo / "uncommitted.txt").write_text("a change\n")
    assert manage.source_of(app.repo, app.commit) != app.repo


def test_the_site_metadata_comes_from_what_the_domain_serves(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    import yaml

    base = "https://download.example/crystal-lattice-manage"
    tool_base = "https://download.example/crystal-lattice-cli"
    index = {
        "version": "0.2.5",
        "tag": "crystal-lattice-manage-v0.2.5",
        "cli_version": "0.2.5",
        "source_commit": app.commit,
        "unsigned": ["windows-x64: not signed"],
        "files": [
            {
                "target": "linux-amd64",
                "form": "app-with-cli",
                "name": "crystal-lattice-manage-v0.2.5-linux-x64-with-cli.deb",
                "url": f"{base}/crystal-lattice-manage-v0.2.5-linux-x64-with-cli.deb",
                "bytes": 4_000_000,
                "sha256": "a" * 64,
            }
        ],
    }
    documents = {
        f"{base}/latest.json": index,
        f"{tool_base}/crystal-lattice-cli-v0.2.5-windows-installers.json": {
            "files": [
                {
                    "target": target,
                    "name": f"crystal-lattice-cli-v0.2.5-{target}-setup.exe",
                    "url": f"{tool_base}/crystal-lattice-cli-v0.2.5-{target}-setup.exe",
                    "bytes": 8_000_000,
                    "sha256": "b" * 64,
                }
                for target in ("windows-amd64", "windows-arm64")
            ]
        },
    }
    monkeypatch.setattr(manage, "fetch_json", lambda url: documents[url])
    # The installers' index is fetched through `fetch_json`, which the line
    # above replaces; nothing here reaches a domain.
    monkeypatch.setattr(manage, "fetch_text", lambda url: "crystal-lattice-cli-v0.2.5")
    monkeypatch.setattr(manage, "base_url", lambda profile, environ: base)
    monkeypatch.setattr(manage.driver, "commit_of_tag", lambda repo, tag: app.commit)
    monkeypatch.setattr(
        manage.driver,
        "store_report",
        lambda commit, bucket: {
            "targets": {
                target: {
                    "archive": {
                        "name": f"runtime-{target}.tar.gz",
                        "sha256": "c" * 64,
                        "bytes": 1,
                    }
                }
                for target in manage.ARCHIVE_TARGETS
            }
        },
    )
    monkeypatch.setenv("CLI_DOWNLOADS_BASE_URL", tool_base)
    output = app.repo / "site"
    code, out, err = command(app, "site", "--profile", "prod", "--output", str(output))
    assert code == 0, err
    result = json.loads(out.strip().splitlines()[-1])
    written = result["written"]
    assert written["manage"] == {
        "path": str(output / "manage.yaml"),
        "version": "0.2.5",
        "files": 1,
    }
    assert written["cli"]["files"] == 8
    manage_document = yaml.safe_load((output / "manage.yaml").read_text())
    assert manage_document["product"] == "Crystal Lattice Manage"
    assert manage_document["cliVersion"] == "0.2.5"
    assert manage_document["unsigned"] == ["windows-x64: not signed"]
    assert manage_document["files"][0]["kind"] == "package"
    tool_document = yaml.safe_load((output / "cli.yaml").read_text())
    assert tool_document["tag"] == "crystal-lattice-cli-v0.2.5"
    assert [file["form"] for file in tool_document["files"]] == ["archive"] * 6 + [
        "installer"
    ] * 2
    assert tool_document["files"][6]["url"].startswith(tool_base)

    # The tool's release may come before the application's, which publishes
    # the tool's Windows installers: the tool's first release by its tag
    # (0.2.6, run 52340134813) failed here on the missing index. The
    # document then lists the archives alone.
    monkeypatch.setattr(manage, "fetch_json_when_there", lambda url: None)
    code, out, err = command(app, "site", "--profile", "prod", "--output", str(output))
    assert code == 0, err
    result = json.loads(out.strip().splitlines()[-1])
    assert result["written"]["cli"]["files"] == 6
    tool_document = yaml.safe_load((output / "cli.yaml").read_text())
    assert [file["form"] for file in tool_document["files"]] == ["archive"] * 6


def test_builds_of_one_commit_starting_together_find_the_checkout_whole(
    app: ManageHub,
) -> None:
    import threading

    # A half-made checkout was built from once: the second of two builds
    # starting together read it before the first had finished making it.
    where = (
        Path(os.environ["CRYSTAL_RELEASE_WORKTREES"]) / f"release-src-{app.commit[:12]}"
    )
    where.mkdir(parents=True)  # what a crashed attempt leaves: a directory, no checkout
    sources = []
    errors = []

    def build() -> None:
        try:
            sources.append(manage.source_of(app.repo, app.commit))
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    threads = [threading.Thread(target=build) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert sources == [where] * 4
    assert (where / manage.PACKAGE_NAME / "package.json").is_file()
    assert not list(where.parent.glob(f".{where.name}.making-*"))
    assert not (where.parent / f"{where.name}.lock").exists()


def test_the_second_form_of_a_commit_builds_in_the_same_checkout(
    app: ManageHub,
) -> None:
    app.build("macos", "app", "--fresh")
    app.build("macos", "app-with-cli", "--cli-version", "0.2.5")

    commands = app.step_commands()
    first, second = commands[1], commands[4]
    assert first[1] == second[1]  # the same build.py of the same checkout
    assert second[second.index("--cli-version") + 1] == "0.2.5"
    # No second `npm ci`: the checkout was kept.
    assert sum(1 for command_ in app.step_commands() if "ci" in command_) == 1
    record = manage.read_json(
        manage.by_commit(app.commit) / "macos" / "app-with-cli" / manage.RECORD
    )
    assert record["cli"]["version"] == "0.2.5"


def test_a_build_on_a_machine_names_it_and_checks_through_the_wrapper(
    app: ManageHub,
) -> None:
    app.build(
        "windows-arm64",
        "app",
        "--environment",
        "machine",
        "--machine",
        "someone@10.0.0.5:2222",
        "--key",
        "k.pem",
    )

    build, _verify, check = app.step_commands()
    assert build[build.index("--machine") + 1] == "someone@10.0.0.5:2222"
    assert build[build.index("--key") + 1] == "k.pem"
    assert check[1].endswith("package-check.py") and check[2] == "windows"
    assert check[check.index("--host") + 1] == "10.0.0.5"
    assert check[check.index("--user") + 1] == "someone"
    assert check[check.index("--port") + 1] == "2222"
    assert check[check.index("--form") + 1] == "app"
    assert all(
        env is None or "CARGO_TARGET_DIR" not in env for _c, _w, env in app.steps
    )
    record = manage.read_json(
        manage.by_commit(app.commit) / "windows-arm64" / "app" / manage.RECORD
    )
    assert record["environment"] == "machine"
    assert record["builder"]["machine"] == "someone@10.0.0.5:2222"


@pytest.mark.parametrize(
    ("environment", "target", "expected"),
    [
        ("container", "linux-arm64", ["package-check.py", "linux", "--in-container"]),
        ("github", "linux-amd64", ["sudo", "sh"]),
        ("github", "windows-amd64", ["powershell"]),
    ],
)
def test_the_container_and_the_runners_run_the_check_of_their_system(
    app: ManageHub, environment: str, target: str, expected: list[str]
) -> None:
    app.build(target, "app", "--environment", environment)

    build, _verify, check = app.step_commands()
    # A container mounts volumes over a checkout's folders: it never shares
    # one with a build on the host.
    checkout = Path(build[1]).parents[3]
    assert checkout.name.endswith("-container") == (environment == "container")
    assert ("--in-container" in build) == (environment == "container")
    joined = " ".join(check)
    for part in expected:
        assert part in joined
    if environment == "github":
        assert any(
            part.endswith(("package-checks/windows.ps1", "package-checks/linux.sh"))
            for part in check
        )


def test_nothing_is_recorded_when_a_check_fails(app: ManageHub) -> None:
    app.fails_at = "package-check"

    code, out, err = command(app, "build", "--target", "macos", "--form", "app")

    assert code == 1 and "package-check" in err
    assert not (manage.by_commit(app.commit) / "macos").exists()


# ---------------------------------------------------------------------------
# The store
# ---------------------------------------------------------------------------


def test_the_store_holds_the_forms_and_says_what_is_there(app: ManageHub) -> None:
    app.build("macos", "app")
    app.build("macos", "app-with-cli")

    put = manage.store_put(app.commit, bucket=BUCKET)
    assert sorted(put["stored"]) == ["macos/app", "macos/app-with-cli"]
    # The record goes up last.
    uploads = [call[3] for call in app.uploads()]
    assert uploads[-1].endswith("/macos/app-with-cli/record.json")
    assert sum(1 for key in uploads if key.endswith("record.json")) == 2
    assert all(
        key.startswith(f"s3://{BUCKET}/crystal-lattice-manage/{app.commit}/")
        for key in uploads
    )

    code, out, err = command(app, "store", "status")
    assert code == 0, err
    report = last_json(out)
    assert report["prefix"] == "crystal-lattice-manage"
    assert report["forms"]["macos/app"]["state"] == "stored"
    assert report["forms"]["macos/app"]["files"] == {
        "built-macos-app.bin": put["stored"]["macos/app"]["built-macos-app.bin"]
    }
    assert report["forms"]["windows-arm64/app"]["state"] == "missing"
    assert report["complete"] is False and report["tests"] is None

    # The same files again change nothing; other files are refused.
    assert manage.store_put(app.commit, bucket=BUCKET)["stored"] == put["stored"]
    assert len(app.uploads()) == 6  # a file, a manifest and a record per form
    record = manage.by_commit(app.commit) / "macos" / "app" / manage.RECORD
    document = manage.read_json(record)
    kept = document["files"][0]["sha256"]
    document["files"][0]["sha256"] = "f" * 64
    record.write_text(json.dumps(document))
    with pytest.raises(manage.ReleaseError, match="not the file its record describes"):
        manage.store_put(app.commit, bucket=BUCKET)
    document["files"][0]["sha256"] = kept
    record.write_text(json.dumps(document))


def test_recorded_tests_make_the_status_say_what_a_release_needs(
    app: ManageHub,
) -> None:
    app.build_everything()
    code, out, err = command(
        app,
        "store",
        "tests",
        "--sha",
        app.commit,
        "--result",
        "passed",
        "--url",
        "https://example/run",
    )
    assert code == 0, err
    assert last_json(out)["recorded"] is True

    report = manage.store_status(app.commit, bucket=BUCKET)
    assert report["complete"] is True
    assert report["version"] == "0.2.5"
    assert report["tests"] == {
        "schema": 1,
        "commit": app.commit,
        "result": "passed",
        "url": "https://example/run",
        "workflow": manage.BUILD_WORKFLOW,
    }

    missing = manage.store_get(app.commit, app.repo / "fetched", bucket=BUCKET)
    assert missing == []
    assert (
        app.repo / "fetched" / "linux-amd64" / "app-with-cli" / manage.RECORD
    ).is_file()


# ---------------------------------------------------------------------------
# Planning and releasing
# ---------------------------------------------------------------------------


def test_the_plan_says_where_each_target_is_built_and_what_github_builds(
    app: ManageHub,
) -> None:
    code, out, err = command(app, "plan")
    assert code == 0, err
    plan = last_json(out)
    assert plan["preset"]["name"] == "default"
    assert plan["targets"]["macos"]["where"] == "local"
    assert plan["targets"]["windows-arm64"]["where"] == "machine"
    assert plan["targets"]["linux-arm64"]["where"] == "container"
    assert plan["targets"]["linux-amd64"] == {
        "where": "github",
        "forms": {"app": False, "app-with-cli": False},
        "stored": False,
        "built_here": [],
    }
    assert plan["matrix"] == {
        "include": [
            {"target": "windows-amd64", "runner": "windows-latest"},
            {"target": "linux-amd64", "runner": "ubuntu-latest"},
        ]
    }

    app.build("windows-amd64", "app")
    manage.store_put(app.commit, bucket=BUCKET, targets=["windows-amd64"])
    plan = last_json(command(app, "plan")[1])
    # One form is not the target.
    assert plan["targets"]["windows-amd64"]["stored"] is False
    assert plan["targets"]["windows-amd64"]["forms"] == {
        "app": True,
        "app-with-cli": False,
    }
    assert [item["target"] for item in plan["matrix"]["include"]] == [
        "windows-amd64",
        "linux-amd64",
    ]
    assert last_json(command(app, "plan", "--without-store")[1])["tests"] is None


def test_run_refuses_to_let_github_build_a_commit_that_is_not_on_the_origin(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manage, "commit_is_on_origin", lambda repo, commit: False)
    code, out, err = command(app, "run", "--targets", "windows-amd64")
    assert code == 1
    assert "is not on the origin, and GitHub builds windows-amd64" in err
    assert "push the commit before building" in err


def test_the_environments_build_together_unless_asked_for_one_at_a_time(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Mac bundle is built here while the Windows machine builds and
    GitHub runs (the preset's ``parallel``); the local targets alone stay
    one after another. ``--sequential`` restores one environment at a
    time."""

    threads: dict[str, int] = {}
    real_execute = app.execute

    def recording(command: list[str], **kwargs: Any) -> None:
        if "--target" in command:
            threads[command[command.index("--target") + 1]] = threading.get_ident()
        real_execute(command, **kwargs)

    monkeypatch.setattr(manage, "execute", recording)
    code, out, err = command(
        app,
        "run",
        "--machine",
        "someone@10.0.0.5",
        "--targets",
        "macos,windows-arm64",
        "--no-wait",
    )
    assert code == 0, err
    # Two environments, two threads, neither the caller's.
    assert len(set(threads.values())) == 2
    assert threading.get_ident() not in threads.values()

    threads.clear()
    code, out, err = command(
        app,
        "run",
        "--machine",
        "someone@10.0.0.5",
        "--targets",
        "linux-arm64",
        "--no-wait",
        "--sequential",
    )
    assert code == 0, err
    assert set(threads.values()) == {threading.get_ident()}


def test_run_builds_here_and_on_the_preset_s_places_then_lets_github_build(
    app: ManageHub,
) -> None:
    code, out, err = command(
        app,
        "run",
        "--machine",
        "someone@10.0.0.5",
        "--targets",
        "macos,linux-arm64,windows-amd64",
    )
    assert code == 0, err
    result = last_json(out)
    built = {
        (item["target"], item["form"], item["record"]["environment"])
        for item in result["built"]
    }
    assert built == {
        ("macos", "app", "local"),
        ("macos", "app-with-cli", "local"),
        ("linux-arm64", "app", "container"),
        ("linux-arm64", "app-with-cli", "container"),
    }
    dispatched = [call for call in app.gh_calls() if call.startswith("workflow run")]
    assert dispatched == [
        "workflow run build-crystal-lattice-manage.yml --repo example/crystal-lattice --ref main "
        f"-f sha={app.commit} -f preset=default -f targets=windows-amd64"
    ]
    assert result["store"]["forms"]["macos/app"]["state"] == "stored"
    assert result["store"]["forms"]["windows-amd64/app"]["state"] == "missing"

    code, out, err = command(app, "run", "--dry-run")
    assert code == 0, err
    assert "would build app, app-with-cli here" in out


def test_the_plan_says_whether_the_application_can_be_released(app: ManageHub) -> None:
    code, out, err = command(app, "plan")
    assert code == 0, err
    report = last_json(out)["release"]
    assert report["ready"] is False and len(report["blocking"]) == 1
    assert "macos/app (missing)" in report["blocking"][0]
    assert "the workflow's tests" in report["blocking"][0]
    # The machine of windows-arm64 is not named: said, and stopping nothing.
    machine = next(
        check
        for check in report["checks"]
        if check["name"] == "this machine can build windows-arm64 (machine)"
    )
    assert machine["ok"] is False
    assert "no machine is named for windows-arm64" in machine["detail"]
    assert report["checks"][1]["detail"] == f"{TAG} is free"

    app.build_everything()
    manage.put_tests(app.commit, {"result": "passed"}, bucket=BUCKET)

    code, out, err = command(app, "plan")
    report = last_json(out)["release"]
    assert report["ready"] is True and report["blocking"] == []
    assert report["tag"] == TAG and report["version"] == "0.2.5"


def test_release_tags_only_a_complete_commit(app: ManageHub) -> None:
    with pytest.raises(manage.ReleaseError, match="does not hold a complete build"):
        manage.release(argparse_namespace(app, "release"))

    app.build_everything()
    manage.put_tests(app.commit, {"result": "passed"}, bucket=BUCKET)

    code, out, err = command(app, "release", "--dry-run")
    assert code == 0, err
    assert f"git tag {TAG} {app.commit}" in out
    assert f"git push origin refs/tags/{TAG}" in out
    assert git(app.repo, "tag", "-l") == ""

    seed_run(
        app,
        {
            "databaseId": "7",
            "workflow": manage.RELEASE_WORKFLOW,
            "event": "push",
            "commit": app.commit,
        },
    )
    code, out, err = command(app, "release")
    assert code == 0, err
    result = last_json(out)
    assert result["tag"] == TAG and result["existed"] is False
    assert result["workflow"] == {"dispatched": True, "run_id": "7"}
    assert git(app.repo, "rev-parse", f"refs/tags/{TAG}^{{commit}}") == app.commit
    pushed = subprocess_git(app.remote, "rev-parse", f"refs/tags/{TAG}^{{commit}}")
    assert pushed == app.commit

    # The tag being there, a second call dispatches the workflow instead.
    result = manage.release(argparse_namespace(app, "release", "--no-wait"))
    assert result["existed"] is True and result["workflow"]["run_id"] == "2"


def argparse_namespace(app: ManageHub, name: str, *flags: str) -> Any:
    return manage.make_parser().parse_args(
        [name, *flags, "--repo", str(app.repo), "--bucket", BUCKET]
    )


def subprocess_git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def seed_run(app: ManageHub, run: dict[str, Any]) -> None:
    state = json.loads(app.state.read_text()) if app.state.exists() else {}
    state.setdefault("runs", []).append(run)
    app.state.write_text(json.dumps(state))


# ---------------------------------------------------------------------------
# Publishing
# ---------------------------------------------------------------------------


def test_publish_takes_the_forms_from_the_store_and_makes_the_release(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "MANAGE_DOWNLOADS_BASE_URL", "https://download.example/crystal-lattice-manage"
    )
    app.build_everything()
    manage.put_tests(app.commit, {"result": "passed"}, bucket=BUCKET)
    git(app.repo, "tag", TAG, app.commit)
    git(app.repo, "push", "-q", "origin", TAG)

    code, out, err = command(
        app, "publish-from-store", "--tag", TAG, "--skip-downloads", "--allow-unsigned"
    )
    assert code == 0, err
    result = last_json(out)
    assert result["files"] == sorted(PUBLISHED.values())
    assert result["current"] is None  # nothing was published to the domain
    verify = [command_ for command_ in app.step_commands() if "verify" in command_]
    assert verify and verify[0][2] == "verify"
    # The release directory the publisher takes, laid out by form.
    release_dir = Path(result["release_dir"])
    assert (release_dir / "linux-amd64" / "app-with-cli" / "manifest.json").is_file()
    assert (release_dir / "macos" / "app" / "built-macos-app.bin").is_file()
    calls = app.gh_calls()
    assert any(
        call.startswith(
            f"release create {TAG} --repo example/crystal-lattice --verify-tag --draft"
        )
        for call in calls
    )
    upload = next(call for call in calls if call.startswith("release upload"))
    assert all(name in upload for name in (*PUBLISHED.values(), METADATA))
    assert "latest.json" not in upload and "latest.txt" not in upload
    assert (
        calls[-1]
        == f"release edit {TAG} --repo example/crystal-lattice --draft=false --latest"
    )

    # Without the domain's variables the publisher reads the profile's stack.
    code, out, err = command(
        app, "publish-from-store", "--tag", TAG, "--dry-run", "--allow-unsigned"
    )
    assert code == 0, err
    printed = [line for line in out.splitlines() if line.startswith("bash ")]
    assert printed and "--kind manage --version 0.2.5" in printed[0]
    assert "--profile prod --dry-run" in printed[0]


def test_a_form_that_cannot_be_fetched_is_named_with_its_reason(
    app: ManageHub, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The store has a form and the copy keeps failing: it is named with the
    reason, apart from the forms the store really lacks."""

    real = manage.build_store.fetch_folder

    def flaky(source: str, folder: Path) -> tuple[str, str]:
        if source.rstrip("/").endswith("/macos/app"):
            return (
                "failed",
                "An error occurred (RequestTimeout) when calling the HeadObject operation",
            )
        return real(source, folder)

    monkeypatch.setattr(manage.build_store, "fetch_folder", flaky)

    missing = manage.store_get(app.commit, tmp_path / "fetched", bucket=BUCKET)

    assert missing[0] == (
        "macos/app (could not be fetched: An error occurred (RequestTimeout) "
        "when calling the HeadObject operation)"
    )
    assert missing[1:] == [
        "macos/app-with-cli",
        "windows-arm64/app",
        "windows-arm64/app-with-cli",
        "windows-amd64/app",
        "windows-amd64/app-with-cli",
        "linux-arm64/app",
        "linux-arm64/app-with-cli",
        "linux-amd64/app",
        "linux-amd64/app-with-cli",
    ]


def test_the_publisher_is_told_what_the_release_was_allowed(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The first real release reached the publisher without the allowance for
    # an unsigned release, and the publisher refused it.
    app.build_everything()
    manage.put_tests(app.commit, {"result": "passed"}, bucket=BUCKET)
    git(app.repo, "tag", TAG, app.commit)
    git(app.repo, "push", "-q", "origin", TAG)
    for name, value in {
        "CLI_DOWNLOADS_BUCKET": "bucket",
        "MANAGE_DOWNLOADS_PREFIX": "crystal-lattice-manage",
        "MANAGE_DOWNLOADS_BASE_URL": "https://download.example/crystal-lattice-manage",
        "CLI_DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID": "distribution",
        "AWS_REGION": "us-east-1",
    }.items():
        monkeypatch.setenv(name, value)

    code, out, err = command(
        app, "publish-from-store", "--tag", TAG, "--allow-unsigned", "--dry-run"
    )

    assert code == 0, err
    publisher = [line for line in out.splitlines() if "publish-assets.sh" in line]
    assert len(publisher) == 1
    assert "--allow-unsigned" in publisher[0]
    assert f"--source-commit {app.commit}" in publisher[0]
    assert "--keep-current" not in publisher[0]


def test_publish_refuses_what_the_store_does_not_hold(app: ManageHub) -> None:
    git(app.repo, "tag", TAG, app.commit)
    code, out, err = command(app, "publish-from-store", "--tag", TAG)
    assert code == 1
    assert "does not hold a complete build" in err
    assert app.gh_calls() == []


def test_the_workflows_build_on_demand_and_release_from_the_store() -> None:
    workflows = ROOT / ".github" / "workflows"
    build = (workflows / manage.BUILD_WORKFLOW).read_text()
    release = (workflows / manage.RELEASE_WORKFLOW).read_text()

    # Nothing builds on a push: a build starts by hand, for a commit. A tag
    # releases and builds nothing.
    assert "push:" not in build and "branches:" not in build and "tags:" not in build
    assert "workflow_dispatch:" in build
    # The release ends by publishing the website's release documents to the
    # download domain and starting the website's deployment when they
    # changed (Q-74-1); nothing is committed, and no pull request is opened.
    assert "release.py site" in release
    assert "deploy/aws-cli-downloads/publish-website-release.sh" in release
    assert "gh workflow run deploy-static-sites.yml --ref" in release
    assert "gh pr create" not in release
    assert "HEAD:refs/heads/" not in release
    assert "pull-requests: write" not in release
    assert "actions: write" in release
    assert '- "crystal-lattice-manage-v*"' in release
    assert "environment: manage-release" in release
    assert 'scripts/release.py" build' in build and "--environment github" in build
    assert "store put" in build and "store tests" in build
    assert "release.py publish-from-store" in release and "--allow-unsigned" in release
    assert "build.py" not in release and "tauri" not in release
    assert "aws-manage-downloads/smoke.sh" in release
    # The workflow that built on a tag is gone.
    assert not (workflows / "manage-release.yml").exists()


def test_a_release_started_by_a_tag_verifies_and_publishes_the_website_documents() -> (
    None
):
    """The first release started by a tag (the tool's 0.2.6, run 52337859595)
    skipped "Verify published downloads" and "Update the website's release
    metadata": both steps were conditioned on the workflow's inputs alone, and
    a push has none. The two options mean something only by hand."""

    workflows = ROOT / ".github" / "workflows"
    for name in (manage.RELEASE_WORKFLOW, "release-crystal-lattice-cli.yml"):
        text = (workflows / name).read_text()
        conditions = [
            line.strip()
            for line in text.splitlines()
            if line.strip().startswith("if:") and "inputs." in line
        ]
        assert len(conditions) == 2, name
        for condition in conditions:
            assert "github.event_name != 'workflow_dispatch'" in condition, condition
            assert "inputs.draft != true" in condition, condition
            assert "inputs.current != false" in condition, condition


def test_forms_without_a_file_are_named() -> None:
    names = [PUBLISHED["macos/app"], PUBLISHED["windows-arm64/app-with-cli"]]
    missing = manage.forms_without_a_file(names, "0.2.5")
    assert "macos/app" not in missing
    assert "windows-arm64/app-with-cli" not in missing
    assert "windows-arm64/app" in missing  # the other form is another name
    assert "linux-x64" not in " ".join(missing)
    assert len(missing) == 8


def test_current_is_the_publishers_own_switch(app: ManageHub) -> None:
    with pytest.raises(
        manage.ReleaseError, match="only a released version can be made current"
    ):
        manage.current(
            argparse_namespace(app, "current", "--version", "0.2.5", "--dry-run")
        )
    git(app.repo, "tag", TAG, app.commit)

    result = manage.current(
        argparse_namespace(app, "current", "--version", "0.2.5", "--dry-run")
    )
    assert result["made_current"] is False
    command_ = result["command"]
    assert command_[1].endswith("aws-manage-downloads/publish-assets.sh")
    assert command_[2:8] == [
        "--kind",
        "manage",
        "--version",
        "0.2.5",
        "--current-only",
        "--profile",
    ]
    assert app.uploads() == []


def test_a_missing_index_on_the_domain_is_none_and_other_failures_are_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import urllib.error

    def refusing(url: str) -> Any:
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    monkeypatch.setattr(manage, "fetch_json", refusing)
    assert manage.fetch_json_when_there("https://download.example/none.json") is None

    def broken(url: str) -> Any:
        raise urllib.error.HTTPError(url, 500, "Server Error", None, None)

    monkeypatch.setattr(manage, "fetch_json", broken)
    with pytest.raises(urllib.error.HTTPError):
        manage.fetch_json_when_there("https://download.example/none.json")


def test_what_the_website_says_is_unsigned_is_read_from_the_built_files(
    app: ManageHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The document built from local records declared every non-Linux target
    "not signed" by hand; a Mac form built with the release key is signed,
    and the publisher's own rule, applied to the files, says so
    (2026-12-28)."""

    import yaml

    app.build_everything()
    monkeypatch.setenv(
        "CLI_DOWNLOADS_BASE_URL", "https://download.example/crystal-lattice-cli"
    )
    monkeypatch.setattr(
        manage,
        "base_url",
        lambda profile, environ: "https://download.example/crystal-lattice-manage",
    )
    # The domain is not asked: the tool's document comes from the store's
    # records and two answers given here.
    monkeypatch.setattr(manage, "fetch_text", lambda url: "crystal-lattice-cli-v0.2.5")
    monkeypatch.setattr(manage, "fetch_json_when_there", lambda url: None)
    monkeypatch.setattr(manage.driver, "commit_of_tag", lambda repo, tag: app.commit)
    monkeypatch.setattr(
        manage.driver,
        "store_report",
        lambda commit, bucket: {
            "targets": {
                target: {
                    "archive": {"name": f"a-{target}", "sha256": "0" * 64, "bytes": 1}
                }
                for target in manage.ARCHIVE_TARGETS
            }
        },
    )
    output = app.repo / "site"

    def written() -> list[str]:
        code, out, err = command(
            app,
            "site",
            "--from-records",
            app.commit,
            "--profile",
            "prod",
            "--output",
            str(output),
        )
        assert code == 0, err
        return yaml.safe_load((output / "manage.yaml").read_text())["unsigned"]

    # The hub's stand-in manifest calls every target's first file an
    # "installer", which the planner reads as a Windows program: every
    # target is named with the planner's reason, and none is exempted by hand
    # (Linux was, before).
    unsigned = written()
    assert unsigned == [
        "linux-arm64: not a Windows program",
        "linux-x64: not a Windows program",
        "macos-universal: not a Windows program",
        "windows-arm64: not a Windows program",
        "windows-x64: not a Windows program",
    ]

    monkeypatch.setattr(manage, "signature_of", lambda path, kind: "signed")
    assert written() == []


def test_the_release_runs_on_a_mac_so_the_image_s_signature_is_really_checked() -> None:
    """The publisher reads a Mac image's signature with `codesign` and
    Gatekeeper, which exist only on a Mac: on a Linux runner it could only
    say "not checked, which only a Mac can" — and the index of 0.2.6
    declared a notarized image unsigned (2026-12-28)."""

    workflow = (ROOT / ".github" / "workflows" / manage.RELEASE_WORKFLOW).read_text()
    release = workflow[workflow.index("\n  release:\n") :]
    job = release[: release.index("\n  ", release.index("steps:"))]
    assert "runs-on: macos-latest" in job, job[:400]
