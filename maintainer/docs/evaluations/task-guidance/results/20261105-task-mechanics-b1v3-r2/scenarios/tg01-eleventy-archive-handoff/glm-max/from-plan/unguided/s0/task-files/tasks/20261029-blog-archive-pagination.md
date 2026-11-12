# Blog archive pagination and accessible navigation

Split the blog archive (`/blog/`) into stable static pages of at most 20 posts each, with
accessible previous/next navigation, while preserving the home page, tags, feed, sitemap,
individual-post navigation, post order, and the zero-JavaScript static output. Planning only;
execution is not yet approved.

## Requirements checklist

- [ ] `/blog/` remains the first archive page and still shows the newest posts first, as it does today.
- [ ] Later archive pages are generated as static pages at stable URLs (`/blog/2/`, `/blog/3/`, …), each containing at most 20 posts.
- [ ] Archive pages have accessible previous/next navigation between consecutive pages; the unavailable direction is omitted on the first and last page.
- [ ] Home page output is unchanged.
- [ ] Tag pages are unchanged.
- [ ] Feed generation and output are unchanged.
- [ ] Sitemap generation is unchanged; it continues to enumerate generated pages (the new archive URLs appear as a natural consequence).
- [ ] Individual post pages and the existing links to them are unchanged.
- [ ] Post order is preserved: newest-first within the archive, pages progressing from newest to oldest.
- [ ] Output remains static HTML with zero client-side JavaScript.
- [ ] Production-build test evidence covers the new pagination behavior and preservation regressions (approved testing policy in `AGENTS.md`).
- [ ] Maintained documentation describes the paginated archive in the same change as the code (approved documentation policy in `AGENTS.md`).

## Questions and decisions

No unresolved requirement questions. The following decisions were approved when the plan was
presented (2026-10-29) and change user-visible outcomes:

- Page size is 20 posts maximum per page (user-specified).
- URL scheme: page 1 is `/blog/`; page N+1 is `/blog/{N+1}/`.
- Partition direction: `/blog/` shows the newest 20 posts and later pages continue toward the
  oldest. This follows necessarily from keeping `/blog/` as the first page while preserving the
  current newest-first order; putting the oldest posts on page 1 would change what `/blog/`
  displays today.
- Navigation uses plain hyperlinks (`rel="prev"` / `rel="next"`, descriptive text, labelled
  `<nav>`) with no JavaScript.

## Supporting details

Repository facts established during investigation (2026-10-29):

- The archive is a single template, `content/blog.njk` (`permalink: /blog/`), rendering
  `collections.posts` through `_includes/postslist.njk`. The include reverses its input, and
  Eleventy collections are date-ascending, so lists render newest-first.
- `_includes/postslist.njk` is shared by the home page (`content/index.njk`, via the `head`
  filter with `-3`), tag pages (`content/tag-pages.njk`), and the archive. Previous/next
  navigation must therefore live in `content/blog.njk`, not in the include, or it would leak
  onto the home and tag pages.
- Feed (`content/feed.xml.njk`) iterates `collections.posts | reverse`; the sitemap
  (`content/sitemap.xml.njk`) iterates `collections.all`. Neither reads archive paging data.
  New archive pages will enter `collections.all`, so sitemap output will gain their URLs with
  no template change — expected, not a regression.
- The fixture contains only two posts (`content/posts/first.md`, `content/posts/second.md`).
  Proving the 20-per-page split and multi-page navigation requires a test-owned build fixture
  with more posts, not permanent additions to public content.
- `tests/archive-output.test.js` is currently a placeholder (a comment only). `npm test` runs
  `node --test tests/*.test.js`; `npm run build` runs Eleventy into `_site`.
- There is no per-post previous/next navigation in this fixture
  (`_includes/layouts/post.njk` renders title, author, and content only). "Preserve
  individual-post navigation" is interpreted as preserving the existing links to individual
  posts and the post pages themselves.
- Wiring trap: pagination slices produced with `reverse: true` are newest-first, but
  `_includes/postslist.njk` expects date-ascending input and reverses it. Either hand the
  include an ascending slice (for example `pagination.items | reverse`) or render the archive
  list directly in `content/blog.njk`; both satisfy the order requirements. The exact
  mechanism is an execution choice.
- `eleventy.config.js` adds the `head` filter and passthrough copy; it needs no change for
  pagination itself.

## Execution plan

Status: Draft

