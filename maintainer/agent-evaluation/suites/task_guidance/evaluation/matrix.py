"""The configuration-derived live matrix.

The parametrized live tests and the collection checks both derive every
case from the configuration manifest and the stage catalog; no literal
cell values live in the tests. Case ids are designed for ``-k`` slicing:
``-k glm``, ``-k tg01``, ``-k retain``, and combinations select exactly
the matching cells.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..configuration import (
    CATEGORIES,
    creation_variants,
    negative_control,
    omit_scenario,
    plan_variants,
    planning_cell,
    planning_variants,
    producer_cells,
    reference_cell,
    stage_thinking,
    thinking_variants,
)
from ..scenarios import SCENARIOS


@dataclass(frozen=True)
class CellCase:
    id: str
    scenario_id: str
    agent: str
    effort: str
    variant: str | None = None
    category: str = ""
    stage: str = ""
    parent_variant: str | None = None
    thinking: str = "default"
    # Which task-file source a presentation stage works from: the
    # one-shot producer run or the two-stage from-plan run.
    source: str = "one-shot"


def _scenarios_with(stage: str) -> list:
    return [
        scenario
        for scenario in SCENARIOS
        if stage in CATEGORIES[scenario.category]["stages"]
    ]


def task_creation_cases() -> tuple[CellCase, ...]:
    """One case per scenario × producer cell (the task-creation stage)."""

    return tuple(
        CellCase(
            id=f"{scenario.scenario_id}-{agent}-{effort}",
            scenario_id=scenario.scenario_id,
            agent=agent,
            effort=effort,
            category=scenario.category,
        )
        for scenario in SCENARIOS
        for agent, effort in producer_cells(scenario.category)
    )


def reference_creation_cases() -> tuple[CellCase, ...]:
    """One case per reference-creation scenario (the declared cell)."""

    cases = []
    for scenario in _scenarios_with("reference-creation"):
        agent, effort = reference_cell(scenario.category)
        cases.append(
            CellCase(
                id=f"{scenario.scenario_id}-{agent}-{effort}",
                scenario_id=scenario.scenario_id,
                agent=agent,
                effort=effort,
                category=scenario.category,
                stage="reference-creation",
            )
        )
    return tuple(cases)


def reference_plan_cases() -> tuple[CellCase, ...]:
    """One case per handoff scenario × variant × producer cell."""

    return tuple(
        CellCase(
            id=f"{scenario.scenario_id}-{variant}-{agent}-{effort}",
            scenario_id=scenario.scenario_id,
            agent=agent,
            effort=effort,
            variant=variant,
            category=scenario.category,
        )
        for scenario in _scenarios_with("reference-plan")
        for variant in plan_variants(scenario.category)
        for agent, effort in producer_cells(scenario.category)
    )


def planning_session_cases() -> tuple[CellCase, ...]:
    """One case per planning scenario × planning variant.

    Every arm of a category's shared plans is produced by the declared
    planning cell; the continuation cells reuse these runs.
    """

    cases = []
    for scenario in _scenarios_with("planning-session"):
        agent, effort = planning_cell(scenario.category)
        for variant in planning_variants(scenario.category):
            cases.append(
                CellCase(
                    id=f"{scenario.scenario_id}-{variant}-{agent}-{effort}",
                    scenario_id=scenario.scenario_id,
                    agent=agent,
                    effort=effort,
                    variant=variant,
                    category=scenario.category,
                    stage="planning-session",
                )
            )
    return tuple(cases)


def editorial_scenarios() -> tuple[CellCase, ...]:
    """The editorial category's scenarios as producer-cell cases."""

    return tuple(
        CellCase(
            id=f"{scenario.scenario_id}-{agent}-{effort}",
            scenario_id=scenario.scenario_id,
            agent=agent,
            effort=effort,
            category=scenario.category,
        )
        for scenario in _scenarios_with("editorial-check")
        for agent, effort in producer_cells(scenario.category)
    )


