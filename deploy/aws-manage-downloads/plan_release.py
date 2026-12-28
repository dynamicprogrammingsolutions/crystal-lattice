#!/usr/bin/env python3
"""Verify a release that ``build.py`` made and name its files for publication.

The release directory is what ``desktop/crystal-lattice-manage/scripts/build.py``
leaves in ``build/release/<version>/<target>/<form>/``: a manifest and the
files it names. This script checks every file against its manifest and, where
the system it runs on can, its signature; it gives the files the names they
are published under; and it writes the digests, the metadata and the indexes
into a staging directory. It prints what will be published as JSON.

Two kinds of release are published from such a directory:

``manage``
  The management application: the forms ``app`` and ``app-with-cli`` of
  every target, under ``crystal-lattice-manage-v<version>-<system>[-with-cli]``.

``cli``
  The installers of the command-line tool for Windows (the form ``cli``),
  under ``crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe``.

Nothing here talks to AWS. A signed release is the rule; ``--allow-unsigned``
publishes one that is not, and says so in the metadata.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PRODUCTS = {
    "manage": {
        "product": "crystal-lattice-manage",
        "forms": ("app", "app-with-cli"),
        "title": "Crystal Lattice Manage",
        "metadata": "crystal-lattice-manage-v{version}-metadata.json",
        "tag": "crystal-lattice-manage-v{version}",
    },
    "cli": {
        "product": "crystal-lattice-cli",
        "forms": ("cli",),
        "title": "Crystal Lattice CLI",
        "metadata": "crystal-lattice-cli-v{version}-windows-installers.json",
        "tag": "crystal-lattice-cli-v{version}",
    },
}

# How a target of the build is written in a published name.
SYSTEMS = {
    "macos": "macos-universal",
    "macos-arm64": "macos-arm64",
    "macos-amd64": "macos-amd64",
    "windows-arm64": "windows-arm64",
    "windows-amd64": "windows-x64",
    "linux-arm64": "linux-arm64",
    "linux-amd64": "linux-x64",
}

# What a published file ends with, by the kind the manifest gives it.
SUFFIXES = {
    "disk-image": ".dmg",
    "installer": "-setup.exe",
    "package": ".deb",
    "appimage": ".AppImage",
}

# Kinds that are never signed, and why.
UNSIGNED_BY_DESIGN = {
    "package": "Linux packages (.deb) carry no signature",
    "appimage": "AppImage files carry no signature",
}


class Problem(Exception):
    """Why a release cannot be published."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def windows_signature(path: Path) -> str:
    """Whether a Windows program carries an Authenticode signature.

    The signature, when there is one, is the certificate table the optional
    header's data directories name (the fifth entry).
    """
    with path.open("rb") as handle:
        header = handle.read(4096)
        if len(header) < 0x40 or header[:2] != b"MZ":
            return "unsigned: not a Windows program"
        pe_offset = struct.unpack_from("<I", header, 0x3C)[0]
        handle.seek(pe_offset)
        pe = handle.read(4096)
        if pe[:4] != b"PE\0\0":
            return "unsigned: no PE header"
        optional = pe[24:]
        magic = struct.unpack_from("<H", optional, 0)[0]
        directories = optional[112:] if magic == 0x20B else optional[96:]
        if len(directories) < 40:
            return "unsigned: no data directories"
        _, certificate_size = struct.unpack_from("<II", directories, 4 * 8)
    return "signed" if certificate_size > 0 else "unsigned"


def macos_signature(path: Path) -> str:
    detail = subprocess.run(
        ["codesign", "-dv", str(path)], capture_output=True, text=True
    )
    if "not signed" in detail.stderr or detail.returncode != 0:
        return "unsigned"
    if "Signature=adhoc" in detail.stderr:
        return "unsigned: ad-hoc signature, which is not signed for distribution"
    verified = subprocess.run(
        ["codesign", "--verify", "--strict", str(path)], capture_output=True
    )
    return "signed" if verified.returncode == 0 else "unsigned: signature not valid"


