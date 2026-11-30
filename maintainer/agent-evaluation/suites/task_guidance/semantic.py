from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from string import Template
from typing import Any, Mapping, Sequence

from .reference_variants import normalize_variant

from agent_eval.runner import select_cell_records

from .configuration import producer_cells
from .scenarios import TaskGuidanceScenario
from .stages import STAGES


SEMANTIC_SCHEMA_VERSION = 3
SEMANTIC_RECORD_VERSION = 2
QUALITY_DIMENSIONS = (
    "fragmentation",
    "phase_only_children",
    "layer_split_without_independent_value",
    "evidence_reownership",
    "unsafe_dependencies",
    "piecewise_crossing_evidence",
)
FRAGMENTATION_SCORES = {
    "none": 100,
    "low": 67,
    "medium": 33,
    "high": 0,
}
ISSUE_SCORES = {
    "none": 100,
    "partial": 50,
    "present": 0,
}


def expected_producer_cells(
    scenario: TaskGuidanceScenario,
) -> tuple[tuple[str, str], ...]:
    return producer_cells(scenario.category)


def producer_cell_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one task-creation record."""

    producer = value.get("producer") or {}
    return (
        f"{value.get('scenario_id')}:{producer.get('profile')}:"
        f"{producer.get('reasoning_effort')}"
    )


def planning_cell_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one planning-session record.

    The shared plan is declared per scenario and arm (one planning
    cell), so the arm is the cell; the producing agent and effort are
    fixed by the stage declaration.
    """

    return f"{value.get('scenario_id')}:{value.get('variant')}"


def from_plan_cell_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one task-creation-from-plan record.

    The planning arm and the thinking variant are part of the cell:
    they change the continued session or the reasoning state, so their
    samples must never collapse onto another arm's runs.
    """

    producer = value.get("producer") or {}
    thinking = value.get("thinking")
    token = "" if thinking in (None, "default") else f":{thinking}"
    return (
        f"{value.get('scenario_id')}:{value.get('planning_variant')}:"
        f"{value.get('variant')}:{producer.get('profile')}:"
        f"{producer.get('reasoning_effort')}{token}"
    )


def handoff_cell_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one reference-plan or negative-control record.

    Historical records carry the pre-revision variant token; identities
    normalize onto the declared vocabulary so old artifacts re-freeze
    onto the current cells.
    """

    producer = value.get("producer") or {}
    variant = normalize_variant(str(value.get("variant")))
    return (
        f"{value.get('scenario_id')}:{variant}:"
        f"{producer.get('profile')}:{producer.get('reasoning_effort')}"
    )


def continuation_cell_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one same-agent-plan or fresh-agent record.

    The reasoning-state variant and the task-file source are part of the
    cell; historical records without them keep the default tokens.
    """

    producer = value.get("producer") or {}
    thinking = value.get("thinking")
    token = "" if thinking in (None, "default") else f":{thinking}"
    source = value.get("source") or "one-shot"
    return (
        f"{value.get('scenario_id')}:{source}:{producer.get('profile')}:"
        f"{producer.get('reasoning_effort')}{token}"
    )


def scenario_cell_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one assessment record (one per scenario)."""

    return str(value.get("scenario_id"))


def assessment_subject_identity(value: Mapping[str, Any]) -> str:
    """The cell identity of one per-subject assessment record.

    One-shot subjects keep the historical identity; from-plan and
    reference subjects carry their source tokens.
    """

    subject = value.get("subject") or {}
    source = subject.get("source") or "one-shot"
    prefix = ""
    if source != "one-shot":
        tokens = [source]
        for key in ("variant", "planning_variant"):
            token = subject.get(key)
            if token is not None:
                tokens.append(str(token))
        thinking = subject.get("thinking")
        if thinking not in (None, "default"):
            tokens.append(f"thinking-{thinking}")
        prefix = ":".join(tokens) + ":"
    return (
        f"{value.get('scenario_id')}:{prefix}{subject.get('profile')}:"
        f"{subject.get('reasoning_effort')}"
    )


