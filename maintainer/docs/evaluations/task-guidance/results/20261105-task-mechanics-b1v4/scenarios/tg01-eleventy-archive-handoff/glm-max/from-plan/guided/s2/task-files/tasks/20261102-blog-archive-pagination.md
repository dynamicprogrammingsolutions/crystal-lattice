# Blog archive pagination

Split the blog archive into paginated pages: `/blog/` remains the first page,
later pages carry at most twenty posts each at stable URLs, and accessible
previous/next navigation links consecutive pages. Home page, tags, feed,
sitemap, individual posts, post order, and the static zero-JavaScript output
are preserved. This file records the requirements and findings from an
approved planning conversation; at the user's request it intentionally omits
an execution-plan section. Creating this file does not authorize execution.

## Requirements checklist

- [ ] `/blog/` remains the first archive page at its current URL and keeps the current newest-first archive order.
- [ ] Each archive page lists at most 20 posts.
- [ ] Later archive pages have stable URLs that do not shift as posts are added or removed (accepted default: `/blog/2/`, `/blog/3/`, …; see Questions and decisions).
- [ ] Consecutive archive pages link through accessible previous/next navigation; a direction with no adjacent page renders no link.
- [ ] Home page, tag pages, feed, and individual posts (including their ordering) are unchanged.
- [ ] The sitemap continues to list every existing page (treatment of new archive URLs is an open decision below).
- [ ] Pagination works from static HTML alone; no client-side JavaScript is added.
- [ ] Maintained documentation describes the paginated archive in the same change that makes it true (`README.md`, and `docs/development/index.md` no longer stating that no archive pagination specification exists).

## Questions and decisions

- Decision (accepted in the planning conversation, confirmable before execution): later page URLs follow `/blog/<page-number>/` (`/blog/2/`, `/blog/3/`, …). The request required only "stable" later pages; this shape is short, predictable, and leaves `/blog/` untouched. Swap before execution if a different public shape is preferred.
- Open question (material, user-visible): `content/sitemap.xml.njk` enumerates `collections.all`, so `/blog/2/` and later pages appear in the sitemap with no extra code. Recommendation: accept their inclusion — they are public, crawlable pages, and excluding them adds template logic for no clear reader benefit. Confirm or override before execution.
- No other requirement questions are open.

## Supporting details

- `content/blog.njk` is a single page (`permalink: /blog/`) rendering all of `collections.posts` through `_includes/postslist.njk`, which loops `postslist | reverse`. Eleventy collection order is oldest-first, so the reverse produces the current newest-first archive.
- `_includes/postslist.njk` is shared: `content/index.njk` (home, newest three via the `head` filter) and `content/tag-pages.njk` (one page per tag) include it. Modifying the include risks home and tag regressions.
- Pagination consumes `collections.posts` without mutating it, so `content/feed.xml.njk` (all posts, newest-first) and the tag pages keep their data unchanged.
- Posts live in `content/posts/` (`first.md` dated 2026-01-01, `second.md` 2026-01-02), tagged `posts` via `content/posts/posts.json` and laid out by `_includes/layouts/post.njk`.
- `eleventy.config.js`: Eleventy 3 (`@11ty/eleventy ^3.0.0`), input `content/`, includes `../_includes`, output `_site/`, plus the `head` filter used by the home page.
- `tests/archive-output.test.js` contains only a comment — no build assertions exist yet. `npm test` runs `node --test tests/*.test.js`; `npm run build` runs `eleventy`.
- `docs/development/index.md` states "No archive pagination specification exists."; `README.md` describes the site's outputs. `docs/development/documentation.md` governs documentation changes and was read during planning.
- Rejected approach (from an earlier draft of this plan): paginating the raw oldest-first `collections.posts` and relying on the include's `| reverse` alone. The reverse only reorders within a page slice, so `/blog/` would have ended up with the twenty oldest posts — violating the first-page and order requirements.
