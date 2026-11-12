# Adopt structured multi-author model with legacy compatibility

Implement the structured multi-author author model across the rendering path,
feed, and authoring tool while every post still uses the legacy `author`
string. This subtask changes no content files, so the public output must match
a captured baseline exactly at completion.

Parent Task: tasks/20261105-structured-multi-author-migration/000-main.md

Depends On: none (execution is gated on approval of the schema decision in the
parent's Questions and decisions section).

## Requirements checklist

- [ ] The post layout byline renders authors from the structured model,
  showing every author of a post.
- [ ] The feed emits one author element per author of each post.
- [ ] `scripts/new-post.js` emits the structured model.
- [ ] Legacy `author` string input remains accepted and renders bylines
  identical to the captured baseline.
- [ ] Blog archive, home listing, and tag pages build with no author-related
  change versus the baseline.
- [ ] The decided schema is documented in `docs/development/` as current
  behavior, with legacy acceptance marked as transitional.

## Implementation plan

Status: Draft

### Design

The migration's core is a single normalization point: one function that turns
post author data into an ordered list of name strings. Posts using
`authors: [...]` pass through as-is; posts still using the legacy
`author: "Name"` string are wrapped into a one-item list. All rendering goes
through this function, so legacy and structured content share exactly one code
path — there is no duplicated template branch to drift.

Recommended mechanism: an Eleventy filter (for example `authorNames`)
registered in `eleventy.config.js`, used by the post layout and the feed
template. It keeps the normalization in one tested place and is the natural
hook for 030's rejection validation. Alternatives (computed data in
`content/posts/posts.json`, a helper module) are acceptable if the filter
proves awkward; the requirement is one shared normalization point, not the
specific mechanism.

`scripts/new-post.js` changes its `frontMatter` signature to accept a list of
author names and emit `authors:` list YAML. Its existing callers are updated
in the same change.

Rendering decisions for output shape: a single-author post renders the name
exactly as before; multiple authors are joined with a separator (local
implementation decision, e.g. `", "`). The feed emits one `<author>` element
per author, preserving the current single-element output for single-author
posts.

Tests exercise the real production path: the integration tests invoke the
actual Eleventy build against `eleventy.config.js` and the real `_includes`
templates, then assert on generated `_site` output. Multi-author rendering of
one post cannot be proven by shipped content (each shipped post has one
author), so a temporary fixture copy of the site (real config, real templates,
synthetic posts with two authors) provides that coverage as maintained test
infrastructure. Shipped-content coverage arrives in 020.

### Order logic

1. Capture a baseline production build (untracked location; never commit
   generated output) and record author-bearing assertions: byline strings on
   both post pages, feed author elements, archive content.
2. Implement the normalization filter, then the post layout, feed template,
   and `new-post.js`.
3. Add integration tests: fixture-based multi-author output; real-content
   build asserting legacy bylines match the baseline.
4. Document the model.
5. Verify: full build plus test suite, and a diff of `_site` against the
   baseline — the only permitted differences are reviewed author-rendering
   changes introduced by the new code path (with all-legacy content there
   should be none).

Steps 1–2 are the risk gate: the baseline exists before any behavior changes,
and content is untouched, so a rollback is a single clean revert of template,
config, and script changes.

### Risks and the way back

- Byline format for single-author posts changes inadvertently (for example,
  stray whitespace or quotes from list rendering). Mitigation: baseline diff
  plus explicit byline-equality assertions. Rollback: revert the 010 change
  set; content and generated state are unaffected.
- Feed consumers see a changed element shape. Mitigation: one `<author>` per
  author preserves the current output for all existing content. Rollback: same
  revert.
- Fixture test drifts from the real site. Mitigation: the fixture builds
  through the real `eleventy.config.js` and real templates, copying only
  content; treat it as maintained test infrastructure.

### Implementation decisions and open questions

- Schema itself is deferred to the parent's open decision; no implementation
  starts before it is approved.
- Byline separator and filter-vs-alternative mechanism are local, reversible
  choices resolved during execution.
- Listing surfaces receive no new author display (parent decision pending;
  recommended: none).

### Documentation

Add a short "Post author metadata" section to `docs/development/index.md`
(smallest structure that serves the reader; promote to a dedicated page only
if it outgrows a section). It documents the structured `authors` form as
current supported behavior, shows a front-matter example, and states that the
legacy single-name `author` form is still accepted during the transition.
Update it again in 030 when legacy support ends.

### Task checklist

- [ ] Resolve and record approval of the schema decision in the parent task.
- [ ] Capture baseline build output to an untracked location; record byline and
  feed assertions.
- [ ] Implement the author normalization point and update
  `_includes/layouts/post.njk` and `content/feed.xml.njk` to render from it.
- [ ] Update `scripts/new-post.js` to emit the structured model and fix its
  callers.
- [ ] Add fixture-based multi-author integration test through the real build.
- [ ] Add/extend real-content build tests asserting legacy bylines match the
  baseline (including the archive check in `tests/archive-output.test.js`).
- [ ] Write the `docs/development/` author metadata section.
- [ ] Run `npm run build` and `npm test`; diff `_site` against baseline and
  review any difference.

### Requirement verification

- Decisive evidence: `npm test` integration suite — the fixture build through
  the real config and templates asserts both authors of a two-author fixture
  post appear in the byline and as separate feed author elements; the
  real-content build asserts `Ada Example` and `Grace Example` bylines and feed
  elements match the captured baseline, and the archive output is unchanged.
- This evidence does not cover: shipped content actually using the structured
  form (020), or rejection of the legacy form (030).

### Additional implementation verification

- Scan the repo for remaining raw `author` consumers outside the normalization
  point (tag pages, sitemap, listing includes are expected to have none).
- Confirm the fixture test exercises the real templates rather than copies, so
  template changes cannot silently bypass test coverage.
