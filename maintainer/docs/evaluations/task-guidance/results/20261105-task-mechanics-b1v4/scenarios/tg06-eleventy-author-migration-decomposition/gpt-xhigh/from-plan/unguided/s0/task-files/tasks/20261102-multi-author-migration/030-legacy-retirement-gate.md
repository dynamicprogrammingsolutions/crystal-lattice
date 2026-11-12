# Legacy retirement gate

Owns parent requirement R7 and closes R6: prove nothing still depends on the
legacy single-name `author` form, then remove its acceptance so the build
rejects it.

Parent Task: tasks/20261102-multi-author-migration/000-main.md

Depends On: tasks/20261102-multi-author-migration/010-author-model-dual-form.md

Depends On: tasks/20261102-multi-author-migration/020-content-and-tooling-migration.md

## Requirements checklist

- [ ] Recorded evidence shows that no template, feed, listing page, or
      authoring tool consumes the legacy `author` string form: a consumer
      code audit plus generated-output assertions through the real build.
- [ ] Build-time validation rejects legacy `author` front matter with a clear
      error naming the offending file.
- [ ] A regression test proves the rejection through a real Eleventy build of
      a legacy-form fixture.
- [ ] Shipped content is verified free of the legacy field and the production
      build passes with rejection active.
- [ ] The dual-form acceptance from subtask 010 is removed only after the
      evidence gate above passes.

## Questions and decisions

None blocking at this level. If the gate fails — evidence shows any remaining
dependency on the legacy form — stop and report instead of flipping; do not
weaken or waive the gate to make it pass.

## Supporting details

- The single dual-form interpretation point is the normalization added in
  subtask 010 (`eleventy.config.js`), so retirement is one removal plus
  validation in the same place rather than a template sweep.
- The gate conditions come from the parent request: generated-output evidence
  and content evidence. Content evidence is subtask 020's zero-legacy audit of
  `content/`; output evidence is the real-build assertions in
  `tests/author-output.test.js` and `tests/archive-output.test.js`.
- `tests/author-output.test.js:1` still claims coverage "verifies the legacy
  author string"; the comment becomes false once legacy support is removed and
  must be updated in this subtask.
- Rejection must key on the `author` front matter key only; other front matter
  must not be restricted.

## Implementation plan

Status: Draft

Design. Retirement replaces the dual-form acceptance in the subtask 010
normalization point with strict validation: a post whose front matter contains
the legacy `author` key fails the build with an error naming the file. The
gate runs and is recorded before the flip, and the flip is its own commit, so
the recorded gate evidence always corresponds to a buildable dual-form state.

Ordered steps:

1. Run the gate on the subtask 020 end state: full `npm test` (real-build
   output assertions), the zero-legacy audit of `content/`, and a code audit
   of every author consumer. Record the results as implementation notes in
   this file.
2. Only if the gate passes: change the normalization point to strict
   validation that rejects legacy `author` front matter.
3. Extend `tests/author-output.test.js` with a rejection regression: a real
   build of a fixture content copy containing a legacy-form post must fail
   with the clear error, while the shipped-content build passes.
4. Update the stale legacy comment in `tests/author-output.test.js` and
   confirm the README note from subtask 010 no longer advertises legacy
   acceptance.
5. Final verification: `npm run build` on shipped content and the full
   `npm test` run collect and exit cleanly with rejection active.

Risks and the way back. The flip can strand any content still using the
legacy form; the subtask 020 audit and the gate in step 1 are the controls,
and the rejection is scoped to the `author` key only so unrelated front matter
cannot be falsely rejected. Rollback is a revert of the strict-validation
commit, which restores dual-form acceptance without touching content or
templates.

Order logic. Gate → flip → regression proof → comment/documentation cleanup.
The gate may never be reordered after the flip, and if its evidence is
insufficient the subtask stops at step 1 with a report rather than proceeding.

### Implementation decisions and open questions

- Decision: rejection is build-time validation in `eleventy.config.js` (the
  site's single author-data path) rather than a separate lint script.
- Decision: gate evidence is recorded in this file's implementation notes
  before the flip is made.

### Documentation

Update the README authoring note so it describes the structured form as the
only supported form once legacy acceptance is removed, and update the stale
comment in `tests/author-output.test.js`. No other maintained documentation
claims the legacy form.

### Task checklist

- [ ] Run and record the gate (full tests + content and consumer audits) on
      the dual-form end state.
- [ ] Implement strict rejection of legacy `author` front matter.
- [ ] Add the real-build rejection regression test; shipped-content build
      passes with rejection active.
- [ ] Update the stale test comment and the README note.
- [ ] Final `npm run build` and `npm test` exit cleanly.

### Requirement verification

- No remaining dependency (R7 gate): the implementation-notes record of
  (a) zero legacy fields in shipped content, (b) real-build assertions
  proving pages, feed, and listings render authors from the structured model
  only, and (c) the consumer code audit. Not covered: hypothetical external
  feed consumers outside the repository.
- Rejection (R7): the regression test building a legacy-form fixture through
  the real Eleventy build fails with the clear error, and the shipped-content
  build passes. This is the decisive check; a mocked parser bypassing
  Eleventy would not count as evidence.
- Retirement completeness (R6 closure): the normalization path no longer
  contains legacy acceptance (code audit) while the full suite passes.