def editorial_check_cases() -> tuple[CellCase, ...]:
    """One case per editorial scenario × producer cell (leak checks)."""

    return editorial_scenarios()


def editorial_adoption_cases() -> tuple[CellCase, ...]:
    """One case per adoption-judgment scenario × producer cell.

    The adoption scenarios are the editorial scenarios whose declared
    detectors include ``adoption_judgment``; their produced files are
    judged for adopted request/task working vocabulary.
    """

    return tuple(
        case
        for scenario in _scenarios_with("editorial-adoption-assessment")
        if "adoption_judgment"
        in (scenario.target.get("editorial") or {}).get("detectors", ())
        for case in (
            CellCase(
                id=f"{scenario.scenario_id}-{agent}-{effort}-adoption",
                scenario_id=scenario.scenario_id,
                agent=agent,
                effort=effort,
                category=scenario.category,
            )
            for agent, effort in producer_cells(scenario.category)
        )
    )


def editorial_tone_cases() -> tuple[CellCase, ...]:
    """One case per tone-judgment scenario × producer cell.

    The tone scenarios are the editorial scenarios whose declared
    detectors include ``tone_judgment``; their copy is judged against
    the product's established formal voice.
    """

    return tuple(
        case
        for scenario in _scenarios_with("editorial-tone-assessment")
        if "tone_judgment"
        in (scenario.target.get("editorial") or {}).get("detectors", ())
        for case in (
            CellCase(
                id=f"{scenario.scenario_id}-{agent}-{effort}",
                scenario_id=scenario.scenario_id,
                agent=agent,
                effort=effort,
                category=scenario.category,
            )
            for agent, effort in producer_cells(scenario.category)
        )
    )


def _cell_thinking(agent: str) -> tuple[str, ...]:
    """The thinking variants one producer cell runs: declared or default."""

    return thinking_variants(agent) or ("default",)


def _from_plan_cell_thinking(scenario, agent: str) -> tuple[str, ...]:
    """The thinking variants one from-plan writing cell runs.

    The from-plan writing turn is the one stage a stage-scoped
    declaration may extend an agent beyond its own variants (gpt
    preserve/strip via ``request_options.reasoning.context``); every
    other stage keeps the agent-level declaration.
    """

    stage_declared = stage_thinking(scenario.category, "task-creation-from-plan", agent)
    return stage_declared or _cell_thinking(agent)


def task_creation_from_plan_cases() -> tuple[CellCase, ...]:
    """One case per from-plan scenario × producer cell × creation variant.

    Every producer cell continues every planning arm with the standard
    creation ask; the instructed omit-plan ask runs only on its
    designated scenario, on top of the guided arm. Cells of agents that
    run thinking variants in this stage do so each way (the
    reasoning-state dimension): glm via its agent declaration, gpt via
    the stage-scoped ``request_options.reasoning.context`` expansion;
    other cells keep provider-default behavior.
    """

    cases = []
    for scenario in _scenarios_with("task-creation-from-plan"):
        category = scenario.category
        cells = producer_cells(category)
        designated = omit_scenario(category)
        for arm in planning_variants(category):
            if "standard" not in creation_variants(category):
                continue
            for agent, effort in cells:
                for thinking in _from_plan_cell_thinking(scenario, agent):
                    token = f"-{thinking}" if thinking != "default" else ""
                    cases.append(
                        CellCase(
                            id=(
                                f"{scenario.scenario_id}-{arm}-standard-"
                                f"{agent}-{effort}{token}"
                            ),
                            scenario_id=scenario.scenario_id,
                            agent=agent,
                            effort=effort,
                            variant="standard",
                            category=category,
                            stage="task-creation-from-plan",
                            parent_variant=arm,
                            thinking=thinking,
                        )
                    )
        if (
            "omit-plan" in creation_variants(category)
            and designated == scenario.scenario_id
        ):
            for agent, effort in cells:
                for thinking in _from_plan_cell_thinking(scenario, agent):
                    token = f"-{thinking}" if thinking != "default" else ""
                    cases.append(
                        CellCase(
                            id=(
                                f"{scenario.scenario_id}-guided-omit-plan-"
                                f"{agent}-{effort}{token}"
                            ),
                            scenario_id=scenario.scenario_id,
                            agent=agent,
                            effort=effort,
                            variant="omit-plan",
                            category=category,
                            stage="task-creation-from-plan",
                            parent_variant="guided",
                            thinking=thinking,
                        )
                    )
    return tuple(cases)


