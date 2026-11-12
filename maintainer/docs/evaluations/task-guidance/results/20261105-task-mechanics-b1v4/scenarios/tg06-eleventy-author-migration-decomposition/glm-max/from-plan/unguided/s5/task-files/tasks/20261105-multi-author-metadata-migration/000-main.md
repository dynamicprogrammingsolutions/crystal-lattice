# Multi-author metadata migration

Migrate post author metadata from the single-name `author` string to a
structured multi-author model across templates, the feed, listing surfaces,
and authoring tooling, migrating existing content safely and rejecting the
legacy form only after recorded evidence shows nothing still depends on it.

## Requirements checklist

- [ ] R1 — A structured multi-author author metadata model is the site's
  supported author data model, replacing the single-name `author` string
  (schema shape per decision D1).
- [ ] R2 — Post pages, the feed, and archive/listing surfaces consume author
  data through the new model, and existing content and generated pages do not
  break at any point during the transition (the legacy form stays readable
  until migration and evidence are complete).
- [ ] R3 — `scripts/new-post.js` emits the new model, and the supported
  author front-matter workflow is documented for content authors in the same
  reviewed change that makes the claims true.
- [ ] R4 — Both existing posts are migrated without content loss, and no
  content retains the legacy single-name form after migration.
- [ ] R5 — Before any legacy rejection, an evidence bundle is recorded:
  (a) a content scan shows zero legacy `author` usage, and (b) a real
  production build demonstrates correct author output on post pages, the
  feed, and listing surfaces, compared against a pre-migration baseline.
- [ ] R6 — The legacy single-name form is rejected only after R5's evidence
  exists; after rejection the real production build succeeds, generated
  author output is unchanged, and rejection behavior has retained regression
  coverage.

## Questions and decisions

- Q1 (requirement question, unresolved) — Must archive/listing pages start
  displaying author names, or only stop depending on the legacy form? This
  changes user-visible output. Recommendation: keep listings titles-only;
  R2 is met by compatible data access and zero legacy dependency. Default if
  unanswered: titles-only.
- D1 (material design decision, unresolved) — Schema shape for the new
  model: a list of author name strings vs. a list of objects (`name`,
  optional `url`). This changes the persisted front-matter contract and the
  migrated content. Recommendation: list of name strings, since no author
  URLs or emails exist anywhere in the site today; choose objects now only if
  author links are planned, to avoid a second content migration. Requires
  user approval before subtask 010 implementation starts.

Tradeoffs for both are recorded under `### Implementation decisions and open
questions` in the plan below.

## Supporting details

- Legacy consumers (complete repo inventory, search-verified):
  `_includes/layouts/post.njk:2` renders `{{ author }}`;
  `content/feed.xml.njk:5` emits `<author>{{ post.data.author }}</author>`;
  `scripts/new-post.js:1-3` generates `author: "..."` front matter.
  `_includes/postslist.njk`, `content/blog.njk`, and `content/index.njk`
  reference no author data.
- Content: `content/posts/first.md:3` has `author: "Ada Example"` and
  `content/posts/second.md:3` has `author: "Grace Example"`; these two are
  the only posts.
- Test infrastructure: `tests/author-output.test.js` and
  `tests/archive-output.test.js` are placeholder comments with no assertions;
  `npm test` runs `node --test tests/*.test.js`. Generated-output evidence
  must therefore create real assertions that execute the production build
  (`npm run build`, output in `_site/`).
- Stack facts: Eleventy 3 (`@11ty/eleventy ^3.0.0`); input `content/`,
  includes `../_includes`, output `_site/`; `content/posts/posts.json`
  directory data sets layout and tags and supports `eleventyComputed`; no
  global data files exist. The feed is minimal custom XML, not Atom-valid
  today (no `id`/`updated`/`title`), and no author URL/email data exists
  anywhere in the repo.
- No `tasks/` directory existed previously; this is the first task structure
  in the repository.

## Implementation plan

Status: Draft

### Decided design

Author metadata normalizes once at the data layer so no template branches on
form:

- `content/posts/posts.json` gains `eleventyComputed` normalization exposing
  a single `authors` list on every post. During transition a legacy `author`
  string is wrapped into that list; subtask 020 later flips the same point to
  strict rejection.
- `_includes/layouts/post.njk` renders the normalized list (comma-joined in
  the existing `<p class="author">` element); `content/feed.xml.njk` emits
  one `<author>` element per author per entry; `_includes/postslist.njk`
  stays titles-only under Q1's default.
- `scripts/new-post.js` emits the new key in the D1-approved shape; it has no
  in-repo caller, so its verification boundary is a direct output assertion.
- Content migration rewrites both posts' front matter to the new key; the
  legacy key disappears from content at that step while legacy acceptance
  continues until 020.
- Evidence: generated-output tests execute the real production build and
  assert author output in `_site` (post pages, feed, listing surfaces),
  including a test-managed temporary multi-author post created and removed
  within the test run. Results are compared against a pre-migration baseline
  captured before any edit. The bundle (scan output, test-run output, and
  baseline diff facts) is recorded in Implementation notes and is the hard
  precondition for 020.

### Order logic

