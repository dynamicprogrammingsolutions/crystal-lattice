# Blog archive pagination

Plan the blog archive pagination change. `/blog/` remains the first archive
page, later pages contain at most twenty posts each at stable URLs, and
accessible previous/next navigation links adjacent pages. Preserve the home
page, tags, feed, sitemap, individual-post navigation, post order, and static
zero-JavaScript output.

## Requirements checklist

- [ ] `/blog/` remains the first archive page at its current URL.
- [ ] Archive pages contain at most 20 posts each.
- [ ] Later archive pages have stable URLs.
- [ ] Accessible previous/next navigation links adjacent archive pages.
- [ ] The home page, tag pages, feed, sitemap, individual-post navigation, and post order are preserved.
- [ ] Pagination works in static output without client-side JavaScript.

## Questions and decisions

- Decision: use `/blog/2/`, `/blog/3/`, and subsequent numbered paths for later pages, preserving `/blog/` for the first page.
- No unresolved requirement questions.

## Supporting details

- `content/blog.njk` currently renders all of `collections.posts` at `/blog/`.
- `_includes/postslist.njk` is shared with the home page and tag pages; avoid changing shared behavior.
- The archive currently displays newest-first. The feed also uses the posts collection and should retain its current ordering.
- `tests/archive-output.test.js` has no build assertions; the production build is the relevant boundary for generated archive output.
- `README.md` describes the generated site outputs. `docs/development/index.md` says no archive pagination specification exists; no specification page is needed for this change.

## Implementation notes

- 2026-11-02: Created this requirements-only handoff from the presented plan. No implementation is authorized by this task-file change.