from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from agent_eval.runner import (
    completeness,
    render_selection,
    select_cell_records,
)

from .configuration import (
    AGENTS,
    CATEGORIES,
    all_producer_cells,
    negative_control_designations,
    plan_variants,
    producer_cells,
)
from .evaluation.matrix import (
    planning_session_cases,
    task_creation_from_plan_cases,
)
from .handoff_semantic import handoff_assessment_subject_identity
from .scenarios import SCENARIOS
from .file_quality import aggregate_file_fidelity, aggregate_file_readability
from .plan_content import aggregate_plan_content
from .quality import aggregate_quality_dimensions
from .semantic import (
    QUALITY_DIMENSIONS,
    aggregate_quality_metrics,
    assessment_subject_identity,
    continuation_cell_identity,
    expected_producer_cells,
    from_plan_cell_identity,
    handoff_cell_identity,
    planning_cell_identity,
    producer_cell_identity,
    scenario_cell_identity,
)
from .stages import STAGES
from .topology import task_tree


def _scenarios_with_stage(stage: str) -> list:
    """The scenarios whose category declares one stage."""

    return [
        scenario
        for scenario in SCENARIOS
        if stage in CATEGORIES[scenario.category]["stages"]
    ]


def _semantic_quality(
    semantic_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Cohort quality over the per-subject assessment records."""

    subjects = [
        (record.get("subject") or {}, record.get("assessment"))
        for record in semantic_records
        if isinstance(record.get("assessment"), dict)
    ]
    groups: dict[str, list[dict[str, Any]]] = {
        "all": [assessment for _, assessment in subjects],
    }
    for subject, assessment in subjects:
        profile = str(subject.get("profile"))
        effort = str(subject.get("reasoning_effort"))
        groups.setdefault(profile, []).append(assessment)
        groups.setdefault(f"{profile}:{effort}", []).append(assessment)
    return {
        "cohorts": {
            name: aggregate_quality_metrics(items)
            for name, items in groups.items()
            if items
        }
    }


def _expected_producers() -> set[str]:
    return {
        f"{scenario.scenario_id}:{profile}:{effort}"
        for scenario in SCENARIOS
        for profile, effort in expected_producer_cells(scenario)
    }


def _expected_reference_creations() -> set[str]:
    return {
        scenario.scenario_id for scenario in _scenarios_with_stage("reference-creation")
    }


def _expected_reference_plans() -> set[str]:
    return {
        f"{scenario.scenario_id}:{variant}:{profile}:{effort}"
        for scenario in _scenarios_with_stage("reference-plan")
        for variant in plan_variants(scenario.category)
        for profile, effort in producer_cells(scenario.category)
    }


def _expected_same_agent_plans() -> set[str]:
    from .evaluation.matrix import same_agent_plan_cases

    return {_same_agent_cell_identity(case) for case in same_agent_plan_cases()}


def _same_agent_cell_identity(case) -> str:
    token = "" if case.thinking == "default" else f":{case.thinking}"
    return f"{case.scenario_id}:{case.source}:{case.agent}:{case.effort}{token}"


def _expected_semantics() -> set[str]:
    from .evaluation.matrix import task_creation_assessment_cases

    return {_file_subject_identity(case) for case in task_creation_assessment_cases()}


def _file_subject_identity(case) -> str:
    """One file-subject case's freeze identity.

    Mirrors ``assessment_subject_identity``: one-shot subjects keep the
    historical identity, from-plan and reference subjects carry their
    source tokens.
    """

    prefix = ""
    if case.source != "one-shot":
        tokens = [case.source]
        if case.variant is not None:
            tokens.append(case.variant)
        if case.parent_variant is not None:
            tokens.append(case.parent_variant)
        if case.thinking != "default":
            tokens.append(f"thinking-{case.thinking}")
        prefix = ":".join(tokens) + ":"
    return f"{case.scenario_id}:{prefix}{case.agent}:{case.effort}"


def _expected_negative_controls() -> set[str]:
    return {control["scenario"] for control in negative_control_designations()}


def _expected_quality() -> set[str]:
    from .evaluation.matrix import task_quality_assessment_cases

    return {_file_subject_identity(case) for case in task_quality_assessment_cases()}


def _expected_fresh_agent_plans() -> set[str]:
    from .evaluation.matrix import fresh_agent_plan_cases

    return {_same_agent_cell_identity(case) for case in fresh_agent_plan_cases()}


def _expected_file_assessments() -> set[str]:
    from .evaluation.matrix import file_fidelity_cases

    return {_file_subject_identity(case) for case in file_fidelity_cases()}


def _plan_stage_subjects() -> set[str]:
    """Shared subjects of the plan-judging assessment stages."""

    from .evaluation.matrix import handoff_assessment_cases

    return {
        f"{case.scenario_id}:{case.variant}:{case.agent}:{case.effort}"
        for case in handoff_assessment_cases()
    }


def _expected_planning() -> set[str]:
    """The shared-plan cells, straight from the live matrix enumeration."""

    return {f"{case.scenario_id}:{case.variant}" for case in planning_session_cases()}


def _expected_from_plan() -> set[str]:
    """The from-plan cells, straight from the live matrix enumeration."""

    expected: set[str] = set()
    for case in task_creation_from_plan_cases():
        token = "" if case.thinking == "default" else f":{case.thinking}"
        expected.add(
            f"{case.scenario_id}:{case.parent_variant}:{case.variant}:"
            f"{case.agent}:{case.effort}{token}"
        )
    return expected


def _producer_values(cells: Mapping[str, tuple[Any, ...]]) -> list[dict[str, Any]]:
    """Producer records with the task tree derived for review."""

    return [
        {
            **record.value,
            "run_id": record.run_id,
            "task_tree": task_tree(record.value.get("task_files", {})),
        }
        for samples in cells.values()
        for record in samples
    ]


def _file_fidelity_summary(values: list[dict[str, Any]]) -> dict[str, Any]:
    return aggregate_file_fidelity(
        [record.get("assessment") or {} for record in values]
    )


def _file_readability_summary(values: list[dict[str, Any]]) -> dict[str, Any]:
    return aggregate_file_readability(
        [record.get("assessment") or {} for record in values]
    )


class _FreezeExport:
    """One stage's freeze wiring: identity, expected set, decorations."""

    def __init__(
        self,
        stage: str,
        *,
        identity,
        expected,
        decorate=None,
        summaries=(),
    ):
        self.stage = stage
        self.identity = identity
        self.expected = expected
        self.decorate = decorate
        self.summaries = summaries


# The freeze export registry. Adding a stage to the catalog with an
# ExportSpec plus one entry here freezes it: records, expected set,
# completeness row, and summaries, with no other freeze code changes.
def _expected_editorial_checks() -> set[str]:
    from .evaluation.matrix import editorial_check_cases

    return {
        f"{case.scenario_id}:{case.agent}:{case.effort}"
        for case in editorial_check_cases()
    }


def _expected_editorial_adoptions() -> set[str]:
    from .evaluation.matrix import editorial_adoption_cases

    return {
        f"{case.scenario_id}:{case.agent}:{case.effort}"
        for case in editorial_adoption_cases()
    }


def _expected_editorial_tones() -> set[str]:
    from .evaluation.matrix import editorial_tone_cases

    return {
        f"{case.scenario_id}:{case.agent}:{case.effort}"
        for case in editorial_tone_cases()
    }


def _editorial_cell_identity(value: Mapping[str, Any]) -> str:
    producer = value.get("producer") or {}
    return (
        f"{value.get('scenario_id')}:{producer.get('profile')}:"
        f"{producer.get('reasoning_effort')}"
    )


_FREEZE_EXPORTS: tuple[_FreezeExport, ...] = (
    _FreezeExport(
        "task-creation",
        identity=producer_cell_identity,
        expected=_expected_producers,
        decorate=_producer_values,
    ),
    _FreezeExport(
        "planning-session",
        identity=planning_cell_identity,
        expected=_expected_planning,
    ),
    _FreezeExport(
        "task-creation-from-plan",
        identity=from_plan_cell_identity,
        expected=_expected_from_plan,
    ),
    _FreezeExport(
        "reference-creation",
        identity=scenario_cell_identity,
        expected=_expected_reference_creations,
    ),
    _FreezeExport(
        "reference-plan",
        identity=handoff_cell_identity,
        expected=_expected_reference_plans,
    ),
    _FreezeExport(
        "same-agent-plan",
        identity=continuation_cell_identity,
        expected=_expected_same_agent_plans,
    ),
    _FreezeExport(
        "negative-control",
        identity=scenario_cell_identity,
        expected=_expected_negative_controls,
    ),
    _FreezeExport(
        "task-creation-assessment",
        identity=assessment_subject_identity,
        expected=_expected_semantics,
        summaries=(("semantic_quality", _semantic_quality),),
    ),
    _FreezeExport(
        "handoff-assessment",
        identity=handoff_assessment_subject_identity,
        expected=_plan_stage_subjects,
    ),
    _FreezeExport(
        "fresh-agent-plan",
        identity=continuation_cell_identity,
        expected=_expected_fresh_agent_plans,
    ),
    _FreezeExport(
        "task-quality-assessment",
        identity=assessment_subject_identity,
        expected=_expected_quality,
        summaries=(("quality_summary", aggregate_quality_dimensions),),
    ),
    _FreezeExport(
        "file-fidelity-assessment",
        identity=assessment_subject_identity,
        expected=_expected_file_assessments,
        summaries=(("file_fidelity_summary", _file_fidelity_summary),),
    ),
    _FreezeExport(
        "file-readability-assessment",
        identity=assessment_subject_identity,
        expected=_expected_file_assessments,
        summaries=(("file_readability_summary", _file_readability_summary),),
    ),
    _FreezeExport(
        "plan-content-assessment",
        identity=handoff_assessment_subject_identity,
        expected=_plan_stage_subjects,
        summaries=(("plan_content_summary", aggregate_plan_content),),
    ),
    _FreezeExport(
        "editorial-check",
        identity=_editorial_cell_identity,
        expected=_expected_editorial_checks,
    ),
    _FreezeExport(
        "editorial-tone-assessment",
        identity=_editorial_cell_identity,
        expected=_expected_editorial_tones,
    ),
    _FreezeExport(
        "editorial-adoption-assessment",
        identity=_editorial_cell_identity,
        expected=_expected_editorial_adoptions,
    ),
)


def consolidate_results(
    artifact_root: Path,
    *,
    labels: Sequence[str] | None = None,
    dataset_id: str = "task-guidance-b0-20260919",
    label: str = "current-guidance baseline",
    bundle: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Freeze the consolidated records of one completed evaluation.

    Selection delegates to the consolidation core: without ``labels`` every
    cell contributes its latest run label; with ``labels`` every record of
    the listed labels becomes one sample of its cell. Expected sets derive
    from the configuration manifest and the scenario data.
    """

    # Registry-driven collection: every stage with an export spec
    # contributes its record group, expected set, status, and summaries.
    groups: dict[str, dict[str, Any]] = {}
    for spec in _FREEZE_EXPORTS:
        stage = STAGES[spec.stage]
        export = stage.export
        assert export is not None
        cells = select_cell_records(
            artifact_root,
            record_name=stage.record,
            cell_identity=spec.identity,
            labels=labels,
        )
        values = spec.decorate(cells) if spec.decorate else _values(cells)
        groups[export.group] = {
            "cells": cells,
            "values": values,
            "expected": spec.expected(),
        }

    provider_cells = select_cell_records(
        artifact_root,
        record_name=STAGES["task-creation"].record,
        cell_identity=_provider_identity,
        labels=labels,
    )
    valid_provider_identities = {
        cell
        for cell, samples in provider_cells.items()
        if any(record.value.get("valid") is True for record in samples)
    }
    provider_blocker_values = [
        record.value
        for cell, samples in provider_cells.items()
        if cell not in valid_provider_identities
        for record in samples
        if record.value.get("valid") is False
        and any(
            "provider errors" in str(reason)
            for reason in record.value.get("invalid_reasons", ())
        )
    ]
    resolved_labels = sorted(
        {
            record.label
            for entry in groups.values()
            for samples in entry["cells"].values()
            for record in samples
        }
    )
    dataset: dict[str, Any] = {
        "schema_version": 2,
        "dataset_id": dataset_id,
        "label": label,
        # The resolved labels of the selected records: the explicit selection
        # when one was given, otherwise the labels default selection picked.
        "labels": resolved_labels,
        "bundle": dict(bundle) if bundle is not None else None,
        "selection": render_selection(groups["producer"]["cells"]),
    }
    for spec in _FREEZE_EXPORTS:
        export = STAGES[spec.stage].export
        entry = groups[export.group]
        dataset[f"{export.group}_records"] = entry["values"]
        for key, summary in spec.summaries:
            dataset[key] = summary(entry["values"])
    dataset["provider_blocker_records"] = provider_blocker_values
    status: dict[str, Any] = {}
    for spec in _FREEZE_EXPORTS:
        export = STAGES[spec.stage].export
        entry = groups[export.group]
        status[export.status_key] = (
            _status(entry["expected"], entry["cells"], valid_key="valid")
            if export.validity
            else completeness(entry["expected"], entry["cells"])
        )
    status["provider_blockers"] = {
        "present": len(provider_blocker_values),
        "identities": sorted(
            _provider_identity(record) for record in provider_blocker_values
        ),
    }
    dataset["status"] = status
    return dataset


def _provider_failure(record: Mapping[str, Any]) -> bool:
    """A run-level provider error, not a guidance-behavior finding."""

    reasons = record.get("invalid_reasons") or []
    return any(
        isinstance(reason, str) and reason.startswith("run failure:")
        for reason in reasons
    )


def render_summary(value: dict[str, Any]) -> str:
    status = value["status"]
    labels = value.get("labels")
    attempts = value.get("attempts")
    lines = [
        f"# Task-guidance {value['label']} status",
        "",
    ]
    if labels:
        lines.append("- Labels: " + ", ".join(f"`{item}`" for item in labels))
    elif isinstance(attempts, Mapping):
        # Historical frozen datasets record per-stage attempts.
        lines.extend(
            [
                f"- Producer attempt: `{attempts['producer']}`",
                f"- Handoff attempt: `{attempts['handoff']}`",
                f"- Semantic attempt: `{attempts['semantic']}`",
            ]
        )
    else:
        lines.append("- Labels: latest per cell")
    lines.extend(
        [
            "",
            "| Stage | Expected | Present | Valid | Invalid | Missing |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    # Registry-driven rows: every stage group present in the status
    # mapping renders one row, in catalog order. Validity-carrying
    # groups show their valid/invalid counts; judgment groups and
    # presence-only groups render dashes.
    for stage in STAGES.values():
        export = stage.export
        if export is None:
            continue
        group = status.get(export.status_key)
        if group is None:
            # Historical frozen datasets predate this stage or carry a
            # pre-rename status key.
            group = next(
                (
                    status[legacy]
                    for legacy in export.legacy_status_keys
                    if legacy in status
                ),
                None,
            )
        if group is None:
            continue
        if export.validity:
            lines.append(
                f"| {export.title} | {group['expected']} | {group['present']} | "
                f"{group['valid']} | {group['invalid']} | "
                f"{len(group['missing'])} |"
            )
        else:
            lines.append(
                f"| {export.title} | {group['expected']} | "
                f"{group['present']} | — | — | {len(group['missing'])} |"
            )
    provider_blockers = status["provider_blockers"]
    lines.append(
        f"| Provider setup blockers | — | {provider_blockers['present']} | "
        "— | — | — |"
    )
    invalid = [
        record
        for group_name in (
            "producer_records",
            "planning_records",
            "from_plan_records",
            "reference_plan_records",
            "handoff_records",
            "same_agent_records",
            "fresh_agent_records",
        )
        for record in value.get(group_name, ())
        if record.get("valid") is False
    ]
    validity_failures = [record for record in invalid if not _provider_failure(record)]
    provider_failures = [record for record in invalid if _provider_failure(record)]
    if validity_failures:
        lines.extend(["", "## Invalid records — validity failures", ""])
        for record in validity_failures:
            identity = (
                producer_cell_identity(record)
                if "variant" not in record
                else handoff_cell_identity(record)
            )
            lines.append(
                f"- `{identity}`: "
                + "; ".join(str(item) for item in record["invalid_reasons"])
            )
    if provider_failures:
        lines.extend(
            [
                "",
                "## Invalid records — provider failures",
                "",
                "Run-level provider errors (outages, authentication), not"
                " guidance-behavior findings.",
                "",
            ]
        )
        for record in provider_failures:
            identity = (
                producer_cell_identity(record)
                if "variant" not in record
                else handoff_cell_identity(record)
            )
            lines.append(
                f"- `{identity}`: "
                + "; ".join(str(item) for item in record["invalid_reasons"])
            )
    if value["provider_blocker_records"]:
        lines.extend(["", "## Provider setup blockers", ""])
        for record in value["provider_blocker_records"]:
            lines.append(
                f"- `{_provider_identity(record)}`: "
                + "; ".join(str(item) for item in record["invalid_reasons"])
            )
    quality = value.get("semantic_quality", {})
    cohorts = quality.get("cohorts", {})
    if cohorts:
        lines.extend(
            [
                "",
                "## Task-creation semantic quality",
                "",
                "| Cohort | Assessments | Overall success | "
                + " | ".join(_quality_title(name) for name in QUALITY_DIMENSIONS)
                + " |",
                "|---|---:|---:|" + "---:|" * len(QUALITY_DIMENSIONS),
            ]
        )
        for name in (
            "all",
            *AGENTS,
            *(f"{agent}:{effort}" for agent, effort in all_producer_cells()),
        ):
            cohort = cohorts.get(name)
            if not cohort:
                continue
            dimensions = cohort["dimensions"]
            lines.append(
                f"| {_cohort_title(name)} | {cohort['assessment_count']} | "
                f"{cohort['overall_success_percentage']:.1f}% | "
                + " | ".join(
                    f"{dimensions[dimension]['average_score']:.1f}%"
                    for dimension in QUALITY_DIMENSIONS
                )
                + " |"
            )
    return "\n".join(lines).rstrip() + "\n"


def _values(cells: Mapping[str, tuple[Any, ...]]) -> list[dict[str, Any]]:
    """Record values with the exact run id of each sample.

    The run id lets the collector map every frozen record to the raw run
    that produced it, so multiple samples of one cell — repeated
    invocations under a label, ``--samples N``, or ``--fresh`` reruns —
    can never collapse onto another sample's run.
    """

    return [
        {**record.value, "run_id": record.run_id}
        for samples in cells.values()
        for record in samples
    ]


def _quality_title(name: str) -> str:
    return {
        "fragmentation": "Fragmentation",
        "phase_only_children": "Phase-only",
        "layer_split_without_independent_value": "Layer split",
        "evidence_reownership": "Evidence reownership",
        "unsafe_dependencies": "Dependency safety",
        "piecewise_crossing_evidence": "Production crossing",
    }[name]


def _cohort_title(name: str) -> str:
    if name == "all":
        return "All"
    if ":" in name:
        agent, effort = name.split(":", 1)
        return f"{agent.upper()} {effort}"
    return name.upper()


def _provider_identity(value: dict[str, Any]) -> str:
    producer = value.get("producer") or {}
    return (
        f"{producer.get('profile')}:{producer.get('model')}:"
        f"{producer.get('reasoning_effort')}"
    )


def _status(
    expected: set[str],
    cells: Mapping[str, tuple[Any, ...]],
    *,
    valid_key: str,
) -> dict[str, Any]:
    """Cell-level status: the latest sample of each cell carries validity."""

    valid = 0
    invalid = 0
    for samples in cells.values():
        representative = max(
            samples,
            key=lambda record: (record.sample_index, record.modified),
        )
        if representative.value.get(valid_key) is True:
            valid += 1
        elif representative.value.get(valid_key) is False:
            invalid += 1
    return {
        "expected": len(expected),
        "present": len(cells),
        "valid": valid,
        "invalid": invalid,
        "missing": sorted(set(expected) - set(cells)),
    }
