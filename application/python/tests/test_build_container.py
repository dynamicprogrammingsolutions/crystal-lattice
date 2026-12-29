"""The container environment: the image helpers every product shares
(``scripts/build_container.py``) and the tool's container way
(``release_cli.py``).

Docker is replaced by ``fixtures/fake_docker.py``; the repository, the
commit's tree and the archive's digest are real.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import threading
from collections.abc import Callable
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
for folder in (
    ROOT / "application" / "python" / "scripts",
    ROOT / "scripts",
    ROOT / "application" / "python" / "tests",
):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import build_container  # type: ignore[import-not-found]  # noqa: E402
import release_base  # type: ignore[import-not-found]  # noqa: E402
import release_cli  # type: ignore[import-not-found]  # noqa: E402

from test_build_store import BUCKET, build_fake  # noqa: E402
from test_release_driver import Hub, fake_executable  # noqa: E402

LINUX = release_base.TARGETS["linux-arm64"]
CONTAINER = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
IMAGE = release_cli.CONTAINER_IMAGE + ":arm64"


class Docker:
    """What the fake docker was asked, and what it received."""

    def __init__(self, tmp_path: Path) -> None:
        self.log = tmp_path / "docker.log"
        self.received = tmp_path / "docker-received.txt"

    def calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def heads(self) -> list[str]:
        return [call[0] for call in self.calls()]

    def streams(self) -> list[list[str]]:
        if not self.received.exists():
            return []
        return [line.split(" ") for line in self.received.read_text().splitlines()]


def install_fake_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Docker:
    fake = Docker(tmp_path)
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    fake_executable(tmp_path / "bin", "docker", "fake_docker")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_DOCKER_LOG", str(fake.log))
    monkeypatch.setenv("FAKE_DOCKER_RECEIVED", str(fake.received))
    for name, value in (
        ("FAKE_DOCKER_IMAGE_LABEL", ""),
        ("FAKE_DOCKER_EXIT", "0"),
        ("FAKE_DOCKER_RESULT", ""),
        ("FAKE_DOCKER_DAEMON", ""),
    ):
        monkeypatch.setenv(name, value)
    return fake


@pytest.fixture
def docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Docker:
    return install_fake_docker(tmp_path, monkeypatch)


def tar_of(folder: Path, commit: str) -> bytes:
    """The stream the container sends back: ``<commit>/<target>/…``, as
    ``docker cp`` names it from the root of the results."""

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        tar.add(folder, arcname=f"{commit[:12]}/{folder.name}")
    return buffer.getvalue()


def result_of_the_container(where: Path, commit: str) -> str:
    """A linux-arm64 build of ``commit`` with its record, as the container
    streams it; returns where the fake docker reads it."""

    inside = where / "inside-the-container"
    shutil.rmtree(inside, ignore_errors=True)
    folder = build_fake(inside, commit, "linux-arm64", b"built in the container").parent
    path = where / "container-result.tar"
    path.write_bytes(tar_of(folder, commit))
    return str(path)


# ---------------------------------------------------------------------------
# The shared image helpers
# ---------------------------------------------------------------------------


def test_docker_is_named_when_it_is_not_installed_or_not_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, docker: Docker
) -> None:
    assert build_container.docker_command() == ["docker"]

    with pytest.MonkeyPatch.context() as away:
        away.setenv("PATH", str(tmp_path / "nowhere"))
        with pytest.raises(build_container.ContainerError, match="not installed"):
            build_container.docker_command()

    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")
    with pytest.raises(build_container.ContainerError, match="not running.*daemon"):
        build_container.docker_command()


def test_the_image_is_built_when_missing_or_older_than_its_files(
    tmp_path: Path, docker: Docker
) -> None:
    dockerfile = tmp_path / "Dockerfile"
    packages = tmp_path / "packages.txt"
    dockerfile.write_text("FROM x\n")
    packages.write_text("a\n")
    built: list[list[str]] = []
    said: list[str] = []

    def build(argv: Any) -> None:
        built.append(list(argv))
        # What docker does: the label goes onto the image.
        label = next(
            part for part in argv if part.startswith(build_container.IMAGE_LABEL)
        )
        os.environ["FAKE_DOCKER_IMAGE_LABEL"] = label.split("=", 1)[1]

    def ensure(**given: Any) -> str:
        return build_container.ensure_image(
            "product-build:arm64",
            dockerfile=dockerfile,
            context=tmp_path,
            platform="linux/arm64",
            sources=(dockerfile, packages),
            run=build,
            log=said.append,
            **given,
        )

    assert ensure() == "product-build:arm64"
    assert len(built) == 1, "missing: built"
    assert built[0][:6] == [
        "docker",
        "build",
        "--platform",
        "linux/arm64",
        "-t",
        "product-build:arm64",
    ]
    digest = build_container.source_digest(dockerfile, packages)
    assert f"{build_container.IMAGE_LABEL}={digest}" in built[0]
    assert built[0][-3:] == ["-f", str(dockerfile), str(tmp_path)]
    assert said == ["== building the image product-build:arm64"]

    ensure()
    assert len(built) == 1, "current: not built again"

    packages.write_text("a\nb\n")
    ensure()
    assert len(built) == 2, "a changed package list builds the image again"

    ensure(rebuild=True)
    assert len(built) == 3


def test_the_application_builds_its_image_through_the_shared_helpers() -> None:
    """The application's build names its image and its files, and calls the
    shared functions; it has no docker build of its own any longer."""

    text = (ROOT / "desktop/crystal-lattice-manage/scripts/build.py").read_text()
    assert "from build_container import (" in text
    own = text.split("def ensure_image", 1)[1].split("\n\n\ndef ", 1)[0]
    assert "ensure_container_image(" in own
    assert '"build"' not in own and "IMAGE_LABEL" not in own


# ---------------------------------------------------------------------------
# The tool's container way
# ---------------------------------------------------------------------------


@pytest.fixture
def hub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Hub:
    return Hub(tmp_path, monkeypatch)


@pytest.fixture
def hub_with_docker(
    hub: Hub, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Hub, Docker]:
    """The hub with the command's own files in its repository (they travel
    into the container after the tree), and the fake docker."""

    for member in release_cli.TOOLING:
        destination = hub.repo / member
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / member, destination)
    return hub, install_fake_docker(tmp_path, monkeypatch)


def prepared(hub: Hub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "FAKE_DOCKER_RESULT", result_of_the_container(hub.repo, hub.commit)
    )


def test_the_tool_builds_in_the_container_and_the_result_is_checked_here(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, fake = hub_with_docker
    prepared(hub, monkeypatch)
    digest = build_container.source_digest(release_cli.CONTAINER_DOCKERFILE)

    result = release_cli.build_in_container(hub.repo, hub.commit, LINUX)

    name = "crystal-lattice-python-runtime-v0.2.5-linux-arm64.tar.gz"
    expected = release_base.release_dir(hub.repo, hub.commit) / "linux-arm64"
    assert result["archive"] == str(expected / name)
    assert Path(result["archive"]).read_bytes() == b"built in the container"
    assert result["record"]["target"] == "linux-arm64"
    assert (
        result["record"]["archive"]["sha256"]
        == hashlib.sha256(b"built in the container").hexdigest()
    )

    calls = fake.calls()
    assert fake.heads() == [
        "info",
        "image",
        "build",
        "create",
        "cp",
        "cp",
        "start",
        "inspect",
        "cp",
        "rm",
    ], calls
    # The fake docker records its arguments, without its own name.
    build = calls[2]
    assert build[:5] == ["build", "--platform", "linux/arm64", "-t", IMAGE]
    assert f"{build_container.IMAGE_LABEL}={digest}" in build
    created = calls[3]
    assert created[:3] == ["create", "--platform", "linux/arm64"]
    for cache in release_cli.CONTAINER_CACHES:
        assert (
            f"crystal-lattice-cli-{cache}-arm64:/work/src/build/release/{cache}"
            in created
        )
    assert created[-4:-1] == [IMAGE, "sh", "-c"]
    script = created[-1]
    assert script.startswith("set -eu\ncd /work/src\n")
    assert (
        "python application/python/scripts/release_cli.py build "
        f"--target linux-arm64 --sha {hub.commit} --source . --environment container"
    ) in script
    assert [call[-1] for call in calls[4:6]] == [
        f"{CONTAINER}:/work/src",
        f"{CONTAINER}:/work/src",
    ]
    assert calls[6] == ["start", "--attach", CONTAINER]
    assert calls[7] == ["inspect", "--format", "{{.State.ExitCode}}", CONTAINER]
    assert calls[8] == [
        "cp",
        f"{CONTAINER}:/work/src/build/release/{hub.commit[:12]}",
        "-",
    ]
    assert calls[9] == ["rm", "--force", CONTAINER]

    # The first stream is the commit's tree; the second the command's files.
    tree, tooling = fake.streams()
    assert "application/python/pyproject.toml" in tree
    assert sorted(tooling) == sorted(release_cli.TOOLING)
    assert "scripts/build_container.py" in tooling


def test_an_image_that_is_current_is_not_built_again(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, fake = hub_with_docker
    prepared(hub, monkeypatch)
    release_cli.build_in_container(hub.repo, hub.commit, LINUX)
    assert "build" in fake.heads(), "the image was missing: built"

    # What docker remembers of the image it built.
    monkeypatch.setenv(
        "FAKE_DOCKER_IMAGE_LABEL",
        build_container.source_digest(release_cli.CONTAINER_DOCKERFILE),
    )
    before = len(fake.calls())
    release_cli.build_in_container(hub.repo, hub.commit, LINUX)
    assert "build" not in fake.heads()[before:]


def test_a_build_that_fails_in_the_container_is_reported_and_the_container_gone(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, fake = hub_with_docker
    prepared(hub, monkeypatch)
    monkeypatch.setenv("FAKE_DOCKER_EXIT", "3")
    with pytest.raises(
        release_base.ReleaseError,
        match=r"linux-arm64 in the container ended with exit code 3",
    ):
        release_cli.build_in_container(hub.repo, hub.commit, LINUX)
    assert fake.heads()[-2:] == ["inspect", "rm"]
    fetched = [call for call in fake.calls() if call[0] == "cp" and call[-1] == "-"]
    assert fetched == [], "nothing was fetched"
    assert not (release_base.release_dir(hub.repo, hub.commit) / "linux-arm64").exists()


def test_only_the_linux_targets_build_in_the_container(
    hub_with_docker: tuple[Hub, Docker],
) -> None:
    hub, fake = hub_with_docker
    with pytest.raises(
        release_base.ReleaseError, match="the container builds the Linux targets"
    ):
        release_cli.build_in_container(
            hub.repo, hub.commit, release_base.TARGETS["windows-arm64"]
        )
    assert fake.calls() == []


def test_without_docker_the_container_way_says_so(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, _ = hub_with_docker
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")
    with pytest.raises(release_base.ReleaseError, match="Docker is not running"):
        release_cli.build_in_container(hub.repo, hub.commit, LINUX)


def test_a_dry_run_prints_what_the_container_way_would_do(
    hub_with_docker: tuple[Hub, Docker], capsys: pytest.CaptureFixture[str]
) -> None:
    hub, fake = hub_with_docker
    release_cli.build_in_container(hub.repo, hub.commit, LINUX, dry_run=True)
    printed = capsys.readouterr().out
    assert "docker build --platform linux/arm64 -t " + IMAGE in printed
    assert (
        "git archive " + hub.commit[:12] + " | docker cp - <container>:/work/src"
        in printed
    )
    assert "--environment container" in printed
    assert (
        f"docker cp <container>:/work/src/build/release/{hub.commit[:12]} -" in printed
    )
    assert fake.calls() == [], "a dry run calls nothing"


def test_the_driver_builds_a_container_target_and_stores_it(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, fake = hub_with_docker
    prepared(hub, monkeypatch)
    (hub.repo / "release-presets" / "cli" / "default.json").write_text(
        json.dumps(
            {
                "description": "Written by a test.",
                "targets": {
                    name: (
                        {"where": "container"}
                        if name == "linux-arm64"
                        else {"where": "github"}
                    )
                    for name in release_base.TARGETS
                },
            }
        )
    )
    with contextlib.redirect_stdout(io.StringIO()):
        result = release_cli.run(
            release_cli.argparse.Namespace(
                repo=hub.repo,
                sha=None,
                bucket=BUCKET,
                profile=None,
                preset="default",
                targets="linux-arm64",
                dry_run=False,
                no_wait=False,
                machine=None,
                known_hosts=None,
            )
        )
    built = result["built_in_containers"]["linux-arm64"]
    assert built["archive"] == str(
        release_base.release_dir(hub.repo, hub.commit)
        / "linux-arm64"
        / "crystal-lattice-python-runtime-v0.2.5-linux-arm64.tar.gz"
    )
    assert result["stored"] == ["linux-arm64"]
    assert result["store"]["targets"]["linux-arm64"]["state"] == "stored"
    assert fake.heads()[-1] == "rm"
    uploads = hub.uploads()
    assert any("linux-arm64/record.json" in " ".join(call) for call in uploads)


def test_the_plan_says_a_container_target_can_be_built_when_docker_answers(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, _ = hub_with_docker
    arguments = release_cli.argparse.Namespace(
        repo=hub.repo, bucket=None, profile=None, machine=None, known_hosts=None
    )

    def probe() -> dict[str, Any]:
        checks = release_cli.preflight(
            arguments,
            hub.commit,
            "0.2.5",
            ["linux-arm64"],
            {"linux-arm64": "container"},
        )
        return next(
            c
            for c in checks["checks"]
            if c["name"].startswith("this machine can build")
        )

    assert probe()["ok"] is True
    assert "(container)" in probe()["name"]
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")
    assert probe()["ok"] is False
    assert "Docker is not running" in probe()["detail"]


def lanes_of_three(
    hub: Hub, monkeypatch: pytest.MonkeyPatch, threads: dict[str, int]
) -> Callable[..., dict[str, Any]]:
    """A preset that builds one target here, one in the container and one on
    GitHub, together; the lanes record the thread they run in. Returns the
    driver, called with the three targets."""

    prepared(hub, monkeypatch)
    (hub.repo / "release-presets" / "cli" / "default.json").write_text(
        json.dumps(
            {
                "description": "Written by a test.",
                "parallel": True,
                "targets": {
                    name: (
                        {"where": "local"}
                        if name == "darwin-arm64"
                        else (
                            {"where": "container"}
                            if name == "linux-arm64"
                            else {"where": "github"}
                        )
                    )
                    for name in release_base.TARGETS
                },
            }
        )
    )
    real_container = release_cli.build_in_container

    def local_build(arguments: argparse.Namespace) -> Path:
        threads["local"] = threading.get_ident()
        return build_fake(hub.repo, hub.commit, arguments.target)

    def container_build(repo: Path, commit: str, target: Any, **rest: Any) -> Any:
        threads["container"] = threading.get_ident()
        return real_container(repo, commit, target, **rest)

    monkeypatch.setattr(release_cli, "build", local_build)
    monkeypatch.setattr(release_cli, "build_in_container", container_build)

    def run(**overrides: Any) -> dict[str, Any]:
        threads.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            return release_cli.run(
                release_cli.argparse.Namespace(
                    **{
                        "repo": hub.repo,
                        "sha": None,
                        "bucket": BUCKET,
                        "profile": None,
                        "preset": "default",
                        "targets": "darwin-arm64,linux-arm64,linux-amd64",
                        "dry_run": False,
                        "no_wait": True,
                        "machine": None,
                        "known_hosts": None,
                        "sequential": False,
                        **overrides,
                    }
                )
            )

    return run


def test_the_environments_build_together_when_the_preset_says_so(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the local targets share what forbids overlap; GitHub, each
    machine and each container build at the same time as this Mac does when
    the preset says ``parallel`` (the user's question of 2026-12-28)."""

    hub, _ = hub_with_docker
    threads: dict[str, int] = {}
    run = lanes_of_three(hub, monkeypatch, threads)

    result = run()
    assert result["stored"] == ["linux-arm64", "darwin-arm64"]
    assert result["built_in_containers"]["linux-arm64"]
    assert result["workflow"] and result["workflow"]["dispatched"]
    # Two lanes, two threads, neither the caller's: they were building at
    # once, and GitHub's was started first.
    assert len(set(threads.values())) == 2
    assert threading.get_ident() not in threads.values()


def test_one_environment_at_a_time_when_asked(
    hub_with_docker: tuple[Hub, Docker], monkeypatch: pytest.MonkeyPatch
) -> None:
    hub, _ = hub_with_docker
    threads: dict[str, int] = {}
    run = lanes_of_three(hub, monkeypatch, threads)

    result = run(sequential=True)
    assert result["stored"] == ["linux-arm64", "darwin-arm64"]
    assert set(threads.values()) == {threading.get_ident()}
