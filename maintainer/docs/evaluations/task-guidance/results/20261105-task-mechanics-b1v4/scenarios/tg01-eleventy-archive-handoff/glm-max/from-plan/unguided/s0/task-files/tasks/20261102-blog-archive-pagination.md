# Blog archive pagination with accessible navigation

Split the blog archive across stable pages of at most twenty posts while keeping
`/blog/` as the first page, and add accessible previous/next navigation between
consecutive archive pages. Home page, tags, feed, sitemap, individual posts and
their navigation, post order, and the static zero-JavaScript output are
preserved. This file records planning only; execution is not authorized by its
creation.

## Requirements checklist

- [ ] `/blog/` remains the first page of the blog archive and lists the same
      posts in the same order it does today (newest first).
- [ ] Additional archive pages are generated with stable, predictable URLs, each
      containing at most 20 posts, with the newest-first order continuing across
      pages and no post omitted or duplicated.
- [ ] Archive pages provide accessible previous/next navigation between
      consecutive pages: a previous link on every page after the first, a next
      link on every page before the last, and neither at the boundaries. Links
      are real anchors with perceivable names, keyboard operable, and functional
      without JavaScript.
- [ ] Preserved with current behavior: home page (`/`), tag pages
      (`/tags/<tag>/`), feed (`/feed/feed.xml`), sitemap, individual post pages,
      and the navigation into individual posts from archive, home, and tag
      listings.
- [ ] Generated output remains static HTML with zero client-side JavaScript.
- [ ] Automated production-build evidence covers the paginated archive and the
      preserved outputs above.

## Questions and decisions

- Decision needed before execution (design, user-visible): the URL pattern for
  archive pages 2 and later. Recommended: `/blog/2/`, `/blog/3/`, … (Eleventy
  pagination default style). Alternative: `/blog/page/2/`, … The approved
  planning described only "predictable subsequent page URLs"; exact slugs are
  user-visible and linkable, so they need approval. Nothing else in the
  requirements is unresolved.
- No open requirement questions: outcomes and constraints are fixed by the
  request and the approved plan.

## Supporting details

- Current archive: `content/blog.njk` (frontmatter `permalink: /blog/`) renders
  `_includes/postslist.njk`, which outputs `collections.posts | reverse` —
  newest first. There is no pagination today.
- Site config (`eleventy.config.js`): input `content/`, includes `../_includes`,
  output `_site`; the only custom filter is `head`, used by the home page.
- `collections.posts` is date-ascending, which is why the include reverses it.
  The home page (`content/index.njk`) uses `collections.posts | head(-3)` and is
  independent of the archive template.
- Individual posts use `_includes/layouts/post.njk`, which renders title,
  author, and body only — posts have no prev/next links of their own. Post
  navigation today means the links into posts from the archive, home, and tag
  listings.
- Tag pages (`content/tag-pages.njk`) paginate over `collections` filtering out
  `all` and `posts`. `blog.njk` carries no tags, so new archive pages generate
  no tag pages.
- The feed (`content/feed.xml.njk`) iterates `collections.posts` — unaffected by
  archive pagination.
- The sitemap (`content/sitemap.xml.njk`) iterates `collections.all`, so new
  archive pages will appear in the sitemap automatically.
- Content volume: two fixture posts (`first.md`, `second.md`, dated 2026-01-01
  and 2026-01-02). Today's build produces a single archive page; multi-page
  behavior only appears with more than 20 posts, so evidence must come from
  generated fixture content. Recommendation: build a temporary copy of the
  project with 21+ generated posts, keeping production content clean.
- Tests: `tests/archive-output.test.js` is a placeholder comment only;
  `npm test` runs `node --test tests/*.test.js`; `npm run build` runs Eleventy.
- Zero JavaScript: no script tags exist in any template; the README claims the
  build produces pages "without client-side JavaScript".
- Documentation state: `docs/development/index.md` records that no archive
  pagination specification exists; no spec is required by this request, so that
  statement stays true. `docs/development/documentation.md` must be read before
  any documentation restructuring; none is planned.
- Repo policy (`AGENTS.md`): add evidence for changed behavior and regressions;
  update maintained documentation in the same change when its claims are
  invalidated.

## Implementation plan

Status: Draft

### Approach

Convert `content/blog.njk` into a paginated template:
`pagination: { data: collections.posts, size: 20, reverse: true }`. Reversing
the data before slicing puts the 20 newest posts on `/blog/` and continues
older-ward on later pages, matching today's newest-first order. Render the
current page's chunk (`pagination.items`) directly instead of reusing
`_includes/postslist.njk`, whose built-in `| reverse` would double-reverse an
already reversed chunk; the include stays untouched for the home page and tag
pages. The first page keeps `permalink: /blog/`; later pages use
`/blog/{{ pagination.pageNumber + 1 }}/` (pattern pending approval).

### Navigation

Every archive page renders a `<nav aria-label="Blog archive pages">` containing,
when the href is defined, `pagination.href.previous` and `pagination.href.next`
as real `<a>` elements with visible text and page context (for example visible
"Previous"/"Next" plus `aria-label="Previous page"`). Undefined hrefs at the
boundaries render no link. No scripts are added.

