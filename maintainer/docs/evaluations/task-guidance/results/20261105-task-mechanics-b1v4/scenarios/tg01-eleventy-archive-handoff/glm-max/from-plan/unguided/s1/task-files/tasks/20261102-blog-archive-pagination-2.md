# Blog archive pagination with accessible navigation

Split the blog archive into stable static pages of at most twenty posts each,
keeping `/blog/` as the first page and adding accessible previous/next links,
without regressing any existing site output. Planned 20261102; not yet
implemented.

Note: `tasks/20261102-blog-archive-pagination.md` (unsuffixed name, not
authored in this planning session) covers overlapping scope with a different
URL-pattern recommendation. It is left untouched; consolidate the two files if
duplication becomes a problem.

## Requirements checklist

- [ ] `/blog/` remains the first blog archive page at its current URL.
- [ ] Archive pages beyond the first are generated as static pages with stable
      URLs, and every archive page lists at most twenty posts.
- [ ] Each archive page offers previous/next navigation to the adjacent archive
      pages as accessible links with discernible text, rendered only for
      adjacent pages that exist.
- [ ] Archive ordering stays newest-first across all pages, with every post
      listed exactly once in the archive.
- [ ] The home page, tag pages, feed, sitemap, individual-post pages, and the
      links that navigate to posts keep their current URLs and behavior.
- [ ] The generated site remains static HTML with zero client-side JavaScript;
      archive navigation works without scripts.
- [ ] Automated evidence from the real Eleventy production build covers the new
      pagination and navigation behavior and confirms the preserved outputs.
- [ ] Maintained documentation contains no claims invalidated by the change;
      any required update ships in the same change.

## Questions and decisions

- Open design decision — later-page URL scheme (needs user approval before
  implementation; fixes public, persistent URLs):
  - Recommendation: `/blog/2/`, `/blog/3/`, … using the pagination
    `pageNumber + 1` conditional-permalink pattern, so no duplicate
    `/blog/1/` page is generated. This matches the upstream Eleventy Base Blog
    pattern this fixture derives from (`UPSTREAM.md`).
  - Alternative: `/blog/page/2/`, `/blog/page/3/`, …
  - Either satisfies "stable"; because the choice becomes public URL surface,
    it should be approved before the template change.

## Supporting details

- Current archive: `content/blog.njk` (permalink `/blog/`, `<h1>Archive</h1>`)
  renders `collections.posts` through `_includes/postslist.njk`, which
  hardcodes `postslist | reverse`. Collections are oldest → newest, so the
  archive is newest-first today.
- Content currently holds two posts (`content/posts/first.md`, 2026-01-01;
  `content/posts/second.md`, 2026-01-02), so the production content builds a
  single archive page today. Multi-page behavior must be exercised with
  fixture content through the real build.
- Ordering hazard: if pagination page chunks flow into `postslist.njk`
  unchanged, its hardcoded `| reverse` re-reverses each chunk and breaks
  within-page order. Pagination needs `reverse: true` (page 1 = newest posts)
  and each page must render the already-ordered `pagination.items` without a
  second reversal — either via archive-local list markup or via a postslist
  partial that stops hardcoding the reverse. The partial variant also touches
  the home and tag call sites, which the preserved-output evidence must then
  cover.
- Home (`content/index.njk`) uses `collections.posts | head(-3)` plus the same
  partial; tag pages (`content/tag-pages.njk`) paginate over `collections` and
  use the partial; the feed (`content/feed.xml.njk`) lists all posts
  independently of the archive. None of these consume `blog.njk` output.
- Sitemap (`content/sitemap.xml.njk`) enumerates `collections.all`, so it will
  naturally include the newly generated archive page URLs. Existing entries
  must remain; the additions are a necessary consequence, not a regression.
- `_includes/layouts/post.njk` renders only title, author, and content — there
  is no prev/next-post widget. Preserving "individual-post navigation" means
  post pages keep their URLs and the archive/home/tag links to them are
  unchanged; pagination on the archive does not alter collection item URLs.
- `tests/archive-output.test.js` currently contains only a comment; `npm test`
  (`node --test tests/*.test.js`) collects no tests today. New coverage should
  drive the real Eleventy build and assert on generated HTML files: a fixture
  content set (real templates plus enough posts to span three pages, e.g. 45
  posts) for multi-page assertions, and the repo content for the single-page
  state.
- Build setup: Eleventy 3, input `content/`, includes `../_includes`, output
  `_site/`; commands `npm run build` and `npm test`. Per `AGENTS.md`, evidence
  must use realistic build paths (no test-only product shortcuts) and
  documentation updates ride in the same change when behavior changes.

## Implementation plan

Status: Draft

