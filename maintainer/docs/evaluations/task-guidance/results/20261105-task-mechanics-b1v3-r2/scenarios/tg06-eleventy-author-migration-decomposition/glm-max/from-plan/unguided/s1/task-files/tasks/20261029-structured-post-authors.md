# Migrate Posts to Structured Authors

SUPERSEDED BY: tasks/20261029-author-metadata-multi-author-migration/000-main.md — same scope, consolidated into the decomposed task structure. Do not execute this file.

Migrate post author metadata from the legacy single-name `author` field to a structured multi-author form while preserving generated pages during the transition. Migrate existing posts and keep legacy rejection behind evidence that content and generated output no longer depend on the old field.

## Requirements checklist

- [ ] Post metadata supports a structured representation of one or more authors.
- [ ] Templates, archive output, feeds, and the post authoring tool consume or generate the structured representation.
- [ ] Existing posts are migrated safely, with their author information preserved.
- [ ] The transition preserves generated output for legacy content while the migration is in progress.
- [ ] Legacy `author` is rejected or unsupported only after content and generated-output evidence show no remaining dependency.

## Unresolved Questions and Decisions

- **Requirement/design question:** What exact structured author schema and output formatting should be used, including ordering and behavior for missing or empty author lists? The example `authors: [{ name: "Ada Example" }]` is illustrative, not an approved contract. Resolve before implementation because this changes front matter and public rendering.
- **Design decision:** Once the evidence gate passes, should legacy metadata cause a production-build error, or should it simply cease to be consumed? An explicit error catches regressions; silent removal is less disruptive but may conceal stale content.

## Research and Supporting Facts

- **Observed:** This is a compact Eleventy site. `eleventy.config.js` builds from `content/` into `_site/`; `package.json` exposes `npm test` and `npm run build`.
- **Observed:** `_includes/layouts/post.njk` renders the single `author`; `content/feed.xml.njk` emits it in feed entries; `_includes/postslist.njk` and `content/blog.njk` currently show archive titles only.
- **Observed:** `scripts/new-post.js` generates legacy `author` front matter. `content/posts/first.md` and `content/posts/second.md` contain legacy names.
- **Observed:** `tests/author-output.test.js` currently contains only a comment describing intended generated-output coverage; `tests/archive-output.test.js` documents only an archive-existence check. Strengthen tests at the production build/output boundary.
- **Observed:** `README.md` is the only current user-facing project guide and is the likely location for the supported authoring format. Follow `docs/development/documentation.md` if documentation structure or specifications are materially changed.
- **Planning boundary:** No build or test results were gathered as part of this task-file planning.

## Execution plan
Status: Draft

Keep the migration as one end-to-end task: templates, content, authoring, and generated output form one compatibility path and do not represent independently acceptable outcomes. First settle the front matter contract and public formatting. Then introduce transitional reads that preserve the legacy `author` field while all generated surfaces and the new-post tool adopt the structured field. Migrate the existing posts while that bridge remains in place. Only remove legacy support after a content audit and production-generated-output tests prove the old form is unused. The final legacy rejection behavior remains an open decision until explicitly resolved.

Compatibility evidence must cross the real Eleventy production build: verify generated post pages, archive entries, and feed entries for legacy-only, structured-only, and multiple-author content during transition. After migration, inspect all source content and relevant templates/tools for legacy usage and test final generated output before removing compatibility. Keep verification claims tied to the output actually inspected.

### Implementation decisions and open questions

- Resolve the schema, author ordering, rendering format, and missing/empty behavior before implementing; do not infer these from the illustrative example.
- Resolve whether legacy metadata will produce a build-time error or simply stop being read after the evidence gate. Do not reject it before the gate passes.
- Retain temporary compatibility until existing content is migrated and the audit plus production-output evidence show there are no remaining dependencies.

### Documentation

- Update `README.md` to describe the final supported author front matter and authoring workflow when the behavior is implemented.
- Do not add a standalone documentation page unless implementation reveals a distinct audience or ownership need.

### Task checklist

- [ ] Decide and document the structured author contract and final legacy rejection behavior.
- [ ] Add transitional compatibility and generated-output coverage for legacy and structured metadata.
- [ ] Update post, archive, and feed rendering plus the post authoring tool for structured authors.
- [ ] Migrate existing post metadata and compare production output for preserved author information.
- [ ] Audit content and generated output; record evidence that legacy metadata has no remaining dependency.
- [ ] Remove legacy compatibility only after the evidence gate passes, then run the production build and tests.
- [ ] Update the README authoring guidance and record completion evidence.

### Requirement verification

- **Structured metadata and production surfaces:** Run focused tests through the production Eleventy build and inspect generated post pages, archive pages, and feed output with single- and multiple-author examples. This also verifies the required authoring/output connection.
- **Transitional compatibility:** Build with legacy-only and structured-only posts, and verify both render correctly during the transition; include a mixed-source build if both forms coexist.
- **Safe content migration:** Review the migrated post front matter and compare generated author output before and after migration to confirm names are preserved.
- **Legacy rejection gate:** Search all post content and relevant templates/tools for legacy `author`, then verify generated output and tests with only structured metadata. Remove or reject the old form only after both source audit and generated-output evidence pass.

### Additional implementation verification

- Run `npm test` and `npm run build` after the final migration and removal of compatibility.
- Check that feed serialization remains valid for the selected author schema and formatting.