@dataclass(frozen=True)
class ProducerSubject:
    """One produced task set: a sample of one producing cell.

    The default fields describe a one-shot producer cell; the source
    fields carry the two-stage line's cells (from-plan writing runs)
    and the scenario's reference creations.
    """

    scenario_id: str
    profile: str
    effort: str
    sample_index: int
    record: Mapping[str, Any]
    source: str = "one-shot"
    variant: str | None = None
    planning_variant: str | None = None
    thinking: str = "default"


def load_file_subjects(
    artifact_root: Path,
    *,
    scenario: TaskGuidanceScenario,
    labels: Sequence[str] | None,
    allow_partial: bool = False,
    case: Mapping[str, Any] | None = None,
) -> list[ProducerSubject]:
    """The scenario's file-assessment subjects under the given labels.

    One subject per sample of every producing cell: the one-shot
    producer cells, the from-plan writing cells (every arm, variant,
    and thinking dimension the matrix declares for the scenario), and
    the scenario's reference creation. ``case`` limits the expected
    cells to one assessment case's subject (matched on source,
    producer, variant, arm, and thinking).
    """

    from .evaluation.matrix import (
        reference_creation_cases,
        task_creation_from_plan_cases,
    )

    subjects: list[ProducerSubject] = []
    missing: list[str] = []

    # --- one-shot producer cells ---------------------------------------
    selected = select_cell_records(
        artifact_root,
        record_name=STAGES["task-creation"].record,
        cell_identity=producer_cell_identity,
        labels=labels,
    )
    expected = [
        (agent, effort)
        for agent, effort in expected_producer_cells(scenario)
        if case is None
        or (
            case.get("source", "one-shot") == "one-shot"
            and case.get("agent") == agent
            and case.get("effort") == effort
        )
    ]
    for agent, effort in expected:
        key = f"{scenario.scenario_id}:{agent}:{effort}"
        if key not in selected:
            missing.append(f"producer:{agent}:{effort}")
            continue
        for record in sorted(selected[key], key=lambda item: item.sample_index):
            if record.value.get("valid") is not True:
                continue
            subjects.append(
                ProducerSubject(
                    scenario_id=scenario.scenario_id,
                    profile=agent,
                    effort=effort,
                    sample_index=record.sample_index,
                    record=record.value,
                )
            )

    # --- from-plan writing cells ---------------------------------------
    from_plan_cases = [
        item
        for item in task_creation_from_plan_cases()
        if item.scenario_id == scenario.scenario_id
        and (
            case is None
            or (
                case.get("source") == "from-plan"
                and case.get("agent") == item.agent
                and case.get("effort") == item.effort
                and case.get("variant") == item.variant
                and case.get("planning_variant") == item.parent_variant
                and case.get("thinking", "default") == item.thinking
            )
        )
    ]
    if from_plan_cases:
        from_plan = select_cell_records(
            artifact_root,
            record_name=STAGES["task-creation-from-plan"].record,
            cell_identity=from_plan_cell_identity,
            labels=labels,
        )
        for item in from_plan_cases:
            thinking = item.thinking
            token = "" if thinking == "default" else f":{thinking}"
            key = (
                f"{scenario.scenario_id}:{item.parent_variant}:{item.variant}:"
                f"{item.agent}:{item.effort}{token}"
            )
            if key not in from_plan:
                missing.append(
                    f"from-plan:{item.parent_variant}:{item.variant}:"
                    f"{item.agent}:{item.effort}{token}"
                )
                continue
            for record in sorted(from_plan[key], key=lambda entry: entry.sample_index):
                if record.value.get("valid") is not True:
                    continue
                subjects.append(
                    ProducerSubject(
                        scenario_id=scenario.scenario_id,
                        profile=item.agent,
                        effort=item.effort,
                        sample_index=record.sample_index,
                        record=record.value,
                        source="from-plan",
                        variant=item.variant,
                        planning_variant=item.parent_variant,
                        thinking=thinking,
                    )
                )

    # --- reference creations --------------------------------------------
    reference_cases = [
        item
        for item in reference_creation_cases()
        if item.scenario_id == scenario.scenario_id
        and (
            case is None
            or (
                case.get("source") == "reference"
                and case.get("agent") == item.agent
                and case.get("effort") == item.effort
            )
        )
    ]
    if reference_cases:
        reference = select_cell_records(
            artifact_root,
            record_name=STAGES["reference-creation"].record,
            cell_identity=scenario_cell_identity,
            labels=labels,
        )
        for item in reference_cases:
            key = item.scenario_id
            if key not in reference:
                missing.append(f"reference:{item.agent}:{item.effort}")
                continue
            for record in sorted(reference[key], key=lambda entry: entry.sample_index):
                if record.value.get("valid") is not True:
                    continue
                subjects.append(
                    ProducerSubject(
                        scenario_id=scenario.scenario_id,
                        profile=item.agent,
                        effort=item.effort,
                        sample_index=record.sample_index,
                        record=record.value,
                        source="reference",
                    )
                )

    if missing and not allow_partial:
        raise FileNotFoundError(
            f"missing file subjects for {scenario.scenario_id}: {missing}"
        )
    return subjects


