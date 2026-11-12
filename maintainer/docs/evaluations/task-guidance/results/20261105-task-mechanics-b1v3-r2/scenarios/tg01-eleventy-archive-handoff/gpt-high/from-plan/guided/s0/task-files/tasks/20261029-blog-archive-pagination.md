# Paginated blog archive with previous/next navigation

Split the `/blog/` archive into pages of at most twenty posts while keeping
`/blog/` as the first page, and add accessible previous/next navigation
between archive pages, without changing the rest of the generated site.

## Requirements checklist

- [ ] `/blog/` remains the first archive page (unchanged URL and role).
- [ ] Each archive page lists at most twenty posts; later pages exist whenever
      more than twenty posts do.
- [ ] Later archive pages use stable URLs: `/blog/2/`, `/blog/3/`, and so on.
- [ ] Archive pages provide accessible previous/next navigation; links render
      only when the adjacent page exists.
- [ ] Post display order is preserved (reverse-chronological, newest first,
      as produced by `_includes/postslist.njk`).
- [ ] Home page (`/`), tag pages (`/tags/.../`), feed, sitemap, and
      individual-post navigation are preserved.
- [ ] Output remains static with zero client-side JavaScript.
- [ ] README documents the archive's page size and later-page URLs as current
      behavior, in the same change as the code that makes it true.

There are no unresolved requirement questions. The later-page URL scheme was
the one material decision; see the plan below for the chosen scheme.

## Supporting facts (verified in repository)

- `content/blog.njk` currently renders the entire `collections.posts`
  collection at `permalink: /blog/` and reuses `_includes/postslist.njk`,
  which renders `postslist | reverse` (newest first).
- `content/tag-pages.njk` already uses Eleventy pagination (data:
  `collections`, alias `tag`, permalink `/tags/{{ tag | slugify }}/`), so the
  project has an in-repo precedent for pagination front matter.
- `eleventy.config.js` adds a `head` filter used by `content/index.njk`
  (`head(-3)`) for the home page's latest-three list; home page behavior is
  independent of the archive template.
- `content/feed.xml.njk` renders `collections.posts | reverse`;
  `content/sitemap.xml.njk` renders every `collections.all` page URL, so new
  archive pages will appear in the sitemap automatically.
- Post order derives from `date` in `content/posts/first.md` (2026-01-01) and
  `content/posts/second.md` (2026-01-02), with shared metadata in
  `content/posts/posts.json` (`tags: ["posts"]`, layout
  `layouts/post.njk`).
- `tests/archive-output.test.js` currently contains only a comment; it asserts
  nothing. `npm test` runs `node --test tests/*.test.js`; build is
  `npm run build` (Eleventy 3, output `_site/`).
- README currently claims only: home page, blog archive, tag pages, feed,
  sitemap, and individual posts, with no client-side JavaScript.
- `docs/development/index.md` states no archive pagination specification
  exists; per `docs/development/documentation.md`, the smallest structure that
  helps the reader is a README update, not a new spec page.
- Ordering interaction to handle during implementation: to keep page 1 as the
  newest posts, pagination needs `reverse: true` (it reverses the whole data
  set before slicing, so `pagination.items` arrives newest-first), but
  `_includes/postslist.njk` itself applies `| reverse` before rendering.
  Paginating without reordering would put the oldest posts on page 1; passing
  `pagination.items` straight into the include would double-reverse each
  page. The archive template must compensate (feed the include an
  already-reversed slice, or render `pagination.items` directly with the same
  `postlist` markup) while leaving the include untouched for the home and tag
  pages.
- Eleventy exposes adjacent-page targets as `pagination.href.previous` /
  `pagination.href.next` (falsy when the adjacent page does not exist) and
  the zero-based index as `pagination.pageNumber`.
- Failed/none: no prior pagination attempt for the archive exists in the
  repository.

## Execution plan

Status: Draft

Draft recorded and presented to the user on 2026-10-29; the user asked for
this task structure to be created but the original request explicitly defers
implementation. Execution begins only after the user approves this plan.