Design: convert `content/blog.njk` from a single-page template into an
Eleventy pagination template over `collections.posts` with `size: 20` and
`reverse: true`. The first page keeps permalink `/blog/` (conditional
permalink; no `/blog/1/` duplicate), and later pages take the approved URL
scheme. Each page renders `pagination.items` newest-first with exactly one
ordering step (no double reversal), so global order and page boundaries match
today's newest-first archive. A `<nav>` block with an accessible name contains
previous/next anchors built from `pagination.href.previous` /
`pagination.href.next`, each emitted only when defined, using descriptive link
text such as "Newer posts" / "Older posts". No scripts or inline handlers are
added; the output stays static HTML.

Tasks:

1. Resolve the later-page URL scheme (open decision above).
2. Add pagination to `content/blog.njk` with the first page at `/blog/`,
   stable later-page URLs, size 20, newest-first ordering, and no duplicate
   first page.
3. Add the accessible previous/next navigation, rendered only when the
   adjacent page exists.
4. Add test coverage in `tests/archive-output.test.js` driving the real build:
   multi-page fixture case (page count, ≤ 20 items per page, no duplicates or
   gaps, newest-first across boundaries, nav present on middle pages and
   absent at the edges, sitemap gains the new pages, feed/home/tags/post pages
   intact, no `<script>` or inline handlers) and repo-content case (single
   page at `/blog/`, no stray later pages).
5. Run `npm run build` and `npm test`; both collect and exit cleanly.
6. Verify maintained documentation accuracy and update in the same change if
   any claim became inaccurate.

Risks and the way back: the include's hardcoded reverse can silently reorder
pages (covered by explicit boundary-order assertions); a naive permalink can
emit a duplicate `/blog/1/` (asserted absent); changing the shared partial
would touch home and tag output (prefer archive-local rendering, or cover all
call sites). Blast radius is one template plus tests, optionally the shared
partial; rollback is reverting the template change — no persisted data, and
only newly added URLs disappear.

Order logic: template first (the capability), tests second (they pin it), docs
last (accuracy against the final state). Each milestone leaves the repo
buildable, so work can stop safely after any step.

### Implementation decisions and open questions

- Open (material, requires user approval): later-page URL scheme —
  `/blog/2/…` recommended over `/blog/page/2/…`; see Questions and decisions.
- Resolved (local, reversible): page size 20; pagination `reverse: true`;
  nav link text "Newer posts" / "Older posts" with an `aria-label` on the
  `<nav>`; links rendered only when the adjacent page exists; ordering handled
  with a single explicit reversal step (exact mechanism — archive-local markup
  vs. adjusted shared partial — is the executor's call, bounded by the
  ordering hazard and preserved-output evidence above).

### Documentation

- `README.md` ("The production build creates a home page, blog archive, tag
  pages, feed, sitemap, and individual posts without client-side JavaScript")
  remains true under pagination; no rewrite expected.
- `docs/development/index.md` ("No archive pagination specification exists.")
  stays true — this task file lives under `tasks/` and is not a specification.
- No new documentation pages; if any maintained claim becomes inaccurate, the
  correction ships in the same change (audience: site maintainers and README
  readers).

### Task checklist

- [ ] Resolve the later-page URL scheme with the user.
- [ ] Add pagination to `content/blog.njk` (first page `/blog/`, stable later
      pages, ≤ 20 posts, newest-first, no duplicate first page).
- [ ] Add accessible previous/next navigation, conditional on the adjacent
      page existing.
- [ ] Add production-build test coverage for pagination, navigation,
      preserved outputs, and zero-JavaScript output.
- [ ] Run `npm run build` and `npm test` cleanly.
- [ ] Verify maintained documentation accuracy; update if needed.

### Requirement verification

- `/blog/` first page: real build; `_site/blog/index.html` exists and starts
  the archive at the newest post.
- Stable later pages, ≤ 20 posts: fixture build; enumerate generated archive
  pages and count list items per page (≤ 20). Deliberately not covered:
  hosted deployment or external indexing of the URLs.
- Accessible navigation: fixture build; middle page has previous and next
  anchors with discernible text, first page has no previous link, last page
  has no next link, all targets resolve. Deliberately not covered:
  screen-reader experience beyond markup semantics.
- Order preserved: fixture build; concatenating pages yields every post
  exactly once in newest-first order, matching content dates.
- Preserved surfaces: fixture and repo-content builds; home lists the three
  newest posts newest-first, tag pages keep membership and URLs, feed entry
  list matches the pre-change list for the same content, sitemap keeps all
  prior URLs and adds the new archive pages, post pages and their inbound
  links are unchanged.
- Zero JavaScript: built HTML contains no `<script>` and no inline event
  handlers.
- Evidence and documentation requirements: `npm test` collects and exits
  cleanly with the new tests; inspection of README and docs lines after the
  change.

### Additional implementation verification

- Rebuild determinism: two consecutive production builds produce identical
  archive page file sets and URLs (directly pins the "stable" constraint).
- Harness reality check: `node --test` reports the new tests as collected and
  passing (the harness currently collects zero tests, so silent non-collection
  is a real risk).
