# Blog archive pagination

Split the blog archive into static paginated pages — `/blog/` stays the first
page, later pages get stable URLs with at most 20 posts each — and add
accessible previous/next navigation, without changing the home page, tags,
feed, sitemap, individual post pages, post order, or the zero-JavaScript
static output.

Planned 2026-11-05. The implementation plan is intentionally omitted from
this file at user request: no implementation direction, tasks, verification
plan, or risks are recorded here. No requirement questions are open; the
approved later-page URL pattern is recorded in the requirements checklist.
Task creation does not authorize execution.

## Requirements checklist

- [ ] `/blog/` remains the published URL of the first archive page.
- [ ] Each archive page lists at most 20 posts.
- [ ] Displayed post order is unchanged and continues across page boundaries:
      page 1 holds the newest posts, later pages the next-oldest ones, with no
      duplicates or gaps.
- [ ] Once more than 20 posts exist, stable later pages are generated at
      `/blog/2/`, `/blog/3/`, and so on (approved URL pattern).
- [ ] Each archive page provides accessible previous and next navigation for
      the targets that exist: the first page has no previous link and the last
      page no next link.
- [ ] Home page, tag pages, feed, individual post pages and their URLs, and
      post order are preserved.
- [ ] The sitemap retains its existing behavior, including listing all
      published pages; new archive pages are included without unrelated
      sitemap changes.
- [ ] Archive browsing works with zero client-side JavaScript (static links
      only).

## Supporting details

- Current archive (fact): `content/blog.njk` (`permalink: /blog/`) renders
  the whole `collections.posts` through `_includes/postslist.njk`. The include
  displays `postslist | reverse`, so consumers feed it oldest-first data and
  readers see newest-first.
- Shared include contract (fact): `_includes/postslist.njk` reverses its
  input. Handing it a newest-first page slice would flip that page's display
  order; home (`content/index.njk`, latest three via `head(-3)`) and tag pages
  (`collections[tag]`) rely on the same contract.
- Consumer inventory (fact): `content/feed.xml.njk` (permalink
  `/feed/feed.xml`) lists every post newest-first. `content/tag-pages.njk`
  paginates the entire `collections` object (`size: 1`, `alias: tag`,
  `filter: [all, posts]`, permalink `/tags/{{ tag | slugify }}/`), so any
  newly registered named collection would also gain a tag page from this
  template.
- Sitemap (fact): `content/sitemap.xml.njk` iterates `collections.all`, so
  every generated archive page automatically gains an entry.
- Individual posts (fact): `_includes/layouts/post.njk` renders
  title/author/content only and contains no per-post previous/next links, so
  "individual-post navigation" to preserve means the existing post pages and
  URLs. `content/posts/posts.json` gives posts the `layouts/post.njk` layout
  and tag `posts`; posts carry explicit `date` front matter (currently two:
  2026-01-01 and 2026-01-02).
- Test infrastructure (fact): `tests/archive-output.test.js` contains only a
  placeholder comment (no assertions); `npm test` runs
  `node --test tests/*.test.js`. `npm run build` runs Eleventy with input
  `content/`, includes `../_includes`, output `_site/`.
- Docs baseline (fact): `docs/development/index.md` states no archive
  pagination specification exists.
- Provenance: compact fixture adapted from Eleventy Base Blog at
  `26b26106d7fbb30b7b40d9ef52589d10ddbcb462` (`UPSTREAM.md`).
