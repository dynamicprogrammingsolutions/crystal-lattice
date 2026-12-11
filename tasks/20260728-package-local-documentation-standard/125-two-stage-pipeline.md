# Two-stage creation pipeline (non-lossy add-and-compare)

Parent scope: task 120 (Theme D amendment, approved September 27, 2026).
This subtask implements the added two-stage arms next to the kept one-shot
producer, the planning gate, and their wiring through the suite and the
parallel runner.

## Requirements checklist

- [ ] Arm 0 (one-shot `task-creation`) stays runnable and unchanged; all
  existing stages, records, and baselines keep collecting exactly as before.
- [ ] Arm 1 `planning-session` (guided): a fresh fixture workspace, the
  scenario's natural request, the tasks guidance INCLUDED in the planning
  turn's system message, and an ask to present the implementation plan
  without implementing.
- [ ] Arm 2 `planning-session` (unguided): identical, except the tasks
  guidance is ABSENT from the planning turn's system message
  (`include_tasks=False`); the compiled fixture workspace contains no tasks
  guidance either (fixture targets have no tasks slot — verified).
- [ ] `task-creation-from-plan`: the SAME session continues with the tasks
  guidance included (delivery check `tasks_occurrences == 1` holds for the
  writing turn), the agent creates the task file(s); every producer
  validity check of `task-creation` applies.
- [ ] Preserve-thinking variants run in ALL new-stage variations; every
  scenario must run correctly both ways. Per-provider mechanisms:
  ollama strip = `interleaved-thinking` plugin; zai preserve =
  `request_options.thinking.clear_thinking: false`; GPT preserve/strip =
  `request_options.reasoning.context` `all_turns`/`current_turn` via the
  openai_responses reasoning extension (CORRECTED November 5 per user:
  GPT has a real reasoning-retention control — reasoning context with
  all-turns retention by default — superseding the earlier "provider
  default, documented limitation" note that had considered only the
  interleaved-thinking plugin).
- [ ] The planning session is judged by the plan-content assessment
  against the scenario's `plan_target`; the gate status is recorded with
  the planning run (shared per scenario+arm at top effort, reused as the
  continuation prefix across producer cells).
- [ ] OMIT-PLAN is a single additional test on top of prior planning: an
  instructed omission in the creation turn for one scenario; the canonical
  omit fixture stays as the historical bridge.
- [ ] Kind scenarios get one most-useful stage only (first candidate:
  guided planning + preserve-thinking), chosen by which shows meaningful
  new or different MISTAKES; a second arm is added only if it adds value.
- [ ] Arms without added measurable value are pruned from default runs
  (kept runnable, not selected by default) after the trial.
- [ ] The parallel runner runs the new stages with the same one-command
  slicing and per-agent parallelism as the existing stages.

## Decided mechanics (from the September 27 session)

- Guidance delivery is per-request: the fixture targets' compiled
  AGENTS.md has NO tasks slot, so arm differences reduce to the
  `include_tasks` request flag already used by assessments; the writing
  turn always compiles with `include_tasks=True`.
- Preserve-thinking is CONFIG-FILE-DRIVEN per provider (corrected
  September 28 per the zai reasoning tests): zai preserves via
  `request_options.thinking.clear_thinking: false` (server-side state,
  no plugin); zai strip = default. Ollama preserves by default (inline
  `<think>` content re-sent); ollama strip =
  `path:${env:BUILTIN_PLUGINS}/interleaved-thinking` in the plugin list
  — the plugin is needed ONLY for ollama.
- STAGE-DECLARED BASE CONFIG + OVERRIDES (final, September 28): one
  base config file per agent; every stage declares
  `{config, agent_id, overrides}` in configuration.json, and small
  variations are OVERRIDES via the existing core mechanism
  (`resolve_request_config` merges a per-request override dict over the
  base agent config; `_effective_overrides` stores them on the session
  and shallow-merges later turns — so the zai thinking setting applied
  at planning persists and the writing turn flips only `include_tasks`).
  Examples: planning-unguided = `{include_tasks: false}`; zai preserve =
  `{request_options: {thinking: {clear_thinking: false}}}`; ollama strip
  = `{plugins: [...agent plugins + interleaved-thinking path...]}`;
  model/effort = existing override keys. No per-variant config files.
  The overrides are committed stage data applied through the core path;
  delivery checks stay as verification.
