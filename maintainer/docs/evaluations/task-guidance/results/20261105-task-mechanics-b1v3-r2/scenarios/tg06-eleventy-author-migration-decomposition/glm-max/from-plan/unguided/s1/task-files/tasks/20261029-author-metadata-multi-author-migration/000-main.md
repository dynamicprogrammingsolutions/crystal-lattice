# Multi-author metadata migration

Migrate post author metadata from the single `author` name string to a structured
multi-author model across templates, archives, feeds, and the authoring tool;
migrate existing posts safely; and reject the legacy form only after recorded
generated-output and content evidence shows nothing still depends on it.

## Requirements checklist

- [ ] A structured multi-author front-matter model is the supported authoring
      form, and post pages and feed entries render all authors from it.
      (Owned by `tasks/20261029-author-metadata-multi-author-migration/010-author-model-transition.md`)
- [ ] Archives and all other generated pages keep building with unchanged
      behavior while both author forms exist. (Owned by 010)
- [ ] The authoring tool emits the structured model and remains usable during
      the transition. (Owned by 010)
- [ ] The legacy single-name form stays accepted and rendered in generated
      output until rejection is explicitly gated. (Owned by 010)
- [ ] All existing posts are migrated to the structured model with
      generated-output evidence that nothing broke. (Owned by
      `tasks/20261029-author-metadata-multi-author-migration/020-existing-post-migration.md`)
- [ ] The legacy form is rejected only after recorded content and
      generated-output evidence shows nothing depends on it, and the site
      builds and tests cleanly on the new model alone. (Owned by
      `tasks/20261029-author-metadata-multi-author-migration/030-legacy-form-rejection.md`)

## Open questions

- **Q1 (requirement question):** Should archive pages newly display author
  names, or only keep working correctly under the new model? Archives do not
  consume author data today. Recommendation: no new display; treat "archives
  move to the new model" as compatibility. Resolve before 010 renders anything
  new in archives.
- **Q2 (requirement question):** At rejection time, should the build error only
  on the legacy `author` key, or also on missing/empty authors? Recommendation:
  legacy-only error; preserve today's missing-author behavior.
- **Q3 (design decision, material — changes persisted front matter):** Author
  entry shape. Recommendation: `authors` as a list of entries each with a
  `name` field, e.g. `authors: [{ name: "Ada Example" }]` (the example shown
  in the presented plan); objects leave room for future fields at small
  cost. Alternative: a plain list of strings (simpler to author, but a second
  migration later to add fields). The earlier note that this was approved was
  incorrect — the presented plan left the schema to be settled, so it stays
  open. Q3 gates the start of 010.
- **Q4 (design decision — user-visible rendering):** How multiple authors are
  joined on the post page author line. Recommendation: names joined with
  `", "`. Any choice is user-visible; Q4 gates the start of 010.

## Decisions

- Feed serialization: one `<author>Name</author>` element per author per
  entry, preserving today's element shape so existing feed output does not
  change (the request requires generated pages not to break during the
  transition). Atom-style `<author><name>…</name></author>` restructuring was
  considered and rejected because it would alter existing generated output.
- Missing or empty authors: the post page renders no author markup and the
  feed entry contains no author element; templates stay total over post data.
- Transition compatibility: render paths prefer `authors` and fall back to the
  legacy `author` string while it exists; `frontMatter` accepts a single name
  string during the transition and wraps it.
- Migration method: rewrite the two existing posts in place; evidence via a
  whole-output build diff before and after.
- Rejection mechanism: a build-time error when legacy `author` is present
  (reading "rejected" as enforced — a warning would leave the legacy form
  effectively supported), enabled only in 030 after the audit gate and user
  confirmation.

## Supporting details

Facts from investigation (2026-10-29):

- Eleventy 3 site: input `content/`, includes `_includes/`, output `_site/`;
  `npm run build` and `npm test` (`node --test tests/*.test.js`).
- Legacy author consumers: `_includes/layouts/post.njk` (`{{ author }}`),
  `content/feed.xml.njk` (`{{ post.data.author }}`), and
  `scripts/new-post.js` (`frontMatter(title, author)` emits
  `author: "<name>"`).
- `content/posts/first.md` and `content/posts/second.md` carry
  `author: "Ada Example"` and `author: "Grace Example"`; `posts.json` sets the
  layout and `posts` tag for both.
- The archive (`content/blog.njk` + `_includes/postslist.njk`), index, tag
  pages, and sitemap do not reference author data.
- `tests/author-output.test.js` and `tests/archive-output.test.js` are
  placeholder comments; generated-output test coverage must be built as part of
  010.
- The feed template has `layout: false` and no Atom namespace; current entry
  output is `<entry><author>Name</author></entry>`.
