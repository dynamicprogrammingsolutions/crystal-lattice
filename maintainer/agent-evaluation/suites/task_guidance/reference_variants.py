"""Deterministic reference-file variants.

``reference-creation`` produces the scenario's reference task file each
run; the presentation stages derive their inputs from it
deterministically so no hand-authored fixture can go stale. The
``with-plan`` variant is the file as created; ``incomplete`` guts the
requirements so the negative control stays a floor.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

_PLAN_HEADINGS = ("## Execution plan", "## Draft implementation plan")

# Declared variant -> fixture filename, while the reference source is
# still the hand-authored handoff fixture set (until reference-creation
# replaces it).
FIXTURE_VARIANT: dict[str, str] = {
    "with-plan": "retain",
    "incomplete": "incomplete",
}

# Historical record variant -> declared variant: records written before
# the stage revision keep their old variant token; freezing normalizes
# them onto the current vocabulary so old artifacts re-freeze cleanly.
RECORD_VARIANT: dict[str, str] = {
    "retain": "with-plan",
    "omit": "without-plan",
}


def normalize_variant(value: str) -> str:
    """One record variant in the declared vocabulary."""
    return RECORD_VARIANT.get(value, value)


def strip_execution_plan(text: str) -> str:
    """Remove the execution-plan section, keeping everything else."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping = False
    for line in lines:
        stripped = line.strip()
        if skipping:
            if stripped.startswith("#") and not stripped.startswith("#"):
                pass
            if stripped.startswith("#"):
                skipping = False
            else:
                continue
        if not skipping and any(
            stripped == heading or stripped.startswith(heading + ":")
            for heading in _PLAN_HEADINGS
        ):
            skipping = True
            continue
        out.append(line)
    return "".join(out).rstrip() + "\n"


def gut_requirements(text: str) -> str:
    """Blank the requirements checklist, leaving headings and details."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    gutting = False
    for line in lines:
        stripped = line.strip()
        if stripped == "## Requirements checklist":
            out.append(line)
            gutting = True
            continue
        if gutting:
            if stripped.startswith("#"):
                gutting = False
            elif stripped.startswith("- ["):
                out.append("- [ ] *(removed for the negative control)*\n")
                continue
        out.append(line)
    return "".join(out)


def derive_variant(source: Path | str, variant: str) -> str:
    """The deterministic variant of one reference task file."""
    text = source.read_text(encoding="utf-8") if isinstance(source, Path) else source
    if variant == "with-plan":
        return text
    if variant == "incomplete":
        return gut_requirements(strip_execution_plan(text))
    raise ValueError(f"unknown reference variant: {variant}")


def derive_reference_files(
    source_files: Mapping[str, str], variant: str
) -> dict[str, str]:
    """The deterministic variant of one reference-creation file set.

    ``with-plan`` keeps every file exactly as created; ``incomplete``
    strips the execution plan and guts the requirements of each file so
    the negative control stays a floor.
    """
    if variant not in ("with-plan", "incomplete"):
        raise ValueError(f"unknown reference variant: {variant}")
    if variant == "with-plan":
        return dict(source_files)
    return {
        path: derive_variant(content, variant)
        for path, content in sorted(source_files.items())
    }