- Cross-model continuation: the shared plan is produced by GPT at max
  effort (recorded decision), and producer cells (glm/gpt) continue that
  session via `continue_from` + session restore; cell differences measure
  file creation, not planning luck. The planning turn's delivery record
  carries `include_tasks` per arm so judges stay identity-blind.
- Planning prompt = the scenario's natural request + a standard
  investigate-and-present-your-plan instruction (no implementation).
- Creation-turn prompt = a standard create-the-task-file continuation
  ask; the omit variant adds the explicit no-plan-section instruction.

- November 5, 2026 (parent-link presentation, done): continuation
  sessions in result packages now link their inherited prefix to the
  packaged parent sample. The collector registers every packaged run by
  run id AND run-model cell identity, and lineage resolution accepts a
  parent recorded as a distinct replay of the same cell (the common
  cache-replay case: the continuation stage re-executes its parent to
  rebuild the saved session, so `parent_run_id` names a run the package
  does not carry). Rendered as an "Inherited prefix" bullet in the
  continuation session page, a `parent_session` field in `run.json`
  lineage, and a session link on the "Continuation parent run" line of
  cell index pages. Both current packages (b1v4 candidate and b1v3-r2
  retest) were re-collected with the linkage; the
  planning-session/from-plan expected-set and presentation wiring for
  the two new stages remains open.
## Execution plan

Status: Draft

1. Stage catalog: `planning-session` (executor `run_planning_session`,
   variants guided/unguided, record `task-guidance-planning.json`) and
   `task-creation-from-plan` (executor `run_task_creation_from_plan`,
   record `task-guidance-from-plan.json`); wire into configuration.json
   for the six dev scenarios; kind scenarios declare only the one chosen
   stage.
2. Harness: `run_planning_session` (fresh TaskGuidanceWorkspaceFactory
   workspace; `include_tasks` per variant; validity: completed, non-empty
   response, no mutations) and `run_task_creation_from_plan`
   (`continue_from` the planning run on its workspace;
   `include_tasks=True`; capture task files; full producer validity +
   delivery checks; omit-instruction variant uses
   `assert_no_execution_plan`-style checks). Value types carry the
   planning session snapshot for the gate.
3. Config variant: extend `agent_config_file(..., variant=...)` with
   `"strip-thinking"` (plugin appended); the from-plan executor selects
   the variant per case; cache identity includes the variant.
4. Gate: judge each planning session with `plan_content_prompt` +
   plan-content assessment on the GLM judge cell; record the judgment and
   a pass/fail gate flag on the planning record (threshold: no missing
   requirement grades and coverage ≥ 0.8 unless the target says stricter;
  regeneration is a fresh re-run until the gate passes).
5. Matrix + records + freeze + result-package wiring following the
   established per-stage patterns (cases keyed by arm and
   preserve-thinking; producer-table columns for arm + gate).
6. Runner: add the new stages to `STAGE_GROUPS` (planning before
   from-plan, from-plan before its assessments); CLI slicing works
   unchanged.
7. Trial: one dev scenario first (tg01) across arms × preserve-thinking;
   prune per the recorded rule; then matrix-wide for surviving arms; kind
   arm selection by the mistake rule.
8. Tests: stage wiring, case enumeration, planning validity, from-plan
   validity (incl. instructed omission), config variant (plugin present),
   gate pass/fail paths, runner group ordering.

### Remaining-work plan (November 5, 2026; approved to finish 125)

1. GPT thinking correction: map `thinking=preserve|strip` for gpt onto
   `request_options.reasoning.context` (`all_turns`/`current_turn`) in
   `agent_config_file`; declare `agents.gpt.thinking = [preserve, strip]`;
   gpt from-plan cells expand both ways (dry-run recount); confirm the
   extension default semantics by unit tests + one live planning+creation
   cycle per variant.
2. Dynamic stage export (architecture): move per-stage export knowledge
   into the stage registry — each `StageSpec` gains export metadata
   (frozen record-group key derived from its `record` filename, package
   directory name, lineage flag, workspace-factory kind). Freeze derives
   completeness rows and record groups by iterating `STAGES`;
   `_collect_cell` iterates the same registry instead of hardcoded
   per-stage branches, so a newly added stage is frozen, collected, and
   rendered without touching freeze/result-package code. Old frozen
   datasets keep collecting via the group-name mapping.
