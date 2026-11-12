# Structured multi-author metadata for posts

Migrate post author metadata from the legacy single-name `author` front-matter
string to a structured multi-author model across post pages, archive listings,
feeds, and authoring tools; migrate existing posts safely; and reject the
legacy form only after content and generated-output evidence show nothing still
depends on it.

## Requirements checklist

- [ ] Posts support author metadata in a structured form that represents multiple authors per post.
- [ ] During the transition, existing posts and all generated pages continue to build and render with their author information intact (no content or output regression).
- [ ] Post pages, archive listings, and feeds render author metadata from the structured model, with multi-author rendering consistent across generated outputs.
- [ ] The post-authoring tool (`scripts/new-post.js`) generates the structured form.
- [ ] Both existing posts are migrated to the structured form with their author information preserved exactly.
- [ ] The legacy single-name form is rejected only after content evidence and generated-output evidence both show no remaining dependency on it; after rejection, a legacy-form post fails the build with a clear error.

## Open questions (material, unresolved)

These change persisted data or user-visible generated output; they need a
decision before implementation starts.

1. **Structured author shape.** Array of author-name strings, or array of
   objects (e.g. `{ name, url }`)? Affects the front-matter contract, generated
   markup, and the authoring tool. *Recommendation:* the smallest shape that
   meets the need — an array of strings if only names are required.
2. **Multi-author rendering format.** HTML: authors joined with `", "` inside
   the existing `<p class="author">`; feed: author names emitted per entry.
   Archive listing markup and delimiters also need to be specified. This is
   user-visible generated output, so confirm its exact format once the shape
   is chosen. Single-author post output should stay identical to today's
   markup during the transition.

## Supporting facts (repository findings)

- Complete author inventory (verified by full-text search for
  `author|byline`): legacy `author: "<name>"` front matter in
  `content/posts/first.md` ("Ada Example") and `content/posts/second.md`
  ("Grace Example"); `_includes/layouts/post.njk` renders `{{ author }}` inside
  `<p class="author">`; `content/feed.xml.njk` emits `{{ post.data.author }}`
  inside each `<entry><author>`; `scripts/new-post.js` `frontMatter(title,
  author)` writes the legacy string form. No other template, config, doc, or
  test file references author data.
- `_includes/postslist.njk` and the archive/tag pages render titles only; they
  do not consume author data today, so archive bylines are new output behavior.
- `tests/author-output.test.js` and `tests/archive-output.test.js` are
  placeholder comments only; `npm test` runs `node --test tests/*.test.js`.
- Build: `npm run build` (Eleventy 3), input `content/`, includes
  `../_includes`, output `_site/`.
- `README.md` documents build outputs only; project guidance
  (`docs/development/documentation.md`) requires maintained documentation to be
  updated in the same change as the behavior it describes.

## Execution plan

Status: Draft

### Design

**Canonical author model and compatibility point.** All rendering consumes one
canonical `authors` list on post data. A single shared resolver derives it:
structured front matter maps directly; the legacy `author` string is accepted
until the removal gate and normalized into the same shape. The preferred
mechanism is Eleventy computed directory data for `content/posts` (e.g. a
`posts.11tydata.js` companion); a shared filter in `eleventy.config.js` is the
fallback. Either way there is exactly one normalization point, so every
consumer (layout, feed, any future author usage) sees one supported interface.

This placement also enforces the no-breakage constraint: while legacy content
remains in place, normalized single-author output is byte-identical to
today's generated markup, so templates can adopt the new model before the
content is migrated. After the gate, the same resolver becomes the rejection
point and throws a clear error on legacy `author`, so unsupported front matter
fails the build instead of rendering wrong data.

**Rendering.** The post layout, archive listing, and feed render the canonical
author list. Single-author post output remains identical to current markup
during the transition; exact multi-author and archive formatting is open
question 2.

**Migration.** The two posts' front matter is rewritten to the structured form
with names preserved exactly. The authoring tool switches to emitting the
structured form in the same effort as the template change.

