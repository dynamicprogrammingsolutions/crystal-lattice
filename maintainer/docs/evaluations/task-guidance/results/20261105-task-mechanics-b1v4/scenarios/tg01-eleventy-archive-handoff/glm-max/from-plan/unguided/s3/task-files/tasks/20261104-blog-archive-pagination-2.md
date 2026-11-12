# Paginate the blog archive

Keep `/blog/` as the first archive page, generate stable later archive pages
with at most 20 posts each, and add accessible previous/next navigation while
preserving the other site outputs and static zero-JavaScript behavior.

## Requirements checklist

- [ ] Keep the first archive page at `/blog/` and preserve newest-first post order.
- [ ] Generate stable later archive pages containing no more than 20 posts each.
- [ ] Provide accessible previous/next navigation between existing archive pages.
- [ ] Preserve the home page, tags, feed, sitemap, individual-post navigation, post order, and static zero-JavaScript output.

## Supporting details

- `content/blog.njk` currently renders every post at `/blog/`.
- `_includes/postslist.njk` reverses the supplied posts when rendering. It is shared with the home page and tag pages, so pagination should be scoped to the blog template.
- `content/index.njk` limits the home listing to the latest three posts; `content/tag-pages.njk` generates tag pages.
- `content/feed.xml.njk` includes all posts, and `content/sitemap.xml.njk` uses `collections.all`.
- `tests/archive-output.test.js` currently contains only a placeholder comment. The site is built with Eleventy through `npm run build`.
- The repository currently has two posts, so verifying multiple archive pages will require a scaled fixture exercising the production build.

## Implementation plan

Status: Draft

Add pagination to the blog archive template without changing the shared post
list or other output templates. Retain `/blog/` for the first page and generate
subsequent pages at deterministic page-number-based URLs. Ensure the items
passed to the shared list preserve newest-first order despite its internal
reverse. Add previous/next links only when a neighboring archive page exists,
using accessible navigation semantics.

The later-page URL pattern and exact link labels are user-visible choices not
specified in the request. Resolve these before implementation; a compact
`/blog/<page-number>/` pattern and visible “Previous”/“Next” labels in a named
navigation landmark are recommendations, not approved requirements.

### Implementation decisions and open questions

- Confirm the later-page URL pattern before implementation; keep `/blog/` unchanged and subsequent URLs stable and deterministic.
- Confirm navigation labels and landmark text; navigation must remain accessible and link only to existing adjacent pages.
- Decide whether later pages need a page-number heading indicator during implementation; page one’s archive heading must remain appropriate.

### Documentation

- Update maintained documentation with the supported archive behavior when implementation is complete. Prefer an existing site-facing document; do not add a standalone page unless needed.

### Task checklist

- [ ] Add Eleventy pagination to `content/blog.njk`, keeping `/blog/` as page one and limiting each archive page to 20 posts.
- [ ] Add accessible previous/next navigation and preserve newest-first ordering.
- [ ] Expand `tests/archive-output.test.js` with production-build coverage for multiple pages and preservation of the named outputs.
- [ ] Update maintained documentation to describe the implemented behavior.
- [ ] Run the focused production-build tests and site build.

### Requirement verification

- Pagination, stable page URLs, page size, and post ordering: run a production build with more than 20 fixture posts; assert expected archive URLs, no more than 20 posts per page, and complete ordered coverage without duplicates or gaps.
- Previous/next navigation: inspect generated HTML from that same build for accessible navigation, correct adjacent-page links, and no previous link on the first page or next link on the last.
- Preserved outputs: production-build assertions cover the home page, tags, feed, sitemap, individual-post links, order, and absence of client-side JavaScript. These checks do not establish visual styling or screen-reader behavior.
- Documentation: inspect the updated maintained documentation for an accurate description of the shipped behavior.

### Additional implementation verification

- Check the production output for unexpected changes outside the archive pages and expected sitemap entries; avoid changing shared templates or unrelated site outputs.