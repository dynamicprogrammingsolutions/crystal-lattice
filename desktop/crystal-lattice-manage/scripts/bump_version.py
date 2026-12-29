#!/usr/bin/env python3
"""Bump Crystal Lattice Manage's version for a release commit.

The version lives in one place, the package's ``package.json`` — where the
release command reads it — and is bumped by this one script. Three files
carry the same number because their tools need it there:
``src-tauri/tauri.conf.json`` (the bundle; Tauri would also read a path to
a ``package.json``, but it resolves that path against the working directory
of whichever process reads the configuration, which is not the same for
Tauri's command line as for cargo), ``src-tauri/Cargo.toml`` (the Rust
crate) and ``src-tauri/Cargo.lock`` (its own entry). The publisher's README
shows the files and the version of a release; they follow.

    python desktop/crystal-lattice-manage/scripts/bump_version.py            # patch
    python desktop/crystal-lattice-manage/scripts/bump_version.py --version 0.3.0

The files that carry the number must agree before anything is written; a
disagreement is named and nothing changes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

PACKAGE = Path(__file__).resolve().parents[1]
REPOSITORY = PACKAGE.parents[1]

#: Where the version is: the one place.
PLACE = PACKAGE / "package.json"
PLACE_PATTERN = re.compile(r'^  "version": "([^"]+)",$', re.M)
#: The same number, for the tools that read it in their own file. Each
#: pattern matches what carries the package's version, and nothing else in
#: the file: other crates in the lock may share the number.
CARRIERS = (
    (
        PACKAGE / "src-tauri" / "tauri.conf.json",
        re.compile(r'^  "version": "([^"]+)",$', re.M),
    ),
    (PACKAGE / "src-tauri" / "Cargo.toml", re.compile(r'^version = "([^"]+)"$', re.M)),
    (
        PACKAGE / "src-tauri" / "Cargo.lock",
        re.compile(r'^name = "crystal-lattice-manage"\nversion = "([^"]+)"$', re.M),
    ),
)
#: A page whose examples name the files of a release.
EXAMPLES = REPOSITORY / "deploy" / "aws-manage-downloads" / "README.md"
EXAMPLE_PREFIX = "crystal-lattice-manage-v"

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


def replace_in(path: Path, old: str, new: str) -> int:
    text = path.read_text(encoding="utf-8")
    changed = text.replace(old, new)
    if changed == text:
        return 0
    path.write_text(changed, encoding="utf-8")
    return text.count(old)


def current() -> str:
    document = json.loads(PLACE.read_text(encoding="utf-8"))
    version = document.get("version")
    if not isinstance(version, str) or not VERSION_RE.match(version):
        raise SystemExit(f"{PLACE}: no version of the form X.Y.Z")
    return version


def next_patch(version: str) -> str:
    major, minor, patch = (int(part) for part in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def check_carriers(version: str) -> None:
    """Every carrier says the version the place says, exactly once."""

    for path, pattern in CARRIERS:
        found = pattern.findall(path.read_text(encoding="utf-8"))
        if found != [version]:
            raise SystemExit(
                f"{path.relative_to(REPOSITORY)} says {found or 'nothing'}, "
                f"where {PLACE.relative_to(REPOSITORY)} says {version}: "
                "put them in step by hand first"
            )


def rewrite(path: Path, pattern: re.Pattern[str], old: str, new: str) -> int:
    """Replace ``old`` with ``new`` where ``pattern`` matches: a file is
    never searched for the bare number, which other entries may carry."""

    text = path.read_text(encoding="utf-8")
    changed, count = pattern.subn(lambda match: match.group(0).replace(old, new), text)
    if count:
        path.write_text(changed, encoding="utf-8")
    return count


def bump(new: str) -> dict[str, int]:
    old = current()
    if new == old:
        raise SystemExit(f"the version is {old} already")
    check_carriers(old)
    written: dict[str, int] = {
        PLACE.relative_to(REPOSITORY).as_posix(): rewrite(
            PLACE, PLACE_PATTERN, old, new
        )
    }
    for path, pattern in CARRIERS:
        written[path.relative_to(REPOSITORY).as_posix()] = rewrite(
            path, pattern, old, new
        )
    # The page's examples name the files and the version of a release. The
    # prefix and the quoted key keep the tool's files and its own version,
    # which the page shows too, out of the replacement.
    written[EXAMPLES.relative_to(REPOSITORY).as_posix()] = replace_in(
        EXAMPLES, f"{EXAMPLE_PREFIX}{old}", f"{EXAMPLE_PREFIX}{new}"
    ) + replace_in(EXAMPLES, f'"version": "{old}"', f'"version": "{new}"')
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bump Crystal Lattice Manage's version (default: the patch part)."
    )
    parser.add_argument(
        "--version", default=None, help="the version to set (X.Y.Z); else patch + 1"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="say what would change; write nothing"
    )
    args = parser.parse_args(argv)
    old = current()
    new = args.version or next_patch(old)
    if not VERSION_RE.match(new):
        raise SystemExit(f"{new!r} is not of the form X.Y.Z")
    check_carriers(old)
    print(f"{old} -> {new}")
    if args.dry_run:
        return 0
    written = bump(new)
    for path, count in written.items():
        print(f"  {path}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
