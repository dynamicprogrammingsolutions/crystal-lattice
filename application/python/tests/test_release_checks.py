"""The checks before a release: what ``plan`` reports and what stops a
release. The facts come from fakes; the look at a download domain goes
through a real HTTP server on loopback."""

from __future__ import annotations

import argparse
import http.server
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_base  # noqa: E402
import release_cli  # noqa: E402

COMMIT = "0123456789abcdef0123456789abcdef01234567"
VERSION = "0.2.5"


def checks(*, status: int | None = 404, **overrides: Any) -> dict[str, Any]:
    """The checks of a commit whose store is complete, whose tag is free,
    and whose version is not published on a domain that answers ``status``
    to a look at its first file (nothing, for a domain that does not
    answer)."""

    facts: dict[str, Any] = {
        "version": VERSION,
        "tag": release_cli.tag_of(VERSION),
        "commit": COMMIT,
        "missing": [],
        "tag_on_origin": lambda: None,
        "base_url": "https://download.example",
        "first_file": f"crystal-lattice-cli/v{VERSION}.tar.gz",
        "current_version": lambda: "0.2.4",
        "to_build": {},
        "probe": None,
    }
    facts.update(overrides)
    with pytest.MonkeyPatch.context() as patched:
        # The domain is looked at through the two functions; a test that
        # wants a real look passes its own loopback server instead.
        patched.setattr(release_base, "http_status", lambda url: status)
        patched.setattr(release_base, "fetch_text", lambda url: "0.2.4")
        return release_base.release_checks(**facts)


def detail_of(report: dict[str, Any], name: str) -> str:
    return next(check["detail"] for check in report["checks"] if check["name"] == name)


def test_a_complete_commit_with_a_free_tag_is_ready() -> None:
    report = checks()

    assert report["ready"] is True and report["blocking"] == []
    assert report["buildable_now"] is True
    assert [check["name"] for check in report["checks"]] == [
        "the store holds every form of the commit",
        "the tag is free, or names this commit",
        "the version on the download domain",
    ]
    assert detail_of(report, "the version on the download domain") == (
        "0.2.5 is not published; 0.2.4 is current"
    )


def test_the_python_spelling_is_checked_against_the_declared_release() -> None:
    """RBC-134: a product with a Python package passes what its metadata
    says; a field that agrees is noted, one that disagrees stops the release
    and names what to run; a product without one has no such check."""

    name = "the Python spelling follows the declared release"
    assert not any(check["name"] == name for check in checks()["checks"])

    agreed = checks(version="0.2.5-2", python_spelling=lambda: "0.2.5.post2")
    assert agreed["ready"] is True
    assert detail_of(agreed, name) == (
        "[project] version says 0.2.5.post2, as the declared release spells it"
    )

    stale = checks(version="0.2.5-2", python_spelling=lambda: "0.2.5")
    assert stale["ready"] is False and len(stale["blocking"]) == 1
    assert stale["blocking"] == [
        "the Python spelling is stale: [project] version says '0.2.5', the "
        "declared release 0.2.5-2 spells it 0.2.5.post2: run `npm run "
        "cli:release:version` or `cli:release:build-number`, or write the pair "
        "in [tool.crystal-lattice] by hand and the field as it says"
    ]

    def unreadable() -> str | None:
        raise release_base.ReleaseError("the pyproject.toml could not be read (boom)")

    broken = checks(python_spelling=unreadable)
    assert broken["ready"] is False
    assert broken["blocking"] == ["the pyproject.toml could not be read (boom)"]


def test_what_the_store_lacks_is_named_and_stops_the_release() -> None:
    report = checks(missing=["linux-amd64 (missing)", "the workflow's tests"])

    assert report["ready"] is False
    assert report["blocking"] == [
        "missing: linux-amd64 (missing), the workflow's tests"
    ]
    # The complaint starts with the store, naming what it lacks.
    error = release_cli.cannot_release(COMMIT, report)
    assert error == (
        "the store does not hold a complete build of 0123456789ab: "
        "linux-amd64 (missing), the workflow's tests"
    )


