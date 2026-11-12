# Reject legacy single-name author form

Flips author metadata handling to strict rejection after subtask 010's
evidence gate, adds regression coverage for the rejection, and moves
documentation from target-only markers to current guidance.

Parent Task: tasks/20261105-multi-author-metadata-migration/000-main.md

Depends On: tasks/20261105-multi-author-metadata-migration/010-structured-model-legacy-compat.md

## Requirements checklist

Owned requirement from the parent (R6):

- [ ] The legacy `author` string form is rejected: its presence in post front
  matter fails the build with a clear error.
- [ ] Rejection landed only after 010's R5 evidence bundle (zero-legacy scan
  plus baseline-comparable generated-output evidence) is recorded.
- [ ] After rejection, the real production build of existing content
  succeeds and generated author output is unchanged against the
  post-migration state.
- [ ] Negative-path (legacy input → build failure) and positive-path build
  regression tests are retained in the `npm test` suite.

## Supporting details

- Gate precondition: 010's Implementation notes must record the evidence
  bundle (zero-legacy content scan, real-build generated-output assertions,
  baseline diff facts). Re-read those notes and re-run the legacy-usage scan
  before starting; do not rely on memory of 010's state.
- Strict mechanism: the normalization point 010 added in
  `content/posts/posts.json` (`eleventyComputed`) becomes strict — it throws
  a clear error on legacy `author` presence instead of wrapping it into
  `authors`. Legacy acceptance ends in this same change.
- Documentation from 010 marks rejection with a visible `Not implemented`
  marker; this change moves those claims to current guidance in the same
  reviewed change so no public claim is ever false.
- Content is already fully migrated by 010; this subtask changes acceptance
  behavior and tests only.

## Implementation plan

Status: Draft

### Decided design

Reuse the single data-layer normalization point as the rejection point:
flip it from wrapping to throwing a clear build error when a legacy `author`
string is present in post front matter. Update the documentation markers and
add the regression tests in the same change. No template, feed, or tooling
changes are needed here; they already consume only the normalized `authors`
model from 010.

### Order logic

Re-verify the gate (scan + recorded bundle) → flip strict → documentation
markers → regression tests → full suite and build. The gate re-check runs
first so a stale or missing evidence bundle stops the work before any
behavior change.

### Risks and the way back

Main risk is a legacy consumer the 010 inventory missed (including content
added between subtasks); the fresh repo-wide scan before flipping strict is
the mitigation, and the build error itself surfaces any survivor immediately.
Blast radius is the validation flip, documentation markers, and tests.
Rollback: revert the strict flip to 010's dual-support normalization — safe
because content is already migrated and templates only read `authors`.

### Implementation decisions and open questions

- Rejection mechanism (decided by recommendation): build-time hard failure at
  the normalization point rather than a warning — silence would leave legacy
  content building successfully, defeating the retirement.

### Documentation

- Move the authoring documentation's rejection claims from the
  `Not implemented` marker to current guidance in the same reviewed change
  that makes them true.

### Task checklist

- [ ] Re-run the repo-wide legacy-usage scan and confirm 010's R5 evidence
  bundle is recorded in its Implementation notes.
- [ ] Flip the `content/posts/posts.json` normalization to strict rejection
  with a clear build error.
- [ ] Move documentation markers to current guidance in the same change.
- [ ] Add the negative-path regression test (temp legacy-form post fails the
  build) and keep the positive build assertions green.
- [ ] Run the full suite and a standalone build clean; record completion
  evidence in Implementation notes.

### Requirement verification

- Rejection (R6) → decisive evidence: the real-build negative test (a temp
  legacy-form post causes the build to fail with the rejection error) plus
  the positive full suite succeeding on real content with generated author
  output unchanged against the post-migration baseline facts recorded by
  010. Not covered: tooling or content outside this repository.
- The "only after evidence" constraint → verified by the Implementation
  notes entries showing the gate re-check preceded the strict flip.

### Additional implementation verification

- Diff generated author output for both posts and the feed against the
  post-migration baseline facts from 010 to confirm rejection changed no
  generated output.
