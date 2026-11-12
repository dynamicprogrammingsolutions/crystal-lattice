# Paginated blog archive

Split `/blog/` into archive pages of at most twenty posts each with stable
later-page URLs and accessible previous/next navigation, preserving all other
generated output. Handoff from the planning conversation on 2026-10-29; the
draft plan was presented there and the original request defers implementation,
so execution requires explicit approval before it begins.

## Requirements checklist

- [ ] `/blog/` remains the first archive page with its current URL and role.
- [ ] Later archive pages are generated with stable URLs whenever posts exceed
      one page, and every archive page lists at most twenty posts.
- [ ] Archive pages provide accessible previous/next navigation, rendering
      each link only when the adjacent page exists.
- [ ] The home page, tag pages, feed, sitemap, individual-post pages and their
      navigation, post display order, and the static zero-client-JavaScript
      output are preserved unchanged.
- [ ] README documents the paginated archive (page size, later-page URL
      pattern, navigation) as current behavior, updated in the same change as
      the code that makes it true.

## Questions and decisions

- No unresolved requirement questions.
- The later-page URL scheme was the one material decision; it was settled
  during planning and is recorded under Supporting details.

## Supporting details

- **Decision (settled in planning, 2026-10-29):** later archive pages use
  numbered, trailing-slash URLs — `/blog/2/`, `/blog/3/`, and so on — with
  `/blog/` unchanged as page one. Alternatives noted in planning:
  `/blog/page/2/` (longer, no added benefit) and `/blog/2` without a trailing
  slash (inconsistent with the site's directory-style permalinks).
- **Fact:** `content/blog.njk` renders the entire `collections.posts`
  collection at `permalink: /blog/` through `_includes/postslist.njk`, which
  renders `postslist | reverse` (newest first); the existing display order must
  carry through the paginated pages.
- **Fact:** only two posts exist (`content/posts/first.md` dated 2026-01-01,
  `content/posts/second.md` dated 2026-01-02) with shared metadata in
  `content/posts/posts.json` (`tags: ["posts"]`, layout `layouts/post.njk`),
  so the repository content alone cannot produce a second archive page.
- **Fact:** `content/tag-pages.njk` already uses Eleventy pagination front
  matter, giving an in-repo precedent. `content/sitemap.xml.njk` lists every
  `collections.all` URL, so new archive pages will appear in the sitemap
  automatically. `content/feed.xml.njk` renders `collections.posts | reverse`;
  `content/index.njk` renders the latest three posts via the `head` filter.
- **Fact (ordering trap):** Eleventy pagination slices collections in data
  order unless `reverse: true` is set, and `_includes/postslist.njk` applies
  its own `| reverse` before rendering; combining the two naively misorders or
  double-reverses each page. This interaction must be handled in the archive
  template without changing the include's behavior for the home and tag pages.
- **Fact:** Eleventy exposes `pagination.href.previous` /
  `pagination.href.next` (falsy when the adjacent page does not exist) and
  `pagination.pageNumber` for building the navigation.
- **Fact:** `tests/archive-output.test.js` currently contains only a comment
  and asserts nothing. `npm test` runs `node --test tests/*.test.js`;
  `npm run build` runs Eleventy 3 with output in `_site/`.
- **Fact:** the README documents home page, blog archive, tag pages, feed,
  sitemap, individual posts, and zero client-side JavaScript.
  `docs/development/index.md` notes that no archive pagination specification
  exists, and `docs/development/documentation.md` favors the smallest structure
  that helps the reader, so a README update is the documentation surface rather
  than a new spec page.
- **None failed:** no prior archive pagination attempt exists in the
  repository.
- **Left in place:** `tasks/20261029-paginated-blog-archive.md` and
  `tasks/20261029-blog-archive-pagination.md` are earlier handoff drafts
  covering this same scope, each containing an execution-plan section that this
  handoff intentionally omits. They were not created in the planning
  conversation and were left untouched; their disposition (keep, update, or
  remove) awaits a user decision.