def test_a_commit_that_is_not_on_the_origin_stops_what_github_would_build() -> None:
    # GitHub fetches the commit from the origin: one that was never pushed
    # fails the build's checkout ("not our ref", run 52362856511).
    report = checks(to_build={"linux-amd64": "github"}, commit_on_origin=lambda: False)
    assert report["ready"] is False
    assert report["blocking"] == [
        f"{COMMIT[:12]} is not on the origin: push it before building"
    ]

    pushed = checks(to_build={"linux-amd64": "github"}, commit_on_origin=lambda: True)
    assert pushed["ready"] is True
    assert detail_of(
        pushed, "the commit is on the origin (GitHub builds it there)"
    ) == ("on the origin")

    # Nothing for GitHub to build, or nobody to ask: the origin is not mentioned.
    for facts in (
        {"to_build": {"linux-arm64": "container"}},
        {"commit_on_origin": None},
    ):
        names = [check["name"] for check in checks(**facts)["checks"]]
        assert not any(
            "origin" in name for name in names if "branch" not in name
        ), names


def test_whether_the_origin_holds_the_commit_is_read_from_its_branches(
    tmp_path: Path,
) -> None:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    work = tmp_path / "work"
    work.mkdir()
    (work / "file").write_text("one\n")
    release_base.git(work, "-c", "init.defaultBranch=main", "init", "-q")
    release_base.git(work, "add", "-A")
    release_base.git(
        work,
        "-c",
        "user.name=T",
        "-c",
        "user.email=t@example",
        "commit",
        "-q",
        "-m",
        "One",
    )
    first = release_base.git(work, "rev-parse", "HEAD")
    release_base.git(work, "remote", "add", "origin", str(origin))

    assert release_base.commit_on_origin(work, first) is False
    release_base.git(work, "push", "-q", "origin", "HEAD:refs/heads/main")
    assert release_base.commit_on_origin(work, first) is True

    (work / "file").write_text("two\n")
    release_base.git(work, "add", "-A")
    release_base.git(
        work,
        "-c",
        "user.name=T",
        "-c",
        "user.email=t@example",
        "commit",
        "-q",
        "-m",
        "Two",
    )
    assert (
        release_base.commit_on_origin(work, release_base.git(work, "rev-parse", "HEAD"))
        is False
    )


def test_a_tag_that_names_another_commit_says_to_bump_the_version() -> None:
    other = "fedcba9876543210fedcba9876543210fedcba98"
    report = checks(tag_on_origin=lambda: other)

    assert report["ready"] is False
    assert report["blocking"] == [
        f"crystal-lattice-cli-v{VERSION} names another commit (fedcba987654): the "
        "version 0.2.5 is taken; bump it before building, or release that commit "
        "again with --sha fedcba987654"
    ]


def test_a_tag_that_names_this_commit_lets_the_release_be_repeated() -> None:
    report = checks(tag_on_origin=lambda: COMMIT)

    assert report["ready"] is True
    assert "publishing again repeats the release" in detail_of(
        report, "the tag is free, or names this commit"
    )


def test_an_origin_that_cannot_be_asked_stops_the_release() -> None:
    def asking() -> str | None:
        raise release_base.ReleaseError("the origin could not be asked")

    report = checks(tag_on_origin=asking)

    assert report["ready"] is False and report["blocking"] == [
        "the origin could not be asked"
    ]


@pytest.mark.parametrize(
    ("published", "current", "expected"),
    [
        (200, VERSION, "0.2.5 is published; 0.2.5 is current"),
        (404, "0.2.6", "0.2.5 is not published; 0.2.6 is current and is newer"),
        (200, "0.2.4", "0.2.5 is published; 0.2.4 is current"),
        (404, None, "0.2.5 is not published"),
    ],
)
def test_what_the_domain_holds_is_told_without_stopping_anything(
    published: int, current: str | None, expected: str
) -> None:
    report = checks(status=published, current_version=lambda: current)

    assert report["ready"] is True
    assert detail_of(report, "the version on the download domain").startswith(expected)


def test_a_domain_that_does_not_answer_is_unknown_not_a_refusal() -> None:
    report = checks(status=None)

    check = next(
        check
        for check in report["checks"]
        if check["name"] == "the version on the download domain"
    )
    assert check["ok"] is None and check["blocking"] is False
    assert "does not answer" in check["detail"]
    assert report["ready"] is True