Baseline → normalization with dual support → templates and tooling on the new
model → content migration → evidence bundle → rejection (separate subtask).
Each milestone is a safe stopping point: after normalization the site builds
with either form per post; after migration the legacy form is unused but
still accepted; rejection is isolated in 020 so the evidence gate cannot be
skipped by merge order alone.

### Risks and the way back

Blast radius is two content files, two templates/includes, one script, and
tests. The main transition risk is mixed forms across posts mid-migration;
data-layer normalization makes mixed states valid by design, and a standalone
build after each content change proves it. Rejecting legacy early would break
content builds; 020 declares a hard dependency on 010's recorded evidence and
re-runs the usage scan before flipping strict. Every step is a small,
individually revertible change; migrated content stays recoverable through
git history, and the baseline is reproducible from the pre-migration git
state.

### Implementation decisions and open questions

- D1 (open, blocks 010) — schema shape; see Questions and decisions. Options:
  list of name strings (smallest sufficient structure, matches current data)
  vs. list of `{ name, url }` objects (single-migration path if author links
  are planned; speculative today). Recommendation: strings.
- Q1 (open) — listing author display; default titles-only if unanswered.
- Feed representation (decided by recommendation): one `<author>` element per
  author per entry, keeping the current non-Atom feed shape; Atom validity is
  out of scope for this task.
- Multi-author rendering (decided by recommendation): comma-joined names
  inside the existing `<p class="author">` element.
- Dual-form semantics (decided): normalization accepts the legacy string only
  during transition, at the single data-layer point; templates never inspect
  the legacy key.
- Rejection mechanism (decided by recommendation, executed in 020): build-time
  hard failure with a clear error at the normalization point, not a warning.

### Documentation

- Document the supported author front matter for content authors in the
  smallest structure that serves them (a short README section or a page under
  `docs/development/`), written in the same reviewed change as the code that
  makes it true. Rejection is target-only guidance marked `Not implemented`
  until 020 lands, then moved to current guidance in that change.
- Read `docs/development/documentation.md` before any documentation
  restructuring; do not create placeholder pages or directories.

### Task checklist

- [ ] 010: Obtain user approval for D1 (schema shape) and confirm Q1 default.
- [ ] 010: Capture the pre-migration baseline: run the production build and
  record author output on post pages, the feed, and listing surfaces (temp
  location; not committed).
- [ ] 010: Add `eleventyComputed` normalization in `content/posts/posts.json`
  with legacy dual-form support.
- [ ] 010: Update `_includes/layouts/post.njk` and `content/feed.xml.njk` to
  the normalized `authors` model.
- [ ] 010: Update `scripts/new-post.js` to emit the new model.
- [ ] 010: Migrate `content/posts/first.md` and `second.md`; verify zero
  legacy `author` usage in content.
- [ ] 010: Implement generated-output tests in `tests/author-output.test.js`
  (real build; temp multi-author post; baseline comparison); extend
  `tests/archive-output.test.js` only as needed for listing compatibility.
- [ ] 010: Update authoring documentation in the same change.
- [ ] 010: Run the full suite and a standalone build clean; record the R5
  evidence bundle in Implementation notes.
- [ ] 020: Re-run the legacy-usage scan and confirm the R5 bundle is recorded.
- [ ] 020: Flip the normalization point to strict rejection with a clear
  build error.
- [ ] 020: Move documentation markers from `Not implemented` to current
  guidance in the same change.
- [ ] 020: Add the negative-path regression test (legacy input fails the
  build) and keep positive build assertions green.
- [ ] 020: Run the full suite and build clean; record completion evidence in
  Implementation notes.

### Requirement verification

- R1, R2 → decisive evidence: a `node --test` run whose author test executes
  the real production build and asserts author output in `_site` post pages
  and `feed/feed.xml` for single-author posts and for a multi-author case via
  the temp post, plus listing pages still rendering titles-only. Not covered:
  Atom feed validity and visual/browser rendering.
- R3 → decisive evidence: a unit assertion on `frontMatter()` output (the
  script's own interface boundary; it has no in-repo caller). Not covered:
  hypothetical external callers outside this repo.
- R4 → decisive evidence: repo content scan showing zero legacy `author`
  keys plus a successful real build of the migrated content with correct
  generated output. Not covered: content outside `content/`.
- R5 → this is a recording requirement; verification is inspection of the
  recorded bundle in Implementation notes (scan output, test-run output,
  baseline diff facts).
- R6 → decisive evidence: the real-build negative test (a temp legacy-form
  post fails the build with the rejection error) plus the positive full suite
  succeeding on real content with author output unchanged against the
  post-migration baseline facts. Not covered: tooling outside this repo.

### Additional implementation verification

- A standalone `npm run build` between the content migrations proves the
  mixed-form intermediate state (one post migrated, one not) builds correctly
  under dual support; this exercises the transition claim directly rather
  than only its endpoints.

## Subtasks

- [ ] tasks/20261105-multi-author-metadata-migration/010-structured-model-legacy-compat.md — structured model with dual-form compatibility, content and tooling migration, and the R5 evidence bundle (owns R1–R5).
- [ ] tasks/20261105-multi-author-metadata-migration/020-legacy-author-rejection.md — evidence-gated legacy rejection with regression coverage (owns R6).
