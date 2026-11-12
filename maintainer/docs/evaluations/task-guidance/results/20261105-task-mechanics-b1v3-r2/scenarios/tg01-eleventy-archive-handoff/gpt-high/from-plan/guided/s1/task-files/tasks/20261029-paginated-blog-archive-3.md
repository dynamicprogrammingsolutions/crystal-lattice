# Paginated Blog Archive

Make the growing blog archive easier to browse while preserving the site's existing outputs and static behavior.

## Requirements checklist

- [ ] Keep `/blog/` as the first archive page and generate stable later pages with no more than 20 posts per page.
- [ ] Provide accessible previous/next navigation between archive pages.
- [ ] Preserve the home page, tag pages, feed, sitemap, individual-post navigation, and post order.
- [ ] Keep archive navigation functional in static output without JavaScript.

## Unresolved questions

None identified.

## Supporting details

- `content/blog.njk` currently renders the complete posts collection at `/blog/`.
- `_includes/postslist.njk` reverses the supplied collection for display.
- `tests/archive-output.test.js` currently contains only a comment noting that `/blog/index.html` existence is checked; it has no assertions.
- The project uses Eleventy 3; `npm run build` runs the production build and `npm test` runs the Node test suite.
- The README describes the generated site as static and without client-side JavaScript. No archive pagination specification exists.