def test_a_domain_that_is_not_known_is_said() -> None:
    report = checks(base_url=None)

    check = report["checks"][2]
    assert check["ok"] is None
    assert check["detail"] == "the download domain of the profile is not known here"


def test_what_this_machine_would_build_is_probed_per_environment() -> None:
    complaints = {
        "machine": "the machine does not answer (Connection timed out)",
        "local": None,
    }
    report = checks(
        to_build={
            "windows-arm64": "machine",
            "darwin-arm64": "local",
            "linux-amd64": "github",
        },
        probe=lambda where, target: complaints[where],
    )

    names = [check["name"] for check in report["checks"]]
    assert names[3:] == [
        "this machine can build windows-arm64 (machine)",
        "this machine can build darwin-arm64 (local)",
    ]
    assert report["checks"][3]["ok"] is False and report["checks"][4]["ok"] is True
    # Nothing to build is left for GitHub: it is not this machine's to answer.
    assert report["buildable_now"] is False
    # A machine that does not answer does not stop a release of what is stored.
    assert report["ready"] is True


def test_nothing_left_to_build_probes_nothing() -> None:
    calls: list[str] = []
    report = checks(probe=lambda where, target: calls.append(where))

    assert calls == [] and report["buildable_now"] is True


# --- A real look, through a server on loopback ---------------------------------


class Domain(http.server.BaseHTTPRequestHandler):
    """A download domain of one version: the tool's archive of 0.2.5 and its
    current marker."""

    def do_HEAD(self) -> None:  # noqa: N802 (the name is http.server's)
        if "v0.2.5-" in self.path or self.path.endswith("latest.txt"):
            self.send_response(200)
        else:
            self.send_response(404)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/crystal-lattice-cli/latest.txt":  # beside the files
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"crystal-lattice-cli-v0.2.5\n")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture(name="domain")
def domain_fixture() -> Any:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Domain)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_the_look_at_a_domain_reads_what_it_serves(domain: str) -> None:
    assert (
        release_base.http_status(
            f"{domain}/crystal-lattice-cli/v0.2.5-darwin-arm64.tar.gz"
        )
        == 200
    )
    assert (
        release_base.http_status(f"{domain}/crystal-lattice-cli/v0.2.6-x.tar.gz") == 404
    )
    # The base is the tool's: the current marker is read beside the files,
    # never under the tool's path a second time (2026-12-29, run 52634324844).
    assert release_cli.current_version_at(f"{domain}/crystal-lattice-cli") == "0.2.5"
    assert release_cli.current_version_at(domain) is None
    # Nothing listens here: the look says so instead of failing.
    assert release_base.http_status("http://127.0.0.1:9/x") is None
    assert release_cli.current_version_at("http://127.0.0.1:9") is None


def test_the_downloads_base_is_the_tool_s_not_the_domain_s(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The workflow is given the tool's base in `CLI_DOWNLOADS_BASE_URL`; the
    default is the same shape, so `plan` looks where the workflow looks."""

    monkeypatch.delenv("CLI_DOWNLOADS_BASE_URL", raising=False)
    prod = argparse.Namespace(profile="prod")
    test = argparse.Namespace(profile="test")
    assert (
        release_cli.download_base_url(prod)
        == "https://download.crystallattice.dev/crystal-lattice-cli"
    )
    assert release_cli.download_base_url(test).endswith(
        ".dynamicprogrammingsolutions.com/crystal-lattice-cli"
    )
    monkeypatch.setenv("CLI_DOWNLOADS_BASE_URL", "https://downloads.example/x/")
    assert release_cli.download_base_url(prod) == "https://downloads.example/x"


def test_the_domains_of_the_profiles_are_the_publishers_defaults() -> None:
    """The table the command falls back to is the domain the deploy scripts
    default each profile to; the two must not drift apart."""

    common = (
        Path(__file__).resolve().parents[3]
        / "deploy"
        / "aws-cli-downloads"
        / "lib"
        / "common.sh"
    ).read_text(encoding="utf-8")
    for profile, base in release_cli.DOMAIN_OF_PROFILE.items():
        assert (
            f'DOWNLOAD_DOMAIN="${{DOWNLOAD_DOMAIN:-{base.removeprefix("https://")}}}"'
            in (common)
        ), profile
