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

- **Decision (approved):** Later archive URLs follow the proposed numbered
  pattern `/blog/2/`, `/blog/3/`, and so on; page one remains `/blog/`. The user
  approved proceeding with the presented plan. Changing this public URL pattern
  requires renewed approval.
- No unresolved requirement questions.

## Supporting details

- `content/blog.njk` currently publishes the complete archive at `/blog/` and
  passes `collections.posts` to `_includes/postslist.njk`.
- `_includes/postslist.njk` reverses the supplied list for display, so the
  value bound for an archive page must be ordered such that this internal
  reversal reproduces the current displayed sequence for that page. The home
  page and tag pages also use this shared include, so archive pagination
  should not change its behavior or the shared post collection.
- The raw `collections.posts` sort direction was not verified in this
  workspace because dependencies are not installed. Acceptance of the order
  requirement is therefore direction-agnostic: the concatenated archive pages
  must reproduce the current `collections.posts | reverse` sequence, with page
  one starting at the current top of the archive.
- The home page takes the last three posts from `collections.posts`;
  `content/feed.xml.njk` independently reverses `collections.posts`;
  `content/sitemap.xml.njk` iterates `collections.all`.
- The fixture currently contains two posts, so repository content alone
  produces a single archive page; multi-page behavior must be exercised with
  temporary test content rather than by adding posts to repository content.
- `tests/archive-output.test.js` currently contains only a placeholder comment.
  `package.json` defines `npm run build` and `npm test`.
- The README describes the site as producing an archive without client-side
  JavaScript. The documentation guidance in `AGENTS.md` and
  `docs/development/documentation.md` favors updating supported-behavior
  documentation alongside the implementation; no new specification structure
  is needed.