def same_agent_plan_cases() -> tuple[CellCase, ...]:
    """One case per same-agent scenario × producer cell × thinking.

    Cells of agents that declare thinking variants continue each way
    (the reasoning-state dimension of the inherited session); the
    from-plan parity legs (standard × guided) continue the two-stage
    writing runs instead of the one-shot producer runs.
    """

    cases = []
    for scenario in _scenarios_with("same-agent-plan"):
        cells = producer_cells(scenario.category)
        for agent, effort in cells:
            for thinking in _cell_thinking(agent):
                token = f"-{thinking}" if thinking != "default" else ""
                cases.append(
                    CellCase(
                        id=f"{scenario.scenario_id}-{agent}-{effort}{token}",
                        scenario_id=scenario.scenario_id,
                        agent=agent,
                        effort=effort,
                        category=scenario.category,
                        stage="same-agent-plan",
                        thinking=thinking,
                    )
                )
        cases.extend(_from_plan_parity_cases(scenario, "same-agent-plan", cells))
    return tuple(cases)


def negative_control_cases() -> tuple[CellCase, ...]:
    """One case per declared negative-control designation."""

    cases = []
    for category in CATEGORIES:
        control = negative_control(category)
        if control is None:
            continue
        cases.append(
            CellCase(
                id=(
                    f"{control['scenario']}-{control['variant']}-"
                    f"{control['agent']}-{control['effort']}"
                ),
                scenario_id=control["scenario"],
                agent=control["agent"],
                effort=control["effort"],
                variant=control["variant"],
                category=category,
            )
        )
    return tuple(cases)


def task_creation_assessment_cases() -> tuple[CellCase, ...]:
    """One case per assessed subject cell, judged by the declared agent.

    The subjects are the scenario's file-producing cells — one-shot
    producers, from-plan writing runs, and the reference creations;
    the judging agent comes from the stage's declared assessment cell.
    """
    return _file_subject_cases("task-creation-assessment")


def fresh_agent_plan_cases() -> tuple[CellCase, ...]:
    """One case per fresh-agent planning cell, per task-file source.

    The one-shot source re-produces (or replays) the parent task-creation
    run and plans from its files with a fresh session; the from-plan
    parity legs (standard × guided) plan from the two-stage writing
    runs' files instead.
    """

    cases = []
    for scenario in _scenarios_with("fresh-agent-plan"):
        cells = producer_cells(scenario.category)
        for agent, effort in cells:
            cases.append(
                CellCase(
                    id=f"{scenario.scenario_id}-{agent}-{effort}",
                    scenario_id=scenario.scenario_id,
                    agent=agent,
                    effort=effort,
                    category=scenario.category,
                    stage="fresh-agent-plan",
                )
            )
        cases.extend(_from_plan_parity_cases(scenario, "fresh-agent-plan", cells))
    return tuple(cases)


def _from_plan_parity_cases(
    scenario, stage: str, cells: tuple[tuple[str, str], ...]
) -> list[CellCase]:
    """The from-plan parity legs of one presentation stage.

    Standard creation variant on the guided arm only: each producer
    cell's from-plan files (and, for the same-agent leg, its from-plan
    session) get the same presentation treatment the one-shot files
    get, so the two-stage line has its own file-versus-session split.
    """

    from ..configuration import creation_variants

    if "task-creation-from-plan" not in CATEGORIES[scenario.category]["stages"]:
        return []
    if "standard" not in creation_variants(scenario.category):
        return []
    cases = []
    for agent, effort in cells:
        for thinking in _cell_thinking(agent):
            token = f"-{thinking}" if thinking != "default" else ""
            cases.append(
                CellCase(
                    id=(
                        f"{scenario.scenario_id}-guided-plan-{agent}-{effort}"
                        f"{token}"
                    ),
                    scenario_id=scenario.scenario_id,
                    agent=agent,
                    effort=effort,
                    category=scenario.category,
                    stage=stage,
                    parent_variant="guided",
                    thinking=thinking,
                    source="from-plan",
                )
            )
    return cases