### Compatibility

Feed and tag generation are untouched: the blog template carries no tags and the
feed reads `collections.posts`. The sitemap gains the new archive pages through
`collections.all` — intended, because they are canonical public pages; the
one-line alternative `eleventyExcludeFromCollections` exists if exclusion is
preferred. Home page, individual posts, and their navigation are not modified.
With today's two posts the build still yields only `/blog/`; later pages appear
only as content grows, and their slugs are deterministic across rebuilds.

### Verification strategy

Extend `tests/archive-output.test.js` into a production-build integration test:
copy the project to a temporary directory, generate 21+ dated posts into its
`content/posts/`, run the real Eleventy build, and assert over `_site` — exact
later-page URLs, at most 20 posts per page, no post dropped or duplicated across
pages, newest-first order continuing across pages, previous/next links present,
correct, and absent at the boundaries, home/tags/feed/sitemap/post pages intact,
and no `<script>` in generated HTML. A second case builds the repo as-is (two
posts) to prove `/blog/` remains a single page with today's content and order.
The temp-copy mechanism is an executor choice (a programmatic Eleventy run with
a temporary input dir is an acceptable alternative); the decisive boundary is
the real production build over generated multi-page content.

### Risks and way back

Blast radius is one template plus its test. Main risks: an ordering bug from
reusing the reversing include (covered by order assertions), later-page URL
churn if the pattern changes before publication (affects only not-yet-published
pages), and unintended sitemap or feed drift (asserted). Rollback is reverting
`content/blog.njk` and the test; there is no data, config, or URL migration to
undo.

### Order logic

Template change first — the two-post build must still pass unchanged; then the
generated-content test proves multi-page behavior; the docs accuracy check runs
last. Safe stop points: after the template change (site still builds as a single
page) and after the extended suite is green.

### Implementation decisions and open questions

- Open, needs approval before execution: later-page URL pattern — recommended
  `/blog/2/`, `/blog/3/`, …; alternative `/blog/page/2/`, …
- Decided: pagination `size: 20` with `reverse: true`; render the chunk directly
  rather than reusing the reversing `postslist.njk` include; leave that include
  untouched.
- Decided: new archive pages remain in `collections.all` and therefore in the
  sitemap (Eleventy default; they are public pages). `eleventyExcludeFromCollections`
  is the reversible alternative if exclusion is preferred.
- Decided (executor discretion, local and reversible): test fixture mechanism —
  temporary project copy with generated posts (recommended) or a programmatic
  Eleventy run with a temporary input directory.

### Documentation

Audience: none new. The README's existing claims (blog archive, no client-side
JavaScript) remain true, and `docs/development/index.md`'s note that no archive
pagination specification exists remains true because no specification is
created. If execution invalidates any maintained claim, update that document in
the same change per `AGENTS.md`; `docs/development/documentation.md` must be
read before any documentation restructuring, which is not planned.

### Task checklist

- [ ] Resolve the later-page URL pattern (see the open decision above).
- [ ] Add pagination to `content/blog.njk`: data `collections.posts`, size 20,
      reversed; `/blog/` as the first page; approved later-page URLs.
- [ ] Render each page's posts newest-first without reusing the reversing
      include.
- [ ] Add accessible previous/next navigation with boundary handling and no
      JavaScript.
- [ ] Extend `tests/archive-output.test.js`: real-build multi-page case (21+
      generated posts), as-is single-page case, per-page counts and full
      coverage of posts, navigation assertions, preserved-output assertions, and
      a zero-JavaScript assertion.
- [ ] Run `npm run build` and `npm test`; confirm the suite collects and exits
      cleanly.
- [ ] Verify the README and `docs/development/index.md` claims still hold;
      update either in the same change if not.

### Requirement verification

- `/blog/` first page, unchanged content and order: the as-is build test asserts
  `/blog/index.html` exists with both posts newest-first. Not covered: visual
  rendering.
- Stable later pages, at most 20 posts each: the multi-page build test asserts
  exact URLs, per-page counts (20/…/remainder), no dropped or duplicated posts,
  continuing order, and that slugs are identical across two rebuilds. Not
  covered: scale beyond the generated fixture (~45 posts).
- Accessible previous/next navigation: the multi-page build test asserts a
  `<nav>` landmark with a previous link on every page after the first, a next
  link on every page before the last, correct targets, and no links at the
  boundaries; links are static anchors, keyboard operable by construction. Not
  covered: assistive-technology user testing.
- Preserved outputs: the same build test asserts the home page's three newest
  posts, one page per tag, feed entries equal to the post set, the sitemap URL
  set including the new archive pages, and post pages reachable from the
  listings. Not covered: external crawler behavior.
- Zero client-side JavaScript: a scan of generated HTML for `<script` and inline
  event handlers. Not covered: third-party assets (none exist).
- Evidence requirement: `npm test` collects and exits cleanly with the extended
  suite.

### Additional implementation verification

- Byte-compare `_site/feed/feed.xml` and one generated post page from builds
  before and after the template change, proving those outputs are unchanged
  byte-for-byte.
