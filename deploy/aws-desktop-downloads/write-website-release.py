#!/usr/bin/env python3
"""Write the website's document for Crystal Lattice Desktop from a published
release's metadata, in the shape the landing page reads
(``src/content/loadDesktopRelease.ts``).

    python3 write-website-release.py \\
        --metadata release-metadata.json \\
        --base-url https://download.crystallattice.dev/crystal-lattice-desktop \\
        --output website-release.yaml

The metadata is what the release lane writes (``release-metadata.json``:
the version, the build number, the architectures, the minimum macOS, the
disk image's name and digest). The website's build fetches the document
from the download domain, as it does the tool's and the application's;
nothing is committed for a release. Only the standard library is used: the
publisher runs where Python is, without PyYAML.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


class Problem(Exception):
    """The metadata cannot be written as the website's document."""


def document_of(metadata: dict, base_url: str) -> dict:
    try:
        digest = str(metadata["sha256"])
        image = str(metadata["dmg"])
        return {
            "product": "Crystal Lattice Desktop",
            "version": str(metadata["marketing_version"]),
            "buildNumber": int(metadata["build_number"]),
            "minimumMacos": str(metadata["minimum_macos"]),
            "architectures": [str(item) for item in metadata["architectures"]],
            "dmg": {
                "filename": image,
                "url": f"{base_url.rstrip('/')}/{image}",
                "sha256": digest,
            },
        }
    except (KeyError, TypeError, ValueError) as error:
        raise Problem(f"the release metadata does not say what the website needs: {error}") from error


def quoted(value: object) -> str:
    """A YAML scalar between double quotes, as the document has been
    written: JSON's quoting is YAML's."""

    return json.dumps(str(value), ensure_ascii=False)


def render(document: dict) -> str:
    lines = [
        f"product: {quoted(document['product'])}",
        f"version: {quoted(document['version'])}",
        f"buildNumber: {document['buildNumber']}",
        f"minimumMacos: {quoted(document['minimumMacos'])}",
        "architectures:",
        *[f"  - {quoted(item)}" for item in document["architectures"]],
        "dmg:",
        f"  filename: {quoted(document['dmg']['filename'])}",
        f"  url: {quoted(document['dmg']['url'])}",
        f"  sha256: {quoted(document['dmg']['sha256'])}",
    ]
    return "\n".join(lines) + "\n"


def check(document: dict) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+", document["version"]):
        raise Problem(f"{document['version']!r} is not a version (major.minor.patch)")
    if document["buildNumber"] < 1:
        raise Problem("the build number is not a positive integer")
    if not re.fullmatch(r"[0-9a-f]{64}", document["dmg"]["sha256"]):
        raise Problem("the disk image's digest is not a SHA-256")
    if not document["dmg"]["filename"].endswith(".dmg"):
        raise Problem(f"{document['dmg']['filename']!r} is not a disk image")
    if not document["architectures"]:
        raise Problem("no architecture is named")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write the website's release document for the desktop app."
    )
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        metadata = json.loads(arguments.metadata.read_text(encoding="utf-8"))
        document = document_of(metadata, arguments.base_url)
        check(document)
        arguments.output.write_text(render(document), encoding="utf-8")
    except (OSError, ValueError, Problem) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
