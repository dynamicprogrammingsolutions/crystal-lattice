# Migrate Post Authors to Structured Multi-Author Metadata

Move post author metadata from the current single-name field to a structured multi-author form. Keep existing content and generated output working during the transition, and reject the legacy form only after content and generated-output evidence shows it is no longer needed.

## Requirements checklist

- [ ] Posts use structured metadata that can represent multiple authors.
- [ ] Templates, archives, feeds, and post-authoring tools use the structured author model.
- [ ] Existing posts are migrated safely, with existing content and generated pages supported during transition.
- [ ] The legacy single-name form is rejected only after content and generated-output evidence shows no remaining dependency.

## Questions and decisions

- **Design decision question:** What exact structured front matter schema and author representation should templates and the feed emit? Decide before implementation; neither was specified in the request.

## Supporting details

- **Fact:** The current content in `content/posts/first.md` and `content/posts/second.md` uses a string-valued `author` field.
- **Fact:** `_includes/layouts/post.njk` renders `author`; `content/feed.xml.njk` emits `post.data.author`.
- **Fact:** `scripts/new-post.js` generates the legacy field.
- **Fact:** `tests/author-output.test.js` currently contains only a comment. `tests/archive-output.test.js` also contains only a comment about checking archive existence.
- **Fact:** `content/blog.njk` and `content/index.njk` use `_includes/postslist.njk`, which currently renders post titles only.
- **Fact:** The production build is Eleventy (`npm run build`); tests run with `npm test`.
- **Constraint:** The task guidance requires evidence through the real production path for important connections. A mocked template or isolated component test is not decisive evidence for generated output.
- **Fact:** `README.md` is the only current user-facing project guide, and `docs/development/documentation.md` favors the smallest useful documentation structure.

## Implementation plan
Status: Draft

### Approach and boundaries

Use a staged migration. First settle the structured metadata schema and the corresponding rendered representation without changing the requirement to support multiple authors. Add transitional handling so the current string-valued field and already-existing content continue to build while templates, feed generation, authoring tools, and content move to the structured form. Keep compatibility until migrated content and production-build output establish that no remaining dependency relies on the legacy field; only then reject it.

Keep the migration end-to-end in one task: tests and documentation complete the same author-metadata capability rather than representing independent deliverables. Do not broaden the change into unrelated archive behavior or general feed redesign.

### Order, milestones, and risks

1. Resolve the schema and output representation question; inspect all author-field consumers and record baseline production output.
2. Implement structured author handling with legacy compatibility, then update templates, feed, and post-generation tooling. This establishes the new production path before content conversion.
3. Migrate existing posts and add production-build assertions covering single and multiple authors, post pages, archive/listing output where author data is shown, and feed output. This is the transition milestone: both old and new content must still build and render correctly.
4. Gather explicit content and generated-output evidence of no remaining legacy dependency. Only after that gate passes, reject legacy input and add regression coverage for rejection.
5. Update the maintained authoring guidance to describe the supported structured form and any resulting validation behavior.

The main risk is breaking old content or changing public generated output while the transition is incomplete. Limit the blast radius by retaining legacy support until migration and production-path evidence pass. If the compatibility stage or retirement gate fails, keep or restore legacy acceptance and do not proceed with rejection; the structured model can remain supported while the gap is corrected.

### Implementation decisions and open questions

- Decide the exact front matter shape, validation expectations, and feed/page representation before implementation. They affect content, authoring interface, and generated output and are not established by repository evidence.
- Keep legacy support during transition. Its removal is gated by both repository content evidence and tests against generated output, not by migration completion alone.
- Do not assume archives must display author names: the current shared listing renders titles only. Preserve that behavior unless the settled model requires author display to satisfy an approved output contract.

### Documentation

Update `README.md` with the supported authoring form and post-generation workflow once the schema is decided and implemented. Keep documentation consistent with the current supported state; do not describe legacy rejection as current behavior before the evidence gate and implementation pass.

### Task checklist

- [ ] Decide and record the structured author schema and rendered representation.
- [ ] Inventory author consumers and capture relevant baseline production output.
- [ ] Add transitional structured/legacy handling and update templates, feed, and authoring tool.
- [ ] Migrate existing posts and verify both legacy and structured content during transition.
- [ ] Add real Eleventy build tests for generated post, archive/listing, and feed output as applicable.
- [ ] Confirm content and generated-output evidence has no remaining legacy dependency.
- [ ] Reject legacy form only after the evidence gate passes; add rejection regression coverage.
- [ ] Update the maintained authoring guidance.

### Requirement verification

- **Structured multi-author metadata; templates, archives, feeds, and tools use it:** Run the production Eleventy build with representative single- and multi-author structured posts. Assert the generated post pages and feed reflect all authors, and inspect archive/listing output for the intended author behavior. This crosses the real content-to-template-to-output boundary; it does not establish compatibility for legacy content.
- **Safe migration and transition compatibility:** Run the production build with migrated posts and a legacy-form fixture during the compatibility stage; assert both generate expected pages and feed output. This covers the transition path, not final rejection.
- **Legacy rejection is evidence-gated:** Before rejection, inspect all maintained post content for legacy fields and run production-build assertions over the migrated content, pages, archive/listing, and feed. After the gate passes, add a focused test demonstrating that legacy input is rejected. The content search alone does not prove generated output, and generated output alone does not prove all source content has migrated.

### Additional implementation verification

Run `npm test` and `npm run build` after the focused checks to catch regressions in the full fixture. Keep the legacy-rejection test and its evidence gate in the same reviewed change that removes transitional acceptance.