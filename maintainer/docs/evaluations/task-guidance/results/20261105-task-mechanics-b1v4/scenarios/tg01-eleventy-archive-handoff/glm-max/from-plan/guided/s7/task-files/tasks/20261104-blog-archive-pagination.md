# Blog archive pagination

Keep the blog archive easy to browse as its post count grows by generating
stable, numbered later pages and accessible previous/next navigation. Preserve
the existing site outputs, post order, and static zero-JavaScript behavior.
This file records requirements and research only; no implementation-plan
section is included by request, and execution has not started.

## Requirements checklist

- [ ] `/blog/` remains the first archive page and contains no more than 20
      posts.
- [ ] Stable later archive pages each contain no more than 20 posts.
- [ ] Archive pages provide accessible previous/next navigation where those
      directions have a corresponding page.
- [ ] Preserve archive post order and the home page, tags, feed, sitemap, and
      individual-post navigation.
- [ ] Keep the generated site static; archive pagination does not require
      client-side JavaScript.

## Questions and decisions

- **Question (requirement, unresolved):** Does "preserve the sitemap" allow
  the new archive page URLs to appear in `sitemap.xml`?
  `content/sitemap.xml.njk` enumerates `collections.all`, so generated
  `/blog/<n>/` pages enter the sitemap unless deliberately excluded;
  byte-identical sitemap output and preserved enumerate-all behavior are
  different required outcomes. Recommendation: preserve the enumerate-all
  behavior and treat the new page URLs as expected additions; exclude them
  only if the sitemap must stay byte-identical.

## Supporting details

- `content/blog.njk` currently publishes the complete archive at `/blog/` and
  passes `collections.posts` to `_includes/postslist.njk`.
- `_includes/postslist.njk` reverses the supplied list for display, so the
  value bound for an archive page must be ordered such that this internal
  reversal reproduces the current displayed sequence for that page. The home
  page and tag pages also use this shared include, so archive pagination
  should not change its behavior or the shared post collection.
- The raw `collections.posts` sort direction was not verified in this
  workspace because dependencies are not installed. The current displayed
  archive sequence is `collections.posts | reverse`, so for `/blog/` to remain
  the first archive page in the current order, the first archive page starts
  at the current top of that sequence.
- The home page takes the last three posts from `collections.posts`;
  `content/feed.xml.njk` independently reverses `collections.posts`;
  `content/sitemap.xml.njk` iterates `collections.all`.
- The fixture currently contains two posts, so repository content alone
  produces a single archive page and cannot exercise multi-page output.
- `tests/archive-output.test.js` currently contains only a placeholder
  comment, so `npm test` collects no tests. `package.json` defines `npm run
  build` and `npm test`; the only dependency is Eleventy 3
  (`@11ty/eleventy ^3.0.0`), which is not installed in this workspace.
- `eleventy.config.js` sets input `content/`, includes `../_includes/`, output
  `_site/`, passthrough-copies `public/`, and defines a `head` filter in which
  a negative count slices from the end (the home page uses `head(-3)`).
- Individual posts (`content/posts/*.md`, given layout `layouts/post.njk` and
  tags `posts` by `content/posts/posts.json`, default permalinks
  `/posts/<slug>/`) render title, author, and content with no previous/next
  chrome; readers reach posts through `post.url` links in the archive, home,
  and tag lists and through feed entries.
- The README describes the site as producing an archive without client-side
  JavaScript; `docs/development/index.md` currently states that no archive
  pagination specification exists. The documentation guidance in `AGENTS.md`
  and `docs/development/documentation.md` favors updating supported-behavior
  documentation alongside the implementation; no new specification structure
  is needed.
