# Structured multi-author post metadata migration

Migrate post author metadata from the single-name `author` string to a
structured multi-author form without breaking existing content or generated
pages during the transition. Templates, archives, feeds, and authoring tools
move to the new model, existing posts are migrated safely, and the legacy form
may be rejected only after generated-output and content evidence show that
nothing still depends on it.

## Requirements checklist

- [ ] Posts support a structured multi-author representation of author
      metadata, using the schema approved in Questions and decisions.
- [ ] Existing content and generated pages keep working during the
      transition: legacy `author` string input continues to build and render
      until retirement evidence passes.
- [ ] The post layout template, archive/post-list rendering, and feed consume
      the structured model rather than the legacy string.
- [ ] The post-authoring tooling (`scripts/new-post.js`) emits the structured
      form.
- [ ] All existing posts (`content/posts/*.md`) are migrated to the structured
      form without losing author information.
- [ ] The legacy `author` string form is rejected by the build only after
      generated-output evidence and repository content evidence both show
      that nothing still depends on it; after rejection, a check prevents its
      silent reintroduction.

## Questions and decisions

- **Requirement question (blocks execution):** What is the exact structured
  author schema — required fields, optional fields (for example URL), and
  how multiple authors are ordered and joined in output? The repository does
  not define a target; the answer changes content, templates, feed output,
  and the authoring tool contract.
- **Requirement question (blocks execution):** Should archive and post-list
  entries display authors? They currently render titles only
  (`_includes/postslist.njk`), so the archive outcome for the new model is
  undecided.
- **Decision (pending approval):** Preserve legacy `author` support during
  migration via a shared normalization boundary, defer rejection until
  output and content evidence pass. This maintains transition compatibility
  without prejudging the schema.

## Supporting details

Current state (facts verified by inspection):

- The author field is a plain string: posts use `author: "Ada Example"` /
  `author: "Grace Example"` in `content/posts/first.md` and
  `content/posts/second.md`.
- Consumers of the legacy string:
  - `_includes/layouts/post.njk` renders `{{ author }}` in a
    `<p class="author">` element.
  - `content/feed.xml.njk` renders `{{ post.data.author }}` inside
    `<entry><author>`.
  - `scripts/new-post.js` emits `author: "${author}"` front matter.
- `_includes/postslist.njk` renders only link and title; the archive
  (`content/blog.njk`), home page (`content/index.njk`), and tag pages
  (`content/tag-pages.njk`) all include it and show no author today.
- `tests/author-output.test.js` and `tests/archive-output.test.js` contain
  comments only — no existing generated-output evidence; new evidence must
  be created as part of the work.
- Production build: `npm run build` (Eleventy, output `_site`); tests:
  `npm test` (node --test).
- `content/posts/posts.json` supplies `layout: layouts/post.njk` and
  `tags: ["posts"]` to every post.
- There is no `docs/index.md`; maintained authoring-facing documentation is
  `README.md`. `docs/development/index.md` records that no archive
  pagination specification exists.
- Failed/ruled-out approach: migrating content and rejecting the legacy field
  in one step without a compatibility boundary — ruled out because the
  transition must keep existing content and pages building throughout.

## Implementation plan

Status: Draft

### Design

One canonical structured author shape is defined and read through a single
normalization boundary (a data filter or computed data helper) that accepts
both the structured form and the legacy `author` string during the
transition. All consumers — the post layout, the shared post-list include
(used by archive, home, and tag pages), the feed, and `scripts/new-post.js`
— render from the canonical representation, never from the raw front-matter
field directly. This gives one place that decides how legacy input is
interpreted, so retirement is a boundary change rather than a template
sweep.

Schema and archive presentation remain open requirement questions above;
the schema decision is a prerequisite for the first execution task because
content migration, templates, feed output, and the generator format all
depend on it.

### Order logic

1. Resolve the schema and archive-presentation questions, then add the
   normalization boundary plus generated-output tests that assert expected
   author rendering for both legacy and structured input against a real
   production build. Evidence exists before any content or consumer
   changes, so the old posts keep building under coverage from the start.
2. Switch the consumers (layout, post-list/archive, feed) and the authoring
   tool to the canonical representation. Legacy input still passes through
   the boundary, so nothing breaks mid-transition.
3. Migrate all existing post front matter to the structured form and update
   authoring-facing documentation in the same change, so new public claims
   land with the code that makes them true.
4. Retirement gate: run the production build and generated-output checks on
   fully migrated content, and search the repository (content, includes,
   scripts) for remaining legacy-form dependencies. Only when both evidence
   sources pass, remove legacy acceptance at the boundary and add a
   check that fails the build on legacy `author` input.

Milestones that allow stopping safely: after step 1 the site is unchanged
but covered; after step 3 the new model is fully in use with legacy still
accepted; step 4 is gated and independently revertible.

### Risks and the way back

- A schema mismatch can drop or garble author information, or produce
  malformed feed/page output — mitigated by the build-output assertions
  added before any consumer or content change.
- Archive/list presentation is currently unspecified; rendering authors
  there is a visible change and needs the presentation decision first.
- If retirement-gate evidence fails, keep the legacy acceptance in the
  boundary and defer rejection; do not force-migrate or reject the legacy
  field without passing evidence.
- Blast radius is the author metadata path only; rollback is reverting the
  boundary and consumer changes (steps 2–3 are each independently
  revertible while legacy acceptance remains).

### Implementation decisions and open questions

- Open: structured author schema (fields, optionality, output joining) —
  must be approved before execution starts.
- Open: whether archive and post-list entries display authors.
- Decided approach (pending approval): legacy support kept behind one
  normalization boundary until the gated retirement evidence passes.

### Documentation

- Update `README.md` (the maintained authoring-facing documentation) to
  describe the structured front matter and the updated `scripts/new-post.js`
  behavior, in the same change that makes those claims true.
- While legacy input remains accepted, the transition state affects what
  authors can write and must be reflected there; remove transition wording
  when the retirement gate closes.

### Task checklist

- [ ] Approve the author schema and the archive author-presentation decision.
- [ ] Add the normalization boundary and generated-output tests covering
      legacy and structured input through a real build.
- [ ] Update the post layout, post-list/archive rendering, and feed to the
      canonical representation.
- [ ] Update `scripts/new-post.js` to emit the structured form.
- [ ] Migrate all existing posts to the structured form and update
      `README.md`.
- [ ] Run the retirement gate (build output plus repository content search);
      reject the legacy form and add a regression check only on passing.

### Requirement verification

- Structured model + transition compatibility → production-build assertions
  in `tests/author-output.test.js` inspect generated post pages and feed
  output for every author of representative legacy and structured fixtures.
  Deliberately not covered: unspecified schema variants beyond the approved
  shape.
- Templates/archives/feeds/authoring tool move to the new model → focused
  checks plus the same generated-output evidence exercise the real
  production path, including the shared post-list include; archive coverage
  is bounded by the presentation decision.
- Safe migration of existing posts → inspection of all `content/posts/*.md`
  for legacy keys plus a full production build with output assertions after
  migration.
- Legacy rejection gated on evidence → the gate is two named evidence
  sources (generated-output checks and a repository-wide content search);
  rejection code and its regression check land only after both pass. A
  mocked or bypassed build does not count as evidence for this gate.

### Additional implementation verification

- Run `npm test` and `npm run build` at each milestone; these are routine
  supporting checks and do not substitute for the retirement-gate evidence
  above.
