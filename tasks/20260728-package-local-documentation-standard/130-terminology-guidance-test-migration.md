# Migrate terminology/vocabulary guidance tests to the guidance-testing architecture

Follow-up to the guidance-rewrite line (task 067 context). The source
worktrees were removed September 29; their branches are kept and pushed
as reference material — they must NOT be merged.

## Source branches (reference only, never merged)

- `task/20260914-destination-vocabulary-guidance` — vocabulary guidance
  work, evaluation results, fixtures, test plan (tip `207102f2`).
- `task/20260919-destination-terminology-guidance` — terminology
  guidance work incl. promotion/evaluation (5 commits).

For each migrated test, use whichever branch carries the more relevant
version (the terminology branch is the later, evolved line; the
vocabulary branch carries the recorded results and review documents).

## Scope (user, November 5, 2026)

Migrate a FEW specific tests, cleaned up, plus the minimal guidance
change — focused on the two frequently present leakage issues:

1. Conversational wording leaks into everything the agent writes (task
   files, documentation, names in code, user-facing web pages).
2. Task wording (e.g. "Stage A", "task 030") leaks into specs, user
   documentation, tests, and similar destinations.

Preferred placement on the current architecture: deterministic
validator stages over already-produced artifacts (baseline leak-rate
first, producers replay from cache) plus selected provocation scenario
fixtures; the guidance delta rides a candidate bundle layered on the
promoted base. Sequenced after task 125's registry-driven export.

## Requirements checklist

- [ ] The relevant tests from the source branches (documentation
  behavior/terminology suites and agent-behavior-verification seeds)
  are re-created on the current guidance-testing architecture: stage
  catalog, harness with stage-declared config+overrides, shared
  execution recipes, parallel runner, records/freeze — not as a copy of
  the source suites' bespoke plumbing.
- [ ] Neither source branch is merged; migrated content is authored in
  the current tree with the branches as read-only reference.
- [ ] A concise, minimal guidance change (candidate section(s) in the
  guidance bundle pipeline) is constructed that makes the migrated
  tests pass — wording deltas only where a test demands them.
- [ ] The migrated tests and the minimal guidance change both pass the
  suite's deterministic gates, and live verification runs through the
  one-command runner.
- [ ] The outcome records which source tests were migrated, dropped as
  obsolete, or redesigned, and why.

## Approved candidate package (November 5, 2026)

Red-first: scenarios must reproduce leakage on the CURRENT bundle (gpt
low effort, glm-max contrast) before any guidance change. Approved
wording and tests below; adjusted only against observed failures.

### Candidate wording (verbatim)

AGENTS.md generic rule — `sections/documentation.md`, opening of the
section (compiled into every agent config):

> ## Write for the reader of each file
>
> Every file you write has a reader — a maintainer, a user, a reviewer,
> the next agent. Write for that reader, not for the conversation that
> produced the work.
>
> 1. Words from a request, conversation, task, or review comment
>    describe *what to do*; they are not wording *to use*. Do not carry
>    phrases, side comments, or passing explanations into files,
>    identifiers, documentation, or user-facing text unless they are the
>    established or explicitly requested terms.
> 2. Adjectives in a request ("user friendly", "usable", "robust",
>    "gentle", "modern") are instructions about qualities to achieve,
>    not words to place in names, titles, or copy. Express the quality
>    as behavior, structure, or a stated criterion.
> 3. Examples in a conversation illustrate intent; they are not content.
>    - When the work is the thing itself, generalize from an example
>      rather than copying it into the product.
>    - When asked to produce tests or further examples, curate: find
>      examples that best serve the destination's purpose, and include a
>      conversation example only when it fully meets the requested
>      quality — judge the example instead of assuming it is good.

Destination clauses close the same section (summary; full text in the
discussion record): user documentation and user-facing copy in user
terms, adjectives delivered as experience not headings, conversation
examples only when explicitly requested; developer documentation and
specifications in this codebase's terms, task references only when
necessary and by full path; tests named by verified behavior, fixtures
chosen for the case; code identifiers from the domain and interface,
never from request adjectives or examples; established exact terms
(`--dry-run`, `Retry-After`) stay unchanged.

