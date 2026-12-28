#!/usr/bin/env python3
"""Release presets: where each target of a product's release is built.

A preset is a JSON file under ``release-presets/<product>/``. ``default``
is the one a build uses when no preset is named; a file's stem is the
preset's name. The format is the same for every product.

    {
      "description": "One sentence, for whoever chooses a preset.",
      "parallel": true,
      "targets": {
        "darwin-arm64": {"where": "local"},
        "darwin-amd64": {"where": "local", "via": "rosetta"},
        "windows-arm64": {"where": "machine"},
        "linux-amd64": {"where": "github"}
      }
    }

``where`` is one of:

``github``
    A GitHub runner, in the product's build workflow.
``local``
    The machine the release is driven from. ``via`` may be ``rosetta``
    when that machine is an Apple Silicon Mac and the target is Intel.
``container``
    A Linux container on that machine.
``machine``
    Another computer over SSH. A preset never holds an address: the
    product's build names its machines through its own environment
    variables or options.

``parallel`` (optional; false when absent) says whether a build runs the
environments that share nothing — GitHub, each machine, each container —
at the same time as the local targets and as each other. The local targets
always build one after another: they share the checkout, the caches and
the compiler's working directories. What an environment builds is stored
when it finishes; a failure in one environment does not stop the others,
and is reported together with their results.

A preset names each of the product's targets exactly once. A file that
leaves a target out, names one twice, names a target the product does not
have, or names an environment that does not exist is refused with a message
that says which file and which target.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "release-presets"
DEFAULT_NAME = "default"
ENVIRONMENTS = ("github", "local", "container", "machine")
VIAS = ("rosetta",)


class PresetError(RuntimeError):
    """A preset that cannot be used; the message names the file."""


@dataclass(frozen=True)
class Placement:
    """Where one target is built, and how."""

    where: str
    via: str | None = None


@dataclass(frozen=True)
class Preset:
    product: str
    name: str
    path: Path
    description: str
    targets: dict[str, Placement]
    #: Whether a build runs the environments that share nothing one after
    #: another or together (``parallel`` in the file; false when absent).
    parallel: bool = False

    def where(self, environment: str) -> tuple[str, ...]:
        """The targets built in ``environment``, in the file's order."""

        return tuple(
            name
            for name, placement in self.targets.items()
            if placement.where == environment
        )


def preset_path(product: str, name: str | None = None, *, repo: Path = ROOT) -> Path:
    return repo / "release-presets" / product / f"{name or DEFAULT_NAME}.json"


def names(product: str, *, repo: Path = ROOT) -> list[str]:
    """The presets a product has, ``default`` first."""

    directory = repo / "release-presets" / product
    if not directory.is_dir():
        return []
    found = sorted(path.stem for path in directory.glob("*.json") if path.is_file())
    return [DEFAULT_NAME, *sorted(name for name in found if name != DEFAULT_NAME)]


def load(
    product: str,
    targets: Iterable[str],
    *,
    name: str | None = None,
    repo: Path = ROOT,
) -> Preset:
    """The preset ``name`` of ``product`` (its default when ``name`` is
    None), checked against the product's ``targets``."""

    expected = list(targets)
    path = preset_path(product, name, repo=repo)
    if not path.is_file():
        known = ", ".join(names(product, repo=repo)) or "none"
        raise PresetError(
            f"{relative(path, repo)}: no such preset for {product} "
            f"(its presets: {known})"
        )
    try:
        document = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=_without_duplicates(path, repo),
        )
    except json.JSONDecodeError as error:
        raise PresetError(
            f"{relative(path, repo)}: not JSON (line {error.lineno}: {error.msg})"
        ) from error
    _check_shape(document, path, repo)
    assert isinstance(document, dict)
    description = document.get("description", "")
    entries = document.get("targets")
    assert isinstance(entries, dict)
    placements: dict[str, Placement] = {}
    for target, entry in entries.items():
        placements[target] = _placement(target, entry, path, repo)
    _check_targets(placements, expected, path, repo)
    return Preset(
        product=product,
        name=path.stem,
        path=path,
        description=description if isinstance(description, str) else "",
        targets=placements,
        parallel=bool(document.get("parallel", False)),
    )


