# Paginated blog archive

Keep the blog archive easy to browse as the number of posts grows, while preserving existing site outputs and static behavior.

## Requirements checklist
- [ ] Keep `/blog/` as the first archive page and limit every archive page to at most 20 posts.
- [ ] Generate stable URLs for later archive pages and accessible previous/next navigation.
- [ ] Preserve the home page, tags, feed, sitemap, individual-post navigation, post order, and static zero-JavaScript output.

## Unresolved questions and decisions
- No unresolved requirement questions identified.
- **Decision:** Use numbered trailing-slash URLs for pages after the first, such as `/blog/2/` and `/blog/3/`, preserving `/blog/` for the first page.

## Research and supporting facts
- `content/blog.njk` currently renders the complete posts collection at `/blog/`.
- `_includes/postslist.njk` reverses its input before rendering; preserve this existing display order.
- `tests/archive-output.test.js` currently contains only a note that the production build checks for `/blog/index.html`; it has no assertions.
- `package.json` defines `npm test` as `node --test tests/*.test.js` and `npm run build` as `eleventy`.
- The README describes the production outputs and their no-client-JavaScript behavior. No archive pagination specification exists.

## Execution plan
Status: Draft

Configure Eleventy pagination for the posts collection, with a page size of 20 and the existing archive template rendering each slice. Keep page one at `/blog/` and use `/blog/2/`, `/blog/3/`, and so on for later pages. Retain the existing reverse-for-display behavior so pagination does not change post order. Add a semantic navigation landmark with descriptive previous/next link text, rendering only links for pages that exist. Generate the archive as static output without client-side JavaScript.

### Implementation decisions and open questions
- Keep pagination scoped to the blog archive; do not paginate tags, the home page, or other collections.
- Use numbered trailing-slash URLs for later pages as the stable URL scheme.
- No unresolved implementation questions identified.

### Documentation
- Update the README’s current behavior description to document the 20-post page limit and numbered later archive pages.

### Task checklist
- [ ] Configure paginated archive output while preserving `/blog/` and display order.
- [ ] Add accessible conditional previous/next navigation.
- [ ] Expand production-build tests for archive pages and preserved outputs.
- [ ] Update the README to describe the supported archive behavior.

### Requirement verification
- Verify through a production build that `/blog/` and numbered later pages are generated, contain at most 20 posts, and retain the existing display order.
- Verify generated navigation links point to the correct adjacent pages, omit unavailable directions at the ends, and use accessible semantic markup.
- Verify the home page, tag pages, feed, sitemap, and individual-post navigation still build with their expected content and ordering.
- Verify generated output contains no client-side JavaScript required for archive navigation.

### Additional implementation verification
- Run `npm test` and `npm run build`; inspect the generated archive output.