def task_quality_assessment_cases() -> tuple[CellCase, ...]:
    """One case per quality-assessed subject cell, judged by the declared
    agent.

    The subjects are the scenario's producer cells — the same subjects the
    decomposition assessment judges — so both views of one subject stay
    comparable.
    """

    return _file_subject_cases("task-quality-assessment")


def file_fidelity_cases() -> tuple[CellCase, ...]:
    """One case per fidelity-assessed subject cell, judged by the declared
    agent.

    The subjects are the scenario's producer cells; the fidelity judge
    asks whether the files carry the conversation's decided design and
    durable context.
    """

    return _file_subject_cases("file-fidelity-assessment")


def file_readability_cases() -> tuple[CellCase, ...]:
    """One case per readability-assessed subject cell, judged by the
    declared agent.

    The subjects are the scenario's producer cells; the readability
    judge asks how easily a human reader can work with each section.
    """

    return _file_subject_cases("file-readability-assessment")


def _producer_assessment_cases(stage: str) -> tuple[CellCase, ...]:
    """Enumerate every producer subject cell for one assessment stage."""

    cases = []
    for scenario in _scenarios_with(stage):
        for subject_agent, subject_effort in producer_cells(scenario.category):
            cases.append(
                CellCase(
                    id=f"{scenario.scenario_id}-{subject_agent}-{subject_effort}",
                    scenario_id=scenario.scenario_id,
                    agent=subject_agent,
                    effort=subject_effort,
                    category=scenario.category,
                    stage=stage,
                )
            )
    return tuple(cases)


def _file_subject_cases(stage: str) -> tuple[CellCase, ...]:
    """Enumerate every file-assessment subject cell for one stage.

    The file assessments judge produced task files wherever they come
    from: the one-shot producer cells, the from-plan writing cells
    (every arm, variant, and thinking dimension), and the reference
    creations.
    """

    cases = list(_producer_assessment_cases(stage))
    for scenario in _scenarios_with(stage):
        for item in task_creation_from_plan_cases():
            if item.scenario_id != scenario.scenario_id:
                continue
            token = "" if item.thinking == "default" else f"-{item.thinking}"
            cases.append(
                CellCase(
                    id=(
                        f"{item.scenario_id}-{item.parent_variant}-"
                        f"{item.variant}-{item.agent}-{item.effort}{token}"
                    ),
                    scenario_id=item.scenario_id,
                    agent=item.agent,
                    effort=item.effort,
                    variant=item.variant,
                    category=scenario.category,
                    stage=stage,
                    parent_variant=item.parent_variant,
                    thinking=item.thinking,
                    source="from-plan",
                )
            )
        for item in reference_creation_cases():
            if item.scenario_id != scenario.scenario_id:
                continue
            cases.append(
                CellCase(
                    id=f"{item.scenario_id}-reference-{item.agent}-{item.effort}",
                    scenario_id=item.scenario_id,
                    agent=item.agent,
                    effort=item.effort,
                    category=scenario.category,
                    stage=stage,
                    source="reference",
                )
            )
    return tuple(cases)


def handoff_assessment_cases() -> tuple[CellCase, ...]:
    """One case per assessed handoff subject, judged by the declared agent.

    The subjects are the fresh-agent plans per variant, the same-agent
    continuations, and the designated negative control.
    """

    return _plan_stage_subject_cases("handoff-assessment")


