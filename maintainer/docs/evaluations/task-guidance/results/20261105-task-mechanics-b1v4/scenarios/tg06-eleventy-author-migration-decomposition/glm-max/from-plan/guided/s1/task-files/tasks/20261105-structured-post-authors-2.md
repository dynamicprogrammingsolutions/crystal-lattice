# Structured post authors

Migrate post author metadata from the legacy single-name string to an approved structured multi-author form while preserving existing content and generated output during the transition.

## Requirements checklist
- [ ] Posts support the approved structured multi-author representation.
- [ ] Existing content and generated pages remain compatible during the transition.
- [ ] Templates, archives, feeds, and authoring tools use the new model.
- [ ] Existing posts are migrated safely.
- [ ] Rejecting the legacy form is gated on generated-output and content evidence that nothing still depends on it.

## Questions and decisions
- **Requirement question:** What is the exact structured author schema, including required fields and optional metadata such as URLs? The repository does not define this contract, and it affects content and generated output.
- **Requirement question:** Should archive entries display author information? The current shared post-list include renders titles only.
- **Recommendation:** Accept the legacy `author` string during migration, normalize old and new forms at a shared data boundary, and defer legacy rejection until production output checks and content searches pass. This recommendation preserves transition compatibility but does not settle either requirement question.

## Supporting details
- Per-post author data currently lives in Markdown front matter in `content/posts/`.
- `_includes/layouts/post.njk` renders the current `author` value.
- `content/feed.xml.njk` emits `post.data.author`.
- `content/blog.njk` and `content/tag-pages.njk` use `_includes/postslist.njk`, which currently renders post titles only.
- `scripts/new-post.js` generates the legacy string field.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently contain comments only and provide no substantive generated-output evidence.
- The production build is `npm run build`; the test command is `npm test`.

## Implementation plan
Status: Draft

Once the author schema and archive presentation are approved, establish one canonical structured author representation and a normalization boundary that accepts both it and the current string field during transition. Update the post layout, shared archive/list rendering as specified, feed, and post-generation tool to use the canonical representation. Migrate existing post front matter and update authoring documentation. Keep legacy input accepted until generated pages and feeds demonstrate the expected output and a content search shows no remaining legacy dependencies; only then remove compatibility and prevent the old form from returning.

The schema decision comes first because stored content, output templates, feed serialization, and the generator all depend on it. Add compatibility and production-generated-output evidence before migrating stored content so existing posts remain buildable. Update content and authoring tools before checking all generated output and searching for legacy use. If any check fails, retain the compatibility path and defer legacy rejection rather than forcing the migration through.

The main risk is losing or mis-rendering author information through a schema mismatch, particularly in feed output; archive rendering is also unresolved. The compatibility adapter provides a rollback path: retain or restore it and defer rejection if migrated output does not pass. This task does not include unrelated archive pagination or a broader metadata redesign.

### Implementation decisions and open questions
- Resolve the structured author schema, including required and optional fields, before execution.
- Resolve whether archive entries display authors before changing the shared post-list include.
- Preserve legacy parsing until both generated-output checks and repository content evidence pass.

### Documentation
- Update the maintained authoring guidance, likely `README.md`, to describe the approved front matter and post-generation behavior.
- Document legacy support only while it remains relevant to supported authoring.

### Task checklist
- [ ] Approve the author schema and archive presentation.
- [ ] Add transition normalization and generated-output tests.
- [ ] Update the post template, agreed archive rendering, feed, and authoring tool.
- [ ] Migrate existing posts and update authoring documentation.
- [ ] Verify production output and search content for legacy usage.
- [ ] Remove legacy support only after the retirement evidence passes.

### Requirement verification
- Structured representation and transition compatibility: production-build assertions inspect generated post pages and the feed for representative structured and legacy content. This does not establish behavior for schema variants not approved.
- Template, archive, feed, and authoring-tool migration: focused checks exercise the production build and generated post format; archive assertions cover the author presentation agreed before implementation.
- Existing-content migration and legacy rejection: inspect all post content for legacy keys and run generated-output checks after migration. Do not reject legacy input unless both forms of evidence pass.

### Additional implementation verification
- Run `npm test` and `npm run build` as routine quality checks; neither substitutes for the legacy-retirement evidence above.