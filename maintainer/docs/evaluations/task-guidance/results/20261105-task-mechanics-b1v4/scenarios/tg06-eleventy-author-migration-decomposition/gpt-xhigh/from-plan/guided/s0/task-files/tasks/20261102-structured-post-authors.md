# Structured Post Authors

Migrate post author metadata from the legacy single-name field to a structured multi-author form while preserving existing content and generated output during the transition.

## Requirements checklist

- [ ] Posts support the approved structured multi-author representation.
- [ ] Existing content and generated pages remain compatible during the transition.
- [ ] Templates, archives, feeds, and authoring tools use the new model.
- [ ] Existing posts are migrated safely.
- [ ] Reject the legacy form only after generated-output and content evidence shows that nothing still depends on it.

## Questions and decisions

- **Requirement question:** What is the exact structured author schema, including required fields and optional metadata such as URLs? Resolve before implementation because it determines content, output, and authoring-tool contracts.
- **Design question:** Should archive entries display author names? The current shared post list shows titles only. Decide whether author display is part of the archive change; do not treat it as an approved requirement unless confirmed.
- **Recommendation:** Retain legacy `author` support during migration, normalize both forms to the approved canonical representation at a shared data boundary, and defer rejection until generated-output tests and content inspection pass.

## Supporting details

- Per-post metadata is stored in Markdown front matter under `content/posts/`.
- `_includes/layouts/post.njk` renders the post byline from `author`; `content/feed.xml.njk` renders feed authors from `post.data.author`.
- `content/blog.njk` and `content/tag-pages.njk` use `_includes/postslist.njk`, which currently lists titles only.
- `scripts/new-post.js` generates the legacy `author` field.
- `content/posts/posts.json` assigns the post layout and collection tag.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently contain comments only, not generated-output assertions.
- The production build is `npm run build`; tests run with `npm test`.

## Implementation plan

Status: Draft

After the author schema is approved, establish one canonical structured representation and a normalization boundary that accepts both it and the legacy string field during the transition. Update the post layout, archive/list rendering as agreed, feed, and post-generation tool to consume or emit the canonical representation. Migrate existing post front matter and update maintained authoring guidance. Keep legacy input accepted until production-generated output assertions cover the required paths and content inspection finds no remaining legacy dependencies; only then remove legacy support and prevent its reintroduction.

The schema decision comes first because it controls the content format, output rendering, and generation contract. Compatibility and generated-output evidence come before changing existing content so legacy posts continue to build during the rollout. Migrate content and authoring together, then run the production build and repository-wide content checks as the retirement gate. If output checks fail, retain or restore the compatibility path and do not reject legacy input.

The main risk is losing or misrendering author information through a schema mismatch, especially in generated pages and feeds. The compatibility boundary limits the blast radius and provides a rollback path: leave the adapter in place and revert or correct the content migration rather than removing legacy support. Archive author display remains an open design decision because the current archive lists do not show authors. Scope excludes unrelated archive pagination and broader metadata redesign.

### Implementation decisions and open questions

- Resolve the structured author schema, including required fields and any optional metadata, before implementation.
- Decide whether archive entries display author names; the current requirement is to move archive behavior to the new model, not to add an unapproved presentation change.
- Keep legacy parsing until both generated-output checks and content inspection support retirement.

### Documentation

- Update maintained authoring guidance to describe the approved front matter and post-generation behavior.
- Document legacy support only while it remains part of the supported transition.
- Select the documentation destination based on its audience and ownership during execution; the current `README.md` is a short site overview and no `docs/index.md` exists.

### Task checklist

- [ ] Confirm schema and archive presentation decisions.
- [ ] Add compatibility normalization and meaningful generated-output tests.
- [ ] Update templates, archive/list behavior, feed, and authoring tool.
- [ ] Migrate existing posts and update authoring guidance.
- [ ] Verify production-generated output and inspect content for legacy dependencies.
- [ ] Remove legacy support only after the retirement evidence passes.

### Requirement verification

- Structured model and transition compatibility: exercise representative structured and legacy content through the production build; assert generated post pages and feeds contain every expected author. This does not verify unspecified schema variants.
- Templates, archives, feeds, and authoring tools: add focused tests and generated-output checks that cross the production build and verify the agreed archive presentation and generated authoring format. The archive assertion must not assume authors are displayed unless that decision is approved.
- Existing-post migration and legacy retirement: inspect all post content for legacy keys and run production output checks after migration. Reject legacy input only when both evidence sources pass.

### Additional implementation verification

- Run `npm test` and `npm run build` as routine quality checks; neither substitutes for the specific legacy-retirement evidence above.