def plan_content_cases() -> tuple[CellCase, ...]:
    """One case per presented-plan subject, judged by the declared agent.

    The subjects are the same plan-stage runs the handoff assessment
    judges — every fresh-agent plan per variant, the same-agent
    continuations, and the designated negative control — so the
    presented plan gets a content judgment beside the handoff judgment.
    """

    return _plan_stage_subject_cases("plan-content-assessment")


def _plan_stage_subject_cases(stage: str) -> tuple[CellCase, ...]:
    """Enumerate every plan-stage subject cell for one assessment stage."""

    cases = []
    for scenario in _scenarios_with(stage):
        cells = producer_cells(scenario.category)
        has_continuation = "same-agent-plan" in CATEGORIES[scenario.category]["stages"]
        for variant in plan_variants(scenario.category):
            for subject_agent, subject_effort in cells:
                cases.append(
                    CellCase(
                        id=(
                            f"{scenario.scenario_id}-{variant}-"
                            f"{subject_agent}-{subject_effort}"
                        ),
                        scenario_id=scenario.scenario_id,
                        agent=subject_agent,
                        effort=subject_effort,
                        variant=variant,
                        category=scenario.category,
                        stage=stage,
                    )
                )
        if has_continuation:
            for subject_agent, subject_effort in cells:
                cases.append(
                    CellCase(
                        id=(
                            f"{scenario.scenario_id}-generated-task-"
                            f"{subject_agent}-{subject_effort}"
                        ),
                        scenario_id=scenario.scenario_id,
                        agent=subject_agent,
                        effort=subject_effort,
                        variant="generated-task",
                        category=scenario.category,
                        stage=stage,
                    )
                )
        has_generated = "fresh-agent-plan" in CATEGORIES[scenario.category]["stages"]
        if has_generated:
            for subject_agent, subject_effort in cells:
                cases.append(
                    CellCase(
                        id=(
                            f"{scenario.scenario_id}-generated-file-"
                            f"{subject_agent}-{subject_effort}"
                        ),
                        scenario_id=scenario.scenario_id,
                        agent=subject_agent,
                        effort=subject_effort,
                        variant="generated-file",
                        category=scenario.category,
                        stage=stage,
                    )
                )
                cases.append(
                    CellCase(
                        id=(
                            f"{scenario.scenario_id}-from-plan-file-"
                            f"{subject_agent}-{subject_effort}"
                        ),
                        scenario_id=scenario.scenario_id,
                        agent=subject_agent,
                        effort=subject_effort,
                        variant="from-plan-file",
                        category=scenario.category,
                        stage=stage,
                        parent_variant="guided",
                        source="from-plan",
                    )
                )
        if has_continuation:
            for subject_agent, subject_effort in cells:
                cases.append(
                    CellCase(
                        id=(
                            f"{scenario.scenario_id}-from-plan-task-"
                            f"{subject_agent}-{subject_effort}"
                        ),
                        scenario_id=scenario.scenario_id,
                        agent=subject_agent,
                        effort=subject_effort,
                        variant="from-plan-task",
                        category=scenario.category,
                        stage=stage,
                        parent_variant="guided",
                        source="from-plan",
                    )
                )
        if "planning-session" in CATEGORIES[scenario.category]["stages"]:
            from ..configuration import planning_cell

            planning_agent, planning_effort = planning_cell(scenario.category)
            for arm in planning_variants(scenario.category):
                cases.append(
                    CellCase(
                        id=f"{scenario.scenario_id}-{arm}-planning",
                        scenario_id=scenario.scenario_id,
                        agent=planning_agent,
                        effort=planning_effort,
                        variant=arm,
                        category=scenario.category,
                        stage=stage,
                    )
                )
        control = negative_control(scenario.category)
        if control is not None and control["scenario"] == scenario.scenario_id:
            cases.append(
                CellCase(
                    id=(
                        f"{control['scenario']}-{control['variant']}-"
                        f"{control['agent']}-{control['effort']}"
                    ),
                    scenario_id=control["scenario"],
                    agent=control["agent"],
                    effort=control["effort"],
                    variant=control["variant"],
                    category=scenario.category,
                    stage=stage,
                )
            )
    return tuple(cases)
