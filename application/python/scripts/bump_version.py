#!/usr/bin/env python3
"""Bump the crystal-lattice-cli version for a release preparation commit.

Updates the release the tool declares in ``application/python/pyproject.toml``
— the ``version`` and ``build`` of its ``[tool.crystal-lattice]`` table — and
the Python spelling generated from it (``[project] version``), and syncs the
previous version string in the documentation files that reference it (the
root README status line, the application README install/archive examples,
the installation guides, and the deploy runbook examples).

The release is a version ``X.Y.Z`` and a build, the number of the build of
that version (the first build is 1): ``--bump patch|minor|major`` raises the
version and starts the builds again at 1; ``--bump build`` raises the build
and leaves the version and the documentation alone. The documentation names
versions without their builds.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Tuple

from release_base import (
    BUILD_SEPARATOR,
    ReleaseError,
    file_version,
    python_version,
    stored_version,
)


ROOT = Path(__file__).resolve().parents[3]
PYPROJECT_PATH = Path("application") / "python" / "pyproject.toml"
DECLARED_TABLE = "[tool.crystal-lattice]"
PROJECT_TABLE = "[project]"
DOC_PATHS = (
    Path("README.md"),
    Path("application") / "python" / "README.md",
    Path("application") / "python" / "docs" / "installation-macos-linux.md",
    Path("application") / "python" / "docs" / "installation-windows.md",
    Path("application") / "python" / "docs" / "installation-manual.md",
    Path("deploy") / "aws-cli-downloads" / "README.md",
)
# Lines mentioning agent-core carry the independent core package version and
# must never receive a CLI version replacement.
CORE_REFERENCE_MARKER = "agent-core"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Bump the release the crystal-lattice-cli declares in "
            "application/python/pyproject.toml ([tool.crystal-lattice]: the "
            "version and its build; [project] version follows), and sync the "
            "previous version string in the documentation files that "
            "reference it."
        )
    )
    parser.add_argument(
        "--bump",
        choices=("patch", "minor", "major", "build"),
        default="patch",
        help="what to bump: a version segment (default: patch) or the build",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=ROOT,
        help="repository root (default: the repository containing this script)",
    )
    return parser.parse_args(argv)


Version = Tuple[int, int, int, int]


def bump_version(version: Version, segment: str) -> Version:
    """The next version or build: a version bump starts the builds again at
    one; a build bump raises the build and keeps the version."""

    major, minor, patch, build = version
    if segment == "build":
        return major, minor, patch, build + 1
    if segment == "patch":
        return major, minor, patch + 1, 1
    if segment == "minor":
        return major, minor + 1, 0, 1
    return major + 1, 0, 0, 1


def replace_doc_versions(text: str, old: str, new: str) -> tuple[str, int]:
    """Replace CLI version references in ``text`` with digit guards.

    Neighboring digits block a match so a future ``0.1.10`` is never corrupted
    by a ``0.1.1`` replacement, a build written after it (``0.1.1-2``) keeps
    its version, and lines referencing ``agent-core`` keep the independent
    core package version.
    """

    pattern = re.compile(
        rf"(?<!\d){re.escape(old)}(?!\d)(?!{re.escape(BUILD_SEPARATOR)}\d)"
    )
    updated_lines: list[str] = []
    count = 0
    for line in text.splitlines(keepends=True):
        if CORE_REFERENCE_MARKER in line:
            updated_lines.append(line)
            continue
        updated_line, line_count = pattern.subn(new, line)
        count += line_count
        updated_lines.append(updated_line)
    return "".join(updated_lines), count


def table_span(lines: list[str], header: str) -> tuple[int, int]:
    """The lines of a TOML table: from its header to the next header."""

    start = next(
        (index for index, line in enumerate(lines) if line.strip() == header),
        -1,
    )
    if start < 0:
        raise ValueError(f"the table {header} was not found")
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if lines[index].lstrip().startswith("[")
        ),
        len(lines),
    )
    return start, end


def set_key(lines: list[str], header: str, key: str, value_line: str) -> list[str]:
    """Gives ``key`` of the table ``header`` the line ``value_line``, in place
    or inserted at the table's end."""

    start, end = table_span(lines, header)
    for index in range(start + 1, end):
        stripped = lines[index].strip()
        if re.match(rf"{re.escape(key)}\s*=", stripped):
            ending = "\n" if lines[index].endswith("\n") else ""
            lines[index] = value_line + ending
            return lines
    insert = end
    while insert > start + 1 and lines[insert - 1].strip() == "":
        insert -= 1
    ending = "\n" if (insert > 0 and lines[insert - 1].endswith("\n")) else ""
    lines.insert(insert, value_line + ending)
    return lines


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.expanduser().resolve()
    pyproject = repo_root / PYPROJECT_PATH
    if not pyproject.is_file():
        print(f"Could not find {pyproject}", file=sys.stderr)
        return 1

    text = pyproject.read_text(encoding="utf-8")
    try:
        current = stored_version(text)
    except ReleaseError as error:
        print(f"Could not read the declared release in {pyproject}: {error}", file=sys.stderr)
        return 1
    updated = bump_version(current, args.bump)
    old_version = file_version(current)
    new_version = file_version(updated)
    # The documentation names versions without their builds.
    documented_from = file_version(current[:3] + (1,))

    major, minor, patch, build = updated
    lines = text.splitlines(keepends=True)
    try:
        lines = set_key(lines, DECLARED_TABLE, "version", f'version = "{major}.{minor}.{patch}"')
        lines = set_key(lines, DECLARED_TABLE, "build", f"build = {build}")
        lines = set_key(
            lines, PROJECT_TABLE, "version", f'version = "{python_version(updated)}"'
        )
    except ValueError as error:
        print(f"Could not update {pyproject}: {error}", file=sys.stderr)
        return 1
    pyproject.write_text("".join(lines), encoding="utf-8")

    print(f"crystal-lattice-cli {old_version} -> {new_version} (Python {python_version(updated)})")
    print(f"  {PYPROJECT_PATH.as_posix()}: the declared release and [project] version updated")
    if args.bump == "build":
        # The documentation names the version, which a build keeps.
        return 0
    for relative in DOC_PATHS:
        doc_path = repo_root / relative
        if not doc_path.is_file():
            continue
        doc_text = doc_path.read_text(encoding="utf-8")
        updated_text, count = replace_doc_versions(doc_text, documented_from, new_version)
        if count:
            doc_path.write_text(updated_text, encoding="utf-8")
        print(f"  {relative.as_posix()}: {count} reference(s) updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