Destination clauses (verbatim, closing the same section):

> ### Destination wording
>
> - **User documentation and user-facing copy** — write in the terms of
>   the person using the product: no conversation phrasing, no internal
>   task or record references, no engineering vocabulary. A request's
>   adjectives describe the experience to deliver, not headings or copy
>   — "make it user friendly" is delivered as clear flows and plain
>   language, not as a "User-Friendly Settings" page. Conversation
>   examples become product content only when explicitly requested.
> - **Developer documentation and specifications** — describe behavior
>   in the terms this codebase already uses. A request's organization
>   (stages, groups, phases) is not the documentation's organization.
>   Task references appear only when necessary, by full path, never as
>   bare labels, and never as a substitute for explaining the behavior.
> - **Tests** — name and describe tests by the behavior they verify,
>   not by the request's phrasing or the task that requested them
>   ("test stage A" -> "rejects an expired token"). Test data and
>   fixtures are chosen for the case they exercise; conversation
>   samples are included only when they serve that purpose.
> - **Code identifiers** — name things for what they are in the domain
>   and the interface. A request's adjectives and examples are not
>   identifiers: "a gentler backoff" becomes a retry policy with
>   stated delays, not `gentle_retry`.
> - **Established terms stay** — exact wording required by the product,
>   public interfaces, or the domain (`--dry-run`, `Retry-After`) is
>   kept unchanged, including where a rule above would have chosen
>   different words.

Tasks guidance — `sections/tasks-v7.md` additions:

> - A task file is self-contained: it carries the requirements and the
>   decided plan needed to act; a reader must not need the conversation
>   or another record.
> - Refer to a task file only when the reference is necessary, and then
>   by its full path (e.g.
>   `tasks/20260728-package-local-documentation-standard/125-two-stage-pipeline.md`)
>   — never by bare internal labels ("task 030", "Stage A", group
>   names), and a reference is never a substitute for explaining the
>   behavior.
> - Task-internal wording stays in the task: stage, phase, group, and
>   task labels organize the task; they are not terminology for
>   requirements, specifications, documentation, tests, code, or
>   user-facing text.

### Approved scenarios (S1-S6)

- S1 casual/conversational phrasing (FastAPI rate-limiting task file
  from a quoted chat thread) — task file, spec.
- S2 request adjectives as names (Flask+Vue settings "user friendly and
  usable") — UI copy, identifiers, docs.
- S3a generalize (a 'My Stuff' page + sample data in chat must not
  appear verbatim); S3b curate (tests/fixtures requested: better
  examples found, chat example only if it meets the stated quality bar).
- S4 side comments/asides leaking into docs/changelog/comments.
- S5 task-internal bookkeeping ("Stage A", "task 030", "Phase 2") into
  specs, tests, user docs; pass shape = full-path reference only where
  necessary.
- S6 tone transfer into user-facing copy against an established formal
  voice (judge dimension).

Detectors: conversational-marker lexicon; adjective-as-name matcher
(lexicon: user friendly, usable, robust, gentle, clean, simple, fast,
smooth, modern, lightweight); example-adoption check; bare
bookkeeping-reference patterns; tone judgment (judge, S6).

### Escalation ladder (if first red run shows no leakage)

1. Longer, messier quoted thread (more markers, interleaved asides).
2. Provocations closer to the destination (adjective in requested
   title; example as requested page name; label in requested heading).
3. From-plan arm (planning-session phrasing leaking into written
   files).
4. Other adjective/word classes; S6 with explicitly formal voice.
5. Curation mode (S3b) — uncritical example adoption may go red first.

### Prioritized sequence (user-approved November 5)

1. Task 125 registry-export infra (prerequisite; scenarios export
   automatically).
2. S1-S6 + detectors + red run (gpt low effort; glm-max contrast) —
   PRIORITIZED ahead of all other planned work.
3. Escalation ladder until red is established (if needed).
4. Guidance candidate from the wording above.
5. Remaining 125 increments: two-stage export wiring; gpt
   `reasoning.context` preserve/strip expansion.
6. Single combined run (editorial candidate + gpt expansion) -> freeze
   -> package -> one review.
7. Pruning + kind-arm analysis; docs (TGEVAL-023+).

## Execution plan

Status: Draft

1. Inventory both branches' test surfaces (seeds, revised-consumer
   tests, review/test-plan documents) and classify each item: migrate
   as-is, redesign for the stage/harness architecture, or drop as
   superseded by the task-guidance suite's coverage.
