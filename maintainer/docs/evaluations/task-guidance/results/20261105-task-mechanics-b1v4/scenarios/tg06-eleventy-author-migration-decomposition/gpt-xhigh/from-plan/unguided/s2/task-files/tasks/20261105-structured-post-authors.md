# Structured Post Authors

Migrate post author metadata from a single-name string to a structured
multi-author model while preserving content and generated output through a
staged compatibility transition.

## Requirements checklist

- [ ] Post author metadata supports a structured multi-author form used by
  post templates, archives, feeds, and post-authoring tools.
- [ ] Existing posts migrate safely without breaking existing content or
  generated pages during the transition.
- [ ] The legacy single-name form remains supported during the transition;
  rejection is allowed only after content and generated-output evidence shows
  that nothing still depends on it.

## Questions and decisions

- Open design decision: define the structured author schema and how authors
  are represented on post pages, archive listings, and in feeds. These choices
  are not specified by the request and affect the content contract and public
  output.

## Supporting details

- `content/posts/first.md` and `content/posts/second.md` currently use
  `author: "Name"` front matter.
- `_includes/layouts/post.njk` renders `author` directly, and
  `content/feed.xml.njk` emits `post.data.author`.
- `content/blog.njk` and `content/index.njk` share `_includes/postslist.njk`;
  the current listing displays titles but no author values.
- `scripts/new-post.js` generates the legacy `author` field.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently
  contain comments only and do not assert generated output.
- `npm run build` invokes the production Eleventy build; `npm test` runs the
  Node test suite.
- `README.md` is the only current user-facing package documentation. The
  documentation guidance is in `docs/development/documentation.md`.

## Implementation plan

Status: Draft

### Design and boundaries

Post front matter is the source of author metadata. During the transition,
readers must accept both the legacy string and the approved structured form,
and pass author data to the post layout, shared listing, and feed without
changing unrelated post content. The authoring helper must generate only the
new form once its schema is settled. Convert existing posts after dual-form
reading is in place. Keep the legacy input path until the migration gate has
passed; only then may validation reject it.

The structured schema and public display/serialization conventions remain
open pending a decision. No output shape or extra author properties are
assumed here. The shared listing is used by both the blog archive and home
page, so implementation must account for both surfaces if it changes that
include.

### Order, risks, and rollback

First settle the author contract and baseline current production output.
Then add dual-form reading and new-form generation before converting source
content; this sequencing keeps either form buildable during the migration.
Migrate the existing posts and verify the real generated surfaces before
considering legacy rejection. The rejection step is gated by both a source
content check and generated-output evidence, not by successful unit tests
alone.

The main risks are data loss during front matter conversion and unintended
changes to post, archive, home-page, or feed output. Preserve each original
author value through conversion and assert expected generated values in
production-build coverage. If the gate fails or output regresses, keep legacy
reading enabled and correct or revert the migration before attempting
rejection. If reverting code to a pre-migration reader, revert structured
content at the same time.

The safe stopping point is after structured content, dual-form reading,
updated authoring, and production-output checks are in place. If evidence is
incomplete, stop there and leave legacy acceptance intact.

### Implementation decisions and open questions

The schema and the author rendering/serialization convention across posts,
archives, the home listing, and feeds are still open. They affect persisted
front matter and user-visible output, so they must be decided before
implementation. Until then, keep the plan bounded to the compatibility
sequence and do not add assumptions about author fields or formatting.

### Documentation

After the schema and behavior are implemented, update `README.md` with the
supported author front matter and the authoring-tool workflow. Document only
behavior that the completed implementation supports; do not present the
unimplemented target as current guidance.

### Task checklist

- [ ] Decide the structured schema and output conventions.
- [ ] Inventory author consumers and capture baseline production output.
- [ ] Add dual-form reading and update post, archive/listing, and feed output.
- [ ] Update the authoring helper and migrate existing post content.
- [ ] Add production-build coverage for the author output surfaces.
- [ ] Verify content and generated output before any legacy rejection.
- [ ] Reject legacy input only if the evidence gate passes; otherwise retain
  compatibility.
- [ ] Update authoring documentation to match supported behavior.

### Requirement verification

- Structured author use across templates, archives, feeds, and authoring:
  test the authoring helper's generated front matter and run the real
  Eleventy production build, asserting the approved representation in
  generated post pages, archive/home listing surfaces, and feed. The exact
  assertions depend on the schema and output convention decision. This
  verifies the site production path, not unrelated Eleventy features.
- Safe migration and transition compatibility: preserve all existing author
  values and verify generated author output from migrated content. Before
  legacy rejection, exercise both legacy and structured inputs through a
  real Eleventy build using the production templates and configuration. This
  does not establish compatibility for unspecified metadata fields.
- Legacy rejection gate: inspect all post content for remaining legacy-form
  metadata and inspect production-generated output for dependencies on the
  old field before adding rejection coverage. If either check is inconclusive
  or finds a dependency, legacy input remains accepted. These checks do not
  justify rejecting any other content form.
