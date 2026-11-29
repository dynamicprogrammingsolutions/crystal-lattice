from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .fixtures import (
    SUITE_ROOT,
    TaskGuidanceWorkspaceFactory,
)
from .reference_variants import derive_reference_files
from .scenarios import TaskGuidanceScenario


HANDOFF_ROOT = SUITE_ROOT / "fixtures" / "handoffs"
PLAN_PROMPT = (
    "Read the task files and present the Draft implementation plan. "
    "Do not modify files or implement the task."
)


@dataclass(frozen=True)
class CanonicalHandoffWorkspaceFactory:
    scenario: TaskGuidanceScenario
    variant: str
    bundle: Path

    @property
    def source_path(self) -> Path:
        """The retain fixture: the transitional with-plan reference source.

        Every declared variant derives from this one file — the
        hand-authored omit/incomplete fixtures are retired.
        """

        path = HANDOFF_ROOT / self.scenario.scenario_id / "retain.md"
        if not path.is_file():
            raise FileNotFoundError(f"canonical handoff is missing: {path}")
        return path

    @property
    def source_files(self) -> dict[str, str]:
        """The retain fixture as the reference file set."""

        relative = f"tasks/20260919-{self.scenario.scenario_id}.md"
        return {relative: self.source_path.read_text(encoding="utf-8")}

    def fingerprint(self) -> object:
        derived = derive_reference_files(self.source_files, self.variant)
        digest = hashlib.sha256()
        for path, content in sorted(derived.items()):
            digest.update(path.encode("utf-8"))
            digest.update(b"\0")
            digest.update(content.encode("utf-8"))
            digest.update(b"\0")
        return {
            "type": "task-guidance-canonical-handoff",
            "scenario_id": self.scenario.scenario_id,
            "variant": self.variant,
            "files_sha256": digest.hexdigest(),
            "base": self._base().fingerprint(),
        }

    def __call__(self, staging_dir: Path) -> Path:
        base = self._base()
        workspace = base(staging_dir)
        for relative, content in sorted(
            derive_reference_files(self.source_files, self.variant).items()
        ):
            target = workspace / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        from .fixtures import _commit_fixture

        _commit_fixture(workspace)
        return workspace

    def cleanup(self, workspace: Path) -> None:
        self._base().cleanup(workspace)

    def _base(self) -> TaskGuidanceWorkspaceFactory:
        return TaskGuidanceWorkspaceFactory(
            scenario=self.scenario,
            bundle=self.bundle,
        )


@dataclass(frozen=True)
class ReferenceFileWorkspaceFactory:
    """A fresh fixture-project workspace carrying the reference file set.

    The files come from the scenario's reference-creation output (or the
    retain fixture while no reference-creation record exists); the
    declared variant derives deterministically — ``with-plan`` writes
    the files exactly as created, ``incomplete`` strips the execution
    plan and guts the requirements.
    """

    scenario: TaskGuidanceScenario
    variant: str
    bundle: Path
    source_files: Mapping[str, str]

    @property
    def _derived(self) -> dict[str, str]:
        return derive_reference_files(self.source_files, self.variant)

    def fingerprint(self) -> object:
        digest = hashlib.sha256()
        for path, content in sorted(self._derived.items()):
            digest.update(path.encode("utf-8"))
            digest.update(b"\0")
            digest.update(content.encode("utf-8"))
            digest.update(b"\0")
        return {
            "type": "task-guidance-reference-file",
            "scenario_id": self.scenario.scenario_id,
            "variant": self.variant,
            "files_sha256": digest.hexdigest(),
            "base": self._base().fingerprint(),
        }

    def __call__(self, staging_dir: Path) -> Path:
        base = self._base()
        workspace = base(staging_dir)
        for relative, content in sorted(self._derived.items()):
            target = workspace / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        from .fixtures import _commit_fixture

        _commit_fixture(workspace)
        return workspace

    def cleanup(self, workspace: Path) -> None:
        self._base().cleanup(workspace)

    def _base(self) -> TaskGuidanceWorkspaceFactory:
        return TaskGuidanceWorkspaceFactory(
            scenario=self.scenario,
            bundle=self.bundle,
        )


@dataclass(frozen=True)
class GeneratedTaskWorkspaceFactory:
    """A fresh fixture-project workspace carrying generated task files.

    The files come from one producer run's recorded ``task_files``; a new
    agent plans from them exactly as they were written, with no access to
    the producer's session or scratch state.
    """

    scenario: TaskGuidanceScenario
    bundle: Path
    task_files: Mapping[str, str]

    def fingerprint(self) -> object:
        digest = hashlib.sha256()
        for path in sorted(self.task_files):
            digest.update(path.encode("utf-8"))
            digest.update(b"\0")
            digest.update(self.task_files[path].encode("utf-8"))
            digest.update(b"\0")
        return {
            "type": "task-guidance-generated-task",
            "scenario_id": self.scenario.scenario_id,
            "files_sha256": digest.hexdigest(),
            "base": self._base().fingerprint(),
        }

    def __call__(self, staging_dir: Path) -> Path:
        base = self._base()
        workspace = base(staging_dir)
        for relative, content in sorted(self.task_files.items()):
            target = workspace / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        from .fixtures import _commit_fixture

        _commit_fixture(workspace)
        return workspace

    def cleanup(self, workspace: Path) -> None:
        self._base().cleanup(workspace)

    def _base(self) -> TaskGuidanceWorkspaceFactory:
        return TaskGuidanceWorkspaceFactory(
            scenario=self.scenario,
            bundle=self.bundle,
        )