3. Export wiring for the two stages (on the registry): planning runs
   (arm, include_tasks flag, gate verdict) and from-plan runs (variant,
   planning arm, parent linkage) enter the frozen dataset and packages
   (`planning-<arm>/` shared-plan cells; `from-plan/<variant>/` under
   producer cells); from-plan inherited prefixes link to the packaged
   planning session through the existing identity registry; Plan-stages
   tables gain planning-arm + gate columns.
4. Re-freeze and re-collect the b1v4 and b1v3-r2 packages so the stages
   are inspectable end to end; package checks green.
5. Pruning + kind-arm preparation (user decides): an analysis note from
   the b1v3/b1v4 data — guided vs unguided plan-content coverage,
   preserve vs strip from-plan validity, omit-plan compliance — with a
   recommendation per the recorded pruning rule and the kind MISTAKES
   rule; no default-matrix change without the user's decision.
6. Tests + docs: registry-driven wiring tests (freeze groups, package
   dirs, views), gpt thinking-variant tests; TGEVAL-023+ requirement
   rows and suite test-plan/test-cases pages for the two stages + gate.

### Approved view reorganization (November 5, 2026)

User-approved cleanup of the result-package views (items 1+2+5+6; no
LLM runs): registry-derived section titles carrying stage names
everywhere; scenario results.md restructured per execution stage in
pipeline order (stage description, samples with validity and
variant/thinking, judgment numbers as columns, assessment map at the
end); matrix.md reorganized into Part I Stages / Part II Judgments
(every judge gets the quality-cohort + detail pattern with stage names
and judged-subject sets; handoff detail grouped by source stage;
latest-judgment-per-cell dedupe); package check asserts every packaged
run kind appears in a view section. Pending user decisions: item 3
(from-plan files as subjects of the four file assessments — 204 judge
runs; recommended to ride the combined run), item 4 (plan-presentation
parity legs for from-plan files — matrix growth).

### Approved stage revision (November 5, 2026)

Stage renames (catalog-wide; views regenerate; raw run dirs keep
historical names): `handoff-plan` -> `reference-plan` (variant
`with-plan` ONLY — the without-plan variant is dropped per user
decision), `continuation` -> `same-agent-plan` (gains preserve/strip
thinking variants on glm cells), `generated-plan` -> `fresh-agent-plan`,
`negative-control` unchanged. New stage `reference-creation`: a
declared reference cell produces the scenario's task file each run
(keyed to the guidance bundle — never stale); reference-plan's
with-plan variant and negative-control's incomplete variant derive
deterministically from it; hand-authored handoff fixtures retire.

Reference cell: the agent with the highest measured task-file quality
— glm:max per the b1v4 semantic cohorts (97.2% overall vs gpt 92.5%/
90.7%/88.9%); re-audited by the file-quality instrument once
reference-creation outputs are judged in the combined run.

Instrument standardization: task-file quality (semantic + quality +
fidelity + readability) applies to task-creation, task-creation-from-
plan, reference-creation; plan-content applies to planning-session and
every presentation stage; presentation quality (score, coverage,
self-contained, rediscovery, documentation, testing) applies to
reference-plan, same-agent-plan, fresh-agent-plan, negative-control,
AND planning-session (today gate-only). New "Plan recovery comparison"
view: same-agent-plan (preserve/strip) vs fresh-agent-plan vs
negative-control per scenario, with delta-to-same-agent columns.

### Final decisions (November 5, 2026 — execution approved)

- Parity legs for from-plan files: STANDARD variant × GUIDED arm only
  (~26 execution cells: fresh-agent read of from-plan files +
  same-agent continuation from the writing turn, glm legs carrying
  preserve/strip; ~52 judgments).
- task-quality-assessment is declared (its subjects join the
  file-quality instrument; ~80+ judge runs accepted).
- Dropping the without-plan reference variant accepted as scope
  reduction (negative-control remains the floor).
- Hand-authored handoff fixtures are removed from the repo once
  reference-creation lands (committed packages preserve history).
- Execution order: stage catalog revision -> instrument
  standardization -> view cleanup + comparison block + package
  regeneration -> gpt reasoning.context expansion -> editorial
  S1-S6 + detectors + red run (task 130) -> single combined run ->
  pruning/kind-arm analysis + docs (TGEVAL-023+).

### Durable context for session handoff (November 5, 2026)

