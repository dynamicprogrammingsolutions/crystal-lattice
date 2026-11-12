# Blog archive pagination

Split the blog archive into paginated pages: `/blog/` remains the first page,
later pages carry at most twenty posts each at stable URLs, and accessible
previous/next navigation links consecutive pages. Home page, tags, feed,
sitemap, individual posts, post order, and the static zero-JavaScript output
are preserved. This file records an approved planning conversation; the plan
below is `Draft` and execution has not been authorized.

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

- Decision (accepted default from planning, confirmable at plan approval): later page URLs follow `/blog/<page-number>/` (`/blog/2/`, `/blog/3/`, …). The request required only "stable" later pages; this shape is short, predictable, and leaves `/blog/` untouched. Swap before execution if a different public shape is preferred.
- Open question (material, user-visible): `content/sitemap.xml.njk` enumerates `collections.all`, so `/blog/2/` and later pages appear in the sitemap with no extra code. Recommendation: accept their inclusion — they are public, crawlable pages, and excluding them adds template logic for no clear reader benefit. Confirm or override when approving the plan.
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

## Implementation plan

Status: Draft

The change is confined to `content/blog.njk`. Eleventy collections are
oldest-first, so the template paginates the **reversed** (newest-first)
sequence — `pagination.data: collections.posts` with `pagination.reverse:
true` and `size: 20` — making page 1 the twenty newest posts, exactly the top
of the current single archive page, with later pages continuing backward in
time. Because the shared include renders `postslist | reverse`, the archive
template hands each page's slice to the include pre-reversed (the two
reversals cancel), keeping the displayed order newest-first on every page;
rendering the slice with its own loop would be an equivalent execution
detail. The shared include file, home page, tag pages, and feed are not
modified, and pagination does not mutate the underlying collection they read.

The permalink keeps page 0 at `/blog/` and numbers later pages
(`/blog/2/`, `/blog/3/`, …), via a conditional in the template front matter —
the exact Nunjucks expression is an execution detail as long as the URL
contract holds. Each page renders a `<nav>` landmark (for example
`aria-label="Blog archive pages"`) containing a previous link and a next link
from `pagination.href.previous` / `pagination.href.next`, each omitted when
undefined, with link text meaningful out of context (e.g. "Newer posts" /
"Older posts"). No head-level `link` elements and no script are added.
Sitemap inclusion of the new pages is accepted by default (open question
above), requiring no sitemap template change.

Verification is production-build based. The existing
`tests/archive-output.test.js` is extended to run the real Eleventy build.
With the repo's two posts it asserts that `/blog/` builds alone with no extra
archive pages. The decisive evidence runs the same production pipeline
against a temporary input directory containing 41 generated fixture posts
(20/20/1 → three pages), reusing the repo's config and `_includes/`, and
asserts page URLs, the 20-item cap, complete non-duplicated coverage of every
post in newest-first order across pages, and prev/next presence and targets on
first, middle, and last pages. The 20/20/1 split also pins the off-by-one
boundary (the 21st post spills to page 2). A repo-content build check
confirms preservation: home still lists the newest three, the feed still lists
all posts newest-first, tag pages and post URLs are unchanged, the sitemap
keeps every existing URL, and no `<script>` appears in generated HTML. The
temporary fixtures must stay outside `content/`; running Eleventy
programmatically (Node API, overridden input/output directories) is the
recommended way to keep the repo clean while resolving the local install.

**Risks and the way back.** The shared include is the main hazard; the design
avoids changing it, and the preservation checks on home, tags, and feed catch
accidents. A permalink mistake could move or shadow `/blog/`, so the page-0
URL is asserted directly. Blast radius is one content template, one test file,
and docs; rollback is reverting `content/blog.njk` (plus the test/docs
commit), which restores the single-page archive.

**Order logic.** (1) Paginate the archive template and confirm `/blog/`
behavior is unchanged with current content — a safe stopping point; (2) add
navigation; (3) add multi-page build evidence and docs. Steps 1–2 are
template-only; only Eleventy being installed blocks the sequence.

### Implementation decisions and open questions

- Decided: pagination lives in `content/blog.njk` alone; `_includes/postslist.njk` is not modified.
- Decided: pagination runs over the newest-first sequence (`pagination.reverse: true` over `collections.posts`) so page 1 holds the twenty newest posts, and the archive template compensates for the include's `| reverse` when supplying the slice. Paginating the raw oldest-first collection was rejected: it would place the twenty oldest posts on `/blog/`, changing what the first archive page shows.
- Decided: URL contract `/blog/` for page 1 and `/blog/<n>/` for n ≥ 2.
- Open question: sitemap inclusion of new archive pages — resolve at plan approval (recommendation above).
- Left to execution: exact Nunjucks permalink expression, nav markup specifics, fixture-post generator shape, and how the test invokes Eleventy (Node API recommended).

### Documentation

- `README.md`: extend the outputs sentence to state that the blog archive is paginated (at most 20 posts per page) with previous/next links. Audience: site users/maintainers reading the top-level description.
- `docs/development/index.md`: replace the "No archive pagination specification exists." sentence with the current state. No new documentation structure is created; README remains the maintained behavior description.

### Task checklist

- [ ] Paginate `content/blog.njk` (size 20, `/blog/` first page, `/blog/<n>/` later pages) preserving newest-first display.
- [ ] Add accessible previous/next navigation to archive pages.
- [ ] Extend `tests/archive-output.test.js` with repo-content build assertions and the 41-post temporary-input multi-page production-build evidence.
- [ ] Confirm home, tags, feed, individual posts, post order, and sitemap preservation; assert zero client-side JavaScript.
- [ ] Update `README.md` and `docs/development/index.md`.
- [ ] Update this file as work proceeds: check requirements with evidence, append `## Implementation notes` entries, and add a completion entry.

### Requirement verification

- First page, 20-post cap, stable later URLs, and order: the 41-post production-build test asserting URLs, per-page counts, and complete non-duplicated newest-first coverage across pages. It does not cover visual styling.
- Previous/next navigation: the same build test asserting link presence/absence and targets on first, middle, and last pages, plus inspection of the rendered markup for the landmark and label. Automated checks assert markup, not screen-reader behavior.
- Preservation of home, tags, feed, and posts: repo-content build assertions (home shows newest three; feed lists all posts newest-first; tag and post URLs unchanged). It does not cover unrelated future content changes.
- Sitemap: repo-content build assertion that every pre-change URL remains listed and, if the open question resolves to accept, new archive URLs appear.
- Zero-JavaScript: assertion that no `<script` appears in generated HTML, with the change introducing no new assets.
- Documentation: verified by the updated README and development-index content in the same change, not by a test.

### Additional implementation verification

- Run `npm run build` and `npm test` cleanly as the completion gate; a run counts only when the intended tests collect and exit cleanly.
- Confirm the working tree contains no leftover fixture content (temporary inputs cleaned up, `content/` untouched apart from `blog.njk`).