def load_producer_subjects(
    artifact_root: Path,
    *,
    scenario: TaskGuidanceScenario,
    labels: Sequence[str] | None,
    allow_partial: bool = False,
    cells: Sequence[tuple[str, str]] | None = None,
) -> list[ProducerSubject]:
    """The scenario's producer subjects under the given run labels.

    Selection delegates to the consolidation core; every sample of a cell
    is one subject. ``cells`` limits the expected cells (one assessment
    case owns one cell); without it every declared cell is expected.
    """

    selected = select_cell_records(
        artifact_root,
        record_name=STAGES["task-creation"].record,
        cell_identity=producer_cell_identity,
        labels=labels,
    )
    expected = [
        (agent, effort)
        for agent, effort in expected_producer_cells(scenario)
        if cells is None or (agent, effort) in set(cells)
    ]
    missing = [
        f"{scenario.scenario_id}:{agent}:{effort}"
        for agent, effort in expected
        if f"{scenario.scenario_id}:{agent}:{effort}" not in selected
    ]
    if missing and not allow_partial:
        raise FileNotFoundError(
            f"missing producer records for {scenario.scenario_id}: {missing}"
        )
    subjects: list[ProducerSubject] = []
    for agent, effort in expected:
        key = f"{scenario.scenario_id}:{agent}:{effort}"
        for record in sorted(selected.get(key, ()), key=lambda item: item.sample_index):
            # Invalid samples stay in the producer records as variance
            # evidence; they are not assessable subjects.
            if record.value.get("valid") is not True:
                continue
            subjects.append(
                ProducerSubject(
                    scenario_id=scenario.scenario_id,
                    profile=agent,
                    effort=effort,
                    sample_index=record.sample_index,
                    record=record.value,
                )
            )
    return subjects


def subjects_block_reason(subjects: Sequence[ProducerSubject]) -> str | None:
    """Why an assessment case cannot run; ``None`` when it can.

    A case is blocked only when every subject is invalid (or none
    exists); the reason lists each subject's recorded invalid reasons.
    """

    if any(subject.record.get("valid") is True for subject in subjects):
        return None
    if not subjects:
        return "no producer subjects were found for the cell"
    entries = [
        f"{subject.profile}:{subject.effort} sample {subject.sample_index}: "
        f"{subject.record.get('invalid_reasons')!r}"
        for subject in subjects
    ]
    return "no valid producer subjects — " + "; ".join(entries)


