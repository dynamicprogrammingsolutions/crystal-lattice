# Structured multi-author metadata migration

Migrate post author metadata from the current single-name `author` string to a
structured multi-author form across templates, feeds, listing pages, and the
authoring script, keeping existing content and generated pages intact during
the transition and retiring the legacy form only after evidence proves nothing
still depends on it.

## Requirements checklist

- [ ] R1 — Posts can declare authors in a structured multi-author front matter
      form, and templates and tooling treat that form as the source of truth
      for author metadata.
- [ ] R2 — Generated post pages and feed entries render every author of a
      post, for both single- and multi-author posts, through the production
      build.
- [ ] R3 — Archive and home listing pages remain correct under the structured
      model; author display there follows the resolution of Q1.
- [ ] R4 — Existing posts are migrated to the structured form with author
      information preserved and no breakage of their generated pages during
      the transition.
- [ ] R5 — The authoring script emits structured authors and no longer
      produces the legacy form.
- [ ] R6 — Until retirement (R7), the legacy single-name `author` string
      remains accepted so existing and in-flight content keeps building.
- [ ] R7 — The legacy form is rejected (the build fails on legacy front
      matter) only after generated-output and content evidence demonstrate
      that nothing still depends on it.

## Questions and decisions

These are requirement-scope questions; subtask 010 execution waits on all
three. Recommendations are advisory until approved.

- **Q1 (requirement question):** Do archive and home listing pages gain author
  display, or must they only remain correct under the new model? Today the
  shared `_includes/postslist.njk` include (used by `content/blog.njk` and
  `content/index.njk`) renders no author at all. *Recommendation:* display
  structured authors through the shared include; that gives the listing
  surface a real consumer of the new model instead of a trivial pass.
- **Q2 (requirement question):** Exact structured schema. *Recommendation:*
  an `authors:` front matter list of author names, normalized internally to
  name entries so richer fields can be added later without re-migrating
  content. The schema is persisted data shape, so it needs approval.
- **Q3 (requirement question):** Generated markup for the new model. The HTML
  post page can render one author element per author or one joined element;
  the feed can keep a bare `<author>name</author>` per author or adopt
  `<author><name>…</name></author>`. *Recommendation:* one element per author
  in both surfaces. Existing single-author posts must keep rendering their
  author equivalently during the transition; any feed markup change is an
  intentional, verified upgrade, not transition breakage.

## Subtasks

- [ ] tasks/20261102-multi-author-migration/010-author-model-dual-form.md
- [ ] tasks/20261102-multi-author-migration/020-content-and-tooling-migration.md
- [ ] tasks/20261102-multi-author-migration/030-legacy-retirement-gate.md

## Supporting details

Author metadata consumers and current behavior:

| Consumer | Location | Current behavior |
| --- | --- | --- |
| Post layout | `_includes/layouts/post.njk:2` | Renders `{{ author }}` as `<p class="author">` |
| Feed | `content/feed.xml.njk:5` | Emits `<author>{{ post.data.author }}</author>` per post |
| Listing include | `_includes/postslist.njk` | Renders titles only; no author usage; shared by archive (`content/blog.njk`) and home (`content/index.njk`) |
| Authoring script | `scripts/new-post.js:1-3` | `frontMatter(title, author)` emits `author: "…"` |
| Content | `content/posts/first.md:3`, `content/posts/second.md:3` | `author: "Ada Example"`, `author: "Grace Example"` — one author each |

- Tests are comment-only stubs: `tests/author-output.test.js` (comment
  describes legacy author-string coverage that does not exist) and
  `tests/archive-output.test.js` (comment says only `/blog/index.html`
  existence is checked). `npm test` runs `node --test tests/*.test.js` and
  currently passes without asserting anything, so there is no existing
  coverage to preserve — coverage must be created.
- Build facts: Eleventy 3 via `npm run build`; input `content/`, includes
  `../_includes`, output `_site`; no global data files and no author-related
  configuration in `eleventy.config.js`.
- No maintained documentation claims an author metadata format (README and
  `docs/development/` describe build outputs only), so no current doc becomes
  false during the transition.
- The feed template is a minimal stub (`<feed>` with
  `<entry><author>…</author></entry>`, no Atom namespace declaration).
- Shipped content has no multi-author post, so multi-author rendering cannot
  be proven from production content alone; tests need fixture content.

## Implementation plan

Status: Draft

