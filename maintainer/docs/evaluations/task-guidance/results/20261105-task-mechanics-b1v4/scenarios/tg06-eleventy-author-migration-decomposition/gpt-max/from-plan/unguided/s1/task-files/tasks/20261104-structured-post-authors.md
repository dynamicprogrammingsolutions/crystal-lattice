# Migrate post author metadata to structured multi-author form

Plan the migration from the current single-name `author` field to structured
multi-author metadata while preserving existing content and generated output
during the transition.

## Requirements checklist

- [ ] Posts support structured metadata for one or more authors.
- [ ] Templates, archives, feeds, and authoring tools use the structured model.
- [ ] Existing posts are migrated without losing author information or breaking
  generated pages during the transition.
- [ ] Legacy single-name metadata remains supported until content and
  generated-output evidence show that nothing depends on it.
- [ ] Legacy metadata is rejected only after that evidence is reviewed and the
  transition gate passes.

## Questions and decisions

- **Design decision open:** What is the exact structured author schema,
  including required fields and the feed representation? This affects
  front matter, generated markup, and validation. Decide before implementation;
  preserve the current rendered behavior for legacy posts during the transition.

## Supporting details

- **Fact:** Existing posts are `content/posts/first.md` and
  `content/posts/second.md`; each has a string-valued `author`.
- **Fact:** `_includes/layouts/post.njk` renders `author` on post pages.
- **Fact:** `content/feed.xml.njk` emits `post.data.author` in feed entries.
- **Fact:** `scripts/new-post.js` generates the legacy field.
- **Fact:** `content/blog.njk` and `content/index.njk` use
  `_includes/postslist.njk`, which currently renders titles only. Verify
  whether author information should appear there as part of their migration.
- **Fact:** `tests/author-output.test.js` has no assertions. The archive test
  currently checks only archive existence, not author output.
- **Fact:** `package.json` provides `npm test` and `npm run build`.
- **Fact:** No `docs/index.md` exists. The applicable documentation guidance
  is in `docs/development/documentation.md`; place any authoring guidance with
  the subsystem and audience it serves.
- **Assumption:** Existing single-author output should remain equivalent while
  legacy metadata is accepted. The exact equivalent representation for
  multi-author posts depends on the schema and must be decided before coding.

## Implementation plan

Status: Draft

Support both metadata forms during the migration window. Templates and feed
generation should render the structured form, while legacy content continues
to produce its existing author output. The authoring tool should emit the
structured form, and existing posts should be converted without changing the
authors represented. Retire acceptance of the legacy form only in a later
gated step, after checks over source content and production-generated output
show it has no remaining dependents.

Keep the schema and its user-visible serialization as an explicit unresolved
design decision rather than choosing one implicitly in implementation. The
archive and home listing currently show no authors; determine whether that
surface is expected to expose author metadata before altering its output.

Sequence work so dual-form rendering and real production-path coverage exist
before content conversion. Convert content and update the authoring tool while
legacy support remains available, allowing a safe rollback to the prior
content form if output checks fail. The legacy-rejection step is blocked on
successful generated-output and content evidence; if evidence is incomplete
or reveals dependence, keep compatibility support and do not reject legacy
input.

### Implementation decisions and open questions

- Resolve the author schema and feed serialization before implementation;
  this is a public content and output contract.
- Decide whether archives and the home listing should display authors. Their
  shared include currently displays titles only.
- Preserve legacy rendering through the migration window. Do not infer an
  unapproved error or fallback policy for malformed structured values.
- Keep legacy rejection in the same end-to-end task but as a separately gated
  milestone; it must not be treated as an automatic consequence of converting
  the current two posts.

### Documentation

- Update the maintained authoring instructions for the supported structured
  format and transition state in the appropriate existing documentation
  location, or add concise authoring documentation where the audience and
  ownership justify it.
- Do not present the structured format as current guidance until implementation
  supports it. During transition, label any target-only instructions clearly.
- Update documentation in the implementation change that makes its claims
  true.

### Task checklist

- [ ] Decide and record the author schema and output representation.
- [ ] Baseline current generated author output and inventory all consumers.
- [ ] Add structured metadata rendering while preserving legacy output.
- [ ] Update authoring tool and migrate existing post content.
- [ ] Add production-build coverage for post pages, archive surfaces, and feed.
- [ ] Verify source content and generated output have no legacy dependencies.
- [ ] Reject legacy input only after the transition gate passes.
- [ ] Update authoring documentation to match supported behavior.

### Requirement verification

- Requirements for structured post rendering and preserving legacy output:
  run the production Eleventy build with fixtures covering legacy single-author
  content and structured single- and multi-author content; inspect/assert
  generated post pages and feed output. This does not establish that all
  repository content has been migrated.
- Requirements for archives and authoring-tool migration: exercise the
  production build through the actual archive/listing templates and verify the
  authoring tool's generated front matter against the chosen schema. This does
  not decide whether archives should expose authors; settle that decision
  first.
- Requirements for safe migration and legacy rejection: verify all maintained
  post sources use the structured form, then run the production build and
  assert author output across generated post pages, archive surfaces, and
  feed. Do not reject legacy input if either source inspection or generated
  output evidence is incomplete or fails.

### Additional implementation verification

- Run `npm test` and `npm run build` after focused production-path evidence
  passes. These are supporting checks and do not replace the transition gate.
- **Risk:** A premature legacy rejection can break unconverted content or
  downstream authoring workflows. Keep the compatibility step isolated and
  reversible until the evidence gate passes; if it fails, retain dual-form
  support and correct the migration before attempting rejection again.
