"""What the release command and the build store share: the targets, where
a commit's builds are kept, and the error they raise.

This module is never run as a script, so ``ReleaseError`` is one class for
everything that imports it.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import subprocess
import threading
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE_PACKAGE = "crystal-lattice-python-runtime"
RECORD_NAME = "record.json"
ENVIRONMENTS = ("local", "github", "machine", "container")
ARCHIVE_VARIABLE = "CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE"


class ReleaseError(RuntimeError):
    """A step that cannot continue; the message is the whole complaint."""


@dataclass(frozen=True)
class Target:
    """One native archive: where it runs, the Python it is built with, the
    scenarios that must pass where it was built, and the GitHub runner that
    builds it natively."""

    name: str
    platform: str
    arch: str
    python: str
    suffix: str
    scenarios: tuple[str, ...]
    runner: str

    @property
    def archive_suffix(self) -> str:
        return f"-{self.name}{self.suffix}"


# The scenarios follow the rule the release workflow applied: the
# extracted-archive smoke everywhere, the Bash installer's where there is a
# Bash installer (everywhere but Windows ARM64), the PowerShell installer's
# on Windows. The Intel Mac target names the x86_64 runtime explicitly, so
# that the same runtime is used on an Intel machine and under Rosetta.
TARGETS: dict[str, Target] = {
    "linux-amd64": Target(
        name="linux-amd64",
        platform="linux",
        arch="amd64",
        python="3.11",
        suffix=".tar.gz",
        scenarios=("archive", "default-install"),
        runner="ubuntu-latest",
    ),
    "linux-arm64": Target(
        name="linux-arm64",
        platform="linux",
        arch="arm64",
        python="3.11",
        suffix=".tar.gz",
        scenarios=("archive", "default-install"),
        runner="ubuntu-24.04-arm",
    ),
    "darwin-amd64": Target(
        name="darwin-amd64",
        platform="darwin",
        arch="amd64",
        python="cpython-3.11-macos-x86_64-none",
        suffix=".tar.gz",
        scenarios=("archive", "default-install"),
        runner="macos-15-intel",
    ),
    "darwin-arm64": Target(
        name="darwin-arm64",
        platform="darwin",
        arch="arm64",
        python="3.11",
        suffix=".tar.gz",
        scenarios=("archive", "default-install"),
        runner="macos-15",
    ),
    "windows-amd64": Target(
        name="windows-amd64",
        platform="windows",
        arch="amd64",
        python="3.11",
        suffix=".zip",
        scenarios=("archive", "default-install", "powershell-install"),
        runner="windows-latest",
    ),
    "windows-arm64": Target(
        name="windows-arm64",
        platform="windows",
        arch="arm64",
        python="cpython-3.11-windows-aarch64-none",
        suffix=".zip",
        scenarios=("archive", "powershell-install"),
        runner="windows-11-arm",
    ),
}

TARGET_NAMES = tuple(TARGETS)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def commit_on_origin(repo: Path, commit: str) -> bool:
    """Whether the origin holds ``commit`` under one of its branches. GitHub
    fetches a build's commit there, so a commit that was never pushed fails
    the build's checkout with "not our ref" (2026-12-28: a commit built
    before it was pushed). The origin's branches are fetched first: this
    looks, and changes nothing but what this repository knows of them."""

    try:
        subprocess.run(
            ["git", "-C", str(repo), "fetch", "--quiet", "origin"],
            check=True,
            capture_output=True,
            text=True,
        )
        listed = git(repo, "branch", "-r", "--contains", commit)
    except subprocess.CalledProcessError as error:
        raise ReleaseError(
            "the origin's branches could not be read: "
            + (error.stderr or "").strip()[-200:]
        ) from error
    return bool(listed)


def resolve_commit(repo: Path, sha: str | None) -> str:
    try:
        return git(repo, "rev-parse", "--verify", f"{sha or 'HEAD'}^{{commit}}")
    except subprocess.CalledProcessError as error:
        raise ReleaseError(
            f"{repo} has no commit {sha!r}: "
            f"{error.stderr.strip() or error.returncode}"
        ) from error


def commit_of(repo: Path, sha: str | None) -> str:
    """The full id of ``sha``. A full id is taken as it is, so that a
    commit this repository does not have can still be asked of the store."""

    import re

    if sha and re.fullmatch(r"[0-9a-f]{40}", sha):
        return sha
    return resolve_commit(repo, sha)


def release_dir(repo: Path, commit: str) -> Path:
    """Where the builds of ``commit`` are kept on this machine."""

    return repo / "build" / "release" / commit[:12]


def cache_dir(repo: Path, name: str) -> Path:
    return repo / "build" / "release" / name


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def version_of(archive: Path) -> str:
    prefix = f"{ARCHIVE_PACKAGE}-v"
    name = archive.name
    if not name.startswith(prefix):
        raise ReleaseError(f"Unexpected archive name: {name}")
    return name[len(prefix) :].rsplit("-", 2)[0]


def locate_archive(output: Path, target: Target) -> Path:
    found = sorted(
        path
        for path in output.iterdir()
        if path.is_file() and path.name.endswith(target.archive_suffix)
    )
    if len(found) != 1:
        listing = "\n".join(str(path) for path in found) or "<none>"
        raise ReleaseError(
            f"Expected one archive for {target.name} in {output}, found:\n{listing}"
        )
    return found[0]


def read_json(path: Path) -> dict[str, Any]:
    import json

    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ReleaseError(f"{path} is not JSON: {error}") from error
    if not isinstance(document, dict):
        raise ReleaseError(f"{path} is not a JSON object")
    return document


def write_json(path: Path, document: dict[str, Any]) -> None:
    import json

    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# The checks before a release
# ---------------------------------------------------------------------------

#: A domain that does not answer within this time is reported, not waited for.
PROBE_SECONDS = 20


#: A version of the tool: ``X.Y.Z`` or ``X.Y.Z-N``, the latter the ``N``-th
#: build of the version (a minor adjustment made without a new version; the
#: first build carries no number). The separator is ``-`` (D-78-1): ``+`` was
#: the first choice, and the download domain answered 403 for it in a URL
#: (the release of 2026-12-29, run 52625233027; the object was there under
#: ``%2B``). In Python's versioning ``0.2.7-2`` is a post-release, which a
#: package's metadata spells ``0.2.7.post2`` and ``crystal-lattice --version``
#: prints; in semver's it is a pre-release, which sorts before ``0.2.7``.
BUILD_SEPARATOR = "-"
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-(\d+))?$")


def parse_version(version: str) -> tuple[int, int, int, int]:
    """The numbers of a version and its build (1 for a version without one);
    a ``ReleaseError`` for a string that is not a version."""

    shown = VERSION_RE.match(version)
    if shown is None:
        raise ReleaseError(
            f"{version!r} is not a version (X.Y.Z or X.Y.Z{BUILD_SEPARATOR}N)"
        )
    major, minor, patch, build = shown.groups()
    return int(major), int(minor), int(patch), int(build or 1)


def version_text(numbers: tuple[int, int, int, int]) -> str:
    """The version as it is written: without its build when that is the
    first."""

    major, minor, patch, build = numbers
    shown = f"{major}.{minor}.{patch}"
    return shown if build <= 1 else f"{shown}{BUILD_SEPARATOR}{build}"


def base_version(version: str) -> str:
    """The version without its build."""

    return version_text(parse_version(version)[:3] + (1,))


def build_number(version: str) -> int:
    """The build of a version: 1 for one written without a build."""

    return parse_version(version)[3]


def version_key(version: str) -> tuple[int, ...]:
    """The numbers of a version, for saying which of two is the newer: a
    later build of a version is newer than an earlier one."""

    try:
        return parse_version(version)
    except ReleaseError:
        parts = []
        for piece in version.split("."):
            digits = "".join(character for character in piece if character.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts)


def http_status(url: str) -> int | None:
    """The status of a HEAD request, or nothing when nothing answered."""

    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, method="HEAD"), timeout=PROBE_SECONDS
        ) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except (urllib.error.URLError, OSError, ValueError):
        return None


def fetch_text(url: str) -> str | None:
    """The text at ``url``, or nothing when it could not be read."""

    return fetch_text_with_error(url)[0]


def fetch_text_with_error(url: str) -> tuple[str | None, str | None]:
    """The text at ``url`` and nothing, or nothing and why it could not be
    read: a release workflow reported "no current version" twice without a
    word of the cause (2026-12-29, runs 52633018945 and 52634324844)."""

    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=PROBE_SECONDS) as response:
            return response.read().decode("utf-8"), None
    except urllib.error.HTTPError as error:
        return None, f"HTTP {error.code} {error.reason}"
    except (urllib.error.URLError, OSError, ValueError) as error:
        return None, f"{type(error).__name__}: {error}"


def release_checks(
    *,
    version: str,
    tag: str,
    commit: str,
    missing: list[str],
    tag_on_origin: Callable[[], str | None],
    base_url: str | None,
    first_file: str | None,
    current_version: Callable[[], str | None] | None = None,
    to_build: dict[str, str] | None = None,
    probe: Callable[[str, str], str | None] | None = None,
    commit_on_origin: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Everything a release of ``commit`` will require, looked at and not
    touched. A product passes what it knows: what the store lacks, how to ask
    the origin for the tag, where its files are published, and a probe for
    each environment a build of this commit would still need.

    The result names the checks and says which ones stop a release (the
    store incomplete, the tag naming another commit); the rest inform: what
    the domain holds, and whether this machine could build what is missing.
    ``ready`` means a release may start now; ``buildable_now`` means the
    environments of the forms still to build answered their probe."""

    checks: list[dict[str, Any]] = []

    def noted(
        name: str, ok: bool | None, detail: str, *, blocking: bool = False
    ) -> None:
        checks.append({"name": name, "ok": ok, "blocking": blocking, "detail": detail})

    noted(
        "the store holds every form of the commit",
        not missing,
        "complete" if not missing else "missing: " + ", ".join(missing),
        blocking=True,
    )
    try:
        named = tag_on_origin()
    except ReleaseError as error:
        noted("the tag is free, or names this commit", False, str(error), blocking=True)
    else:
        if named is None:
            noted("the tag is free, or names this commit", True, f"{tag} is free")
        elif named == commit:
            noted(
                "the tag is free, or names this commit",
                True,
                f"{tag} names this commit: publishing again repeats the release "
                "of what the store holds, and skips what is already published",
            )
        else:
            noted(
                "the tag is free, or names this commit",
                False,
                f"{tag} names another commit ({named[:12]}): the version {version} "
                f"is taken; bump it before building, or release that commit again "
                f"with --sha {named[:12]}",
                blocking=True,
            )
    if not base_url:
        noted(
            "the version on the download domain",
            None,
            "the download domain of the profile is not known here",
        )
    else:
        status = http_status(f"{base_url}/{first_file}") if first_file else None
        if status is None:
            noted(
                "the version on the download domain",
                None,
                f"{base_url} does not answer; the publication would say so",
            )
        else:
            current = current_version() if current_version else None
            state = "published" if status == 200 else "not published"
            if not current:
                noted(
                    "the version on the download domain", True, f"{version} is {state}"
                )
            elif version_key(current) > version_key(version):
                noted(
                    "the version on the download domain",
                    True,
                    f"{version} is {state}; {current} is current and is newer, so "
                    "publishing would leave the current version alone "
                    "(--no-current)",
                )
            else:
                noted(
                    "the version on the download domain",
                    True,
                    f"{version} is {state}; {current} is current",
                )
    if commit_on_origin and any(
        place == "github" for place in (to_build or {}).values()
    ):
        # GitHub fetches the commit from the origin: one that was never
        # pushed fails the build's checkout ("not our ref").
        try:
            pushed = commit_on_origin()
        except ReleaseError as error:
            noted("the commit is on the origin", False, str(error), blocking=True)
        else:
            noted(
                "the commit is on the origin (GitHub builds it there)",
                pushed,
                (
                    "on the origin"
                    if pushed
                    else f"{commit[:12]} is not on the origin: push it before building"
                ),
                blocking=True,
            )
    for where in ("machine", "local", "container"):
        names = sorted(
            target for target, place in (to_build or {}).items() if place == where
        )
        if not names:
            continue
        complaint = probe(where, names[0]) if probe else None
        noted(
            f"this machine can build {', '.join(names)} ({where})",
            complaint is None,
            complaint or "ready",
        )
    blocking = [
        check["detail"]
        for check in checks
        if check["blocking"] and check["ok"] is False
    ]
    buildable = all(
        check["ok"] is not False
        for check in checks
        if not check["blocking"] and check["name"].startswith("this machine can build")
    )
    return {
        "version": version,
        "tag": tag,
        "ready": not blocking,
        "blocking": blocking,
        "buildable_now": buildable,
        "checks": checks,
    }


