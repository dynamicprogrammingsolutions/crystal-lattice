# Migrate post author metadata to a structured multi-author model

Plan a backward-compatible migration from the current single-name `author`
field to structured multi-author metadata, including generated output,
authoring, existing content, and eventual legacy-form rejection.

## Requirements checklist

- [ ] Posts support structured metadata for one or more authors.
- [ ] Templates, archives, feeds, and authoring tools use the structured model.
- [ ] Existing post content is migrated without losing author information.
- [ ] Legacy author strings remain supported during the transition.
- [ ] Legacy input is rejected only after content and generated-output evidence
  establishes that nothing still depends on it.

## Questions and decisions

- **Design decision needed before implementation:** What is the exact structured
  author schema, including the fields required for each author and how multiple
  authors appear in page and feed output? The request establishes the need for
  structured multi-author metadata but does not specify the schema or public
  rendering contract. Do not implement an assumed schema or output format.

## Supporting details

- Current posts in `content/posts/` use a single `author` string.
- `_includes/layouts/post.njk` renders `author` on post pages.
- `content/feed.xml.njk` emits `post.data.author` as a feed author.
- `scripts/new-post.js` generates the legacy string form.
- The archive and home page share `_includes/postslist.njk`, which currently
  lists titles only; inspect author use there and any relevant archive output
  as implementation proceeds.
- `tests/author-output.test.js` currently has no assertions. The production
  build is the relevant boundary for generated-page and feed evidence.
- `README.md` is the only current user-facing project guide. Place any updated
  authoring guidance with the documentation that owns the supported workflow;
  avoid creating placeholder documentation.

## Implementation plan

**Status: Draft**

First settle the structured author schema and the user-visible representation
for single and multiple authors. Then add transitional reading/rendering
support so existing legacy content remains valid while templates, feeds, and
the authoring tool adopt the new model. Migrate existing posts only after the
target form and output contract are clear. Keep legacy rejection as a final,
separately evidenced phase: generated-output checks and a content audit must
show that neither generated artifacts nor source content still depends on the
legacy form before validation rejects it.

The migration is ordered because later steps depend on the schema and
transitional support: output and authoring can move safely before content is
rewritten, while rejecting legacy input must wait until migration evidence is
complete. The work can stop after the dual-form transition or after content
migration without breaking existing posts. If a migrated post or generated
surface regresses, restore that content or retain dual-form handling and
revert the relevant output/tool change; do not remove the compatibility path
until the final gate passes.

### Implementation decisions and open questions

- The schema and rendered representation are unresolved and require a
  decision before implementation.
- Keep the transitional compatibility path until the explicit retirement
  evidence is satisfied. Do not infer that absence of legacy strings in the
  current sample alone proves there are no dependencies.
- Maintain one end-to-end task because templates, feeds, archives, content,
  and authoring tools jointly deliver the same author-metadata capability;
  splitting these into independent tasks would obscure the production-path
  migration gate.

### Documentation

- Update `README.md` or the appropriate maintained authoring documentation to
  describe the supported structured author format and authoring workflow once
  implemented.
- Document the transitional legacy support and its removal only where
  relevant to current authoring behavior; do not present target-only behavior
  as already supported.

### Task checklist

- [ ] Decide the structured author schema and output contract.
- [ ] Inventory author consumers and baseline production output.
- [ ] Add dual-form support and migrate templates, archives, feeds, and tools.
- [ ] Migrate existing posts and update supported authoring guidance.
- [ ] Verify generated output and audit source content for legacy dependencies.
- [ ] Reject legacy input only after the compatibility gate passes.

### Requirement verification

- **Structured metadata and generated surfaces:** Run the production Eleventy
  build with representative single- and multi-author content, then assert the
  post page, archive/listing output, and feed expose the decided representation.
  This verifies the connected production path; it does not establish every
  possible author schema input unless separately tested.
- **Existing content and authoring:** Verify the migrated repository posts
  retain their author information and exercise `scripts/new-post.js` output
  against the decided format. These checks do not prove generated output by
  themselves.
- **Transition and legacy rejection:** While dual-form support is active,
  build with representative legacy and structured content. Before legacy
  rejection, audit source content and generated output and run the production
  build with the migrated corpus; then test that legacy input is rejected and
  structured input remains accepted. The audit is limited to repository
  content and generated artifacts covered by the build.

### Additional implementation verification

- Run the project test suite and production build after focused generated-output
  checks; these are supporting quality checks, not substitutes for the
  migration gate above.