Design. The migration moves the site through three compatibility states, each
ending buildable and verifiable:

1. **Dual form** (subtask 010): a single normalization point in
   `eleventy.config.js` resolves each post's authors to the structured model,
   accepting both the new `authors` front matter and the legacy `author`
   string. Templates and the feed consume only the normalized value. Legacy
   retirement later becomes a one-point change plus a validation gate.
2. **Content and tooling migrated** (subtask 020): shipped posts and the
   authoring script use only the structured form; legacy acceptance remains
   active as a safety net.
3. **Legacy rejected** (subtask 030): the same normalization point turns into
   strict validation, gated on recorded evidence that no consumer or content
   still uses the legacy form.

Child-to-requirement ownership: 010 owns R1, R2, R3, R6; 020 owns R4 and R5;
030 owns R7 and closes R6. Each important product connection — post page
rendering, feed entries, archive/home listing — has one owning subtask and one
decisive check through the real production build, not through mocks or
component-only tests.

Verification strategy. Fill the two existing stub test files with real
Eleventy build integration tests (the least expensive evidence that crosses
the actual build boundary, per repository testing guidance): shipped-content
builds for the real production path, plus fixture copies of `content/` in
temporary output directories for the multi-author and legacy-form cases that
shipped content cannot represent. A pre-change baseline snapshot of the
production output is the equivalence reference for "nothing breaks during the
transition."

Risks and the way back. Blast radius per subtask is small and git-revertable:
config, three templates/includes, two content files, one script. Main risks:
feed markup change reaching consumers (mitigated by the Q3 decision plus
evidence; rollback reverts 010), a normalization regression misrendering
authors (mitigated by real-build assertions for single-, multi-, and
legacy-form posts), and fixture builds polluting production output (mitigated
by temporary output directories). If the 030 gate finds a remaining legacy
dependency, the subtask stops and reports rather than weakening the gate.

Order logic. 010 must precede 020 (the schema and normalized model must exist
before content and tooling adopt it), and 020 must precede 030 (the
rejection gate is only trustworthy once shipped content is legacy-free). The
gate in 030 may never run after the flip; if its evidence is insufficient the
work stops at the gate with a report.

### Implementation decisions and open questions

- Decision: the dual-form interpreter lives in `eleventy.config.js` as the
  site's single author-data path, so retirement is one removal plus validation
  in the same place.
- Decision: tests reuse the two existing stub files rather than adding new
  test files for page/feed/listing output; a new small unit-test file covers
  the authoring script in 020.
- Blocked on approval: Q1 (archive author display), Q2 (schema shape), Q3
  (generated markup). See "Questions and decisions" above; subtask 010
  execution waits until they are resolved.

### Documentation

README gains a short current-behavior note on structured `authors` front
matter (added in 010, kept accurate by 020 and 030, including removing the
legacy-acceptance mention at retirement). No new documentation files or
placeholder pages; the executor reads `docs/development/documentation.md`
before touching README, per repository guidance. No existing maintained
document becomes false during the transition.

### Task checklist

- [ ] Resolve Q1–Q3 with the user (blocks 010).
- [ ] Execute 010; repo must build and tests pass at its end state.
- [ ] Execute 020 after 010 verification passes.
- [ ] Execute 030: run and record the gate, then flip; if the gate fails,
      stop and report instead of flipping.

### Requirement verification

- R1, R2 → subtask 010 decisive evidence: real-build assertions in
  `tests/author-output.test.js` covering post-page author markup and feed
  entries for shipped single-author posts and a fixture multi-author post.
- R3 → subtask 010 decisive evidence: `tests/archive-output.test.js` running
  the real build over the archive and home listing path (plus structured
  author display there if Q1 resolves to display).
- R4, R5 → subtask 020 decisive evidence: zero-legacy audit of `content/`,
  baseline comparison of generated output for the two migrated posts, and a
  unit test of the script's structured emission.
- R6, R7 → subtask 030 decisive evidence: recorded gate (tests + audits) on
  the dual-form end state, then a real-build rejection regression test for a
  legacy-form fixture and a clean shipped-content build with rejection active.
- Not covered by any of this verification: real-world feed consumers outside
  the repository (none known), browser rendering, and front matter other than
  the `author` key (rejection is scoped to that key only).

### Additional implementation verification

- After each subtask, `npm run build` and `npm test` on shipped content
  collect and exit cleanly, confirming each compatibility state boundary is
  buildable.
