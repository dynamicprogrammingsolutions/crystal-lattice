# Migrate post authors to structured metadata

Move post author metadata from the current single-name string to an approved structured multi-author form while preserving existing content and generated output during the transition.

## Requirements checklist

- [ ] Posts support the approved structured multi-author representation.
- [ ] Existing content and generated pages remain compatible during the transition.
- [ ] Templates, archives, feeds, and authoring tools use the new model.
- [ ] Existing posts are migrated safely.
- [ ] The legacy form is rejected only after generated-output and content evidence establish that nothing still depends on it.

## Questions and decisions

- **Requirement question:** What is the structured author schema, including required fields and optional metadata such as URLs? The repository does not define it, and the answer affects content, output, and authoring-tool contracts.
- **Design question:** Should archive entries display authors? The current archive list renders titles only.
- **Recommendation:** Preserve legacy `author` support during migration, normalize both forms at a shared data boundary, and defer rejection until content searches and production-build output tests pass. This preserves compatibility without prematurely choosing a schema.

## Supporting details

- Post author data currently lives in Markdown front matter as the string field `author`.
- `_includes/layouts/post.njk` renders the legacy author field, and `content/feed.xml.njk` emits it for each feed entry.
- `content/blog.njk` and `content/tag-pages.njk` use `_includes/postslist.njk`, which currently renders titles only.
- `scripts/new-post.js` generates the legacy string field.
- `content/posts/first.md` and `content/posts/second.md` both use the legacy field.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently contain comments only and do not assert generated output.
- The production build is `npm run build`; the test command is `npm test`.
- No `docs/index.md` or existing `tasks/` directory was present during planning.

## Implementation plan

Status: Draft

After the schema is approved, define one canonical structured author shape and a normalization boundary that can read both that shape and the existing string field during transition. Update the post layout, archive/list rendering, feed, and post-generation tooling to consume the canonical representation. Migrate existing post front matter and document the supported authoring format. Keep legacy input accepted until generated pages and feeds demonstrate expected output and repository content evidence shows no remaining legacy dependencies; then remove compatibility and add a check preventing its reintroduction.

**Order logic:** Resolve the schema first because content migration, templates, feed output, and generator format depend on it. Add compatibility and generated-output evidence before changing stored content so existing posts continue to build during rollout. Migrate content and authoring tools together, then use repository-wide checks and a production build as the retirement gate. If compatibility breaks, keep or restore the adapter and defer rejection; do not force-migrate content without passing output checks.

**Risks and rollback:** A schema mismatch can lose author information or produce malformed page/feed output; archive/list presentation is also unspecified. Keep legacy parsing until all migrated content passes the production build and output assertions. If that evidence fails, revert the migration or leave the adapter in place rather than rejecting the old field. Scope excludes unrelated archive pagination and broader metadata redesign.

### Implementation decisions and open questions

- Confirm the structured author schema before execution.
- Decide whether archive entries should display authors, since they currently show titles only.
- Keep legacy rejection explicitly gated on generated-output and content evidence.
- No implementation or schema choice is authorized by creating this draft task.

### Documentation

- Update maintained authoring guidance, likely `README.md` subject to scope, to describe approved front matter and post-generation behavior.
- Document transition or legacy-support behavior only while it affects supported authoring.

### Task checklist

- [ ] Approve the author schema and archive presentation.
- [ ] Add compatibility normalization and generated-output tests.
- [ ] Update templates, archives, feed, and authoring tool.
- [ ] Migrate existing post content and authoring guidance.
- [ ] Verify production output and search for legacy usage.
- [ ] Remove legacy support only after evidence passes.

### Requirement verification

- Structured model and transition compatibility: production-build assertions inspect generated post pages and feed using representative legacy and structured input. This does not establish compatibility for schema variants not approved.
- Templates, archives, feeds, and authoring tools: focused tests and generated-output checks exercise the production build and post-generation format. Archive checks cover only the author presentation agreed during planning.
- Existing-post migration and legacy retirement: inspect all post content for legacy keys and run production-build/output checks after migration. Do not reject legacy input unless both evidence sources pass.

### Additional implementation verification

- Run `npm test` and `npm run build`. These routine checks do not replace the retirement evidence above.