# Structured author model with transition compatibility

Introduce `authors` as the supported multi-author front-matter model. Update
the post layout, feed, and authoring tool to the new model while legacy
`author` stays accepted and rendered. Build the generated-output test coverage
that later phases rely on.

Parent Task: tasks/20261029-author-metadata-multi-author-migration/000-main.md

## Requirements checklist

- [ ] The approved structured form (main Q3/Q4 answered) is accepted as
      `authors`, and the post page renders every author from it.
- [ ] Feed entries render every author of a post from `authors`, one author
      element per author, preserving today's element shape.
- [ ] Posts with no author data render without author markup, and their feed
      entries contain no author element.
- [ ] `scripts/new-post.js` `frontMatter` emits the structured front matter
      and still accepts a single name string during the transition (wrapping
      it).
- [ ] Legacy `author` strings still render on post pages and in the feed while
      present with markup identical to the pre-change baseline, and legacy and
      new content coexist in one build.
- [ ] Archives, index, tag pages, and sitemap keep unchanged output under dual
      acceptance (no new archive author display — see main Q1).
- [ ] Generated-output tests cover new-model single author, multiple authors,
      legacy-only, and mixed content; `npm test` and `npm run build` pass.

## Supporting details

- Author consumers today: `_includes/layouts/post.njk` (`{{ author }}`),
  `content/feed.xml.njk` (`{{ post.data.author }}`).
- `tests/author-output.test.js` and `tests/archive-output.test.js` are
  placeholder comments; they are the designated coverage points.
- Repo content is currently legacy-only (`first.md`, `second.md`); mixed and
  multiple-author cases must come from test fixtures, not from repo content.
- The feed template has `layout: false` and no Atom namespace; preserve the
  current entry shape (`<entry><author>…</author></entry>`, one per author).

## Execution plan

Status: Draft

### Design

Add one shared normalization helper in `eleventy.config.js` (an Eleventy
filter) that returns the author name list for a post: prefer `authors`, fall
back to wrapping the legacy `author` string. The post layout and feed both
render from this helper — a single transition implementation for 030 to
remove. The test harness builds the real Eleventy site from a temp copy of
`content/` with injected fixture posts (single, multiple, legacy, mixed), then
asserts on generated HTML/feed files. No mocked templates and no permanent
fixture pollution of `content/`.

Steps:

1. Add the normalization filter in `eleventy.config.js`.
2. Update `_includes/layouts/post.njk` and `content/feed.xml.njk` to render
   all authors via the filter.
3. Update `scripts/new-post.js` to emit the structured front matter,
   accepting a name string during transition; cover its contract in a test.
4. Implement the build-based harness in `tests/author-output.test.js`,
   including baseline assertions that the existing posts' author markup on
   the page and in the feed is byte-identical to the pre-change output;
   extend `tests/archive-output.test.js` to assert archive stability.
5. Add the README author-front-matter note (`authors` supported; legacy
   transitional).
6. Run `npm test` and `npm run build`; record evidence.

### Implementation decisions and open questions

- Gated: main Q3 (entry shape) and Q4 (display separator) must be answered
  before this subtask starts; they decide the persisted schema and rendered
  output.
- Normalization lives in one shared config filter, not duplicated Nunjucks
  logic.
- Harness uses real builds over temp copies with injected fixtures — realistic
  public path, no test-only template shortcuts.
- Open: main Q1 (archive author display) — this subtask must not add any
  archive display; it only preserves archive behavior.

### Documentation

- README note only, describing current behavior (`authors` supported, legacy
  transitional). No new documentation files.

### Task checklist

- [ ] Normalization filter added.
- [ ] Post layout and feed render all authors via the filter.
- [ ] `frontMatter` emits `authors`; string input still accepted.
- [ ] Generated-output tests: single, multiple, legacy-only, mixed; archive
      stability assertions.
- [ ] README note added.
- [ ] `npm test` and `npm run build` exit cleanly.

### Requirement verification

- New-model rendering (pages + feed): build-based assertions on generated HTML
  and feed files for single and multiple `authors` fixtures.
- Legacy acceptance: legacy-only and mixed fixtures assert legacy strings
  still render in page and feed output with unchanged markup (baseline
  assertions from step 4 must still pass after steps 1–3).
- Missing authors: fixture post with no author data renders no author markup
  and no feed author element.
- Archive/other-page stability: archive test asserts the archive still lists
  all posts; full build output reviewed for index/tags/sitemap.
- Generator contract: test asserting emitted front matter for string and list
  inputs.
- Each requirement's decisive evidence is the real-build output check; the run
  counts only if the suite collects and exits cleanly.

### Additional implementation verification

- Assert the feed emits one author element per author (not one per post) for
  multi-author fixtures.
- Assert an author name containing markup-special characters (e.g. `&`)
  renders escaped in page and feed output, so the new template loops keep
  Nunjucks autoescaping.