Package layout conventions (to be documented in the package index as
part of Phase 3): bare `s<N>/` at a cell root = the producer
(task-creation) samples, because the producer defines the cell; every
other stage hangs below as subdirectories. Scenario-root `planning/`
= shared plans, produced once per scenario x arm by the declared
planning cell (gpt/max) and continued by every producer cell
(cross-model) — belongs to no single cell. Approved matrix view shape
(session, November 5): Part I Stages (pipeline-ordered blocks: samples,
validity, variant/thinking, judgment columns) / Part II Judgments
(each judge: cohort block + detail rows, stage-named titles with
judged-subject sets, latest-judgment-per-cell dedupe) / assessment
map; Plan recovery comparison block: same-agent-plan (preserve/strip)
vs fresh-agent-plan vs negative-control with delta-to-same-agent
columns. Run/recovery/monitoring, freeze, and package conventions:
see maintainer/agent-evaluation docs and task 120's evaluation record.

### Execution sequence and human checkpoints (November 5, 2026)

Work proceeds continuously through each phase; only the listed
checkpoints stop for the user. Exceptional stops: provider outage
beyond recovery passes, or API cost running far above the combined
run's budget estimate.

Phase 1 — Stage catalog revision: renames (reference-plan [with-plan
only], same-agent-plan [preserve/strip on glm], fresh-agent-plan),
reference-creation stage (glm:max) on the landed variant-derivation
module, configuration/matrix/runner/tests; suite green throughout.
Phase 2 — Instrument standardization: from-plan files as file-instrument
subjects; presentation instrument on planning-session; task-quality
declared; parity legs (standard × guided, ~26 cells).
Phase 3 — View cleanup + regeneration: approved items 1+2+5+6,
comparison block, new names, layout note, check hardening; both
committed packages regenerated. Report with links; no stop.
Phase 4 — GPT reasoning.context preserve/strip expansion; dry-run
recount; no stop.
Phase 5 — Editorial line (task 130): S1-S6 fixtures, leak detectors,
red run (gpt low + glm-max contrast) on the CURRENT bundle; escalation
ladder if needed. CHECKPOINT CP1 (conditional): stop only if leakage
does not reproduce after the ladder, or the guidance wording must
deviate from the approved text — otherwise continue directly into the
candidate bundle.
Phase 6 — Single combined run (editorial candidate + gpt expansion +
revised stages and instruments); background monitoring; freeze +
package. CHECKPOINT CP2: user reviews the combined package — promotion
decision (covers b1v4 supersedes the pending standalone question),
pruning decisions, kind-arm selection.
Phase 7 — Apply CP2 decisions (default-matrix pruning, kind arm);
docs TGEVAL-023+; final report.

### Implementation decisions and open questions### Implementation decisions and open questions

- Decided locally (reversible): stage names, record file names, gate
  threshold default 0.8 + no missing grades, planning-prompt wording,
  omit test on tg01.
- Open (user): none blocking; kind-arm second addition and pruning happen
  after the trial per the recorded rules.

### Documentation

- Suite test-plan/test-cases pages gain the two stages, arms, and the
  gate; the reproducing page's runner section already covers slicing;
  plugin README already documents the switch.

### Task checklist

- [x] Stage specs (landed September 28 with the wiring tests corrected
  to the new stage graph: `test_parented_stages_match_the_pipeline_graph`
  now expects three parented stages; the executor-existence and assembly
  tests skip the two in-flight executors via the documented
  PENDING_EXECUTORS set, which shrinks to empty when increment 2 lands)
- [x] Executors (increment 2, landed September 29: `run_planning_session`
  + `run_task_creation_from_plan` on the harness, with
  `PlanningRunValue`, `planning_session_identity`/`from_plan_identity`,
  `PLANNING_VARIANTS`/`CREATION_VARIANTS` + the planning suffix and the
  two creation asks, `compiled_delivery_evidence` now recording the
  actual `include_tasks` flag, and the writing turn's request overrides
  shallow-merging `include_tasks=True` over the planning turn's stored
  overrides; `PENDING_EXECUTORS` removed — executor-existence and
  assembly mechanics coverage fully restored, 233 tests green)
