# Migrate existing post content to the structured author model

Convert the two existing posts from the legacy `author` string to the
structured `authors` form and produce generated-output evidence that public
pages and the feed preserve expected author content. After this subtask,
shipped content no longer uses the legacy form, while the build still accepts
it.

Parent Task: tasks/20261105-structured-multi-author-migration/000-main.md

Depends On: tasks/20261105-structured-multi-author-migration/010-author-model-adoption.md

## Requirements checklist

- [ ] `content/posts/first.md` and `content/posts/second.md` use the
  structured `authors` form and no legacy `author` key remains anywhere in
  `content/`.
- [ ] A production build of the shipped content renders each post's author via
  the structured path on the post page and in the feed, with the expected
  names (`Ada Example`, `Grace Example`).
- [ ] Blog archive, home listing, and tag pages remain unchanged apart from
  reviewed author rendering.
- [ ] The generated-output evidence from this state is recorded (in
  implementation notes) as the gate input for subtask 030.

## Implementation plan

Status: Draft

### Design

This is a content-only change: edit the two front matter blocks to the
approved schema, keeping author names and order identical. The rendering
behavior was already made safe in 010 (single shared normalization path,
baseline comparison), so this subtask's job is to flip the shipped content and
prove the output through the real build — this is the subtask that turns the
parent's "migrated safely" requirement into evidence at the public boundary.

The real-content integration tests from 010 asserted legacy bylines matched
the baseline; in this same change those assertions move to the structured
expectations (same names, structured path). The fixture-based multi-author
test is unaffected.

This subtask also produces the gate evidence 030 re-verifies: a content scan
showing zero legacy `author` keys in `content/`, `scripts/`, tests, and docs,
plus a green real-content build whose author output comes only from the
structured path.

### Order logic

Runs strictly after 010 because the renderer must exist before content moves,
and strictly before 030 because the rejection gate needs this evidence. It is
the safest change in the sequence: two small YAML edits, visible build failure
if malformed, single-commit revert as the way back.

### Risks and the way back

- YAML quoting or list-syntax mistakes break the build. Mitigation: build
  immediately after the edit; failure is loud and points at the file.
  Rollback: revert the content change.
- Author rendering differs from baseline (missing name, changed spacing).
  Mitigation: the moved assertions plus a baseline diff review. Rollback: same
  content revert.

### Implementation decisions and open questions

- None open. Author names and their order are preserved exactly; the byline
  separator was settled as a local decision in 010.

### Documentation

The 010 documentation section already describes the structured form as current
behavior, so no new documentation is required here. If any doc example still
shows the legacy form, update it in the same change so documentation claims
stay true.

### Task checklist

- [ ] Convert `content/posts/first.md` and `content/posts/second.md` to the
  structured `authors` form.
- [ ] Update the real-content test assertions from baseline-legacy to
  structured expectations.
- [ ] Run `npm run build` and `npm test`; verify both post bylines, feed
  author elements, and archive output.
- [ ] Diff `_site` against the 010 baseline; review any difference.
- [ ] Run the content scan confirming zero legacy `author` keys in `content/`,
  `scripts/`, tests, and docs; record the scan result and build evidence in
  implementation notes as 030's gate input.

### Requirement verification

- Decisive evidence: a real production build of the shipped content, asserted
  by the integration suite: each post page's byline shows its author through
  the structured path, the feed contains the author element for each post,
  and the content scan finds no legacy `author` key.
- This evidence does not cover: rejection of the legacy form (030), or
  multi-author rendering of a single shipped post (covered by the 010 fixture
  test, since shipped posts have one author each).

### Additional implementation verification

- Confirm `scripts/new-post.js` output, docs examples, and test fixtures are
  consistent with the migrated content (no mixed-era examples).