def signature_of(path: Path, kind: str, stated: str | None = None) -> str:
    """The signature state of a file, with its reason when it is not signed.
    A Mac image is read with ``codesign`` and Gatekeeper, which exist only
    on a Mac; elsewhere the statement its manifest carries, written by the
    build on the Mac that made it, stands in for the check."""
    if kind == "installer":
        return windows_signature(path)
    if kind == "disk-image":
        if platform.system() == "Darwin":
            return macos_signature(path)
        if stated:
            return stated if stated.startswith("signed") else f"unsigned: {stated}"
        return "unsigned: not checked, which only a Mac can"
    if kind in UNSIGNED_BY_DESIGN:
        return f"none by design: {UNSIGNED_BY_DESIGN[kind]}"
    raise Problem(f"Unknown kind of file: {kind}")


def published_name(
    kind_of_release: str, version: str, target: str, form: str, kind: str
) -> str:
    product = PRODUCTS[kind_of_release]
    system = SYSTEMS.get(target)
    if system is None:
        raise Problem(f"Unknown target: {target}")
    suffix = SUFFIXES.get(kind)
    if suffix is None:
        raise Problem(f"A {kind} file is not published")
    if kind_of_release == "cli" and not target.startswith("windows-"):
        raise Problem(
            f"The tool's installer is published for Windows only, not {target}"
        )
    variant = "-with-cli" if form == "app-with-cli" else ""
    return f"{product['product']}-v{version}-{system}{variant}{suffix}"


def read_manifest(release_dir: Path, target: str, form: str, version: str) -> dict:
    path = release_dir / target / form / "manifest.json"
    if not path.is_file():
        return {}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("version") != version:
        raise Problem(
            f"{path} was built as version {manifest.get('version')}, not {version}"
        )
    if manifest.get("target") != target or manifest.get("form") != form:
        raise Problem(f"{path} names another target or form than its place")
    return manifest


def plan(
    release_dir: Path,
    kind_of_release: str,
    version: str,
    required_targets: list[str],
    allow_unsigned: bool,
) -> tuple[list[dict], dict]:
    """Every file to publish, checked, in a stable order; and what is true
    of the release as a whole: the version of the tool its forms bundle, and
    which signatures are missing."""
    product = PRODUCTS[kind_of_release]
    targets = sorted(
        entry.name
        for entry in release_dir.iterdir()
        if entry.is_dir()
        and any((entry / form / "manifest.json").is_file() for form in product["forms"])
    )
    missing = [target for target in required_targets if target not in targets]
    if missing:
        raise Problem(f"No release of {version} for: {', '.join(missing)}")
    files: list[dict] = []
    unsigned: list[str] = []
    cli_versions: set[str] = set()
    for target in targets:
        manifests = {
            form: read_manifest(release_dir, target, form, version)
            for form in product["forms"]
        }
        if kind_of_release == "manage":
            present = [form for form, manifest in manifests.items() if manifest]
            if sorted(present) != sorted(product["forms"]):
                raise Problem(
                    f"{target} has the form {', '.join(present)} only: the application "
                    "is published with and without the tool together"
                )
        for form, manifest in manifests.items():
            if not manifest:
                continue
            folder = release_dir / target / form
            for archive in manifest.get("cliArchives") or []:
                cli_versions.add(archive["version"])
            for artifact in manifest["artifacts"]:
                kind = artifact["kind"]
                if kind not in SUFFIXES:
                    continue
                path = folder / artifact["file"]
                if not path.is_file():
                    raise Problem(f"{path} is missing")
                size = path.stat().st_size
                if size != artifact["bytes"]:
                    raise Problem(
                        f"{path} has {size} bytes, its manifest says {artifact['bytes']}"
                    )
                digest = sha256_of(path)
                if digest != artifact["sha256"]:
                    raise Problem(f"{path} does not match the digest in its manifest")
                state = signature_of(path, kind, artifact.get("signature"))
                if not state.startswith(("signed", "none by design")):
                    unsigned.append(f"{path.name}: {state}")
                files.append(
                    {
                        "name": published_name(
                            kind_of_release, version, target, form, kind
                        ),
                        "source": str(path),
                        "target": target,
                        "system": SYSTEMS[target],
                        "form": form,
                        "kind": kind,
                        "bytes": size,
                        "sha256": digest,
                        "signature": state,
                        "built_at": manifest.get("builtAt"),
                        "built_on": manifest.get("builtOn"),
                    }
                )
    if unsigned and not allow_unsigned:
        raise Problem(
            "Not signed, and publishing it was not allowed with --allow-unsigned:\n  "
            + "\n  ".join(unsigned)
        )
    if len(files) != len({file["name"] for file in files}):
        raise Problem("Two files would be published under one name")
    if len(cli_versions) > 1:
        raise Problem(
            f"The forms bundle different versions of the tool: {sorted(cli_versions)}"
        )
    about = {
        "cli_version": next(iter(cli_versions)) if cli_versions else None,
        "unsigned": sorted(
            {
                f"{file['system']}: {file['signature']}"
                for file in files
                if not file["signature"].startswith(("signed", "none by design"))
            }
        ),
    }
    return files, about


