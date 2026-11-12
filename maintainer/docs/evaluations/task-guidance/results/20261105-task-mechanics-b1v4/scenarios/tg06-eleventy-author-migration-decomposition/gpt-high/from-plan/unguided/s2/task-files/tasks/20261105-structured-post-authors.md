# Migrate Post Authors to Structured Metadata

Plan the transition from the single-name post `author` field to structured multi-author metadata, preserving existing content and generated output during migration.

## Requirements checklist

- [ ] Posts use structured multi-author metadata across templates, archives, feeds, and authoring tools.
- [ ] Existing posts migrate safely without breaking generated pages during the transition.
- [ ] The legacy single-name form remains supported until content and generated-output evidence shows nothing still depends on it; reject it only after that gate passes.

## Questions and decisions

- **Design decision — unresolved:** What exact front matter schema and rendered/feed representation should structured authors use? Decide these before implementing the model because they determine the content contract and public output.

## Supporting details

- Current content in `content/posts/first.md` and `content/posts/second.md` uses `author` as a string.
- `_includes/layouts/post.njk` renders `author`; `content/feed.xml.njk` emits `post.data.author`.
- `scripts/new-post.js` generates the legacy field.
- `tests/author-output.test.js` currently contains no assertions. The existing test file is the natural place for production-build generated-output coverage.
- `content/blog.njk` and `content/index.njk` use `_includes/postslist.njk`, which currently renders titles only. Verify these paths as part of the migration so any applicable author output stays consistent.
- The project has no existing task files or author-metadata documentation. Keep maintained documentation with the authoring behavior rather than adding a placeholder structure.

## Implementation plan

Status: Draft

Keep the old `author` string readable while introducing the decided structured multi-author content contract. Update the post rendering path, archive/listing paths where authors appear, feed output, and post-authoring generator to consume the new model. Migrate the current posts while compatibility remains available. Do not reject the legacy form until both the source-content inventory and actual production-build output demonstrate that nothing depends on it.

Use a real Eleventy production build for decisive output evidence: assert author rendering for posts, relevant archive/listing output, and feed; include both single- and multi-author cases in the structured form. Separately verify the migrated content and legacy-input gate. The existing author-output test currently provides no evidence, so add coverage through the production build rather than relying only on isolated template checks.

The order is deliberate: decide the contract first, then add compatibility and output support, migrate content and authoring generation, and only then evaluate legacy removal. This allows the build to continue serving existing posts at each migration milestone. If the structured output breaks existing consumers, preserve the compatibility reader and roll back the output/template change before retiring legacy support.

### Implementation decisions and open questions

- Decide the structured author front matter schema and corresponding public page/feed representation before implementation. This is material because it affects the content contract and generated output.
- Keep the legacy reader until real content and generated-output evidence passes the retirement gate. Do not treat absence of current legacy content alone as sufficient if generated output still depends on the old form.

### Documentation

Update the maintained authoring guidance alongside the implementation to describe the supported structured form and the legacy transition state. Do not describe the target format as current guidance before it is implemented.

### Task checklist

- [ ] Settle and record the structured author schema and output representation.
- [ ] Add structured-author rendering with legacy compatibility.
- [ ] Update author output in post, archive/listing, and feed paths as applicable.
- [ ] Update the post-generation tool to emit structured author metadata.
- [ ] Migrate existing posts while preserving production output.
- [ ] Add production-build assertions for structured author output and migration behavior.
- [ ] Verify content and generated output before removing legacy acceptance.
- [ ] Update authoring documentation to reflect implemented behavior.

### Requirement verification

- Structured-author support: run the production Eleventy build and assert expected author output for single- and multi-author posts on post pages, applicable archive/listing surfaces, and feed. This verifies the integrated generated-output boundary, not just isolated template logic.
- Safe migration and transition compatibility: build with migrated posts and a legacy-form fixture/content case and assert both generate expected output. This does not prove compatibility with unrepresented external consumers.
- Legacy rejection gate: inspect all post front matter for remaining legacy fields and run the production build/output assertions after removing legacy acceptance. Reject legacy input only if both content inventory and generated-output evidence show no remaining dependency.

### Additional implementation verification

Run the test suite and production build after focused generated-output checks; these are routine quality checks and do not replace the evidence above.