- [x] Configuration wiring (landed September 29: both dev categories
  declare `planning-session` `{variants: [guided, unguided], agent: gpt,
  effort: max}` — the shared-plan cell — and `task-creation-from-plan`
  `{variants: [standard, omit-plan], omit_scenario: tg01 | null}`; kind
  stays one-shot until the trial selects its arm. Catalog schemas are
  `("variants", "agent", "effort")` and `("variants", "omit_scenario")`;
  configuration helpers `planning_variants`/`planning_cell`/
  `creation_variants`/`omit_scenario`; matrix `CellCase.parent_variant`
  added; live evaluation tests `test_planning_session.py` +
  `test_task_creation_from_plan.py`; execution recipes with full
  planning-arm delivery checks (unguided expects `tasks_occurrences ==
  0` and a matching recorded `include_tasks` flag) and the full
  task-creation producer validity for from-plan runs plus the
  instructed-omission check via `plan_is_absent_or_draft`; runner
  STAGE_GROUPS places planning-session with the producers and
  from-plan before its assessments; collection test and pytest markers
  registered. Enumerated: 12 shared plans, 38 from-plan cases (omit on
  tg01 only), every pre-existing count unchanged; full dry-run 229
  cases)
- [x] Planning-session executor + validity (executor September 29,
  validity wiring with the configuration increment: completed,
  non-empty response, no mutated files, arm-correct delivery —
  `agents_occurrences == 1`, `tasks_occurrences` 1 (guided) / 0
  (unguided), recorded `include_tasks` matches the arm, tool family
  matches)
- [x] From-plan executor + validity + omit instruction (executor
  September 29, validity wiring with the configuration increment: every
  producer validity check of task-creation applies to the writing turn
  — including `tasks_occurrences == 1` whatever the planning arm — plus
  a valid-parent gate and, for omit-plan, the instructed omission
  checked with `plan_is_absent_or_draft`)
- [x] Agent-config variant (strip-thinking) (landed September 29:
  behavioral thinking variants `default`/`preserve`/`strip` map onto
  per-provider mechanisms — ollama strip =
  `path:${env:BUILTIN_PLUGINS}/interleaved-thinking` appended by
  `agent_config_file(..., thinking=...)` (own resolved file name), zai
  preserve = `request_options.thinking.clear_thinking: false` request
  override, zai strip and ollama preserve = provider defaults, gpt =
  provider default both ways (documented limitation). configuration
  declares `agents.glm.thinking = [preserve, strip]` (gpt none);
  harnesses and both harness factories are keyed by `(agent, thinking)`;
  both new-stage cache identities carry the thinking component; the
  from-plan matrix expands glm cells both ways (gpt cells once) — 51
  from-plan cases, full dry-run 242, 238 deterministic tests green)
- [x] Plan-content gate on planning runs (landed October 4: the
  planning-session stage declares its gate judge
  `{gate: {agent: glm, effort: max}}`; after each valid planning run the
  judge assesses the presented plan with `plan_content_prompt`, and
  `plan_gate_evaluation` records the deterministic verdict — coverage =
  fraction of plan requirements at the top of their scale, threshold
  0.8 overridable per scenario target via `plan_gate_min_coverage`,
  missing grades rejected upstream by normalization — beside the
  planning record as `task-guidance-planning-gate.json`)
- [x] Matrix/records/freeze/package wiring (matrix + per-run records +
  runner wiring landed September 29; the freeze/results/result-package
  expected-set and presentation wiring for the two new stages remains)
- [x] Runner stage groups (landed September 29 with the configuration
  increment: planning-session in the producer group,
  task-creation-from-plan before its assessments; CLI slicing unchanged)
- [ ] Trial on tg01 + pruning + kind-arm selection
- [ ] Tests and docs

### Requirement verification

- Arm equivalence and non-loss: the existing deterministic suite (228
  tests) stays green with the new stages added, and a dry-run still
  enumerates every pre-existing case unchanged.
- Two-stage behavior: one real trial run on tg01 through the runner
  (planning gate recorded, from-plan delivery `tasks_occurrences == 1`,
  task files produced, unguided planning turn shows the tasks section
  absent from its compiled system message).
- Preserve-thinking: the strip-thinking config variant loads the plugin
  (unit) and both variants complete a real planning+creation cycle.
- Omit instruction: the instructed-omission case produces a
  requirements-only file (validity check), distinct from the canonical
  omit fixture stage.

### Additional implementation verification

- Runner ordering: new stages appear in `STAGE_GROUPS` between producers
  and assessments; unit test asserts the order.