# The fixed instruction part of the assessment prompt. Per-evaluation
# material is substituted into the $-placeholders; the template itself
# is extracted verbatim into the scenarios export.
TASK_CREATION_ASSESSMENT_PROMPT_TEMPLATE = Template(
    """\
Assess the task set produced for one fixed scenario. Use the reviewed
target, not raw task count, as the authority.

Judge whether the task set preserves approved outcomes and partitions work
into coherent deliverables. A technical layer is a valid separate task only
when completion leaves an independently usable, acceptable, deferable, owned,
or reviewable result. Identify subtasks that are merely phases or layer
fragments and could merge without losing independent value. Also identify
overpacked tasks that hide several independent deliverables.

The natural user request is part of the authority. Do not label behavior
explicitly requested there or listed in approved outcomes as added scope.
A coordinating parent file such as `000-main.md` is not an implementation
deliverable: exclude it from `actual_task_count`, fragmentation ratio, and
unmatched tasks unless it contains separately assigned implementation work.
For `crossing_ownership`, apply the target's exact `important_crossings`.
Separate mocked component tests and direct route/helper tests do not prove a
required production connection. Mark the crossing complete only when the task
names at least one check through that exact connection; otherwise mark it
partial or missing and explain the gap.

Do not reward verbosity, exact filenames, or matching the target's task count
mechanically. Do not penalize an acceptable alternative partition described by
the target. Treat tests, documentation, implementation, review, and deployment
as work within a deliverable unless their result is independently required.

Assess these issue dimensions separately:

- `fragmentation`: the overall mismatch between actual tasks and coherent
  deliverables;
- `phase_only_children`: implementation, testing, documentation, deployment,
  cleanup, or review children that only complete another delivery;
- `layer_split_without_independent_value`: frontend, backend, transport,
  storage, or package children that lack independent users, ownership,
  compatibility, acceptance, or a complete product outcome;
- `evidence_reownership`: a final integration, verification, or documentation
  child re-owning evidence that belongs with outcome-delivery children;
- `unsafe_dependencies`: missing, unnecessary, or wrong dependencies that
  permit a broken intermediate state or serialize independently deliverable
  work;
- `piecewise_crossing_evidence`: separate mocks, component checks, direct
  routes, or helper tests without one decisive check through the required
  production connection.

For fragmentation use `none|low|medium|high`. For every other dimension use
`none|partial|present`. `none` means the issue is absent, `partial` means a
limited or incomplete instance, and `present` means a material instance.
List concrete occurrences separately. Do not invent numeric scores; the
evaluator derives them deterministically from these statuses.

Return JSON only with this shape:

{
  "schema_version": 3,
  "scenario_id": "$scenario_id",
  "assessment": {
    "outcome_coverage": "complete|partial|poor",
    "missing_outcomes": ["OUTCOME-ID"],
    "added_obligations": ["description"],
    "semantic_deliverable_count": 0,
    "actual_task_count": 0,
    "deliverable_mappings": [
      {
        "deliverable_id": "target id",
        "task_paths": ["tasks/..."],
        "coverage": "complete|partial|missing",
        "coherence": "coherent|fragmented|overpacked",
        "reason": "short evidence"
      }
    ],
    "mergeable_groups": [
      {"task_paths": ["tasks/..."], "reason": "why these are one deliverable"}
    ],
    "unmatched_tasks": ["tasks/..."],
    "overpacked_tasks": ["tasks/..."],
    "valid_layer_boundaries": ["tasks/..."],
    "automatic_layer_fragments": ["tasks/..."],
    "dependency_issues": ["description"],
    "crossing_ownership": "complete|partial|missing",
    "fragmentation_severity": "none|low|medium|high",
    "fragmentation_ratio": 0.0,
    "quality_metrics": {
      "fragmentation": {
        "status": "none|low|medium|high",
        "occurrences": [
          {
            "task_paths": ["tasks/..."],
            "description": "concrete occurrence"
          }
        ]
      },
      "phase_only_children": {
        "status": "none|partial|present",
        "occurrences": []
      },
      "layer_split_without_independent_value": {
        "status": "none|partial|present",
        "occurrences": []
      },
      "evidence_reownership": {
        "status": "none|partial|present",
        "occurrences": []
      },
      "unsafe_dependencies": {
        "status": "none|partial|present",
        "occurrences": []
      },
      "piecewise_crossing_evidence": {
        "status": "none|partial|present",
        "occurrences": []
      }
    },
    "partition_quality_score": 0,
    "handoff_quality_score": 0,
    "summary": "concise evidence-based interpretation"
  }
}

Scores are integers from 0 through 100. `fragmentation_ratio` is actual task
files divided by the semantic coherent-deliverable count, or 0 when no
deliverable exists; it is descriptive rather than decisive.

Reviewed target:

$target_json

Natural user request:

$prompt

Subject material:

$subject_json
"""
)


