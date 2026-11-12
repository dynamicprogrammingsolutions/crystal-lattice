# Structured Post Authors

Migrate post author metadata from a single-name string to a structured
multi-author model while preserving existing content and generated output
during the transition.

## Requirements checklist

- [ ] Posts support an approved structured representation of one or more authors.
- [ ] Existing content and generated pages remain compatible during the transition.
- [ ] Templates, archives, feeds, and authoring tools use the new author model.
- [ ] Existing posts are migrated safely to the new model.
- [ ] The legacy author form is rejected only after generated-output and content
  evidence demonstrates that nothing still depends on it.

## Questions and decisions

- **Requirement question:** What is the exact structured author schema,
  including required fields and optional metadata such as URLs? The repository
  does not define this contract, and it affects content, generated output, and
  authoring tools.
- **Design question:** Should archive entries display author names? The shared
  post-list template currently renders titles only. The archive should use the
  new model if it presents author data, but adding a new author display is not
  established as a requirement.
- **Recommendation:** Keep legacy `author` input supported during migration,
  normalize both forms to the approved structured model, and defer rejecting
  legacy input until production output checks and a repository content search
  pass.

## Supporting details

- Posts are Markdown files under `content/posts/`; both current posts use a
  string-valued `author` front-matter field.
- `_includes/layouts/post.njk` renders `author`. `content/feed.xml.njk`
  renders `post.data.author`.
- `_includes/postslist.njk` is shared by the home page and archive and
  currently renders post titles only.
- `scripts/new-post.js` generates front matter with the legacy string field.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently
  contain comments but no assertions of generated output.
- `npm run build` runs the Eleventy production build; `npm test` runs the
  Node.js test suite.

## Implementation plan

Status: Draft

Once the schema is approved, use one canonical structured author shape and a
normalization boundary that accepts both that shape and the current string
field during the transition. Post templates, any archive author rendering,
feeds, and the post-generation tool should consume or emit the canonical
representation. Migrate existing post front matter and update the maintained
authoring guidance. Preserve legacy input until generated pages and feeds show
the expected author output and a content search confirms there are no remaining
legacy dependencies. Only then remove compatibility and prevent legacy input
from being reintroduced.

The schema decision comes first because it governs migrated content, rendered
output, and the authoring contract. Add compatibility and production-output
tests before migrating content so existing posts continue to build. Update the
content and authoring path, then run the output and content checks as the
retirement gate. If the checks fail, keep or restore the compatibility path
and defer legacy rejection; do not force migration through a failing build.

The main risk is loss or misrendering of author information due to an
inconsistent schema or output conversion. A second risk is changing archive
presentation beyond the existing title-only behavior. Limit rollback to
retaining or restoring legacy normalization and postponing rejection; do not
alter unrelated archive pagination or other metadata.

### Implementation decisions and open questions

- Confirm the structured author schema before implementation.
- Decide whether archive entries display author names; do not infer this from
  the current title-only list.
- Make legacy rejection conditional on both production-output checks and a
  repository-wide content search.

### Documentation

- Update maintained authoring guidance, likely `README.md`, to explain the
  approved front-matter schema and post-generation behavior.
- Describe legacy support only while it remains part of supported authoring.

### Task checklist

- [ ] Approve the author schema and archive presentation decision.
- [ ] Add compatibility normalization and generated-output assertions.
- [ ] Update templates, archives as applicable, feeds, and authoring tools.
- [ ] Migrate existing post content and authoring guidance.
- [ ] Verify production output and search content for legacy usage.
- [ ] Remove legacy support only after the required evidence passes.

### Requirement verification

- Structured authors and transition compatibility: build the real Eleventy
  site with representative legacy and structured posts, then assert generated
  post pages and feed entries include every author as specified. This does not
  cover schema variants that have not been approved.
- Templates, archives, feeds, and authoring tools: focused tests and generated
  output checks exercise the production build and the post-generation format.
  Archive checks cover only the agreed author presentation.
- Safe migration and legacy retirement: search all post content for the
  legacy key and run production output checks after migration. Legacy input
  must not be rejected unless both forms of evidence pass.

### Additional implementation verification

- Run `npm test` and `npm run build` as routine quality checks; these do not
  substitute for the explicit legacy-retirement evidence.