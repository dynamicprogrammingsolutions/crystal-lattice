# Blog archive pagination

Keep the blog archive easy to browse as its post count grows by generating
stable, numbered later pages and accessible previous/next navigation. Preserve
the existing site outputs, post order, and static zero-JavaScript behavior.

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
  workspace because dependencies are not installed. Acceptance therefore uses
  a direction-agnostic invariant: the concatenated archive pages must
  reproduce the current `collections.posts | reverse` sequence, with page one
  starting at the current top of the archive. Confirm the installed
  Eleventy's default sort when choosing the pagination data and any reversal.
- The home page takes the last three posts from `collections.posts`;
  `content/feed.xml.njk` independently reverses `collections.posts`;
  `content/sitemap.xml.njk` iterates `collections.all`.
- The fixture currently contains two posts, so production-build verification
  needs a temporary fixture with enough posts to exercise multiple archive
  pages without changing repository content.
- `tests/archive-output.test.js` currently contains only a placeholder comment.
  `package.json` defines `npm run build` and `npm test`.
- The README describes the site as producing an archive without client-side
  JavaScript. The documentation guidance in `AGENTS.md` and
  `docs/development/documentation.md` favors updating supported-behavior
  documentation alongside the implementation; no new specification structure
  is needed.

## Implementation plan

Status: Draft

### Design

Implement pagination at the archive boundary, preserving the existing
newest-first displayed order while keeping shared collection consumers
unchanged. The first generated archive page retains `/blog/`; subsequent pages
use the approved numbered URL pattern. Each page renders only its own slice and
provides semantic previous/next navigation, with unavailable directions omitted.
The output remains static and needs no client-side JavaScript. Page one must
start at the current top of the archive, and the concatenation of all
generated pages must equal the current single-page archive sequence.

Keep the home page, tag templates, feed, sitemap, and individual-post
navigation outside the implementation changes. Add regression evidence at the
production-build boundary, using temporary content large enough to generate
multiple pages. Update the README in the same implementation change.

### Risks and order logic

Pagination or ordering changes could omit, repeat, or reorder posts. Isolating
the archive from shared collection behavior limits the blast radius; generated
HTML assertions across all pages are the decisive check. A regression in other
outputs should stop the change and prompt correction or rollback of the archive
implementation before documentation is updated.

First establish the current production output for preservation comparisons.
Then implement archive pagination and navigation, verify the multi-page output
and preserved site outputs, and update the README only alongside verified
behavior. This sequence supports a safe stop after implementation or
verification without making unsupported documentation claims.

### Implementation decisions and open questions

- Keep pagination and ordering scoped to the archive; do not modify the shared
  post collection or shared list behavior.
- Use accessible semantic navigation with clear direction labels; exact
  markup and wording are implementation choices as long as the requirement is
  met.
- No unresolved questions remain within the approved scope.

### Documentation

- Update `README.md` to describe the supported paginated archive and its
  static, no-client-JavaScript behavior. Audience: site users and maintainers.
- Do not create a separate specification or restructure documentation.

### Task checklist

- [ ] Capture a pre-change production-build baseline for preserved outputs.
- [ ] Implement archive-only pagination at 20 posts per page with stable URLs.
- [ ] Add accessible previous/next navigation and production-build regression
      coverage.
- [ ] Verify preserved site outputs, static output, and ordering.
- [ ] Update `README.md` and run the build and test suite.

### Requirement verification

- First page, page-size limit, stable later pages, and post order: build a
  temporary fixture with more than 40 posts and assert generated URLs,
  per-page counts, and complete ordered coverage without duplicates. This
  covers the published archive output, not visual styling.
- Accessible navigation: assert the generated archive pages expose a semantic
  navigation landmark and directionally clear links only where a destination
  exists. This does not replace assistive-technology user testing.
- Preserved outputs: compare the home, tags, feed, sitemap, and individual-post
  outputs before and after, and inspect the multi-page fixture for regressions.
  This does not cover unrelated content changes.
- Static output: verify the generated archive works without client-side
  JavaScript and adds no pagination scripts.

### Additional implementation verification

- Run `npm run build` and `npm test`; report dependency or environment blockers
  rather than treating an uncollected test run as passing.
- With the repository's current two-post content, the build must still produce
  exactly one archive page at `/blog/` with no `/blog/2/` and no navigation
  links, confirming pagination activates only when needed.
- Build twice and compare archive output to confirm deterministic later-page
  URLs and content.