## Implementation Notes

- Phase 1 (stage catalog revision) started November 5, 2026. Landed:
  deterministic reference-variant derivation
  (`suites/task_guidance/reference_variants.py` + tests, `31e18caa`).
  Landed November 5: (2) stage renames across catalog, config,
  matrix, execution, runner wiring, freeze, collector, tests, and docs
  (`1f11aa4f`; suite 248 green). Record filenames stay stable as
  pre-rename identifiers; historical records normalize onto the
  declared variant vocabulary at freeze/load/collect boundaries
  (reference_variants RECORD_VARIANT / FIXTURE_VARIANT); dataset
  groups carry legacy status keys; package layout uses the new stage
  directories (reference-plan/, same-agent/, fresh-agent/).
  Verified by freezing the real worktree artifacts (b1v3/b1v4 labels):
  every expected cell present, zero missing. Next increments, in
  order: DONE (1) reference-creation stage landed November 5
  (catalog entry, glm:max declaration, matrix cases, runner method,
  source resolution with retain-fixture fallback for historical
  labels, deterministic with-plan/incomplete derivation, scenario-
  level packaging with derived reference inputs exported, tests).
  Landed November 5: (1b) same-agent thinking variants (preserve/strip
  on glm cells) + the from-plan parity legs (standard × guided, 18
  execution cells: 9 same-agent continuations + 9 fresh-agent reads;
  judgment subjects extend to 31 cells, thinking variants count as
  samples); hand-authored omit/incomplete fixtures retired — every
  variant derives from the retain reference source (incomplete = plan
  stripped + wrapped requirements gutted). Suite 252 green. Phase 1
  COMPLETE.
- Phase 2 (instrument standardization) landed November 5
  (`41a53508` + planning judgments): task-quality-assessment declared
  live in every category; the four file assessments judge every
  producing cell through one loader (one-shot 26 + from-plan 51 +
  reference 3 = 80 subject cells per judge, 320 judgments); the
  handoff-assessment instrument extends to the planning sessions
  (guided/unguided judged as plans; 37 plan-judgment subject cells).
  Suite 254 green; freeze checks on real artifacts consistent (new
  cells legitimately missing until the combined run).
- Phase 3 (view cleanup + regeneration) landed November 5
  (`79fba14e`, `c7d8f2d0`): scenario results pages group runs into
  catalog-titled pipeline-ordered stage sections and end with the plan
  recovery comparison (same-agent legs with Δ to same-agent mean,
  fresh-agent reads, negative-control floor); matrix renders Part I
  (stages) / Part II (judgments) with latest-judgment-per-cell dedupe;
  package index records the s<N>/planning layout note; both committed
  packages (20261105-task-mechanics-b1v4, -b1v3-r2) refrozen under the
  revised catalog, collected, and passing their package checks.
  Suite 254 green. (3) configuration.json + matrix enumeration updates (with-plan
  only, same-agent thinking variants, 26-cell parity legs,
  standard×guided); (4) runner/executor wiring + fixture retirement;
  (5) freeze/discovery/package updates for the new stages; (6) test
  updates; suite green at each landing.
- Phase 4 (gpt reasoning-context expansion) landed November 5
  (`00e2efd3`): `task-creation-from-plan` declares stage-scoped
  thinking `{gpt: [preserve, strip]}` (catalog schema gains the
  `thinking` key; `stage_thinking(category, stage, agent)` helper);
  matrix from-plan writing cells enumerate it (`_from_plan_cell_
  thinking` — every other stage keeps agent-level declarations, gpt
  one-shot cells stay default). from-plan 51 -> 76 cells (gpt 25
  default -> 25 preserve + 25 strip); file subjects 80 -> 105 per
  judge; parity legs and plan subjects unchanged (18/15/37).
  Mechanism: `request_overrides` maps gpt preserve/strip onto the raw
  `request_options.reasoning.context` (`all_turns`/`current_turn`) —
  verified against the openai_responses reasoning extension: the raw
  option deep-merges into the outbound reasoning object while the
  flat config-level `reasoning_context` is model-gated OFF for
  `gpt-6-luna` (the plugin's effort patterns know only gpt-5.x, so
  the expert escape hatch is the only path that reaches the API).
  Pre-existing finding from the same probe, NOT changed by this
  phase: `reasoning_effort: max` is silently dropped for gpt-6-luna
  by the same model gate (unknown-model fallback lists
  none/minimal/low/medium/high/xhigh), so gpt max cells have been
  running at the API-default effort. high/xhigh flow correctly.
  Flagged for the user at the next milestone; not Phase 4 scope.
  Suite 255 green; freeze on real artifacts lossless (51 historical
  from-plan cells present, gpt default; new cells legitimately absent
  until the combined run); committed b1v4 package still passes
  `result_package check` under the new matrix.
