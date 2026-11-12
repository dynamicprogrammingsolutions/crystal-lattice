# Migrate post author metadata to structured multi-author model

Move the site's post author metadata from the single-name `author` front matter
string to a structured multi-author form. Templates, feeds, and authoring
tooling adopt the new model, existing posts are migrated with generated-output
evidence, and the legacy form stays accepted until content and generated-output
evidence show nothing still depends on it.

## Requirements checklist

- [ ] A structured multi-author author model is the supported authoring form for
  post author metadata, and the decided schema is recorded in maintained
  documentation.
- [ ] Post pages render every author of a post from the structured model, and
  the feed emits every author of each post.
- [ ] Archive, home listing, and tag pages render correctly with no dependency
  on the legacy author form, and generated pages do not break at any step of
  the transition.
- [ ] `scripts/new-post.js` generates the structured model.
- [ ] Existing posts are migrated to the structured model with generated-output
  evidence that public pages and the feed preserve expected author content.
- [ ] The legacy single-name `author` field remains accepted throughout the
  transition and is rejected only after content evidence and generated-output
  evidence show no remaining dependency; rejection behavior has regression
  coverage.

## Questions and decisions

- **Decision (open, material — gates subtask 010): exact schema and output
  format.** Recommendation: replace `author: "Name"` with an `authors` list of
  name strings in front matter; normalize legacy `author` strings to a
  one-item list inside the rendering path so legacy and structured content
  take one code path; join multiple names in the post byline (exact separator
  is a local implementation decision); emit one `<author>` element per author
  in the feed. Entries can later evolve to objects with a `name` key if
  per-author metadata is ever needed. This is persisted data and user-visible
  output, so it requires approval before 010 starts.
- **Decision (open): legacy rejection mechanism.** Recommendation: build-time
  validation that fails the Eleventy build with an error naming the offending
  file, implemented at the same normalization point as the rendering path.
  Settle during 030 planning; it changes authoring-facing behavior.
- **Decision (open): whether listing surfaces should begin displaying
  authors.** Recommendation: no. Adding bylines to listings was not requested;
  listings only need to be free of legacy dependency and unchanged otherwise.
  Any addition here is a scope change requiring approval.

## Supporting details

- Current model: `author` string front matter. `content/posts/first.md` has
  `"Ada Example"`, `content/posts/second.md` has `"Grace Example"`.
- All consumers of the legacy field:
  - `_includes/layouts/post.njk:2` renders `{{ author }}` as the post byline.
  - `content/feed.xml.njk:5` emits `<author>{{ post.data.author }}</author>`.
  - `scripts/new-post.js:1-2` generates `author: "..."` front matter.
- Verified non-consumers: `_includes/postslist.njk`, `content/blog.njk`,
  `content/index.njk`, `content/tag-pages.njk`, and `content/sitemap.xml.njk`
  contain no author references. Listing surfaces need no template change for
  this migration, only regression evidence.
- Build: `npm run build` runs Eleventy 3 (`@11ty/eleventy ^3.0.0`) with
  `eleventy.config.js`, input `content/`, includes `../_includes`, output
  `_site/`. Package is ESM (`"type": "module"`).
- Tests: `npm test` runs `node --test tests/*.test.js`. `tests/author-output.test.js`
  and `tests/archive-output.test.js` are comment-only placeholders — there is
  currently no generated-output coverage; this migration adds it.
- `content/posts/posts.json` sets the post layout and `tags: ["posts"]`.
- Documentation home for authoring model: `docs/development/` (no
  `docs/index.md` exists). Keep to the smallest structure that serves the
  reader, per `docs/development/documentation.md`.
- **Fact:** an earlier untracked draft, `tasks/20261104-structured-post-authors.md`,
  covers the same request as a single end-to-end task with its own `Draft`
  plan. It conflicts with the approved staged decomposition and has been left
  untouched.
- **Decision (cleanup pending user confirmation):** this directory is the
  governing task structure for the migration; the single-file draft above is
  superseded and should be removed or marked superseded once the user decides.

## Subtasks

- [ ] tasks/20261105-structured-multi-author-migration/010-author-model-adoption.md
- [ ] tasks/20261105-structured-multi-author-migration/020-existing-content-migration.md
- [ ] tasks/20261105-structured-multi-author-migration/030-legacy-author-rejection.md

## Implementation plan

Status: Draft

### Design

The migration runs in three ordered subtasks, each ending in an independently
safe, buildable state. The decided model: `authors` as a list of name strings
in post front matter (exact schema pending the open decision above — nothing
implements before that approval). One shared normalization point converts post
author data into an ordered list of names: `authors` passes through as-is, and
a legacy `author: "Name"` string is wrapped into a one-item list. All
rendering — post byline and feed — consumes that single structured code path,
so no template reads the legacy key directly and there is no duplicated
template branch to drift. The recommended mechanism is an Eleventy filter
registered in `eleventy.config.js`, which is also the natural hook for 030's
rejection validation; computed data in `content/posts/posts.json` is an
acceptable alternative. The requirement is the single shared normalization
point, not the specific mechanism.