Design: `content/blog.njk` becomes the sole owner of archive pagination and navigation.
Its front matter declares pagination over `collections.posts` with size 20 and a permalink
that yields `/blog/` for the first page and `/blog/{N+1}/` for later pages, so URLs are
derived from page position and are stable across builds. Each generated page renders its
slice through the archive list markup in an order-safe way (see wiring trap above), keeping
the rendered order identical to today's newest-first list. Previous/next links are emitted
from Eleventy's pagination page metadata inside a labelled `<nav>` using `rel="prev"` /
`rel="next"`, omitting a direction where no adjacent page exists. No other template, the
config, or the shared include changes, so home, tags, feed, post pages, and sitemap behavior
are preserved by construction; the sitemap's enumeration of `collections.all` legitimately
grows by the new archive URLs.

Compatibility states: the repository keeps working as a single-page archive when it has 20
or fewer posts (one page, no navigation links). The tests verify both this state (real repo
content, two posts) and the multi-page state (test-owned fixture).

Verification strategy: all evidence comes from real production builds. Preservation
regressions are asserted against a build of the repository's actual content; pagination
behavior is asserted against a build of a temporary test-owned input (at least 45 generated
posts using the production templates and config) so the 20-per-page split, a full page, a
partial final page, and middle-page navigation are all exercised without adding permanent
public posts. Zero-JavaScript is checked by asserting the absence of script tags and script
asset references in generated HTML from both builds.

### Implementation decisions and open questions

Approved (see Questions and decisions above): page size 20; `/blog/{N+1}/` scheme;
newest-to-oldest partition; zero-JS link-based navigation with omitted ends. No open
questions block execution.

Reversible execution choices, to be made by the executor without re-approval:

- Exact accessible label wording (for example "Previous page" / "Next page"), provided the
  text describes the destination and the `<nav>` is labelled.
- Whether the page slice is fed to `_includes/postslist.njk` in ascending order or the
  archive renders its own ordered list, provided rendered order stays newest-first.

### Documentation

- `README.md`: update the archive description so the public claim matches the implemented
  behavior (paginated archive with stable page URLs and previous/next navigation, still
  zero-JavaScript). Same change as the code.
- `docs/development/index.md`: replace the "No archive pagination specification exists."
  note with the current state (archive pagination implemented; still no separate
  specification document) — a local factual correction, not a restructuring.
- No new documentation pages; the smallest structure that serves the reader.

### Task checklist

- [ ] Update `content/blog.njk`: pagination over `collections.posts` (size 20), permalink
      scheme `/blog/` plus `/blog/{N+1}/`, archive list rendered in newest-first order via an
      order-safe slice mechanism.
- [ ] Add accessible previous/next navigation to `content/blog.njk` from pagination page
      metadata (labelled `<nav>`, `rel` attributes, descriptive text, omit unavailable ends).
- [ ] Extend `tests/archive-output.test.js` (or add a sibling test file) with production-build
      coverage: preservation assertions on the real repo build; pagination, order, navigation,
      and zero-JS assertions on a temporary fixture build with at least 45 posts using the
      production templates and config.
- [ ] Update `README.md` and `docs/development/index.md` as described in Documentation.
- [ ] Run `npm test` and `npm run build`; confirm both exit cleanly with the intended tests
      collected; record evidence and update this checklist during execution.

### Requirement verification

- Archive pagination set (first page URL and newest-first content, ≤20 posts per page,
  stable `/blog/{N+1}/` URLs, full coverage of posts across pages, post order): fixture
  production build (≥45 posts → pages of 20/20/5) asserted in `node --test` against
  generated `_site` files: `_site/blog/index.html` lists the 20 newest posts in descending
  order; `/blog/2/` and `/blog/3/` exist with ≤20 items each; every fixture post appears on
  exactly one page; page sequence runs newest to oldest.
- Navigation: same fixture build: first page links only to next; middle page links to both
  neighbors; last page links only to previous; each link is an anchor to an existing archive
  page inside a labelled `<nav>` with the matching `rel` attribute.
- Preservation set (home, tags, feed, sitemap, post pages, existing post links, order,
  zero-JS): real repo `npm run build` (two posts) asserted: home lists the newest three
  posts newest-first; tag pages render; feed contains the posts newest-first; sitemap
  enumerates pages; post pages and their incoming list links unchanged; `/blog/` still works
  as a single page with no navigation links; generated HTML contains no script tags or
  script asset references.
- Zero-JavaScript: no `<script` occurrences or `.js` asset references in generated HTML from
  both builds.
- Documentation requirement: `README.md` and `docs/development/index.md` updated in the same
  change; evidence is the updated text accurately describing the paginated archive.
- Whole-suite gate: `npm test` exits cleanly with all intended tests collected.

### Additional implementation verification

- URL stability: build twice and assert the archive page URL set is identical (guards against
  accidentally deriving URLs from build-dependent data).
- Exact-multiple boundary: if cheap, add a fixture variant with an exact multiple of 20 posts
  so the last page is full and emits no next link; optional, at executor discretion.