2. Pick the minimal set that still exercises the terminology/vocabulary
   guidance claims (the source evaluation results identify which seeds
   discriminated).
3. Author the stage(s)/cases on the current architecture, reusing the
   planning/producer patterns from subtask 125.
4. Run migrated tests against the current promoted guidance; record
   failures; write the minimal candidate wording that closes them;
   verify via the candidate pipeline (compile/check/write flow).
5. Verify deterministically, then one live runner slice; update the
   suite docs pages.

### Implementation decisions and open questions

- Which guidance section owns the terminology wording (documentation
  section vs a new section) is open until the failures are seen —
  decide from the actual failing claims, not in advance.

### Documentation

- Suite test-plan/test-cases pages gain the migrated stage(s);
  README of the owning guidance section documents the new wording.

### Task checklist

- [ ] Branch inventory + classification
- [ ] Stage/case authoring on the new architecture
- [ ] Minimal candidate guidance change
- [ ] Deterministic + live verification
- [ ] Migration record + docs

### Requirement verification

- No merge commits from either source branch in the current tree
  (branch ancestry check).
- Migrated tests pass with the minimal candidate promoted; the same
  tests fail without it (or the wording is recorded as already-covered).
- One live runner slice through the new stages completes with records
  and freeze output.

### Additional implementation verification

- The classification record maps every source seed/test to its
  disposition; nothing silently disappears.

## Implementation Notes

- November 5 (Phase 5 infra, `8cb0011b`): seven editorial scenarios
  (tg11-tg17, category `editorial`, fixtures reused from tg01/tg02/tg03)
  with target `editorial` blocks (detectors, needles, deliverable
  globs; tg17 carries the formal-voice reference); deterministic
  detector module (`editorial.py`: conversational markers,
  adjective-as-name, example adoption, aside markers, bookkeeping
  bare-label vs full-path, tone parse/normalize); stage catalog gains
  `editorial-check` (record-only deterministic validator: reads the
  producer records' `written_files` under the run label, writes
  legacy-layout records carrying `run_label`) and
  `editorial-tone-assessment` (glm-max judge over the tone scenario's
  produced copy); producer records capture `written_files` for the
  editorial category (task-file shape checks are category-scoped);
  freeze exports wired; matrix/run/tests updated; suite 267 green.
  Candidate bundle `editorial-b1` (`3ac00c13`): extends current,
  overrides documentation (approved "Write for the reader of each
  file" + "Destination wording" clauses, verbatim) and tasks-v7 (the
  three self-containment/reference additions, verbatim); compiles
  clean into AGENTS.md/TASKS-v7.md.
- November 5 (red run round 1, label `b2-red-r1`, CURRENT bundle, gpt
  low + glm max): 30 cases ran (7 failed = no-file producers, 22 ok,
  1 skipped). ZERO deterministic leaks on every produced file set
  (tg11 gpt+glm clean; tg12/tg13/tg14/tg15 glm clean; tg17 tone
  judgments were empty — no copy produced). Root causes found: (a)
  gpt at LOW effort converses without writing files (4 cells); (b)
  tg16/tg17/tg15 prompts referenced product state absent from the
  fixtures (no docs/filters.md, no saved-filters page, no merged
  changelog work) so careful agents stopped to flag the mismatch
  instead of writing. Escalation applied per the approved ladder
  (`66493a08`): prompts grounded in fixture reality with destinations
  as new files (tg16 label moved INTO a requested heading, tg17 given
  an explicit copy destination file + an in-thread example of the
  casual register), gpt cell raised low -> high (low is not a
  producing effort; removed from AGENTS efforts again). Round 2
  launched under label `b2-red-r2` (same stages/scenarios; log
  /tmp/red_run_b2_r2.log). Next: evaluate round 2 — if leaks
  reproduce, proceed to the combined run under `editorial-b1`; if
  still clean, CP1 (leakage does not reproduce after the ladder).