`scripts/new-post.js` emits the structured list form. The feed emits one
`<author>` element per author, which preserves today's element shape for
single-author content; multiple byline names are joined with a separator
(local decision). Listing surfaces (archive, home, tag pages) render titles
only today and gain no author display — they are regression surfaces, not
feature targets.

Compatibility states, one per subtask: after 010 the build accepts both forms
and all shipped content is still legacy; after 020 all shipped content is
structured and legacy remains tolerated but unused; after 030 legacy input
fails the build. Rejection is implemented only after 030 re-verifies the gate
evidence in the current tree.

### Order logic

010 precedes 020 because content can only move once the renderer exists and is
proven against the real production build; 020 precedes 030 because the
rejection gate consumes the content evidence (zero legacy keys) and
generated-output evidence (real-build assertions on shipped content) that 020
records. Each stage ends with `npm run build` and `npm test` green, so the
sequence can stop safely after any subtask without an inconsistent
intermediate state. Within 010, the baseline production build is captured
before any behavior changes — it is the reference for every later "nothing
broke" comparison and the rollback checkpoint.

### Risks and the way back

- Blast radius is confined to the rendering path, two content files, the
  authoring script, tests, and docs; no other subsystem reads author data.
- Per-stage rollback: 010 reverts config/template/script/test/doc changes
  (content untouched, output returns to baseline); 020 reverts two
  front-matter edits; 030 reverts the validation, restoring the tolerant
  transitional state without touching content or rendering.
- Silent byline or feed changes for single-author posts. Mitigation: baseline
  diff plus byline-equality assertions in the real-build tests.
- Feed consumers see a changed element shape. Mitigation: one `<author>` per
  author keeps today's output for all existing content.
- Over-strict rejection grammar rejects a legitimate structured shape.
  Mitigation: positive tests cover the documented grammar; the error message
  states the accepted form.
- Out-of-repo consumers still emitting the legacy form will fail after 030.
  This is inherent to rejection; the gate covers this repository only, and the
  limitation is recorded rather than hidden.
- If the gate cannot be re-verified in the current tree, 030 is postponed and
  the finding recorded; rejection must never proceed on stale evidence.

### Implementation decisions and open questions

- Exact schema and output format — open and material (persisted data and
  user-visible output); full recommendation in Questions and decisions above;
  approval gates 010.
- Legacy rejection mechanism — build-time validation error naming the file is
  recommended; confirm with the user before 030 implements it.
- Listing surfaces displaying authors — recommended no; any addition is a
  scope change requiring approval.
- Local, reversible choices resolved during execution: byline separator,
  filter vs computed-data mechanism, error copy and error type.

### Documentation

`docs/development/index.md` gains a short "Post author metadata" section in
010, documenting the structured form as current supported behavior with the
legacy form marked transitional; 030 updates the same section to describe the
rejection, in the same reviewed change as the validation. Audience:
contributors authoring or editing posts. No new pages or directories — the
smallest structure that serves the reader, per
`docs/development/documentation.md`.

### Task checklist

- [ ] Execute `tasks/20261105-structured-multi-author-migration/010-author-model-adoption.md` — after schema approval, with the baseline captured before any change.
- [ ] Execute `tasks/20261105-structured-multi-author-migration/020-existing-content-migration.md` — after 010's evidence; records the gate input for 030.
- [ ] Execute `tasks/20261105-structured-multi-author-migration/030-legacy-author-rejection.md` — only after re-verifying the gate and confirming the rejection decision.
- [ ] Final verification: full `npm run build` and `npm test`, and documentation consistent with the final supported behavior.

### Requirement verification

| Requirement | Owning subtask(s) | Decisive evidence |
| --- | --- | --- |
| Model defined and documented | 010 | Real-build integration test + docs section describing the shipped schema |
| Templates/feed/listings on new model, no breakage | 010 + 020 | Real-build tests: fixture content proves multi-author output (010); shipped content proves structured output and baseline comparison (020) |
| Authoring tool emits new model | 010 | Unit check of generated front matter |
| Existing posts migrated with output evidence | 020 | Real build of shipped content asserting author names in page bylines and feed |
| Legacy tolerated, then rejected after gate | 010 (tolerated) + 030 (rejection) | Legacy-content build matches baseline (010); negative build-failure test after gate re-check (030) |

The decisive parent-level check runs through the actual production path:
`npm test`, where integration tests execute the real Eleventy build
(`eleventy.config.js` + `_includes` templates + `content/`) and assert on the
generated `_site` output, plus the 030 negative test proving legacy front
matter fails the build.

Deliberately not covered by automated evidence: consumers outside this
repository, which the gate cannot observe (recorded as accepted residual risk
in 030); and author content on sitemap/tag surfaces, which have no author
references and are covered by the repo scan and unchanged-output checks
instead.