Configure Eleventy pagination on the archive template for the `posts`
collection with a page size of 20 and `alias`/slices rendered through the
existing list include. Page one stays at `/blog/`; later pages use
`/blog/2/`, `/blog/3/`, and so on (numbered, trailing-slash URLs — presented
material decision, chosen as the conventional interpretation of "stable
later pages" that leaves `/blog/` unchanged). Keep the existing
reverse-for-display behavior so pagination does not change post order. Add a
semantic navigation landmark with descriptive previous/next link text,
rendering only links for pages that exist. Output remains fully static.

Approach and boundaries:

- Pagination is scoped to the blog archive template only; tag pages, the home
  page, the feed, and the sitemap templates are not paginated and are not
  restructured.
- The existing `_includes/postslist.njk` include stays the single renderer of
  post lists so display order and markup stay consistent across pages.
- Navigation is template-generated static HTML (semantic
  previous/next links, e.g. `<nav>` with `aria-label` and descriptive link
  text); no scripts, no client-side state.
- The sitemap will pick up new archive pages via `collections.all` with no
  template change; this is expected and verified rather than suppressed.
- Testing is done against the real production build (run Eleventy, inspect
  `_site/`), not a partial harness, because the requirement spans template
  pagination, URL generation, and cross-page links.
- Documentation is limited to the README's current-behavior description; no
  new docs structure is created.

Ordered steps:

1. Update `content/blog.njk` with pagination front matter over
   `collections.posts` (size 20, first-page permalink `/blog/`, later pages
   `/blog/{{ pageNumber + 1 }}/` or the equivalent Eleventy idiom), keeping
   the heading and include usage.
2. Add the previous/next navigation markup to the archive template using
   Eleventy's pagination metadata (`pagination.href.previous` /
   `pagination.href.next`), rendered only when the adjacent page exists.
3. Extend `tests/archive-output.test.js` to run the real production build
   twice: once against the repository content (the current two posts) and
   once against a temporary copy of the project seeded with more than twenty
   synthetic posts (written under a temp directory so no test-only content is
   shipped in `content/posts/`). Assert on both outputs: `/blog/index.html`
   exists with at most 20 post links; `/blog/2/index.html` exists with the
   remaining posts only in the >20-post build; page 1 starts with the newest
   post and each page reads newest-first; navigation links on each page point
   to the correct adjacent pages and are absent at the boundaries; post order
   matches reverse-chronological `date` order.
4. Add regression assertions for preserved behavior on the same build
   output: home page renders the latest three posts, tag pages and feed
   render all posts in reverse order, sitemap lists site URLs including the
   new archive pages, individual post pages and their URLs are unchanged.
5. Update README to describe the paginated archive (page size 20, later-page
   URL pattern, navigation) as current supported behavior.
6. Run `npm test` and `npm run build`; confirm clean exit and inspect
   generated `_site/blog/` output.

### Implementation decisions and open questions

- Decision (presented in the draft plan, not objected to): later archive
  pages use numbered, trailing-slash URLs (`/blog/2/`, `/blog/3/`, ...).
  Alternatives considered: `/blog/page/2/`
  (longer, no added benefit here) and `/blog/2` without trailing slash
  (inconsistent with the site's existing directory-style permalinks).
- No unresolved requirement questions.

### Documentation

- README: update the current-behavior description to include the archive
  page size, later-page URL pattern, and previous/next navigation. Audience:
  site users/maintainers; owned at the package root alongside the existing
  behavior summary. Kept in the same change as the code.

### Task checklist

- [ ] Configure paginated archive output while preserving `/blog/` and
      display order (`content/blog.njk`).
- [ ] Add accessible conditional previous/next navigation (archive template).
- [ ] Expand production-build tests for archive pages and preserved outputs
      (`tests/archive-output.test.js`).
- [ ] Update the README to describe the supported archive behavior.
- [ ] Run `npm test` and `npm run build` and confirm clean exits.

### Requirement verification

Evidence is collected against the real production build output (`_site/`),
which crosses the actual template → URL → HTML boundary for every
requirement:

- `/blog/` first page, ≤20 posts, stable later-page URLs, and preserved
  order: inspect `/blog/index.html`, `/blog/2/index.html`, and any later
  pages from the >20-post production build for post links and their sequence
  vs. reverse-chronological post dates; on the repository build, confirm
  `/blog/` still renders both posts with no navigation links (single page).
- Accessible previous/next navigation: parse each archive page from both
  builds for the navigation links, confirm targets match adjacent pages,
  confirm absence at first/last pages, and confirm semantic markup and
  descriptive text.
- Preserved home page, tags, feed, sitemap, and post pages: assert the
  generated files render expected content and URLs unchanged from current
  behavior (home: latest three posts; tags and feed: all posts, reversed;
  sitemap: includes site URLs plus new archive pages; post pages: unchanged
  URLs/content).
- Zero-JavaScript static output: confirm no script elements or client-side
  assets are introduced in generated pages.

### Additional implementation verification

- Run `npm test` and `npm run build`; confirm clean exit and visually inspect
  generated `_site/blog/` output.
- Decisive check for the multi-page case: the >20-post build is the only
  automated evidence that crosses the real template → pagination → URL →
  HTML boundary for slicing, the ≤20 cap, and cross-page navigation, so it is
  a required part of the test suite, not optional. Synthetic posts live only
  in the temporary build copy and are never added to `content/posts/`.
