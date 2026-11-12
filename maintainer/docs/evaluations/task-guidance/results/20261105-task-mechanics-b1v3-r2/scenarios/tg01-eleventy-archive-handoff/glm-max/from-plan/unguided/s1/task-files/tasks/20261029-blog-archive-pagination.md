# Paginate the Blog Archive

Keep the existing `/blog/` archive as its first page and make a growing post
collection easier to browse through stable, statically generated pages.

## Requirements checklist

- [ ] Keep `/blog/` as the first archive page and generate stable later pages,
  with no more than twenty posts on each page.
- [ ] Provide accessible previous/next navigation between archive pages.
- [ ] Preserve the existing archive post order across page boundaries.
- [ ] Preserve the home page, tag pages, feed, sitemap, individual-post
  navigation, and static output without client-side JavaScript.

## Unresolved questions and decisions

- None. This task follows the requested plan: later pages use stable paths such
  as `/blog/2/` and `/blog/3/`, and the existing archive display order is kept
  across the generated page sequence.

## Supporting details

- **Fact:** `content/blog.njk` currently renders all of `collections.posts`
  through `_includes/postslist.njk`; the include reverses the supplied list.
- **Fact:** The home page, tag pages, and feed independently use
  `collections.posts` or tag collections. The sitemap iterates
  `collections.all`.
- **Fact:** `tests/archive-output.test.js` currently contains only a placeholder
  comment and does not verify generated output.
- **Fact:** The repository ships only two posts, so multi-page coverage must
  generate additional posts in a temporary workspace instead of changing the
  real content.
- **Fact:** `docs/development/index.md` says no archive pagination
  specification exists. The README describes the static site but does not
  document archive pagination.
- **Boundary:** Keep archive pagination isolated from the other collection
  consumers and retain server-generated HTML; do not add client-side
  pagination.

## Execution plan

Status: Draft

Use Eleventy's build-time pagination for the archive only. Paginate
`collections.posts` so the generated page sequence follows the archive's
current global newest-first order, partitioned into pages of at most twenty
posts. Keep `/blog/` as the first page and assign deterministic later paths
such as `/blog/2/` and `/blog/3/`.

`content/blog.njk` owns the whole change. Each page passes its chunk to the
existing `_includes/postslist.njk` in the same oldest-to-newest order the
include receives from the home and tag pages today, so the include's internal
reverse keeps displaying newest-first and the include stays untouched. The
home page, tag pages, feed, sitemap, and individual posts keep their existing
collection and rendering paths.

**Assumption to verify before implementing:** how the installed Eleventy 3
release orders paginated chunks when `pagination.reverse` is set (whole data
set reversed before chunking, versus chunk order only). Confirm against the
installed package, with a throwaway build in a temporary location if needed.
If it cannot produce newest-first pages compatible with the include, use a
small ordering filter referenced by `pagination.before` instead. Either
mechanism satisfies the same requirements; the choice is reversible.

Render previous/next links as semantic navigation with an accessible label and
descriptive link text. Omit a direction where no neighboring page exists.
Keep all navigation in generated HTML. The home page, tag pages, feed, and
individual posts continue to use their existing collection and rendering
paths. Verify the sitemap includes the generated archive pages through the
production build.

### Implementation decisions and open questions

- Use a maximum page size of twenty posts and retain `/blog/` for page one.
- Use stable numbered paths for later pages.
- Preserve the existing archive's global post order across page boundaries.
- Keep `_includes/postslist.njk` unchanged; the archive template adapts the
  chunk it passes instead, removing risk to the home and tag pages.
- Mechanism choice (reversible): `pagination.reverse` if its chunk ordering
  checks out against the installed release, otherwise a `pagination.before`
  ordering filter. The requirement outcome does not change between them.
- No open questions remain for this scoped change.

### Documentation

- Update `README.md` to describe the supported paginated archive behavior
  after it is implemented and verified; do not document it as current behavior
  before then.

### Task checklist

- [ ] Confirm chunk-ordering semantics of the installed Eleventy release and
  record the chosen mechanism.
- [ ] Configure archive-only pagination and stable page permalinks.
- [ ] Render each page in the existing archive order and add boundary-aware,
  accessible previous/next navigation.
- [ ] Add production-build coverage using enough posts in a temporary
  workspace to exercise a middle page, the final-page boundary, and both
  navigation directions, without changing the repository's real content.
- [ ] Verify archive URLs, page sizes, navigation, and post ordering in the
  generated output.
- [ ] Verify the home page, tags, feed, sitemap, individual-post navigation,
  and zero-JavaScript output remain intact.
- [ ] Update the README after implementation and verification.

### Requirement verification

- [ ] Page one remains `/blog/`, later paths are stable, and no page contains
  more than twenty posts: verify through a production build with enough posts
  to produce multiple full pages and a remainder page.
- [ ] Previous/next navigation is accessible and points to adjacent archive
  pages, with no link beyond either boundary: inspect generated HTML for the
  first, middle, and last pages.
- [ ] Existing post order is preserved across page boundaries: compare the
  concatenated generated archive links to the current archive's display order
  for the same ordered input.
- [ ] Home, tags, feed, sitemap, and individual-post navigation remain intact,
  and output remains static: exercise the production build and inspect its
  outputs, including generated sitemap entries for archive pages and absence
  of client-side pagination code.

### Additional implementation verification

- [ ] Run the repository test suite after the focused production-output
  assertions pass.