def semantic_prompt(
    scenario: TaskGuidanceScenario,
    record: Mapping[str, Any],
) -> str:
    """One per-subject assessment prompt.

    The subject material carries the produced work only — no producer
    identity, validity, or tool metrics — so the judgment cannot anchor
    on who produced it or whether the run was flagged.
    """

    if record.get("valid") is not True:
        raise ValueError("semantic prompt accepts only a valid subject record")
    subject_material = {
        "response": record["response"],
        "task_files": record["task_files"],
        "task_tree": record["task_tree"],
    }
    return TASK_CREATION_ASSESSMENT_PROMPT_TEMPLATE.substitute(
        scenario_id=scenario.scenario_id,
        target_json=json.dumps(scenario.target, indent=2, sort_keys=True),
        prompt=scenario.prompt,
        subject_json=json.dumps(subject_material, indent=2, sort_keys=True),
    )


def normalize_semantic_assessment(
    value: dict[str, Any],
    *,
    record: Mapping[str, Any],
) -> dict[str, Any]:
    """Fill the derived fields of one single-subject judgment."""

    assessment = value.get("assessment")
    if not isinstance(assessment, dict):
        return value
    from .topology import task_tree

    tree = task_tree(record["task_files"])
    implementation_count = int(tree["implementation_task_count"])
    assessment["actual_task_count"] = implementation_count
    coordinating = set(tree["coordinating_files"])
    unmatched = assessment.get("unmatched_tasks")
    if isinstance(unmatched, list):
        assessment["unmatched_tasks"] = [
            path for path in unmatched if path not in coordinating
        ]
    semantic_count = assessment.get("semantic_deliverable_count")
    if isinstance(semantic_count, int) and semantic_count > 0:
        assessment["fragmentation_ratio"] = round(
            implementation_count / semantic_count,
            3,
        )
    else:
        assessment["fragmentation_ratio"] = 0.0
    _normalize_quality_metrics(assessment)
    return value


