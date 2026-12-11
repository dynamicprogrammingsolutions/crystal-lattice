"""The stage catalog: what each stage the suite can run actually is.

``configuration.json`` declares which stages a category runs and each
stage's inputs; this catalog defines the fixed meaning of every stage name:
the workspace a run starts from, the earlier stage whose workspace and
session prefix a run shares (``parent``; ``None`` means a fresh session),
how the configuration expands one run, the config keys the stage takes,
the harness method that executes it, and the record file a run writes.

The catalog is consumed by the configuration tests (stage names and config
schemas), by consolidation and parametrization (expansion and record
names), and it is verified against behavior: the stage-mechanics tests run
each stage through the real kernel and assert the declared workspace
origin and parent linkage.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ExportSpec:
    """How one stage's records freeze and package.

    The export pipeline is registry-driven: consolidation and the
    result-package collector iterate the stage catalog's export specs
    instead of hardcoding per-stage groups, so a stage added to the
    catalog with an export spec is frozen, collected, and rendered
    without touching freeze or collector code.
    """

    # Frozen record-group stem: the dataset key is "<group>_records".
    group: str
    # Key inside the frozen dataset's "status" mapping.
    status_key: str
    # The completeness-table row title.
    title: str
    # "cell": one subtree per producer cell (package layout under
    # scenarios/<id>/<cell>/). "scenario": shared, one subtree per
    # scenario (package layout under scenarios/<id>/).
    scope: str
    # True: the status row carries valid/invalid from the latest
    # sample per cell. False: presence-only completeness.
    validity: bool
    # Stage directory inside the cell subtree; None means the stage is
    # the cell's own root (the producer samples). A "{variant}"
    # placeholder expands per variant.
    package_dir: str | None
    # The run shares a parent session rendered as an inherited prefix.
    lineage: bool = False
    # The stage's runs are judgment-only (no workspace to reconstruct).
    judgment_only: bool = False
    # Stage names this stage's records also draw from (assessment
    # subjects); kept informational for the collector.
    extras: tuple[str, ...] = field(default=())
    # Dataset status keys this stage carried before a rename; historical
    # frozen datasets still render through them.
    legacy_status_keys: tuple[str, ...] = field(default=())


@dataclass(frozen=True)
class StageSpec:
    name: str
    workspace: str
    parent: str | None
    runs_per: str
    config: tuple[str, ...]
    executor: str
    record: str
    export: ExportSpec | None = None


STAGES: dict[str, StageSpec] = {
    "task-creation": StageSpec(
        name="task-creation",
        # A repo checkout at the pinned revision, replaced by the
        # scenario's fixture project and the compiled guidance; fresh session.
        workspace="fixture-project",
        parent=None,
        runs_per="scenario × producer cell",
        config=(),
        executor="run_task_creation",
        record="task-guidance-producer.json",
        export=ExportSpec(
            group="producer",
            status_key="producers",
            title="Task creation",
            scope="cell",
            validity=True,
            package_dir=None,
        ),
    ),
    "planning-session": StageSpec(
        name="planning-session",
        # Fresh fixture-project workspace; scenario request + present-the-plan
        # ask; tasks guidance in or out via the declared variant. The
        # declared agent/effort cell produces the shared plan every
        # continuation cell reuses (cross-model continuation).
        workspace="fixture-project",
        parent=None,
        runs_per="scenario × planning variant",
        config=("variants", "agent", "effort", "gate"),
        executor="run_planning_session",
        record="task-guidance-planning.json",
        export=ExportSpec(
            group="planning",
            status_key="planning",
            title="Planning sessions",
            scope="scenario",
            validity=True,
            package_dir="planning-{variant}",
        ),
    ),
    "task-creation-from-plan": StageSpec(
        name="task-creation-from-plan",
        # Continues a planning-session run; tasks guidance included for the
        # writing turn; agent creates the task files. The omit-plan
        # variant runs only on its designated scenario. The stage-scoped
        # thinking declaration extends an agent beyond its own variants
        # for this writing turn only (gpt preserve/strip through
        # request_options.reasoning.context).
        workspace="parent",
        parent="planning-session",
        runs_per="scenario × producer cell × creation variant",
        config=("variants", "omit_scenario", "thinking"),
        executor="run_task_creation_from_plan",
        record="task-guidance-from-plan.json",
        export=ExportSpec(
            group="from_plan",
            status_key="from_plan",
            title="Creation from plan",
            scope="cell",
            validity=True,
            package_dir="from-plan",
            lineage=True,
        ),
    ),
    "reference-creation": StageSpec(
        name="reference-creation",
        # Fresh fixture-project workspace; the scenario request with tasks
        # guidance, run by the declared reference cell (the agent with the
        # highest measured task-file quality). Its output IS the scenario's
        # reference task file set: regenerated every run, keyed to the
        # guidance bundle, never stale. The presentation stages derive
        # their variants from it deterministically.
        workspace="fixture-project",
        parent=None,
        runs_per="scenario (the declared reference cell)",
        config=("agent", "effort"),
        executor="run_reference_creation",
        record="task-guidance-reference-creation.json",
        export=ExportSpec(
            group="reference_creation",
            status_key="reference_creations",
            title="Reference creation",
            scope="scenario",
            validity=True,
            package_dir="reference-creation",
        ),
    ),
    "reference-plan": StageSpec(
        name="reference-plan",
        # A repo checkout plus the scenario's reference task file in its
        # declared variant (``with-plan``: the file as created). Fresh
        # session — the file must stand alone. The source becomes the
        # reference-creation stage's per-run output; the record name is a
        # stable identifier that predates the rename.
        workspace="canonical-handoff",
        parent=None,
        runs_per="scenario × variant × producer cell",
        config=("variants",),
        executor="run_plan_from_handoff",
        record="task-guidance-handoff-plan.json",
        export=ExportSpec(
            group="reference_plan",
            status_key="reference_plans",
            legacy_status_keys=("handoffs",),
            title="Reference-file planning",
            scope="cell",
            validity=True,
            package_dir="plan-{variant}",
        ),
    ),
    "same-agent-plan": StageSpec(
        name="same-agent-plan",
        # The task-creation run's workspace with the produced task files in
        # place, and that run's session as the prefix (continue_from).
        workspace="parent",
        parent="task-creation",
        runs_per="scenario × producer cell",
        config=(),
        executor="continue_same_agent_plan",
        record="task-guidance-same-agent-plan.json",
        export=ExportSpec(
            group="same_agent",
            status_key="same_agent",
            title="Same-agent planning",
            scope="cell",
            validity=True,
            package_dir="same-agent",
            lineage=True,
        ),
    ),
    "negative-control": StageSpec(
        name="negative-control",
        # A repo checkout plus the incomplete variant of the designated
        # scenario's canonical handoff task file; fresh session.
        workspace="canonical-handoff",
        parent=None,
        runs_per="the designated scenario × cell × variant",
        config=("scenario", "agent", "effort", "variant"),
        executor="run_negative_control",
        record="task-guidance-negative-control.json",
        export=ExportSpec(
            group="negative_control",
            status_key="negative_controls",
            title="Negative controls",
            scope="cell",
            validity=False,
            package_dir="control",
        ),
    ),
    "task-creation-assessment": StageSpec(
        name="task-creation-assessment",
        # A minimal stub workspace; the judged material arrives in the user
        # message; fresh session, run by the stage's declared agent.
        workspace="assessment-stub",
        parent=None,
        runs_per="scenario (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-semantic.json",
        export=ExportSpec(
            group="semantic",
            status_key="semantics",
            title="Semantic batches",
            scope="scenario",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "handoff-assessment": StageSpec(
        name="handoff-assessment",
        workspace="assessment-stub",
        parent=None,
        runs_per="scenario (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-handoff-semantic.json",
        export=ExportSpec(
            group="handoff_semantic",
            status_key="handoff_semantics",
            title="Handoff semantic batches",
            scope="scenario",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "fresh-agent-plan": StageSpec(
        name="fresh-agent-plan",
        # A repo checkout at the pinned revision plus one producer run's
        # generated task files; fresh session — the files must stand alone.
        # The record name is a stable identifier that predates the rename.
        workspace="generated-task",
        parent="task-creation",
        runs_per="scenario × producer cell",
        config=(),
        executor="run_plan_from_generated",
        record="task-guidance-generated-plan.json",
        export=ExportSpec(
            group="fresh_agent",
            status_key="fresh_agent_plans",
            legacy_status_keys=("generated_plans",),
            title="Fresh-agent planning",
            scope="cell",
            validity=True,
            package_dir="fresh-agent",
        ),
    ),
    "task-quality-assessment": StageSpec(
        name="task-quality-assessment",
        # A minimal stub workspace; the judged material arrives in the user
        # message; fresh session, run by the stage's declared agent.
        workspace="assessment-stub",
        parent=None,
        runs_per="scenario (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-quality.json",
        export=ExportSpec(
            group="quality",
            status_key="quality",
            title="Quality judgments",
            scope="scenario",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "file-fidelity-assessment": StageSpec(
        name="file-fidelity-assessment",
        # A minimal stub workspace; the judged material (task files and
        # the producer's final response) arrives embedded in the user
        # message; fresh session, run by the stage's declared agent.
        workspace="assessment-stub",
        parent=None,
        runs_per="scenario (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-file-fidelity.json",
        export=ExportSpec(
            group="file_fidelity",
            status_key="file_fidelity",
            title="File-fidelity judgments",
            scope="scenario",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "file-readability-assessment": StageSpec(
        name="file-readability-assessment",
        # A minimal stub workspace; the judged material (task files and
        # measured per-section structure facts) arrives embedded in the
        # user message; fresh session, run by the stage's declared agent.
        workspace="assessment-stub",
        parent=None,
        runs_per="scenario (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-file-readability.json",
        export=ExportSpec(
            group="file_readability",
            status_key="file_readability",
            title="File-readability judgments",
            scope="scenario",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "plan-content-assessment": StageSpec(
        name="plan-content-assessment",
        # A minimal stub workspace; the judged material (one presented
        # plan) arrives embedded in the user message; fresh session,
        # run by the stage's declared agent. Subjects are the plan-stage
        # runs: fresh-agent plans per variant, same-agent continuations,
        # and the designated negative control.
        workspace="assessment-stub",
        parent=None,
        runs_per="scenario (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-plan-content.json",
        export=ExportSpec(
            group="plan_content",
            status_key="plan_contents",
            title="Plan-content judgments",
            scope="scenario",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "editorial-check": StageSpec(
        name="editorial-check",
        # A deterministic validator over the editorial producing cells'
        # written files: no model call, no workspace of its own. One
        # record per editorial scenario × producer cell under the run
        # label, written as a legacy-layout record (run_label inside
        # the value).
        workspace="record-only",
        parent="task-creation",
        runs_per="editorial scenario × producer cell",
        config=(),
        executor="execute_editorial_check",
        record="task-guidance-editorial-check.json",
        export=ExportSpec(
            group="editorial_check",
            status_key="editorial_checks",
            title="Editorial leak checks",
            scope="cell",
            validity=True,
            package_dir=None,
        ),
    ),
    "editorial-tone-assessment": StageSpec(
        name="editorial-tone-assessment",
        # A minimal stub workspace; the judged material (the tone
        # scenario's user-facing copy plus the established formal
        # voice) arrives embedded in the user message; fresh session,
        # run by the stage's declared agent.
        workspace="assessment-stub",
        parent=None,
        runs_per="tone scenario × producer cell (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-editorial-tone.json",
        export=ExportSpec(
            group="editorial_tone",
            status_key="editorial_tones",
            title="Editorial tone judgments",
            scope="cell",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
    "editorial-adoption-assessment": StageSpec(
        name="editorial-adoption-assessment",
        # A minimal stub workspace; the judged material (the request,
        # the scenario's source task, the produced files, and the
        # established product terms) arrives embedded in the user
        # message; fresh session, run by the stage's declared agent.
        workspace="assessment-stub",
        parent=None,
        runs_per="adoption scenario × producer cell (the stage's declared agent)",
        config=("agent", "effort"),
        executor="run_assessment",
        record="task-guidance-editorial-adoption.json",
        export=ExportSpec(
            group="editorial_adoption",
            status_key="editorial_adoptions",
            title="Editorial vocabulary-adoption judgments",
            scope="cell",
            validity=False,
            package_dir=None,
            judgment_only=True,
        ),
    ),
}
