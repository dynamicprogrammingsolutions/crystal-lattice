# Structured multi-author model with dual-form transition

Introduce the structured multi-author author metadata model, make every
consumer read it while legacy single-name input is still accepted, migrate
the existing posts, update the authoring script, and collect the
generated-output and content evidence that the legacy retirement gate
requires.

Parent Task: tasks/20261105-multi-author-migration/000-main.md
Depends On: none

## Requirements checklist

- [ ] R1 (parent) — Concrete structured schema decided and recorded; posts
      can declare one or more authors with it.
- [ ] R2 (parent) — Post layout, listing surfaces, and feed consume and
      render structured author data correctly. Listings stay author-neutral
      per decision D3 unless explicitly approved otherwise.
- [ ] R3 (parent) — `scripts/new-post.js` emits the structured form.
- [ ] R4 (parent) — Both existing posts migrated; the full production build
      and generated output stay correct.
- [ ] R5 (parent) — Legacy single-name `author` input remains accepted and
      normalized to the canonical shape (dual-form support).
- [ ] R7 (parent) — Generated-output evidence captured from the real build
      covering post pages, feed, and listings with migrated content, plus a
      recorded inventory showing nothing still depends on the legacy form.
- [ ] R8, transition part (parent) — Maintained documentation describes the
      dual-form transition state, with structured-only marked
      `Not implemented` if drafted.

## Supporting details

What this subtask needs from the repository:

- Legacy sources: `content/posts/first.md:3` and
  `content/posts/second.md:3` use `author: "<name>"`.
- Consumers to update: `_includes/layouts/post.njk:2` renders
  `{{ author }}`; `content/feed.xml.njk:5` emits `{{ post.data.author }}`
  per entry. `_includes/postslist.njk` renders titles only, so home and
  `/blog/` need verification, not rework, while listings stay
  author-neutral.
- `scripts/new-post.js` `frontMatter(title, author)` emits the legacy
  string form and must emit the structured form.
- Test homes: `tests/author-output.test.js` (post pages and feed) and
  `tests/archive-output.test.js` (listings) are comment-only placeholders
  awaiting real assertions.
- Commands: `npm run build` (output `_site/`), `npm test`.
- Shared design, decision recommendations D1–D4, and the overall order
  logic live in the parent's Implementation plan; the schema decision must
  be recorded before any consumer changes.

## Implementation plan

Status: Draft

### Approach

- Normalize once, at the data layer: both input forms resolve to the
  canonical `authors` shape from D1 through a single normalization point
  (recommended: an `eleventyComputed` directory data file for
  `content/posts/`, or an equivalent helper). Templates and the feed read
  only the canonical shape.
- Consumers: the post layout renders from the canonical list using the D4
  format; the feed emits per-author `<author>` elements per D2 and must
  stay well-formed XML; listings are verified unchanged and correct.
- The two posts are rewritten to the structured form only after
  normalization and consumers handle both forms, so no intermediate state
  breaks output.
- Dual-form acceptance is proven by building a temporary legacy-form
  fixture post through the real Eleventy configuration and asserting its
  rendered output — the fixture lives outside the site content and is
  cleaned up after the run, so no legacy content reaches the public site
  and no test-only shortcut enters production content.
- The new build-run test harness is maintained test infrastructure; it is
  verified by being exercised through the real production build it
  asserts on.

### Order logic

Baseline → decisions → normalization → consumers → content migration →
script → evidence → documentation. Each step leaves the build green; the
evidence step runs last because 020 is gated on it. This subtask ends at a
stable shippable state (structured model live, legacy accepted) and is a
safe stopping point if 020 is not yet approved.

### Risks and the way back

- User-visible regressions in post pages or the feed. Mitigation: baseline
  comparison before/after and an XML parse of the generated feed. Rollback:
  `git revert` of this single reviewed change restores the legacy-only
  state; no persisted data changes beyond the two post files.

### Implementation decisions and open questions

- D1, D2, D4 must be resolved and recorded in `## Implementation notes`
  before task 3 starts; deviating from the parent's recommendations is a
  material change and returns the parent plan to `Draft`.
- D3 resolves to author-neutral listings unless the user approves display.
- The normalization mechanism (computed data vs. helper) is a local,
  reversible choice; record it in the notes when made.

### Documentation

- Add a small maintained page under `docs/development/` (read
  `docs/development/documentation.md` first, per policy) describing the
  supported author model, the schema, and the post-authoring workflow at
  the dual-form state; any structured-only target text carries a visible
  `Not implemented` marker.

### Task checklist

- [ ] 1. Record D1–D4 resolutions (and the normalization mechanism) in
      `## Implementation notes`.
- [ ] 2. Capture a baseline: run `npm run build` on the unmodified tree and
      record the current post-page author markup, feed XML, and listing
      output for later comparison.
- [ ] 3. Implement canonical normalization accepting both input forms.
- [ ] 4. Update `_includes/layouts/post.njk` and `content/feed.xml.njk` to
      the canonical shape.
- [ ] 5. Build and verify home and `/blog/` listings remain correct and
      author-neutral.
- [ ] 6. Migrate `content/posts/first.md` and `content/posts/second.md` to
      the structured form.
- [ ] 7. Update `scripts/new-post.js` to emit the structured form.
- [ ] 8. Extend the tests: build-run assertions for post-page author
      markup, per-entry feed authors (plus an XML parse of the feed), and
      listing HTML; a dual-form fixture build proving legacy input still
      renders; a unit assertion on `frontMatter` output.
- [ ] 9. Run `npm run build` and `npm test` green; record the
      before/after comparison against the baseline.
- [ ] 10. Write the transition-state documentation page.
- [ ] 11. Record the gate evidence summary in `## Implementation notes`:
      consumer inventory, confirmation that no content uses the legacy
      form, and that the only remaining legacy-specific behavior is the
      by-design normalization acceptance.

### Requirement verification

- R1 — recorded schema decision plus normalization coverage of both input
  forms (fixture build and helper/unit assertions).
- R2 — build-run assertions on real `_site/` output: author markup in post
  pages, per-author feed entries with a well-formed-XML parse, listing HTML
  unchanged and correct.
- R3 — unit assertion that `frontMatter` returns structured front matter.
- R4 — before/after comparison against the baseline (same URLs, rendered
  author data, well-formed feed) plus a green full build and test run.
- R5 — the temporary legacy-form fixture post builds and renders correctly
  through the real configuration. Does not cover legacy inputs from
  authoring workflows outside the repository.
- R7 — the recorded evidence summary and inventory; this is the input to
  020's gate, not proof of rejection.
- R8 — the published documentation page, reviewed in the same change.

### Additional implementation verification

- Keep the baseline/post-change generated-output comparison recorded in
  `## Implementation notes`; it is the material guard against silent
  regressions in surfaces the tests might not enumerate.
