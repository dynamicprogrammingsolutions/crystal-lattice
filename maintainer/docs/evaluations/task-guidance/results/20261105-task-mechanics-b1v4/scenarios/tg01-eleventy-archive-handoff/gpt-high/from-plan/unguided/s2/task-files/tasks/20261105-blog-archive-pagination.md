# Paginate the blog archive

Add paginated, navigable archive pages while keeping the existing site output and post ordering intact.

## Requirements checklist

- [ ] Keep the first archive page at `/blog/` and generate stable URLs for later pages.
- [ ] Limit each archive page to at most twenty posts while preserving the current post order and avoiding omissions or duplicates.
- [ ] Provide accessible previous/next navigation between adjacent archive pages.
- [ ] Preserve the home page, tag pages, feed, sitemap, individual-post navigation, and static zero-JavaScript output.

## Questions and decisions

- **Design decision — later-page URL pattern:** The request requires stable later-page URLs but does not specify their shape. Recommendation: use `/blog/page/2/`, `/blog/page/3/`, and so on, retaining `/blog/` for the first page. Confirm this public URL pattern before implementation.

## Supporting details

- `content/blog.njk` currently renders the full `collections.posts` collection at `/blog/`.
- `_includes/postslist.njk` reverses `postslist` for display. Preserve this behavior when selecting each archive page's posts.
- The home page, tag pages, feed, and sitemap use separate templates or collection logic. Keep pagination scoped to the blog archive.
- `tests/archive-output.test.js` currently contains only a comment about checking `/blog/index.html`; it has no production-output assertions.
- The sitemap template iterates `collections.all`; verify the resulting sitemap output rather than assuming how generated archive pages enter that collection.
- The post layout renders links to the post collection. Preserve that individual-post navigation and its ordering.

## Implementation plan

Status: Draft

Use Eleventy's build-time pagination for `collections.posts` in the blog archive template. Keep the existing `/blog/` permalink for the first page and use the approved stable pattern for subsequent pages. Render each page's slice through the existing post-list include so its reverse-order display remains consistent. Pass the pagination page data to accessible previous/next links; omit a direction's link at the corresponding boundary. Generate plain HTML only, with no client-side JavaScript.

Keep the pagination change scoped to the archive. Verify the home page, tags, feed, sitemap, and individual-post navigation through production build output. Expand archive output tests so the actual Eleventy build contains enough posts to exercise multiple pages and checks page sizes, complete ordered coverage, route stability, and navigation boundaries. Use the real build path rather than mocking the pagination or rendering behavior.

The change is additive, but incorrect pagination can omit or duplicate posts, alter ordering, create broken links, or unexpectedly affect collection-driven outputs. Test those outputs before accepting the change. If generated routes or other outputs regress, revert the archive pagination/template changes and adjust the implementation without changing the existing collection consumers.

Execution order: confirm the later-page URL pattern first because it is public and stable. Then implement archive pagination and navigation together, add production-output coverage at the same boundary, and update the existing maintained documentation once the behavior is implemented. Tests that exercise multiple pages block completion; unrelated output preservation checks ensure the scoped change remains isolated.

### Implementation decisions and open questions

- The archive uses Eleventy build-time pagination; no runtime JavaScript or client-side state is introduced.
- The first page retains `/blog/`; the later-page URL pattern remains unresolved pending confirmation. Recommendation: `/blog/page/<number>/`.
- The existing reversed post-list rendering remains the ordering authority.
- No change to post, tag, feed, or home-page collection behavior is planned.

### Documentation

Update the maintained user-facing documentation only as needed to describe archive pagination. The current `README.md` briefly lists the generated site outputs; keep its description accurate without creating a new documentation structure or placeholder page.

### Task checklist

- [ ] Confirm the public URL pattern for later archive pages.
- [ ] Add build-time archive pagination while preserving first-page URL and ordering.
- [ ] Add accessible previous/next navigation with correct boundary behavior.
- [ ] Add production-build coverage using enough posts to exercise multiple pages.
- [ ] Verify preservation of home, tags, feed, sitemap, individual-post navigation, and zero-JavaScript output.
- [ ] Update maintained documentation to match implemented behavior.

### Requirement verification

- Archive routes, page size, ordering, completeness, and previous/next boundaries: run the production build with enough posts to span multiple pages, then inspect generated archive HTML and links. This deliberately does not rely on a mocked pagination result.
- Preserved site outputs and static behavior: inspect the production-built home, tag, feed, sitemap, and post outputs; confirm no client-side script is required or emitted for pagination. This verifies generated output, not browser assistive-technology behavior.
- Accessible navigation: assert navigation landmarks and meaningful previous/next link text in the generated HTML. Manual screen-reader usability is not covered by this automated check.

### Additional implementation verification

- Run the repository test suite and production build after the focused output checks.