def write_staging(
    staging: Path,
    kind_of_release: str,
    version: str,
    source_commit: str | None,
    base_url: str | None,
    files: list[dict],
    about: dict,
    published_at: str | None = None,
) -> dict:
    """The published files, their digests, the metadata and the indexes.
    ``published_at`` is the time of the version's first publication when it
    was published before, so that a repeated publication writes the metadata
    it wrote before, byte for byte."""
    product = PRODUCTS[kind_of_release]
    staging.mkdir(parents=True, exist_ok=True)
    published_at = published_at or (
        datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    )
    for file in files:
        target = staging / file["name"]
        if target.exists():
            target.unlink()
        try:
            os.link(file["source"], target)
        except OSError:
            shutil.copy2(file["source"], target)
        (staging / f"{file['name']}.sha256").write_text(
            f"{file['sha256']}  {file['name']}\n", encoding="utf-8"
        )
    public = []
    for file in files:
        entry = {
            key: value
            for key, value in file.items()
            if key not in ("source", "unsigned")
        }
        if base_url:
            entry["url"] = f"{base_url.rstrip('/')}/{file['name']}"
        public.append(entry)
    metadata = {
        "product": product["product"],
        "title": product["title"],
        "version": version,
        "tag": product["tag"].format(version=version),
        "source_commit": source_commit,
        "published_at": published_at,
        "cli_version": about["cli_version"],
        "unsigned": about["unsigned"],
        "files": public,
    }
    metadata_name = product["metadata"].format(version=version)
    (staging / metadata_name).write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    plan_document = {
        "kind": kind_of_release,
        "version": version,
        "files": [
            {
                "name": file["name"],
                "source": str(staging / file["name"]),
                "bytes": file["bytes"],
                "sha256": file["sha256"],
            }
            for file in files
        ]
        + [
            {
                "name": f"{file['name']}.sha256",
                "source": str(staging / f"{file['name']}.sha256"),
            }
            for file in files
        ]
        + [{"name": metadata_name, "source": str(staging / metadata_name)}],
        "indexes": [],
        "unsigned": about["unsigned"],
    }
    if kind_of_release == "manage":
        index = dict(metadata, files=public)
        (staging / "latest.json").write_text(
            json.dumps(index, indent=2) + "\n", encoding="utf-8"
        )
        (staging / "latest.txt").write_text(
            f"{product['tag'].format(version=version)}\n", encoding="utf-8"
        )
        plan_document["indexes"] = [
            {"name": "latest.txt", "source": str(staging / "latest.txt")},
            {"name": "latest.json", "source": str(staging / "latest.json")},
        ]
    return plan_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--release-dir", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--kind", choices=sorted(PRODUCTS), required=True)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--source-commit", default=None)
    parser.add_argument(
        "--base-url", default=None, help="Written into the metadata's links."
    )
    parser.add_argument(
        "--require-targets", default="", help="Comma-separated; each must be there."
    )
    parser.add_argument("--allow-unsigned", action="store_true")
    parser.add_argument(
        "--published-at",
        default=None,
        help="The time of the version's first publication, when it was published before: the metadata keeps it.",
    )
    args = parser.parse_args(argv)
    required = [target for target in args.require_targets.split(",") if target]
    try:
        files, about = plan(
            args.release_dir, args.kind, args.version, required, args.allow_unsigned
        )
        document = write_staging(
            args.staging,
            args.kind,
            args.version,
            args.source_commit,
            args.base_url,
            files,
            about,
            args.published_at,
        )
    except Problem as problem:
        print(f"Cannot publish: {problem}", file=sys.stderr)
        return 1
    json.dump(document, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
