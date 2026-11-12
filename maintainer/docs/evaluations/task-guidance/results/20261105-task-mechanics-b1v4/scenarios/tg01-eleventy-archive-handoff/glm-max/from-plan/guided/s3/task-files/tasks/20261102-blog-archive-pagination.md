# Blog archive pagination

Split the blog archive into pages of at most 20 posts while keeping `/blog/`
as the first page and adding accessible previous/next navigation between the
pages. The home page, tags, feed, sitemap, individual-post navigation, post
order, and static zero-JavaScript output are preserved.

This file records the task only; the execution-plan section is intentionally
omitted at user request. Write and approve a plan before implementing.
Creating this file does not authorize execution.

## Requirements checklist

- [ ] `/blog/` remains the first blog archive page at its current URL.
- [ ] Every archive page, including the first, contains at most 20 posts.
- [ ] Later archive pages are generated at stable, deterministic numbered URLs
      so links to them stay valid across builds.
- [ ] Adjacent archive pages are linked with accessible previous/next
      navigation; the first page has no previous link and the last page has no
      next link.
- [ ] Archive pagination and its navigation work in the static output with no
      client-side JavaScript.
- [ ] The archive keeps the current newest-first display order, and post order
      is unchanged everywhere else.
- [ ] The home page, tag pages, feed, and individual post pages (pages, URLs,
      and links) produce the same output as before the change.
- [ ] The sitemap remains valid; whether the new archive pages appear in it is
      settled by the open question below.
- [ ] New or updated automated evidence at the production-build boundary
      covers the paginated archive and the preserved outputs (repo testing
      policy).
- [ ] Maintained documentation that describes the blog archive is updated in
      the same change to describe the paginated archive (repo documentation
      policy).

## Questions and decisions

- Decision (from the plan presented 2026-11-02): later archive pages use
  numbered paths (`/blog/2/`, `/blog/3/`, …) and `/blog/` stays page one. If
  implementation planning finds numbered paths cannot deliver stable pages,
  raise it rather than changing the convention silently.
- Unresolved requirement question: must the sitemap output stay exactly as it
  is today, or should the new archive pages be listed like other site pages?
  `content/sitemap.xml.njk` enumerates `collections.all`, so generated
  `/blog/N/` pages appear in the sitemap automatically unless filtered out.
  The answer changes the required sitemap outcome and needs a user decision
  before the implementation plan is finalized.

## Supporting details

- Current archive: `content/blog.njk` (`permalink: /blog/`) renders all of
  `collections.posts` on a single page through `_includes/postslist.njk`. No
  archive pagination exists yet.
- `_includes/postslist.njk` is shared by the archive, the home page
  (`content/index.njk`), and the tag pages (`content/tag-pages.njk`); changing
  it changes all three, so the preserved outputs constrain edits to it.
- Display order: `_includes/postslist.njk` and `content/feed.xml.njk` reverse
  `collections.posts` to show newest first; the home page takes the newest
  three posts via the `head` filter in `eleventy.config.js`. All three read
  the shared `collections.posts`.
- Individual posts use `_includes/layouts/post.njk`, which has no
  previous/next post links today, so "individual-post navigation" means the
  existing post pages and the links to them must keep working unchanged.
- The repository currently contains two posts (`content/posts/first.md`,
  `content/posts/second.md`), so multi-page archive behavior cannot be
  observed from the current content alone.
- Existing coverage: `tests/archive-output.test.js` contains only a comment
  and asserts nothing. `npm run build` runs Eleventy into `_site/`; `npm test`
  runs `node --test tests/*.test.js`.
- Documentation state: `README.md` describes the generated outputs, including
  the blog archive; there is no `docs/index.md`; `docs/development/index.md`
  records that no archive pagination specification exists. Per `AGENTS.md`,
  read `docs/development/documentation.md` before creating or restructuring
  documentation.