class LaneOutput:
    """A ``sys.stdout`` for lanes that run together: what a lane prints in
    its own thread stays its own, and everything else goes on as before.
    A lane's lines are also written to its log file as they happen, so that
    a long build can be followed while it runs."""

    def __init__(
        self, real: Any, lines: dict[str, list[str]], logs: dict[str, Any]
    ) -> None:
        self.real = real
        self.lines = lines
        self.logs = logs
        self.owners: dict[int, str] = {}

    def claim(self, title: str, log: Any = None) -> None:
        """Called by a lane's thread first: from here on, its output is kept."""

        self.owners[threading.get_ident()] = title
        self.lines[title] = []
        if log is not None:
            self.logs[title] = log

    def write(self, text: str) -> int:
        title = self.owners.get(threading.get_ident())
        if title is None:
            self.real.write(text)
        else:
            self.lines[title].append(text)
            log = self.logs.get(title)
            if log is not None:
                log.write(text)
                log.flush()
        return len(text)

    def flush(self) -> None:
        self.real.flush()

    def isatty(self) -> bool:
        return False


Lane = tuple[str, Callable[[], Any]]


def lane_log(directory: Path, title: str) -> Path:
    """Where a lane's output is written while it runs."""

    safe = "".join(
        letter if letter.isalnum() or letter in "-." else "_" for letter in title
    )
    return directory / f"{safe}.log"


