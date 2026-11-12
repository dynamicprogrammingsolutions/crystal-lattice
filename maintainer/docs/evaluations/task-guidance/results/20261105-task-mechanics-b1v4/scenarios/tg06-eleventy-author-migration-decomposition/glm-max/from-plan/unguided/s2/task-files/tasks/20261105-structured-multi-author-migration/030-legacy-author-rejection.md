# Reject the legacy author form after the evidence gate

End the transition: make the legacy single-name `author` front matter form a
build failure, with regression coverage for both the rejection and the
structured form, and documentation updated so supported behavior claims stay
true. The rejection may be implemented only after the gate evidence is
re-verified in the same session.

Parent Task: tasks/20261105-structured-multi-author-migration/000-main.md

Depends On: tasks/20261105-structured-multi-author-migration/020-existing-content-migration.md

## Requirements checklist

- [ ] Gate re-verified immediately before implementation: the 020 evidence is
  current — zero legacy `author` keys in `content/`, `scripts/`, tests, and
  docs, and a green real-content build whose author output comes from the
  structured path.
- [ ] A legacy `author` key in post front matter fails the production build
  with an error naming the offending file, per the approved rejection
  mechanism decision.
- [ ] The structured form continues to build successfully, including
  single-author and multi-author posts (regression coverage for both).
- [ ] Documentation no longer presents the legacy form as supported, and
  documents the rejection behavior.

## Implementation plan

Status: Draft

### Design

Validation lives at the same normalization point introduced in 010, so there
is one place that both renders and enforces the model: any post data carrying
the legacy `author` key, or an `authors` value that is not a non-empty list of
name strings, raises an error that fails the build and names the file. This
keeps the accepted grammar and the rendered output provably consistent —
whatever renders is whatever was validated, and vice versa.

The negative test uses a temporary fixture (legacy front matter) and expects
the real Eleventy build to fail with a clear message; the existing positive
suite (fixture multi-author build plus shipped-content build) must remain
green, proving rejection did not tighten the grammar beyond the documented
model.

Hard sequencing rule: this subtask starts only after re-running the gate
checks from 020's recorded evidence in the current tree — content scan and
full build/test run. If anything re-introduced a legacy dependency, rejection
is postponed and the finding recorded.

### Order logic

Runs last by design: it removes a compatibility state, so it must be the final
step after content and output evidence. The way back is small and explicit —
reverting the validation turns the tolerant transitional state back on without
touching content or rendering.

### Risks and the way back

- Over-strict validation rejects a legitimate structured shape (for example,
  an empty list or a list with non-string entries). Mitigation: positive tests
  cover the documented grammar; the error message states the accepted form.
  Rollback: revert the validation change.
- Out-of-repo consumers (older branches, external tooling) may still emit the
  legacy form and will start failing. This is inherent to rejection and
  accepted by the gate design; the gate covers the repository only, and this
  limitation is recorded rather than hidden.
- Documentation drift (pages still implying legacy support). Mitigation:
  documentation update in the same reviewed change as the validation.

### Implementation decisions and open questions

- The rejection mechanism (build-time validation error naming the file) is
  recommended in the parent task and must be confirmed before implementation,
  since it changes authoring-facing behavior.
- Error copy and error type are local implementation decisions.

### Documentation

Update the `docs/development/` author metadata section from 010: remove the
transitional legacy-acceptance note, state that the legacy form is rejected at
build time, and describe the accepted grammar. This is the same reviewed
change as the validation, per the documentation guidance.

### Task checklist

- [ ] Re-verify the gate: rerun the content scan and the full
  build/test suite; confirm 020's recorded evidence is still true.
- [ ] Confirm the rejection mechanism decision with the user.
- [ ] Implement validation at the shared normalization point; fail the build
  naming the offending file.
- [ ] Add the negative integration test (legacy fixture build fails with a
  clear error) and keep the positive suite green.
- [ ] Update the `docs/development/` author metadata section for the rejection.
- [ ] Run `npm run build` and `npm test`; record final evidence.

### Requirement verification

- Decisive evidence: the negative integration test builds a legacy-front-matter
  fixture through the real config and asserts the build fails with an error
  naming the file; the positive suite (shipped-content build and multi-author
  fixture build) stays green; `npm test` collects and exits cleanly.
- This evidence does not cover: consumers outside this repository, which the
  gate cannot observe; that residual risk is accepted and recorded rather than
  tested.

### Additional implementation verification

- Confirm no documentation page, example, or script still presents the legacy
  form as usable, closing the loop with the content scan.
