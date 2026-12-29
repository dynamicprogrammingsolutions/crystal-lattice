#!/usr/bin/env python3
"""Bump the desktop app's version: the one place, and what follows it.

The place is the ``Fastfile``'s ``DEFAULT_MARKETING_VERSION``: what the
release lane builds with unless ``MACOS_MARKETING_VERSION`` is given. The
Xcode project's ``MARKETING_VERSION`` — what Xcode shows for a developer's
own build — follows it, and so does the README's example path. Nothing is
left for a hand: the build number is resolved by the lane.

    python scripts/bump_version.py              # 0.2.7 -> 0.2.8
    python scripts/bump_version.py 0.3.0        # an explicit version

The version is checked against every carrier first; a disagreement stops
the script before anything is written, and names where.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
#: Where the version lives, once.
PLACE = PACKAGE / "fastlane" / "Fastfile"
PLACE_PATTERN = re.compile(r'^DEFAULT_MARKETING_VERSION = "([^"]+)"$', re.M)
#: What must say the same.
CARRIERS = {
    "the Xcode project": (
        PACKAGE
        / "macos"
        / "CrystalLatticeControlDesktopRN.xcodeproj"
        / "project.pbxproj",
        re.compile(r"^(?P<indent>\s*)MARKETING_VERSION = (?P<version>[^;]+);$", re.M),
    ),
}
#: Examples that name the version, and how.
EXAMPLES = {
    "README.md": (
        PACKAGE / "README.md",
        "Crystal-Lattice-Desktop-v{version}-universal.dmg",
    ),
}
VERSION = re.compile(r"^\d+\.\d+\.\d+$")


class BumpError(Exception):
    """A version that cannot be bumped as asked, with the reason."""


def current_version() -> str:
    match = PLACE_PATTERN.search(PLACE.read_text(encoding="utf-8"))
    if not match:
        raise BumpError(f"no DEFAULT_MARKETING_VERSION in {PLACE.relative_to(PACKAGE)}")
    return match.group(1)


def next_patch(version: str) -> str:
    major, minor, patch = (int(part) for part in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def carriers_of(version: str) -> list[str]:
    """Where the carriers say a version other than ``version``."""
    elsewhere = []
    for name, (path, pattern) in CARRIERS.items():
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            if match.group("version") != version:
                elsewhere.append(f"{name} says {match.group('version')}")
    return elsewhere


def examples_of(version: str) -> dict[str, int]:
    """How many times each example names ``version``."""
    found = {}
    for name, (path, shape) in EXAMPLES.items():
        found[name] = path.read_text(encoding="utf-8").count(
            shape.format(version=version)
        )
    return found


def check(version: str) -> None:
    if not VERSION.match(version):
        raise BumpError(f"{version!r} is not a version (major.minor.patch)")
    elsewhere = carriers_of(version)
    if elsewhere:
        raise BumpError(
            f"{version} is not the version everywhere: " + "; ".join(elsewhere)
        )
    for name, count in examples_of(version).items():
        if count == 0:
            raise BumpError(f"{name} does not name {version} as the examples do")


def bump(old: str, new: str) -> list[str]:
    """Rewrite the place, the carriers and the examples from ``old`` to
    ``new``; return what was written."""
    check(old)
    if not VERSION.match(new):
        raise BumpError(f"{new!r} is not a version (major.minor.patch)")
    written: list[str] = []
    place = PLACE.read_text(encoding="utf-8")
    PLACE.write_text(
        PLACE_PATTERN.sub(f'DEFAULT_MARKETING_VERSION = "{new}"', place),
        encoding="utf-8",
    )
    written.append(str(PLACE.relative_to(PACKAGE)))
    for name, (path, pattern) in CARRIERS.items():
        text = path.read_text(encoding="utf-8")
        path.write_text(
            pattern.sub(
                lambda m: f"{m.group('indent')}MARKETING_VERSION = {new};", text
            ),
            encoding="utf-8",
        )
        written.append(f"{path.relative_to(PACKAGE)} ({name})")
    for name, (path, shape) in EXAMPLES.items():
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace(shape.format(version=old), shape.format(version=new)),
            encoding="utf-8",
        )
        written.append(f"{path.relative_to(PACKAGE)} ({name})")
    check(new)
    return written


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        old = current_version()
        new = arguments[0] if arguments else next_patch(old)
        if new == old:
            print(f"{old} is the version already")
            return 0
        print(f"{old} -> {new}")
        for item in bump(old, new):
            print(f"  {item}")
    except BumpError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
