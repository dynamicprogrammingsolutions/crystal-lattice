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
- No `tasks/` directory existed before this task.

## Subtasks

- [ ] tasks/20261105-structured-multi-author-migration/010-author-model-adoption.md
- [ ] tasks/20261105-structured-multi-author-migration/020-existing-content-migration.md
- [ ] tasks/20261105-structured-multi-author-migration/030-legacy-author-rejection.md

## Execution order and safety

010 → 020 → 030. Each subtask leaves the site in a safe, buildable state:

1. **010** adds the structured capability while all content is still legacy;
   public output must match a captured baseline, so nothing breaks.
2. **020** migrates the two posts once the renderer exists; a content-only
   change that is trivially revertible.
3. **030** rejects the legacy form only after re-verifying the gate evidence
   produced by 020; reverting the validation restores the tolerant state.

## Verification map

Decisive parent-level check through the actual production path:
`npm test`, where the integration tests execute the real Eleventy build
(`eleventy.config.js` + `_includes` templates + `content/`) and assert on the
generated `_site` output for post pages, feed, and archive — plus the 030
negative test proving legacy front matter fails the build.

| Requirement | Owning subtask(s) | Decisive evidence |
| --- | --- | --- |
| Model defined and documented | 010 | Real-build integration test + docs section describing the shipped schema |
| Templates/feed/listings on new model, no breakage | 010 + 020 | Real-build tests: fixture content proves multi-author output (010); shipped content proves structured output and baseline comparison (020) |
| Authoring tool emits new model | 010 | Unit check of generated front matter |
| Existing posts migrated with output evidence | 020 | Real build of shipped content asserting author names in page bylines and feed |
| Legacy tolerated, then rejected after gate | 010 (tolerated) + 030 (rejection) | Legacy-content build matches baseline (010); negative build-failure test after gate re-check (030) |