- Phase 5 (editorial line, task 130) November 5: infra landed
  (`8cb0011b` scenarios/detectors/check+tone stages, `3ac00c13`
  candidate bundle editorial-b1). Red run round 1 (b2-red-r1, current
  bundle): no deterministic leaks; producers failed for realism
  reasons (gpt-low does not write files; three prompts referenced
  absent product state). Escalation applied (`66493a08`: grounded
  prompts, gpt high). Round 2 (b2-red-r2) executing in background;
  evaluation and the combined-run decision follow in the next
  session. See task 130 Implementation Notes for the full record.

## Implementation Notes

- September 29, 2026 — increment 2 landed (one commit): the two harness
  executors. `run_planning_session` builds a fresh
  `TaskGuidanceWorkspaceFactory` workspace, appends
  `PLANNING_SESSION_SUFFIX` to the scenario prompt, sets
  `include_tasks` per variant, records
  `task_guidance.planning`/`delivery`/`tool_metrics`, and returns
  `PlanningRunValue` (variant + response + tool stats + delivery; the
  response is the gate input). `run_task_creation_from_plan` continues
  the planning run (`continue_from`, parent workspace), records
  `task_guidance.from_plan` with the parent message count, filters tool
  calls to the writing turn, and returns a full `TaskRunValue` so every
  producer-validity consumer applies unchanged. Both go through
  `_execute` with variant- and parent-aware cache identities.
  `compiled_delivery_evidence` gained an `include_tasks` keyword so an
  unguided planning turn records `include_tasks: false` (its
  `tasks_occurrences` will be 0 from the compiled body itself). The
  omit-plan creation ask is the instructed no-execution-plan-section
  variant of the standard ask; validity application for both stages is
  downstream of the records wiring and stays open.
- September 29, 2026 — configuration wiring landed (one commit): the
  two stages entered configuration.json for the handoff and
  decomposition categories with the decided shapes. The from-plan
  executor re-runs (cache-aware) the category's shared planning run of
  the case's arm through the declared planning harness (gpt/max), then
  continues it through the case cell's harness — cross-model
  continuation, so glm and gpt cells measure file creation, not
  planning luck. The from-plan record carries `planning_variant`,
  `variant`, and `plan_response` so the plan-content gate (next
  increment) can judge the presented plan without re-reading the parent
  run. Omit-plan cases exist only for the designated scenario on the
  guided arm (tg01 × both producer cells). The full CLI dry-run
  enumerates 229 cases with every pre-existing stage's count unchanged;
  233 deterministic tests green.
- September 29, 2026 — strip-thinking increment landed (one commit):
  the reasoning-state dimension is behavioral at the matrix level
  (`CellCase.thinking`, glm cells expanded preserve/strip, gpt cells
  provider-default once) and mechanistic below it: the harness variant
  picks the resolved agent-config file (plugin appended only when the
  selected provider is ollama) and `request_overrides` adds the zai
  preserve option only when the selected provider is zai — so each
  provider runs its real mechanism, never a no-op copy of the other's.
  The strip config file keeps its own name
  (`glm-v1-strip.json`), so run provenance records the exact config.

- October 4, 2026 (requirement-id coordination): task 140
  (`140-isolated-synthetic-evaluation-repositories.md`) claims
  `TGEVAL-022` for isolated synthetic repositories, so this subtask's
  documentation increment starts its new requirement rows at
  `TGEVAL-023`. Task 140 also reworks the workspace/continuation
  factories this subtask's new stages use (`TaskGuidanceWorkspaceFactory`,
  `continue_from` lifetimes, workspace fingerprints); its planned
  cache invalidation covers the identity change, and the two-stage
  stages need no separate migration beyond what 140 migrates for the
  existing parented stages.