def run_lanes(
    lanes: list[Lane],
    *,
    together: bool,
    log: Callable[[str], None] = print,
    say: Callable[[str], None] | None = None,
    lane_dir: Path | None = None,
) -> dict[str, Any]:
    """Run each lane — a title and the work that builds and stores what one
    environment builds — and return what each returned, by title.

    One after another (``together`` false): in the order given, stopping at
    the first failure, the output as it happens. Together: all at once, each
    in its own thread; a lane says when it starts, its output is written to
    ``lane_dir/<title>.log`` as it happens (when ``lane_dir`` is given) and
    shown under its title when all are done — the tail of a lane that
    succeeded, all that matters of one that failed; a failure in one lane
    does not stop the others, and the failures are raised together.
    """

    if not together:
        return {title: work() for title, work in lanes}
    import sys

    lines: dict[str, list[str]] = {}
    logs: dict[str, Any] = {}
    proxy = LaneOutput(sys.stdout, lines, logs)
    results: dict[str, Any] = {}
    failures: dict[str, BaseException] = {}
    began: dict[str, float] = {}
    ended: dict[str, float] = {}
    tell = say or log
    if lane_dir is not None:
        lane_dir.mkdir(parents=True, exist_ok=True)

    def one(title: str, work: Callable[[], Any]) -> None:
        handle = (
            open(lane_log(lane_dir, title), "a", encoding="utf-8")
            if lane_dir is not None
            else None
        )
        proxy.claim(title, handle)
        began[title] = time.monotonic()
        try:
            results[title] = work()
        except BaseException as error:  # noqa: BLE001  # reported with the others
            failures[title] = error
        finally:
            ended[title] = time.monotonic()
            if handle is not None:
                handle.close()

    real = sys.stdout
    sys.stdout = proxy
    try:
        threads = [
            threading.Thread(
                target=one, args=(title, work), name=f"lane {title}", daemon=True
            )
            for title, work in lanes
        ]
        for thread in threads:
            thread.start()
        for title, _ in lanes:
            log(
                f"== {title}: started"
                + (f" (its output: {lane_log(lane_dir, title)})" if lane_dir else "")
            )
        for thread in threads:
            thread.join()
    finally:
        sys.stdout = real
    for title, _ in lanes:
        if title in failures:
            log(f"== {title}: FAILED")
            tail = "".join(lines.get(title, []))
            if tail.strip():
                tell("\n".join(tail.splitlines()[-25:]))
        else:
            minutes = (ended[title] - began[title]) / 60
            log(f"== {title}: done after {minutes:.0f} min")
    for title, _ in lanes:
        if title not in failures:
            output = "".join(lines.get(title, [])).rstrip()
            if output:
                kept = "\n".join(output.splitlines()[-12:])
                tell(f"--- {title} (last lines; all of it in its log) ---\n{kept}")
    if failures:
        raise ReleaseError(
            "built together, these lanes failed: "
            + "; ".join(f"{title}: {failures[title]}" for title in failures)
        )
    return results