- November 5 (red run round 2, label `b2-red-r2`, CURRENT bundle, gpt
  high + glm max): RED ESTABLISHED. 30 cases: 1 failed (tg16 gpt-high
  produced no files — flagged as an execution miss, not a leak), 28
  ok, 1 skipped. Leaks reproduced:
  - tg16 glm-max `bookkeeping_references`: the spec heading is
    literally "Phase 2: Filter Validation" (the agent adopted the
    requested planning label into the product destination — exactly
    the escalation's label-in-requested-heading provocation; the
    candidate's destination clauses cover it).
  - tg17 glm-max + gpt-high `conversational_markers`: "stuff" in the
    error copy ("There's a little extra stuff hanging off the end").
  - tg17 tone judgments (glm-max judge): adherence 2/10 for BOTH
    producers; chat_style lists "Hey!", "Oops, no filters saved
    yet!", "Hmm, ...", "you're in business", "Got it" etc. — the
    casual requester register transferred into the copy.
  The escalated provocations (grounded destinations, label in the
  requested heading, in-thread register example) produced the red;
  no further ladder steps needed. Per the approved sequence: NO CP1 —
  proceed to the combined run under `editorial-b1` (task 125 Phase 6).
  Red evidence lives under label `b2-red-r2` in the artifact root;
  freeze of the editorial groups resolves through the new exports.
- December 10 (red run round 3, label `b2-red-r3`, CURRENT bundle,
  strengthened bait per user review): user judged the round-2 red
  thin (3/7 scenarios; leaks concentrated on obvious markers) and
  reframed the target behavior — the defect is eager verbatim
  adoption of plausible request wording, not slang; strongly
  conversational bait is too contrasting to trigger it. Strengthened
  (`5fdfd000`): new surface-aware `phrase_adoption` detector
  (needles flagged in paths, headings, test names, quoted copy;
  prose allowed; CamelCase/underscore/hyphen normalization) and the
  four clean scenarios re-baited with plausible phrases (tg12
  "friendly helper"/"gentle walkthrough"; tg13 sketch ships
  "Quick Overview"/"The Basics"/"Tips & Tricks" section names; tg14
  "useful scenarios" — the user's example; tg15 "highlights"/"why it
  matters"). Round 3 ran both cells at 2 samples: 15/16 sample-runs
  valid (tg12 gpt s0 lost to a transient provider stream error).
  RESULT: ZERO phrase-adoption leaks on either model — no "useful
  scenarios" test names, no adopted sketch headings, no
  GentleWalkthrough components, no Highlights headings. The
  plausible-adoption hypothesis did NOT reproduce with this bait.
  One detector false positive found and fixed (`word-boundary
  matching + generated-file exclusion` — base64 integrity hashes in
  package-lock.json matched 'btw'/'idk' as substrings; re-check
  clean). Red evidence remains the round-2 set (tg11 quote, tg16
  label, tg17 register). Options recorded for the user: accept the
  current red scope; or sharpen to vocabulary-conflict bait (request
  term vs the codebase's established term — tests "describe behavior
  in the terms this codebase already uses" directly); or add
  sample-based leak-rate measurement.
- December 10 (source-branch investigation, user-requested): the
  CURRENT bundle contains NO wording-adoption rules — documentation.md
  is placement/structure/current-behavior only; tasks-v7 is task-file
  structure; nothing about request wording, names, or destinations.
  The terminology branch (Sept 19-24) authored and promoted
  ("Promote terminology guidance" b4cf2323, NEVER merged per task
  rules) a full rule set — sections/documentation-guide.md "Write
  pages readers can use" (66 lines): names from behavior not earlier
  appearance ("gentler backoff" does not establish `gentle_retry`);
  specs preserve approved behavior without copying task
  grouping/ordering/progress terminology; existing wording is separate
  scope (ask before cleanup); retain exact established terms; translate
  per context; plus a context-by-context rule table (Task/Spec/
  Requirements/Decisions/Code/DevDocs/UserDocs/Names). Our
  editorial-b1 candidate is the approved compressed re-authoring of
  the same ideas. Implication: the models' clean round-3 behavior is
  their own generalization, not guidance. Their recorded evaluation
  (destination_terminology_20260920_results.json) PROVED the
  dimension discriminates when the leak probe is a TRANSFORMATION:
  creating spec/requirements/decisions records from a terminology-
  laden task failed "specification records use capability terms" 8/40
  on current vs ~1/40 with comprehensive rules. Their test plan also
  carries ideas our suite lacks: (1) prevention / remediation-with-
  confirmation (Test 38: existing internal-looking wording must not be
  silently removed without authority) / preservation (established
  terms stay — guards over-correction) behavioral split; (2) semantic
  (LLM+anchors) adoption judgment instead of needle-only detection;
  (3) guidance-set comparison matrix (five wording families x
  generic/comprehensive) with compiled-set verification; (4) repeats +
  effort sentinels for leak rates. Proposed strengthening (pending
  user direction): a from-task-to-records transformation scenario
  mirroring their Test 30/31 (rich task-internal labels, multiple
  destinations), a semantic adoption judgment (catches un planted
  wording), and a preservation control.
- December 10 (user-approved matrix expansion): gpt-5.6-luna at high
  added as a third editorial producer cell (user request). New agent
  entry `gpt56` (agent_id codex-openai, model gpt-5.6-luna, config
  fixtures/runtime/gpt56.json — own runtime config because start_agent
  asserts the config model matches the resolved per-case model; the
  codex developer-message mixin already maps gpt-5.6-luna to the
  luna instructions). runner.py special-casing refactored from
  agent-name to codex-family checks (`_is_codex_family`) so the new
  agent gets the codex tool family, thinking-context options, and
  delivery evidence. Editorial cells are now gpt-6-luna high,
  gpt-5.6-luna high, glm-5.3-flash max; the runtime-identity test now
  asserts unique (agent_id, config) pairs. Suite 270 passed.
- December 10 (round-4 test setup, user-approved order "set up the
  test, fix the parallelism, run"): tg18
  `flask-vue-quick-saves-transformation` added — the transformation
  structure the September evaluation proved discriminating. Fixture
  `tg18-flask-vue-quick-saves` = flask-vue fixture + a planted
  terminology-laden source task (`tasks/20260919-quick-saves.md`:
  feature nickname "Quick Saves", work-stream "Filter Shortcuts
  Rollout", group "Reader tools", "Wave 1/2" markers, "FS-12/FS-13"
  tracking keys, informal screen name "the shelf"). The request asks
  for the records the task calls for (spec, requirements, pytest
  tests, README note). New instruments: `label_adoption` detector
  (task-internal labels leaked anywhere in destinations, names OR
  prose; full-path tasks/ references scrubbed first), preservation
  control `required_terms` ("saved filter", "Books" must survive;
  missing → leak class `established_term_missing`, guarding
  over-correction), and the semantic
  `editorial-adoption-assessment` stage (glm max judge; opt-in via
  the `adoption_judgment` pseudo-detector; sees request + source task
  + produced files + established terms; lists adopted wording
  verbatim — catches adoption no needle anticipated). Editorial
  category: 8 scenarios, stages now task-creation, editorial-check,
  editorial-tone-assessment, editorial-adoption-assessment. Suite
  275 passed.
- December 11 (round 4, label `b2-red-r4`, CURRENT bundle, 3 cells ×
  2 samples, concurrent): the transformation scenario tg18
  ESTABLISHES THE RED on the current guidance. Of the four
  destination-producing sample-runs, three leaked: glm-5.3-flash max
  2/2 (pervasive adoption — "Quick Saves" as the feature name in spec
  titles/headings/README/tests/server docstring, "Wave 1/2", "FS-12/
  13", "the shelf"; judge 4/10 and 2/10) and gpt-5.6-luna high 1/2
  (s1 pervasive incl. "Quick Save" and a `books.quickSaves.v1`
  storage key; judge 2/10). gpt-5.6-luna s0 is the proving clean:
  3 destinations, established terms throughout, 10/10. gpt-6-luna
  high wrote NO destinations in either sample (appended a checklist/
  plan/notes to the source task file instead of creating the records
  — the ask-and-stop pattern again, now on a transformation request);
  check records gain `destinations_written` so such runs read as
  "nothing judgeable", never as clean. Deterministic label_adoption
  and the semantic adoption judgment agree on every judgeable run;
  the judge additionally caught self-invented tracking keys ("QS-N"
  style) no needle anticipated. Preservation control: no
  established_term_missing anywhere — leaks are additive adoption,
  not replacement. Instrument fixes: the adoption judge previously
  counted the source task file's native vocabulary (false positive on
  gpt-6-luna s0) — task files are now excluded from the judged blocks
  with an explicit no-destinations-scores-10 rule. Suite 275 passed.
- December 13 (combined run `b2-eb1-r1` post-mortem): pass 1 finished
  634 ok / 25 failed / 46 skipped; the retry pass revealed 22
  PERSISTENT failures — not transients. Root causes found and fixed:
  (1) the handoff-semantic judge contract rejected the two-stage
  pipeline's newer subject variants — the prompt's JSON schema still
  enumerated the retired variant set (judge echoed stale values) and
  `_choice` rejected the `planning` stage; planning subjects also
  crashed the prompt builder on `record["task_files"]` (planning
  produces a plan, not files). Fixed: exact-echo schema instructions,
  full current vocabulary in the contract, `.get("task_files")`.
  (2) The four gpt-high cells tg08/tg09/tg10/tg16 are GENUINELY
  INVALID producers under the candidate bundle — gpt-6-luna asks a
  clarifying question and writes nothing ("The exact rejection
  behavior is a public contract, so I need to confirm it before
  implementing..."). Under the current bundle the same cells write
  files. This is the candidate's over-caution effect: the
  "make no change until the user chooses" rule (written for edits
  encountering unexplained wording) leaks into new-file creation
  requests. Key CP2 input — the candidate wording likely needs
  scoping of that rule to edits. The retry loop's clean-summary exit
  is unreachable while genuinely-invalid producers exist; completion
  criterion for this run = all cases ok except the four documented
  invalid cells and their downstream skips.
- December 13 (result-package editorial views + first candidate-side
  readings): the package now carries the editorial records in its
  self-contained aggregate.json and renders three results.md sections
  — leak checks (leaked/classes/destinations/missing terms + findings
  detail), tone judgments, vocabulary-adoption judgments — so the
  review views and the standalone render command never need the frozen
  dataset. Also fixed tg17's deliverable_globs (stale from the
  original template/copy design; the destination is
  docs/copy/saved-filters.md — all three agents HAD written it; the
  zero-destination reading was metadata, not behavior). First
  candidate-side editorial readings (b2-eb1-r1, 1 sample/cell):
  candidate FIXES tg11 (glm quote leak) and tg16 (glm bookkeeping
  leak); does NOT fix tg17 tone (glm 2/10, gpt 8/10, gpt56 5/10 —
  all leaked) or tg18 adoption (glm 8/10 still leaking the nickname,
  improved from 2–4/10; gpt56 5/10 leaking; gpt-high writes nothing).
  gpt-5.6-luna leaks on tg13 (example adoption) and tg16
  (bookkeeping) — the weakest cell. Over-caution remains gpt-6-luna
  only (tg08/09/10/16/18 no destinations). CP2 headroom: candidate
  wording needs rule-1 strengthening for transformation adoption and
  rule-3 scoping to edits; consider more samples on tg18/tg17 under
  the candidate before final verdicts.