def relative(path: Path, repo: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _without_duplicates(path: Path, repo: Path) -> Any:
    def hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        seen: dict[str, Any] = {}
        for key, value in pairs:
            if key in seen:
                raise PresetError(f'{relative(path, repo)}: "{key}" appears twice')
            seen[key] = value
        return seen

    return hook


def _check_shape(document: Any, path: Path, repo: Path) -> None:
    if not isinstance(document, dict):
        raise PresetError(f"{relative(path, repo)}: expected an object")
    unknown = sorted(set(document) - {"description", "parallel", "targets"})
    if unknown:
        raise PresetError(
            f'{relative(path, repo)}: unknown key(s) {", ".join(unknown)}; '
            'a preset has "description", "targets" and, optionally, "parallel"'
        )
    if not isinstance(document.get("parallel", False), bool):
        raise PresetError(
            f'{relative(path, repo)}: "parallel" must be true or false: whether '
            "the environments that share nothing build together"
        )
    if not isinstance(document.get("targets"), dict):
        raise PresetError(
            f'{relative(path, repo)}: "targets" must be an object from '
            "target to placement"
        )
    description = document.get("description", "")
    if not isinstance(description, str):
        raise PresetError(f'{relative(path, repo)}: "description" must be text')


def _placement(target: str, entry: Any, path: Path, repo: Path) -> Placement:
    where = relative(path, repo)
    if not isinstance(entry, dict):
        raise PresetError(
            f'{where}: target "{target}" must be an object such as '
            '{"where": "local"}'
        )
    where_value = entry.get("where")
    if where_value not in ENVIRONMENTS:
        raise PresetError(
            f'{where}: target "{target}" names {where_value!r}, which is not '
            f'an environment ({" ,".join(ENVIRONMENTS)})'
        )
    via = entry.get("via")
    if "via" in entry:
        if where_value != "local":
            raise PresetError(
                f'{where}: target "{target}" is built on {where_value}, '
                'and only a local build has "via"'
            )
        if via not in VIAS:
            raise PresetError(
                f'{where}: target "{target}" says "via": {via!r}; known: '
                f'{" ,".join(VIAS)}'
            )
    unknown = sorted(set(entry) - {"where", "via"})
    if unknown:
        raise PresetError(
            f'{where}: target "{target}" has unknown key(s) ' f'{", ".join(unknown)}'
        )
    return Placement(where=where_value, via=via)


def _check_targets(
    placements: Mapping[str, Placement],
    expected: list[str],
    path: Path,
    repo: Path,
) -> None:
    where = relative(path, repo)
    missing = [target for target in expected if target not in placements]
    if missing:
        raise PresetError(
            f'{where}: nothing says where {", ".join(missing)} '
            f'{"are" if len(missing) > 1 else "is"} built'
        )
    extra = [target for target in placements if target not in expected]
    if extra:
        raise PresetError(
            f'{where}: {", ".join(extra)} {"are" if len(extra) > 1 else "is"} '
            "not among the product's targets"
        )


def main(argv: list[str] | None = None) -> int:
    """Show a product's presets, or one preset, as JSON: a check for
    whoever edits a preset."""

    import argparse
    import sys

    parser = argparse.ArgumentParser(
        prog="release_presets.py",
        description="Check and print release presets.",
    )
    parser.add_argument("product", help="the product: for example cli")
    parser.add_argument("name", nargs="?", help="a preset (default: default)")
    parser.add_argument(
        "--targets",
        nargs="+",
        required=True,
        help="the product's targets, to check the preset against",
    )
    parser.add_argument("--repo", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        preset = load(args.product, args.targets, name=args.name, repo=args.repo)
    except PresetError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "product": preset.product,
                "name": preset.name,
                "path": relative(preset.path, args.repo),
                "description": preset.description,
                "targets": {
                    name: placement.__dict__
                    for name, placement in preset.targets.items()
                },
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
