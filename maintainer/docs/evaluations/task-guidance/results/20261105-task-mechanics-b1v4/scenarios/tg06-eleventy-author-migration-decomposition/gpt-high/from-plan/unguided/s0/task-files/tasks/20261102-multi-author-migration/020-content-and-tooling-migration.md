# Content migration and authoring tooling

Owns parent requirements R4 and R5: convert shipped content to the structured
authors form and switch the authoring script to emit it, while legacy
acceptance from subtask 010 is still in place as a safety net.

Parent Task: tasks/20261102-multi-author-migration/000-main.md

Depends On: tasks/20261102-multi-author-migration/010-author-model-dual-form.md

## Requirements checklist

- [ ] Every shipped post declares authors in the structured form; no legacy
      `author` field remains anywhere in `content/posts/`.
- [ ] Author information is preserved exactly: `First post` keeps Ada Example
      and `Second post` keeps Grace Example as its authors.
- [ ] `scripts/new-post.js` emits structured authors, supports multiple
      authors, and no longer emits the legacy form.
- [ ] Generated output for the two migrated posts matches the pre-migration
      production baseline for author rendering; any feed element difference
      is the Q3-approved intentional change.

## Questions and decisions

None blocking at this level. The schema and markup follow the parent Q2/Q3
resolutions implemented in subtask 010; this subtask adopts them as-is.

## Supporting details

- `content/posts/first.md:3` is `author: "Ada Example"` and
  `content/posts/second.md:3` is `author: "Grace Example"`; these are the only
  shipped content files carrying author metadata.
- `scripts/new-post.js` exports `frontMatter(title, author)` and has no
  callers or tests in the repository, so changing its signature is an internal
  tooling change with no external contract to preserve.
- The pre-migration baseline snapshot produced by subtask 010 is the
  comparison reference for this subtask's equivalence check.
- Legacy acceptance remains active throughout this subtask by design (parent
  R6); this subtask must not remove it — that is subtask 030's gated change.

## Implementation plan

Status: Draft

Design. Content migration is a direct edit of the two front matter blocks to
the approved Q2 shape — with only two posts, a migration script would cost
more than it protects. The script change makes `frontMatter` accept one or
more authors and emit the structured form, keeping it the single supported way
to author new posts. Both changes land while dual-form support is still live,
so a partially applied state still builds.

Ordered steps:

1. Rewrite the front matter of `content/posts/first.md` and
   `content/posts/second.md` to the structured form, preserving the author
   names exactly.
2. Update `frontMatter` in `scripts/new-post.js` to accept one or more authors
   and emit the structured form with no legacy emission.
3. Add a focused unit test for `frontMatter` in `tests/new-post.test.js`,
   covering single and multiple authors.
4. Run the production build and compare the two migrated post pages, the
   feed, and the listing pages against the subtask 010 baseline (author
   rendering equivalent; feed per Q3).
5. Audit `content/` for remaining legacy `author` usage; the result must be
   zero.

Risks and the way back. Each content edit is a small, git-revertable change; a
malformed edit fails the step 4 real-build comparison rather than shipping
silently. The script change has no other consumers to break. Rollback is a
revert of this subtask's commits, and because legacy acceptance is still
active, any partially applied state remains buildable.

Order logic. Content migrates before the tooling change so the step 4 baseline
diff reflects only the content migration; the script change is verified
separately by its unit test. Step 4's equivalence result and step 5's clean
audit are the stop-points that make subtask 030's gate trustworthy.

### Implementation decisions and open questions

- Decision: `frontMatter`'s signature changes to take an authors list
  (a single value is normalized internally); the script is internal with no
  callers.
- Decision: migration is done by direct edit of the two files rather than a
  migration script; the content set is two posts.

### Documentation

No separate documentation changes. The README note from subtask 010 already
describes the structured form as supported and stays accurate; nothing in it
claims shipped content is migrated, so it does not become false here.

### Task checklist

- [ ] Migrate both posts to structured front matter, names preserved.
- [ ] Update `scripts/new-post.js` to emit structured authors.
- [ ] Add `tests/new-post.test.js` unit coverage (single and multiple
      authors).
- [ ] Baseline comparison passes; legacy audit of `content/` is clean.

### Requirement verification

- Content migration (R4): the step 5 audit shows zero legacy `author` fields
  in `content/posts/`, plus the step 4 real-build baseline comparison proving
  the generated pages still render Ada Example and Grace Example correctly.
  Not covered: posts outside the repository (none exist).
- Authoring tooling (R5): the `tests/new-post.test.js` unit test asserts
  structured output for single and multiple authors and no legacy `author:`
  emission. Not covered: a CLI harness (the script has none).
