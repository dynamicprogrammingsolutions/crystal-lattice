# Structured multi-author migration for post author metadata

Migrate post author metadata from the current single-name `author` string to a
structured multi-author form across content, templates, archives, feeds, and
authoring tooling, without breaking existing content or generated pages during
the transition. The legacy form may be rejected only after generated-output
and content evidence show nothing still depends on it. The plan below is a
`Draft`: execution has not been approved.

## Requirements checklist

- [ ] Posts support a structured multi-author representation of author
      metadata, replacing the single-name string field (exact schema per
      Questions and decisions).
- [ ] Existing content and generated pages remain compatible throughout the
      transition.
- [ ] Templates, archives, feeds, and authoring tools consume the new model.
- [ ] Existing posts are migrated to the structured form without losing author
      information.
- [ ] The legacy form is rejected only after generated-output and content
      evidence establish that nothing still depends on it.

## Questions and decisions

### Open

- Requirement question — structured author schema: required fields and any
  optional metadata (for example a URL) are not defined anywhere in the
  repository. The answer changes the content format, generated output, and
  the authoring-tool contract, so it must be resolved with the user before
  execution.
- Material design decision — archive author display: post-list surfaces
  currently render title and link only, so displaying authors would be new
  user-visible behavior. Ask unless the user explicitly authorizes the
  choice.

### Decided

- Legacy `author` string input stays accepted while both forms may exist; both
  normalize at one shared boundary. Rejection is gated on generated-output and
  content evidence, matching the final requirement above.

## Supporting details

- Facts below were verified by direct inspection of this repository during
  planning.
- Current storage: `author` is a quoted string in per-post front matter
  (`content/posts/first.md` — "Ada Example"; `content/posts/second.md` —
  "Grace Example"). `content/posts/posts.json` applies `layouts/post.njk` and
  the `posts` tag to every post.
- Render surfaces: `_includes/layouts/post.njk` prints `{{ author }}`;
  `content/feed.xml.njk` prints `post.data.author` per feed entry;
  `_includes/postslist.njk` renders title and URL only and is shared by the
  archive (`content/blog.njk`), home page (`content/index.njk`), and tag
  pages (`content/tag-pages.njk`), so no list surface renders authors today.
- Authoring tool: `scripts/new-post.js` exports `frontMatter(title, author)`,
  which emits legacy `author: "<name>"` front matter; no other in-repo caller
  was found.
- Test state: `tests/author-output.test.js` and `tests/archive-output.test.js`
  contain only comments with no assertions, so the generated-output evidence
  required by the final requirement must be created, not extended.
- Build and tests: `npm run build` runs Eleventy 3 (`eleventy.config.js`:
  input `content`, includes `../_includes`, output `_site`); `npm test` runs
  `node --test tests/*.test.js`.
- `docs/development/index.md` records that no archive pagination
  specification exists; unrelated archive pagination is out of scope here.
- Task-file note: four sibling task files with the same scope already exist
  (`tasks/20261102-structured-post-authors.md`,
  `tasks/20261104-structured-post-authors.md`,
  `tasks/20261105-structured-post-authors.md`, and
  `tasks/20261105-structured-post-authors-2.md`). They were not authored in
  this conversation and none is approved for execution, though the `-2`
  sibling records an equivalent plan. This file records the plan presented to
  the user in the current conversation; confirm the authoritative file before
  executing.

## Implementation plan

Status: Draft

**Approach.** Define one canonical structured author shape (schema pending
approval) and a normalization boundary that accepts both that shape and the
existing string field during the transition. Update the post layout, archive
and list rendering, feed, and post-generation tooling to consume the canonical
representation. Migrate existing post front matter to the structured form and
update maintained authoring guidance for the new format. Legacy input stays
accepted until generated pages and feeds demonstrate expected output for both
input forms and repository content evidence shows no remaining legacy
dependencies; compatibility is then removed and a check prevents
reintroduction.

**Order logic.** Resolve the schema first because content migration,
templates, feed output, and the generator format all depend on it. Land
compatibility and generated-output evidence before changing stored content,
so the old posts continue to build during rollout. Migrate content and
authoring tools together, then use repository-wide checks and a production
build as the retirement gate. If compatibility breaks, keep or restore the
adapter and defer rejection; do not force-migrate content without passing
output checks.

**Risks and the way back.** A schema mismatch can lose author information or
produce malformed page/feed output, and archive/list presentation is
unspecified until the display decision above is made. Keep legacy parsing
until all migrated content passes the production build and output assertions;
if that evidence fails, revert the migration or leave the adapter in place
rather than rejecting the old field. Blast radius is limited to author
rendering surfaces and post front matter; scope excludes unrelated archive
pagination work and broader metadata redesign.

### Implementation decisions and open questions

- Confirm the structured author schema before execution (open requirement
  question above).
- Decide whether archive and other post-list surfaces display author names
  (open material design decision above).
- Keep legacy rejection explicitly gated on generated-output and content
  evidence, matching the final requirement.

### Documentation

- Update the maintained authoring guidance (likely `README.md`, subject to
  ownership and the repository documentation guidance) to describe the
  approved front matter and post-generation behavior.
- Document the transition/legacy-support state only while it affects
  supported authoring.

### Task checklist

- [ ] Approve the author schema and the archive-presentation decision.
- [ ] Add compatibility normalization and generated-output tests covering
      post pages and feed output for representative legacy and structured
      input.
- [ ] Update templates, archive/list rendering, feed, and the authoring tool
      to the canonical model.
- [ ] Migrate existing post content and update authoring guidance.
- [ ] Verify production output and search repository content for remaining
      legacy usage.
- [ ] Remove legacy support only after both evidence sources pass, and add a
      check preventing reintroduction.

### Requirement verification

- Structured support and transition compatibility: production-build
  assertions inspect generated post pages and feed output for every author in
  representative legacy and structured input. Deliberately not covered:
  schema variants beyond those representative inputs.
- Templates, archives, feeds, and authoring tools: focused checks plus
  generated-output checks exercise the real production build and the
  post-generation format; archive checks cover only the author presentation
  decided above.
- Existing-post migration and legacy retirement: inspect all post content for
  legacy keys and run the production build and output checks after migration;
  legacy input is not rejected unless both evidence sources pass.

### Additional implementation verification

- Run `npm test` and `npm run build` as routine checks; they support but do
  not replace the retirement evidence above.
