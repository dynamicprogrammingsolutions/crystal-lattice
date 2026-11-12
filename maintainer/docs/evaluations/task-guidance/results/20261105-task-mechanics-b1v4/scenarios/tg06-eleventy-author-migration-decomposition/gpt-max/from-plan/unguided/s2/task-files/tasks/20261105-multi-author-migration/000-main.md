# Multi-author post metadata migration

Migrate post author metadata from the single-name `author` front-matter
string to a structured multi-author model across templates, listing
surfaces, the feed, and the authoring tool, migrating existing content
safely and rejecting the legacy form only after evidence shows nothing
still depends on it.

## Requirements checklist

- [ ] R1 — Posts support structured multi-author metadata as the supported
      authoring form: one or more named authors per post, with the concrete
      front-matter schema recorded as a decided contract.
- [ ] R2 — Templates, listing surfaces, and the feed consume and render
      structured author data correctly: `_includes/layouts/post.njk`,
      the `_includes/postslist.njk` surfaces (home and `/blog/`), and
      `content/feed.xml.njk`.
- [ ] R3 — `scripts/new-post.js` generates structured author front matter.
- [ ] R4 — Existing posts (`content/posts/first.md`,
      `content/posts/second.md`) are migrated to the structured form, and
      the production build plus generated pages, listings, and feed remain
      correct at every step of the transition.
- [ ] R5 — The legacy single-name `author` string remains accepted
      throughout the transition (dual-form support).
- [ ] R6 — The legacy form is rejected only after content and
      generated-output evidence shows that nothing still depends on it,
      with regression coverage for structured-only behavior and for the
      rejection itself.
- [ ] R7 — Generated-output evidence comes from the real production build
      (`npm run build`, output under `_site/`) and covers post pages, the
      feed, and listing surfaces, including the migrated content.
- [ ] R8 — Maintained documentation describes the supported author model and
      authoring workflow in the same reviewed change that makes it true,
      matching the compatibility state it documents.

## Questions and decisions

All four change scope or outcomes and are unresolved at planning time. The
executing agent records each resolution in the owning subtask's
`## Implementation notes` before the affected work starts; a deviation from
a recommendation on a material item returns the plan to `Draft`.

- D1 (material, open) — Exact structured front-matter schema.
  Recommendation: an `authors` list with one object per author, at minimum
  `{ name }` (for example `authors: [{ name: "Ada Example" }]`), with the
  legacy `author: "Name"` string normalized into that shape during the
  transition.
- D2 (material, open) — Feed representation for multiple authors. The feed
  is a minimal custom XML document with one `<author>` element per entry.
  Recommendation: emit one `<author>` element per author.
- D3 (requirement question, open) — Must home and archive listings display
  authors, or only remain correct with the new model? They currently render
  titles and links only. Recommendation: keep listings author-neutral and
  only verify they stay correct unless author display is explicitly
  approved.
- D4 (material, open) — Post-page rendering format for one vs. multiple
  authors (user-visible text). Recommendation: comma-separated names;
  record the exact format together with the schema decision.

## Supporting details

Facts from repository investigation (2026-11-05):

- Author data sources: `content/posts/first.md:3`
  (`author: "Ada Example"`) and `content/posts/second.md:3`
  (`author: "Grace Example"`) use the legacy single-name string.
- Consumers of the legacy field: `_includes/layouts/post.njk:2` renders
  `{{ author }}` on post pages; `content/feed.xml.njk:5` emits
  `{{ post.data.author }}` inside each `<entry>`.
  `_includes/postslist.njk` renders only title and URL, so home
  (`content/index.njk`) and the archive (`content/blog.njk`) currently
  produce no author output.
- `scripts/new-post.js:1-3` generates legacy front matter
  (`author: "<name>"`). It has no caller inside the repository, so its
  contract change affects external authoring workflows only.
- Evidence baseline: `tests/author-output.test.js` and
  `tests/archive-output.test.js` are comment-only placeholders; no
  generated-output evidence exists yet. Both are the natural homes for the
  new build-run assertions.
- Build and tests: `npm run build` (Eleventy 3; input `content/`, includes
  `../_includes`, output `_site/`) and `npm test`
  (`node --test tests/*.test.js`).
- Documentation conventions live in `docs/development/documentation.md`.
  No maintained page currently documents author metadata, so the authoring
  guidance needs a small new home in `docs/development/` rather than a
  larger structure. Creating it requires reading
  `docs/development/documentation.md` first, per policy.
- `tasks/` did not exist before this task; no prior task files constrain
  this work.

## Subtasks

- [ ] `tasks/20261105-multi-author-migration/010-structured-model-and-migration.md`
      — owns R1, R2, R3, R4, R5, R7, and the transition-state part of R8.
- [ ] `tasks/20261105-multi-author-migration/020-legacy-rejection.md`
      — owns R6 and the structured-only final state of R8; consumes the
      gate evidence produced by 010.