- October 4, 2026 — gate increment landed (one commit): the gate rides
  the planning stage (no new catalog stage), so the gate record lives
  with the planning run and shares its label. Also October 4: task 140
  approved (execution sequenced after these increments).

- November 5, 2026 — registry-driven export + two-stage packaging
  landed (one commit, `bc2d7914`): StageSpec gained an ExportSpec
  (group/status key/title/scope/validity/package dir/lineage), freeze
  consolidation iterates a 13-entry `_FREEZE_EXPORTS` registry
  (identities, expected-set builders, per-group summaries) — planning
  and from-plan expected sets derive from the live matrix enumeration
  (12 shared plans, 51 from-plan cells) — and render_summary derives
  completeness rows from the registry. The collector packages the two
  stages: `scenarios/<id>/planning/<variant>/sN` (session, plan-gate
  page, planning/index.md) and
  `scenarios/<id>/<cell>/from-plan/<arm>/sN` with inherited-prefix
  lineage linked to the packaged planning sample; inline replays of
  the shared plan are registered by scanning every agent runs root so
  from-plan parents always resolve. Validated end to end on the real
  b1v4 label (probe freeze + probe package, check passed): every
  historical record group byte-count-identical to the previous frozen
  dataset; new groups 12/12 planning (all valid, gates exported) and
  51/51 from-plan cells (153 samples, 50 valid + 1 invalid), zero
  unresolved parent links. 245 suite tests green. Remaining:
  gpt `reasoning.context` expansion, final re-freeze/re-collect of the
  committed packages, pruning analysis, docs.

- October 5, 2026 — trial PASSED (label `d-trial-tg01-r4`, 11/11 ok):
  both planning arms valid on `gpt-6-luna` (guided delivery
  `tasks_occurrences == 1`, unguided `== 0` with the recorded
  `include_tasks: false`), and every from-plan case valid — including
  all six cross-model glm continuations and the omit-plan instructed
  omission on both agents. Getting there required three fixes, all
  committed: (1) `ce64b642` framework continuation support — a
  `continuation_fingerprint` contract (snapshot schema for Crystal
  Lattice, full fingerprint fallback elsewhere) replacing the
  full-environment equality guard, plus foreign-agent session rebind
  to the single declared agent with provider-native caches dropped;
  (2) `af1f73a2` planning serialization — an in-process planning memo
  on the harness (dependent executors reuse the shared run) and a
  runner `--max-concurrent` cap, because the process-global runtime
  env overlay (`REPO_ROOT`) allows ONE live workspace root per
  process, which cross-agent parallel case execution would violate
  (past full-matrix runs were single-agent zai, so this was latent);
  (3) `29a367f0` the gpt model switch to `gpt-6-luna` (luna's
  tool-loop path broke server-side around October 5; 6-luna verified
  by tool-loop probe). Matrix-wide runs must use `--max-concurrent 1`
  until the overlay supports multiple roots (candidate follow-up for
  task 140 or the framework specs).
- December 11 — the October 5 serialization constraint is RESOLVED.
  Fork-worker isolation (`7ae24039` "Run each evaluation case in a
  forked worker", October 12) moved each case's whole lifecycle
  (open→program→snapshot→finalize) into a forked child, so the
  process-global runtime env overlay (`REPO_ROOT`) no longer limits
  sibling cases: each fork owns its overlay. Verified by probe label
  `b2-par-probe`: cross-agent concurrency (gpt high + gpt56 high +
  glm max on tg14, one process, no cap) 3/3 ok, and same-agent
  concurrency (tg12+tg13 on gpt with --parallelism {"gpt": 2}) 2/2 ok
  — all records valid, all cache_hit=False (genuine concurrent
  executions). `--max-concurrent 1` is no longer required for
  matrix-wide runs; per-agent caps remain opt-in via --parallelism
  (verified: gpt 2; other agents' same-agent caps still unverified —
  probe before raising). The stale one-live-root comments in
  runner.py are updated.
- December 11 — the luna-6 max rerun (label `b2-gpt6max-r2`) is
  COMPLETE under the current bundle: task-creation + planning 24/24
  ok; from-plan tg04–tg06 36/36 ok (after retries of transient
  OpenAI stream failures — read timeouts and incomplete chunked
  reads, ~5 cases across two passes; no code or concurrency defects).
  Run with the newly verified parallelism (gpt cap 2). The gpt max
  cells now run at genuine max effort via the merged Codex catalog.
