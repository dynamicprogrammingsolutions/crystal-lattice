# Retire the legacy author form after the evidence gate

Reject the legacy single-name `author` string once the content and
generated-output evidence from the structured-model subtask shows nothing
still depends on it, leaving the structured multi-author form as the only
supported author metadata.

Parent Task: tasks/20261105-multi-author-migration/000-main.md
Depends On: tasks/20261105-multi-author-migration/010-structured-model-and-migration.md

## Requirements checklist

- [ ] R6 (parent) — The legacy form is rejected with a clear build/authoring
      error, and only after the gate holds: repository content contains no
      legacy inputs, 010's generated-output evidence is reconfirmed green
      at execution time, and the consumer inventory shows no remaining
      legacy dependency. Regression coverage keeps structured-only
      rendering passing and proves a legacy-form post now fails with a
      clear message.
- [ ] R8, final-state part (parent) — Documentation is rewritten to
      structured-only in the same change as the rejection, with transition
      wording and any `Not implemented` markers removed.

## Supporting details

What this subtask needs:

- Gate input: 010's evidence summary (consumer inventory, content scan,
  green build-run coverage of post pages, feed, and listings with migrated
  content). Stale evidence does not satisfy the gate; it must be
  reconfirmed by running the current build and tests at execution time.
- Legacy acceptance lives in the 010 normalization point; rejection means
  turning legacy input into a clear error there, not adding a second
  validation layer.
- Residual risk to flag, not to block on: `scripts/new-post.js` has no
  in-repo caller, so external authoring workflows may still use the legacy
  form; after rejection their input fails loudly. The request explicitly
  authorizes rejection after the evidence gate, so this is reported as a
  known consequence.
- Rejection error surface (build failure message and where it is raised)
  is a local, reversible implementation choice; record it in
  `## Implementation notes`.

## Implementation plan

Status: Draft

### Approach

- Precondition: reconfirm the gate on the current tree — search for legacy
  `author:` inputs and direct `post.data.author`-style consumers, and run
  the full build and test suite green. If anything unexpected appears,
  stop and report instead of forcing rejection.
- Flip the 010 normalization point to reject legacy input with a clear
  error message naming the file and the expected structured form.
- Verify no legacy path remains in `scripts/new-post.js` (it already
  emits the structured form since 010) or anywhere else.
- Reuse the 010 temporary-fixture build harness to prove a legacy-form
  post now fails the build with the clear message, while structured
  content keeps building and rendering.
- Rewrite the documentation page to structured-only in the same change.

### Order logic

Gate reconfirmation → rejection flip → regression coverage →
documentation → green run. Strictly after 010; one reviewed change. If the
gate reconfirmation fails, the safe state is the dual-form state left by
010 and this subtask reports the finding.

### Risks and the way back

- Unknown external consumers of the legacy form break loudly after
  rejection. Blast radius: authoring workflow errors, not published-page
  breakage, because published output no longer depends on legacy input
  once 010's evidence holds. Way back: `git revert` of this change set
  restores the dual-form state.

### Implementation decisions and open questions

- D1, D2, D4 are final after 010; this subtask inherits them unchanged.
- The rejection error message and mechanism are local choices, recorded in
  `## Implementation notes`.

### Documentation

- Update the `docs/development/` author page to describe structured-only
  authoring: remove dual-form transition text and `Not implemented`
  markers, document the rejection behavior, in the same reviewed change as
  the rejection.

### Task checklist

- [ ] 1. Reconfirm the gate on the current tree: repo-wide search for
      legacy inputs and consumers, plus a green `npm run build` and
      `npm test`. Record the results.
- [ ] 2. Change the normalization point to reject legacy input with a
      clear error naming the offending file and the expected form.
- [ ] 3. Verify `scripts/new-post.js` and all other surfaces have no
      remaining legacy path.
- [ ] 4. Add regression coverage: a legacy-form fixture build fails with
      the clear message; structured content still builds and renders.
- [ ] 5. Rewrite the documentation page to structured-only.
- [ ] 6. Run `npm run build` and `npm test` green; record the outcome.

### Requirement verification

- R6 — the recorded gate reconfirmation (search results plus green build
  and tests), the rejection regression test (legacy fixture fails with a
  clear message through the real build path), and the structured-only
  build-run assertions still passing. Does not cover authoring workflows
  outside the repository; that residual risk is reported, not tested.
- R8 — the updated documentation page, reviewed in the same change.