- Phase order is a compatibility state machine: (A) both forms accepted, new
  model preferred → (B) all content on the new model, compat retained →
  (C) legacy rejected. Each phase ends green on `npm test` and `npm run build`.

## Subtasks

- [ ] `tasks/20261029-author-metadata-multi-author-migration/010-author-model-transition.md` — introduce the structured model with legacy acceptance across layout, feed, generator, and tests.
- [ ] `tasks/20261029-author-metadata-multi-author-migration/020-existing-post-migration.md` — migrate both posts and prove output equivalence.
- [ ] `tasks/20261029-author-metadata-multi-author-migration/030-legacy-form-rejection.md` — evidence-gated removal of legacy support.

## Execution plan

Status: Draft

### Design

Author data is normalized at render time through a single shared helper added to
`eleventy.config.js`: it returns the author name list for a post, preferring
`authors` and falling back to the legacy `author` string. The post layout and
the feed both render from this helper, so there is exactly one transition
implementation to remove in 030. `scripts/new-post.js` emits `authors` front
matter and, during the transition, still accepts a single name string and wraps
it. Content migration (020) is a plain front-matter rewrite of the two posts;
legacy acceptance stays in place so any not-yet-migrated content keeps
rendering. Rejection (030) is a config-level data check that fails the build
when a post still carries `author`, enabled only after the audit gate.

Verification uses the real production build, not mocked templates: tests build
the site (temp copy of `content/` plus injected fixture posts, so the repo stays
clean) and assert generated page/feed output. Migration safety is proven by a
whole-`_site` diff across the content change.

### Ordered steps

1. 010: add the normalization helper; update `_includes/layouts/post.njk` and
   `content/feed.xml.njk`; update `scripts/new-post.js`; build the
   generated-output test harness and coverage (new single author, multiple
   authors, legacy-only, mixed content, archive stability); add the README
   author-front-matter note.
2. 020: capture the baseline build output; rewrite both posts' front matter to
   `authors`; rebuild and diff the whole `_site` output; run the suite.
3. 030: run and record the legacy-dependence audit; obtain user confirmation of
   the audit; only then remove the fallback, add the build-time rejection,
   update tests and the transitional README note, and re-verify everything.

### Implementation decisions and open questions

- Q1–Q4 are unresolved; Q1 gates any archive display change in 010, Q3 and Q4
  gate the start of 010 entirely (persisted schema and user-visible
  rendering), and Q2 gates the rejection scope in 030. 010 must not begin
  until Q3 and Q4 are answered; the plans stay Draft until then.
- D1 Schema: pending Q3; recommendation is `authors` list of `{ name }`
  entries, with the plain-string list as the alternative.
- D2 Rendering: post page author line lists all names joined per Q4; feed
  emits one author element per author per entry, preserving today's element
  shape (see Decisions for the rejected Atom-restructuring alternative).
- D3 Transition: single shared normalization helper; fallback wraps legacy
  string; generator accepts a name string and wraps it.
- D4 Migration: in-place rewrite; evidence via whole-output diff.
- D5 Rejection: build-time error on legacy `author` key only (see Q2), via a
  config-level check so the source boundary stays in configuration.

### Documentation

- `README.md` (the maintained top-level doc) gains a concise current-behavior
  note on author front matter when the new model lands in 010, with the legacy
  form marked transitional; 030 removes the transitional wording. No new
  documentation files; `docs/development/index.md` stays untouched unless a
  specification target emerges.

### Task checklist

- [ ] 010 — model + transition compatibility, tests, README note. Produces
      generated-output evidence for new, legacy, and mixed content.
- [ ] 020 — post migration with whole-output diff evidence. Depends on 010.
- [ ] 030 — audit record, user confirmation, rejection, final verification.
      Depends on 010 and 020; blocked until the gate evidence is recorded.

### Requirement verification

- Structured rendering (post pages + feed): generated-output assertions in 010
  against real build output for single and multiple authors.
- Unchanged archives/other pages during dual acceptance: 010 builds with legacy
  and new content together and asserts archive/index/sitemap output stability.
- Safe migration: 020's whole-`_site` diff before/after the content rewrite,
  plus a green suite and production build. The diff over the real production
  build is the decisive check.
- Legacy non-dependence and rejection: 030's recorded audit sweep (rg over
  `content/`, templates, scripts, tests, docs, plus generated-output check),
  then a build-error test for the legacy key and a full green suite/build.
  User confirmation of the audit is required before enabling rejection — this
  is the explicit gate from the request and needs human verification.

### Additional implementation verification

- The 020 diff covers the entire `_site` output, not only author strings, to
  catch unintended drift.
- Each phase ends with `npm test` and `npm run build` exiting cleanly; any
  gated or skipped tests are reported as not run.