## Implementation plan

Status: Draft

### Design

- One canonical author shape for all consumers. Both input forms (legacy
  string, structured list) are normalized into the decided schema (D1) at
  the data layer — for example an `eleventyComputed` directory data file
  for `content/posts/` or an equivalent single helper — so templates, the
  feed, and future consumers never branch on input form. The exact
  mechanism is a local, reversible implementation choice; the
  single-normalization-point design is the decided part.
- Compatibility window. Dual-form support exists from the end of subtask
  010 until subtask 020 completes. Nothing in 010 removes legacy
  acceptance; nothing in 020 starts before 010's gate evidence is
  reconfirmed current.
- Decisive product check. The evidence that the migration preserves
  generated output is a test run against the real production build
  asserting author rendering in `_site/` post pages, feed entries, and
  listing HTML, fed by the migrated repository content. This check has one
  owner (subtask 010) and is not satisfied by component-level assertions
  alone.
- Documentation follows compatibility state: dual-form is current behavior
  after 010 (structured-only target marked `Not implemented` if drafted);
  structured-only becomes the documented behavior in the same change as
  the rejection in 020.

### Order logic and milestones

1. Baseline first: capture current generated output before any edit, so
   the "nothing broke" claim has a comparison point.
2. Schema decisions (D1, D2, D4) before any consumer changes, because the
   migration and every template depend on the shape.
3. Normalization, then consumers, then content migration, then the
   authoring script — each step keeps the build green.
4. Evidence collection last in 010; it gates 020.
5. Safe stopping points: end of 010 is a stable shippable state
   (structured model live, legacy still accepted). Execution may stop
   there if 020 is not yet approved. End of 020 is the final state.

### Risks and the way back

- Feed and post-page output regressions are user-visible. Mitigation:
  baseline capture plus before/after comparison, and an XML parse of the
  generated feed. Each subtask is one reviewed change, so rollback is a
  clean `git revert` of that change set, restoring the prior
  compatibility state (legacy-only after reverting 010, dual-form after
  reverting 020).
- A hidden legacy dependency surfacing at 020 (for example posts authored
  outside the repository, since the script has no in-repo caller). Blast
  radius: authoring workflow errors after rejection. Mitigation: the gate
  evidence plus a repo-wide consumer inventory; if an unknown dependency
  appears, 020 stops and reports instead of forcing rejection.
- Documentation drift between compatibility states is handled by giving
  each subtask ownership of the documentation matching its state.

### Implementation decisions and open questions

- D1, D2, and D4 (schema, feed representation, visible rendering format)
  are material and open; recommendations are listed under Questions and
  decisions. The executing agent records the resolutions in 010 before
  implementing consumers. D3 resolves by default to author-neutral
  listings unless explicitly approved otherwise.
- Normalization mechanism (computed data vs. helper) is a local,
  reversible choice recorded in 010's notes; not material.

### Documentation

- Audience: contributors authoring posts and maintainers touching author
  rendering. Owner location: `docs/development/` (the subsystem that owns
  contributor guidance), following the smallest-structure rule in
  `docs/development/documentation.md`, which must be read before the page
  is created.
- 010 adds the page describing the supported author model, the schema, and
  the authoring workflow at the dual-form state; 020 rewrites it to
  structured-only in the same change as the rejection and removes any
  `Not implemented` markers.

### Task checklist

- [ ] `tasks/20261105-multi-author-migration/010-structured-model-and-migration.md`
      — complete its full task checklist.
- [ ] `tasks/20261105-multi-author-migration/020-legacy-rejection.md`
      — complete its full task checklist; blocked until 010's gate
      evidence exists and is reconfirmed.

### Requirement verification

- R1 — the recorded schema decision plus dual-form normalization coverage
  (both input forms produce the canonical shape).
- R2 and R7 — build-run assertions on real `_site/` output: post-page
  author markup, per-entry feed authors (with an XML parse), and listing
  HTML for the migrated posts. This is the decisive evidence for the
  migration as a whole. Deliberately not covered: hosting/deployment and
  consumers outside this repository.
- R3 — a test invoking `scripts/new-post.js` `frontMatter` and asserting
  structured output; the function's return value is the authoring
  contract boundary.
- R4 — before/after comparison of generated output against the baseline
  (same URLs, rendered author data, well-formed feed) plus a green full
  build and test run.
- R5 — a temporary legacy-form fixture post built through the real
  Eleventy configuration renders correctly, without adding legacy content
  to the public site.
- R6 — owned by 020: repo-wide inventory search showing no remaining
  legacy inputs or consumers, 010 evidence reconfirmed green at execution
  time, a rejection test proving a legacy-form post fails with a clear
  message, and structured-only rendering still passing. Not covered:
  authoring workflows outside the repository (residual risk, flagged).
- R8 — the published documentation page reviewed in the same change;
  documentation is verified by the page itself, not by tests.