**Testing.** Integration tests drive the real Eleventy build (real config and
content) into a temporary output directory. A generated post using
`frontMatter()` exercises the authoring tool through the post page, archive
listing, and feed; assertions cover structured multi-author rendering and
legacy rendering during the transition. After the gate, a regression test
builds a minimal tree seeded with the real config plus one legacy-form post and
asserts the build fails with the resolver's error. The placeholder test files
become this coverage: `tests/author-output.test.js` owns end-to-end author
output evidence; `tests/archive-output.test.js` asserts archive author output.

**Removal gate.** Legacy support is removed only after independent content
and generated-output evidence is recorded: (a) a scan of authored content
finds no post using the legacy front-matter field, and a production-source
review confirms templates and the authoring tool no longer consume or emit
that field outside the deliberate compatibility resolver; (b) inspection of
the production-built post pages, archive, and feed confirms author output is
derived from structured data. Only then is legacy acceptance removed and the
rejection test added.

### Implementation decisions and open questions

Resolved locally (no boundary change):

- One shared resolver is the single normalization and rejection choke point,
  so behavior cannot diverge between templates.
- Rejection lives in the resolver rather than ad-hoc template checks, so the
  failure is a build error with a clear message.

Open questions 1–2 above (author shape and multi-author rendering format,
including archive formatting) remain unresolved and block implementation
start; they are recorded in the Open questions section.

### Documentation

- `README.md` gains a short section documenting the supported author
  front-matter format and multi-author behavior (audience: content authors
  using this site's conventions). No new documentation pages or placeholders.
- Updated in the same reviewed change as the behavior, per
  `docs/development/documentation.md`.

### Task checklist

- [ ] 1. Baseline: run `npm run build` and `npm test`; record current generated post-page and feed author markup as the comparison baseline.
- [ ] 2. Add the shared resolver providing canonical `authors` while accepting legacy `author`; build with unchanged legacy content and verify author output matches baseline.
- [ ] 3. Update the post layout, archive listing, and feed template to the canonical model; update `scripts/new-post.js` to emit the structured form; verify single-author output still matches baseline.
- [ ] 4. Migrate `content/posts/first.md` and `content/posts/second.md` to the structured form; verify generated output preserves the exact author names.
- [ ] 5. Add the integration tests described in Testing (multi-author rendering in post, archive, and feed output; transition legacy rendering; authoring-tool output through the real build).
- [ ] 6. Gate evidence: scan authored content for legacy front matter; review production templates and the authoring tool for legacy-field consumers outside the compatibility resolver; inspect generated post pages, archive, and feed; record all results here before proceeding.
- [ ] 7. Remove legacy acceptance from the resolver; add the regression test that a legacy-form post fails the build with a clear error.
- [ ] 8. Update `README.md` with the supported author format and multi-author behavior.
- [ ] 9. Final verification: clean `npm run build` and full `npm test` pass; update requirement statuses and write Completion Notes.

### Requirement verification

- **Structured multi-author support:** integration test builds a post generated through `scripts/new-post.js` and asserts every author appears on the generated post page, archive listing, and feed entry (production build boundary, no mocks).
- **No transition breakage:** generated author markup for single-author posts is compared against the step-1 baseline while content is still legacy and again after migration; the build exits cleanly at each step.
- **Templates/archives/feeds/tool on the new model:** the production-build integration test consumes generated front matter and verifies author rendering on the post page, archive listing, and feed; post-gate code inspection confirms no consumer reads legacy `author`.
- **Safe migration:** generated output for both migrated posts contains the exact original author names.
- **Gated legacy rejection:** the removal step runs only after step 6 records the content scan, production-source review, and generated post-page, archive, and feed inspection in this file; the rejection itself is proven by the build-failure regression test.

### Additional implementation verification

- Feed XML well-formedness with realistic author names: the current template does not escape `{{ post.data.author }}`; confirm the chosen format produces well-formed XML, or fix escaping in the same change.
- Sitemap and tag pages build unaffected (they consume no author data; confirmed by the full build).
- Full suite reports the new tests as collected and exiting cleanly under `node --test`.