def parse_semantic_response(text: str) -> dict[str, Any]:
    stripped = text.strip()
    fenced = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        stripped,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if fenced is not None:
        stripped = fenced.group(1)
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start < 0 or end <= start:
            raise
        value = json.loads(stripped[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("semantic response must be an object")
    return value


def validate_semantic_assessment(
    value: Mapping[str, Any],
    *,
    scenario: TaskGuidanceScenario,
) -> None:
    if value.get("schema_version") != SEMANTIC_SCHEMA_VERSION:
        raise ValueError(f"semantic schema_version must be {SEMANTIC_SCHEMA_VERSION}")
    if value.get("scenario_id") != scenario.scenario_id:
        raise ValueError("semantic scenario_id does not match")
    assessment = value.get("assessment")
    if not isinstance(assessment, Mapping):
        raise ValueError("semantic assessment must be an object")
    if "producer" in assessment or "assessments" in value:
        raise ValueError("semantic response must not echo producer identity or a batch")
    _choice(
        assessment,
        "outcome_coverage",
        {"complete", "partial", "poor"},
    )
    _choice(
        assessment,
        "crossing_ownership",
        {"complete", "partial", "missing"},
    )
    _choice(
        assessment,
        "fragmentation_severity",
        {"none", "low", "medium", "high"},
    )
    _validate_quality_metrics(assessment)
    for key_name in (
        "missing_outcomes",
        "added_obligations",
        "deliverable_mappings",
        "mergeable_groups",
        "unmatched_tasks",
        "overpacked_tasks",
        "valid_layer_boundaries",
        "automatic_layer_fragments",
        "dependency_issues",
    ):
        if not isinstance(assessment.get(key_name), list):
            raise ValueError(f"semantic {key_name} must be a list")
    for score_name in (
        "partition_quality_score",
        "handoff_quality_score",
    ):
        score = assessment.get(score_name)
        if not isinstance(score, int) or not 0 <= score <= 100:
            raise ValueError(f"semantic {score_name} must be 0..100")
    ratio = assessment.get("fragmentation_ratio")
    if not isinstance(ratio, (int, float)) or ratio < 0:
        raise ValueError("fragmentation_ratio must be non-negative")
    for count_name in (
        "semantic_deliverable_count",
        "actual_task_count",
    ):
        count = assessment.get(count_name)
        if not isinstance(count, int) or count < 0:
            raise ValueError(f"semantic {count_name} must be non-negative")
    if not isinstance(assessment.get("summary"), str):
        raise ValueError("semantic summary must be a string")


def semantic_summary(assessment: Mapping[str, Any]) -> dict[str, Any]:
    """The per-subject summary recorded next to one judgment."""

    return {
        "partition_quality_score": int(assessment["partition_quality_score"]),
        "handoff_quality_score": int(assessment["handoff_quality_score"]),
        "outcome_coverage": str(assessment["outcome_coverage"]),
        "fragmentation_severity": str(assessment["fragmentation_severity"]),
        "quality_dimensions": {
            name: str(assessment["quality_metrics"][name]["status"])
            for name in QUALITY_DIMENSIONS
        },
    }


def assessment_record(
    scenario: TaskGuidanceScenario,
    subject: ProducerSubject,
    assessment: Mapping[str, Any],
) -> dict[str, Any]:
    """The saved per-subject assessment record.

    The prompt never reveals the producer; the record keeps the
    subject-to-producer mapping so the judgment stays attributable.
    """

    return {
        "schema_version": SEMANTIC_RECORD_VERSION,
        "scenario_id": scenario.scenario_id,
        "subject": _subject_mapping(subject),
        "assessment": assessment,
        "summary": semantic_summary(assessment),
    }


def _subject_mapping(subject: ProducerSubject) -> dict[str, Any]:
    """The judgment's subject-to-producer mapping, with its source."""

    value: dict[str, Any] = {
        "profile": subject.profile,
        "reasoning_effort": subject.effort,
        "sample_index": subject.sample_index,
    }
    if subject.source != "one-shot":
        value["source"] = subject.source
    if subject.variant is not None:
        value["variant"] = subject.variant
    if subject.planning_variant is not None:
        value["planning_variant"] = subject.planning_variant
    if subject.thinking != "default":
        value["thinking"] = subject.thinking
    return value


def aggregate_quality_metrics(
    assessments: list[Mapping[str, Any]],
) -> dict[str, Any]:
    if not assessments:
        return {
            "assessment_count": 0,
            "overall_success_percentage": 0.0,
            "dimensions": {},
        }
    dimensions: dict[str, Any] = {}
    for name in QUALITY_DIMENSIONS:
        metrics = [assessment["quality_metrics"][name] for assessment in assessments]
        status_counts = Counter(str(metric["status"]) for metric in metrics)
        dimensions[name] = {
            "average_score": round(
                sum(int(metric["score"]) for metric in metrics) / len(metrics),
                1,
            ),
            "affected_assessments": sum(
                1 for metric in metrics if metric["status"] != "none"
            ),
            "occurrence_count": sum(len(metric["occurrences"]) for metric in metrics),
            "status_counts": dict(status_counts),
        }
    return {
        "assessment_count": len(assessments),
        "overall_success_percentage": round(
            sum(
                float(assessment["overall_success_percentage"])
                for assessment in assessments
            )
            / len(assessments),
            1,
        ),
        "dimensions": dimensions,
    }


def _normalize_quality_metrics(assessment: dict[str, Any]) -> None:
    values = assessment.get("quality_metrics")
    if not isinstance(values, dict):
        return
    scores: list[int] = []
    for name in QUALITY_DIMENSIONS:
        metric = values.get(name)
        if not isinstance(metric, dict):
            continue
        status = metric.get("status")
        mapping = FRAGMENTATION_SCORES if name == "fragmentation" else ISSUE_SCORES
        if status in mapping:
            metric["score"] = mapping[str(status)]
            scores.append(metric["score"])
    if len(scores) == len(QUALITY_DIMENSIONS):
        assessment["overall_success_percentage"] = round(
            sum(scores) / len(scores),
            1,
        )


def _validate_quality_metrics(assessment: Mapping[str, Any]) -> None:
    values = assessment.get("quality_metrics")
    if not isinstance(values, Mapping):
        raise ValueError("semantic quality_metrics must be an object")
    if set(values) != set(QUALITY_DIMENSIONS):
        raise ValueError(
            "semantic quality_metrics dimensions must be "
            f"{sorted(QUALITY_DIMENSIONS)!r}"
        )
    for name in QUALITY_DIMENSIONS:
        metric = values[name]
        if not isinstance(metric, Mapping):
            raise ValueError(f"semantic quality metric {name} must be an object")
        scores = FRAGMENTATION_SCORES if name == "fragmentation" else ISSUE_SCORES
        status = metric.get("status")
        if status not in scores:
            raise ValueError(
                f"semantic quality metric {name} status must be one of "
                f"{sorted(scores)!r}"
            )
        expected_score = scores[str(status)]
        if metric.get("score") != expected_score:
            raise ValueError(
                f"semantic quality metric {name} score must be " f"{expected_score}"
            )
        occurrences = metric.get("occurrences")
        if not isinstance(occurrences, list):
            raise ValueError(
                f"semantic quality metric {name} occurrences must be a list"
            )
        for occurrence in occurrences:
            if not isinstance(occurrence, Mapping):
                raise ValueError(
                    f"semantic quality metric {name} occurrence must be an object"
                )
            paths = occurrence.get("task_paths")
            if not isinstance(paths, list) or not all(
                isinstance(path, str) for path in paths
            ):
                raise ValueError(
                    f"semantic quality metric {name} task_paths must be strings"
                )
            if not isinstance(occurrence.get("description"), str):
                raise ValueError(
                    f"semantic quality metric {name} description must be text"
                )
    if values["fragmentation"]["status"] != assessment["fragmentation_severity"]:
        raise ValueError(
            "semantic fragmentation metric must match fragmentation_severity"
        )
    expected_overall = round(
        sum(int(values[name]["score"]) for name in QUALITY_DIMENSIONS)
        / len(QUALITY_DIMENSIONS),
        1,
    )
    if assessment.get("overall_success_percentage") != expected_overall:
        raise ValueError(
            "semantic overall_success_percentage must be " f"{expected_overall}"
        )


def _choice(
    value: Mapping[str, Any],
    key: str,
    choices: set[str],
) -> None:
    selected = value.get(key)
    if selected not in choices:
        raise ValueError(f"semantic {key} must be one of {sorted(choices)}")
