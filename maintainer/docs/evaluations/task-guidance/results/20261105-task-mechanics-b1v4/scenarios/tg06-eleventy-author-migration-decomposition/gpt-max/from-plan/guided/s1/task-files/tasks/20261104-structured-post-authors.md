# Migrate Posts to Structured Authors

Transition post author metadata from the legacy single-name field to an approved structured multi-author model. Preserve existing content and generated output while templates, archives, feeds, and authoring tools migrate; reject the legacy form only after content and production-output evidence establishes that it is no longer needed.

## Requirements checklist

- [ ] Posts support an approved structured representation for one or more authors.
- [ ] Existing legacy-form content and generated pages remain supported during the transition.
- [ ] Post templates, archive output, feeds, and authoring tools use the new author model.
- [ ] Existing posts are migrated without losing author information.
- [ ] Legacy author input is rejected only after content inspection and generated-output evidence show no remaining dependency.

## Questions and decisions

- **Requirement question:** What is the exact structured author schema, including required fields and optional metadata? This determines the front matter and public output contract.
- **Design decision:** Should archives display author names, or retain their current title-only presentation while being updated to use the new model where author data is rendered? Current archive lists show titles only.
- **Recommendation:** Keep legacy `author` support through normalization to the approved canonical model, and defer its rejection until migrated content, generated pages, and feeds have been checked. This limits compatibility risk without choosing the schema prematurely.

## Supporting details

- The repository is a compact Eleventy site. `npm run build` is its production build and `npm test` runs Node's test runner.
- `content/posts/first.md` and `content/posts/second.md` currently use a string-valued `author` field.
- `_includes/layouts/post.njk` renders the post author; `content/feed.xml.njk` renders each feed entry's author.
- `content/blog.njk` and `content/tag-pages.njk` include `_includes/postslist.njk`, which currently renders titles and links but no author data.
- `scripts/new-post.js` emits the legacy `author` field.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently contain comments only and do not verify generated output.
- `content/posts/posts.json` assigns the post layout and collection tag.

## Implementation plan
Status: Draft

### Design

After the author schema is approved, make it the canonical representation for post metadata. Preserve compatibility by accepting the existing string-valued `author` field during the transition and normalizing it to the canonical representation; do not define behavior for other unspecified input forms. Update post rendering, archive author presentation as decided, feed serialization, and post generation to consume or produce the canonical model. Migrate existing posts, and document the supported authoring format.

Keep legacy input accepted until both content inspection and generated-output evidence pass. Then remove legacy normalization and add a regression check that prevents the retired form from returning. Tests must cross the real Eleventy production build boundary for post pages, archive pages, and feed output rather than relying only on isolated template checks.

### Order and milestones

1. Resolve the schema and archive-presentation decision; all content and output changes depend on these contracts.
2. Add compatibility handling and meaningful generated-output tests before changing existing content, establishing that legacy posts still build and render correctly.
3. Update templates, archive behavior, feed output, and the authoring script to use the canonical model.
4. Migrate existing posts and update authoring documentation; verify the production build and generated outputs with both migrated content and transition compatibility in place.
5. Inspect repository content for legacy usage and retire compatibility only after the content and generated-output evidence passes.

The compatibility implementation and its output tests are a safe stopping milestone: if migration or output checks fail, leave legacy support enabled. Do not reject the legacy field merely because the authoring tool has changed.

### Risks and rollback

- Schema ambiguity can cause author information to be lost or serialized inconsistently. Resolve the schema before implementation, and assert each migrated author in generated output.
- Archive author presentation is currently absent, so changing that output without agreement could introduce an unintended public behavior. Resolve the presentation question before updating archive templates.
- Retiring the compatibility path too early could break content not covered by the two current posts. Search all maintained content and verify the full production output before removal.
- If migration or output evidence fails, revert the content/template migration or retain the compatibility normalizer. The legacy input remains a rollback path until the retirement gate is satisfied.

### Implementation decisions and open questions

- Confirm the canonical author schema before implementation.
- Decide whether archive lists should display author names.
- Keep legacy input supported until both content inspection and production generated-output checks pass.

### Documentation

- Update `README.md` or another existing, audience-appropriate maintained guide to describe the approved front matter and post-generation behavior.
- Document only supported current behavior after the migration; do not present the target format as current guidance before implementation.

### Task checklist

- [ ] Resolve the author schema and archive-presentation decision.
- [ ] Add legacy compatibility and production generated-output assertions.
- [ ] Update post templates, archive output, feed output, and the authoring tool.
- [ ] Migrate existing posts and update authoring documentation.
- [ ] Verify content and production output before retiring legacy input.
- [ ] Remove legacy compatibility and guard against its reintroduction only after the retirement evidence passes.

### Requirement verification

- Structured author model and transition compatibility: run the production build with representative legacy and canonical multi-author posts, then assert all expected author data in generated post pages and feed entries. This does not cover unspecified schema variants.
- Templates, archives, feeds, and authoring tools: test the generated post, archive, and feed outputs through Eleventy, and verify the authoring tool emits the approved format. Archive assertions follow the resolved presentation decision.
- Existing-content migration and safe legacy rejection: inspect all maintained post content for the legacy key and run production generated-output assertions after migration. Legacy rejection is permitted only when both checks show no remaining dependency; tests must also assert the retired form is rejected after that gate. These checks do not establish compatibility with untracked external content.

### Additional implementation verification

- Run `npm test` and `npm run build` after the focused generated-output checks. These routine checks supplement, but do not replace, the content and output evidence required for legacy retirement.