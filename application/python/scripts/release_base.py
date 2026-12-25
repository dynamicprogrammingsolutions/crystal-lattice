"""What the release command and the build store share: the targets, where
a commit's builds are kept, and the error they raise.

This module is never run as a script, so ``ReleaseError`` is one class for
everything that imports it.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import subprocess
from typing import Any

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
