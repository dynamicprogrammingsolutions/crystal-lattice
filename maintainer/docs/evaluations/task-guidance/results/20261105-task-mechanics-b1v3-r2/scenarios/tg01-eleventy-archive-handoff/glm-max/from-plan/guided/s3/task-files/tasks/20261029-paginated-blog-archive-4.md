# Paginated blog archive

Requirements-only handoff for splitting the blog archive into pages as post
volume grows: `/blog/` stays the first archive page, later pages carry at most
twenty posts each at stable URLs, and adjacent pages link through accessible
previous/next navigation while every other output and the static
zero-JavaScript build are preserved. No execution plan is retained here, per
instruction; creating this file does not authorize execution.

## Requirements checklist

- [ ] `/blog/` remains the blog archive's first page.
- [ ] The archive is split into pages listing at most 20 posts each, with a
      page generated for every post beyond the first page.
- [ ] Each later archive page has a stable URL, deterministic across builds.
- [ ] Archive pages provide accessible previous/next navigation; a
      direction's link is rendered only when the adjacent page exists.
- [ ] The home page, tag pages, feed, sitemap, individual-post pages and their
      navigation, post display order, and the fully static
      zero-client-JavaScript output are preserved unchanged.

## Requirement questions

None unresolved.

## Supporting details

- **Fact:** a draft execution plan for this request was presented in the
  2026-10-29 planning conversation; per instruction it is not recorded in this
  handoff. Implementation decisions — including the URL scheme for later
  archive pages — are unrecorded here and must be derived, presented, and
  approved before execution.
- **Fact:** the original request placed the 20-post cap on later pages; the
  interpretation approved during planning applies the cap to every archive
  page, including `/blog/`.
- **Fact:** `content/blog.njk` renders the entire `collections.posts`
  collection at `permalink: /blog/` through `_includes/postslist.njk`, which
  renders `postslist | reverse` (newest first by post `date`).
- **Fact:** `postslist.njk` is shared with the home page
  (`content/index.njk`, latest three posts via the `head(-3)` filter) and the
  tag pages (`content/tag-pages.njk`); changes to it affect those pages.
- **Fact:** `content/tag-pages.njk` already uses Eleventy pagination front
  matter (`data: collections`, alias `tag`, filter `[all, posts]`).
- **Fact:** `content/feed.xml.njk` renders `collections.posts | reverse`;
  `content/sitemap.xml.njk` renders every `collections.all` page URL. Expected
  consequence (verify at execution): pagination pages appear in
  `collections.all` and therefore in the sitemap without a template change.
- **Fact:** post order derives from `date` front matter
  (`content/posts/first.md` 2026-01-01, `content/posts/second.md`
  2026-01-02); `content/posts/posts.json` gives every post the `posts` tag and
  layout `layouts/post.njk`. Only two posts exist, so current content alone
  cannot produce a second archive page.
- **Fact:** `tests/archive-output.test.js` contains only a comment and asserts
  nothing. `npm test` runs `node --test tests/*.test.js`; `npm run build` runs
  Eleventy 3 (`@11ty/eleventy ^3.0.0`) with output in `_site/`.
- **Fact:** the README documents home page, blog archive, tag pages, feed,
  sitemap, individual posts, and zero client-side JavaScript.
  `docs/development/index.md` notes no archive pagination specification exists.
  Standing `AGENTS.md` policies (update affected maintained documentation when
  behavior changes; add evidence for changed behavior) still bind execution
  even though this handoff omits the plan's documentation and verification
  sections.
- **Left in place:** `tasks/20261029-paginated-blog-archive.md`,
  `tasks/20261029-paginated-blog-archive-2.md`,
  `tasks/20261029-paginated-blog-archive-3.md`, and
  `tasks/20261029-blog-archive-pagination.md` are earlier handoffs covering
  the same scope; they were left untouched. Their disposition (keep, update,
  or remove) awaits a user decision.
