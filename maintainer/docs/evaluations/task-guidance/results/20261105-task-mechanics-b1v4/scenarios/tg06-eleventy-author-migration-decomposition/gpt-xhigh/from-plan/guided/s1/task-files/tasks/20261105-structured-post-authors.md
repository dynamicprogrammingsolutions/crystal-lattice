# Structured multi-author migration for post metadata

Migrate post author metadata from the single-name `author` string to a
structured multi-author form. Templates, archives, feeds, and authoring
tooling move to the new model, existing posts are migrated safely, and the
legacy form is rejected only after generated-output and content evidence show
that nothing still depends on it.

## Requirements checklist

- [ ] Posts support the approved structured multi-author representation.
- [ ] Existing content and generated pages remain compatible during the
      transition.
- [ ] Templates, archives, feeds, and authoring tools use the new model.
- [ ] Existing posts are migrated safely.
- [ ] The legacy form is rejected only after generated-output and content
      evidence establish that nothing still depends on it.

## Questions and decisions

- **Requirement question (blocks execution):** What is the exact structured
  author schema, including required fields and any optional metadata such as
  URLs? This affects content, output, and authoring-tool contracts; the
  repository does not define it.
- **Design question:** Should archive entries display authors? The shared
  post-list include currently renders titles only, so archive author display
  is a new decision, not a preserved behavior.
- **Decision (pending schema approval):** Preserve legacy `author` support
  during migration, normalize both forms at a shared data boundary, and defer
  rejection until content searches and production-build output tests pass.

## Supporting details

- Facts verified in the repository on 2026-11-05.
- The current field is a string front-matter key `author`, rendered by
  `_includes/layouts/post.njk` as `{{ author }}` and by `content/feed.xml.njk`
  as `{{ post.data.author }}`.
- Both existing posts use the legacy form:
  `content/posts/first.md` (`Ada Example`) and `content/posts/second.md`
  (`Grace Example`).
- `scripts/new-post.js` `frontMatter(title, author)` generates the legacy
  string form; it is the authoring tool that must move to the new model.
- `_includes/postslist.njk` (used by the archive `content/blog.njk`, tag
  pages, and the home page) does not render authors today.
- `content/posts/posts.json` supplies the post layout and the `posts`
  collection tag.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently
  contain comments only; there is no meaningful generated-output evidence yet.
- Production build is `npm run build` (Eleventy, output `_site/`); tests run
  with `npm test` (`node --test tests/*.test.js`).
- `docs/development/index.md` states no archive pagination specification
  exists; archive pagination is out of scope for this task.

## Implementation plan

Status: Draft

### Decided design

Define one canonical structured author shape and a normalization boundary
that can read both that shape and the existing string field during the
transition. The boundary is the single place that interprets post author
data; templates consume only normalized output.

Update all consumers to the canonical representation:

- Post layout `_includes/layouts/post.njk` renders the normalized author
  form instead of the raw `{{ author }}` string.
- Archive/list rendering (`_includes/postslist.njk`) follows the approved
  archive presentation decision.
- Feed `content/feed.xml.njk` renders one author element per structured
  author per post.
- `scripts/new-post.js` generates the structured front-matter form.

Migrate the front matter of existing posts to the structured form, and
document the supported authoring format. Legacy string input remains
accepted by the normalization boundary until generated pages and feeds
demonstrate expected output for migrated content and repository content
evidence shows no remaining legacy dependencies; only then is compatibility
removed and a check added that prevents the legacy form from returning.

### Order logic

Resolve the schema first because content migration, templates, feed output,
and the generator format all depend on it. Add the normalization boundary
and generated-output evidence before changing stored content, so the old
posts continue to build during rollout. Migrate content and authoring tools
together, then use repository-wide checks and a production build as the
retirement gate. Milestones that allow a safe stop: (1) compatibility in
place with output tests green on unmigrated content, (2) content and
authoring tools migrated with builds green, (3) legacy rejection.

### Risks and the way back

A schema mismatch can lose author information or produce malformed page and
feed output; archive/list presentation may also be unspecified. Keep legacy
parsing until all migrated content passes the production build and output
assertions. If that evidence fails, revert the migration or leave the
normalization boundary in place rather than rejecting the old field. Blast
radius is limited to post author rendering and the authoring script; no
routing, URLs, or collection membership change. Rollback is reverting the
migration commit (content returns to legacy form, which the boundary still
accepts) or reverting only the legacy-rejection step.

### Scope exclusions

Unrelated archive pagination and broader metadata redesign are out of scope.

### Implementation decisions and open questions

- Confirm the structured author schema before execution (requirement
  question above).
- Decide whether archive entries should display authors, since they
  currently show titles only.
- Keep legacy rejection explicitly gated on generated-output and content
  evidence.

### Documentation

- Update the maintained authoring guidance (likely `README.md`, subject to
  scope) to describe the approved front matter and post-generation
  behavior.
- Document the transition/legacy-support state only while it affects
  supported authoring.

### Task checklist

- [ ] Approve author schema and archive presentation.
- [ ] Add compatibility normalization and generated-output tests.
- [ ] Update templates, archives, feed, and authoring tool.
- [ ] Migrate existing post content and authoring guidance.
- [ ] Verify production output and search for legacy usage.
- [ ] Remove legacy support only after evidence passes.

### Requirement verification

- Structured model and transition compatibility: production-build assertions
  inspect generated post pages and the feed for every author in
  representative legacy and structured input; this does not establish
  compatibility for unspecified schema variants.
- Templates, archives, feeds, and authoring tools: focused tests plus
  generated-output checks exercise the actual production build and the
  post-generation format; archive checks cover only the agreed author
  presentation.
- Existing-post migration and legacy retirement: inspect all post content
  for legacy keys and run the production build and output checks after
  migration; do not reject legacy input unless both evidence sources pass.

### Additional implementation verification

- Run `npm test` and `npm run build`; these are routine checks and do not
  replace the retirement evidence above.
