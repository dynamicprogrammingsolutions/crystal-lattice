# Paginate the blog archive

Add paginated, navigable archive pages while keeping the existing site output and post ordering intact.

## Requirements checklist

- [ ] Keep the first archive page at `/blog/` and generate stable URLs for later pages.
- [ ] Limit each archive page to at most twenty posts while preserving the current post order and avoiding omissions or duplicates.
- [ ] Provide accessible previous/next navigation between adjacent archive pages.
- [ ] Preserve the home page, tag pages, feed, sitemap, individual-post navigation, and static zero-JavaScript output.

## Questions and decisions

- **Design decision — later-page URL pattern (open, blocks implementation):** The request requires stable later-page URLs but does not specify their shape. Recommendation: use `/blog/page/2/`, `/blog/page/3/`, and so on, retaining `/blog/` for the first page. The concatenated upstream Eleventy Base Blog pattern (`/blog/page2/`, per `UPSTREAM.md` provenance) was considered as an alternative. Both are stable and no existing URLs conflict, so the choice is reversible now but must be fixed before implementation and left unchanged once pages are published. Confirm this public URL pattern before implementation.
- No unresolved requirement questions.

## Supporting details

- `content/blog.njk` currently renders the full `collections.posts` collection at `/blog/`.
- `_includes/postslist.njk` hard-codes `postslist | reverse` and is shared by the home page, tag pages, and the archive. A pagination chunk already in display order (newest first) would be reversed again if passed through it, so the archive must render its page items directly; the include stays untouched so home and tag output cannot drift.
- Separate templates own the other outputs: `content/index.njk` lists `collections.posts | head(-3)` (the newest three), `content/feed.xml.njk` lists every post newest first from `collections.posts`, and `content/tag-pages.njk` paginates over all collections with `all` and `posts` filtered out. Keep pagination scoped to the blog archive.
- `tests/archive-output.test.js` currently contains only a comment about checking `/blog/index.html`; it has no production-output assertions. `npm test` runs `node --test tests/*.test.js` and `npm run build` runs `eleventy` (Eleventy ^3.0.0).
- Fixture content is two posts (`first` 2026-01-01, `second` 2026-01-02, tagged `posts` via `posts.json`), so a production build yields a single archive page. Multi-page pagination can only be exercised by building a temporary copy of the real templates and configuration with generated posts; production content stays untouched.
- `collections.posts` is date-ascending — the home page's `head(-3)` plus the include's reverse is what produces "newest three first" today — so page 1 must hold the newest posts. Eleventy pagination's `reverse` option reverses the data before chunking; its exact semantics are verified against the installed version during execution, with the multi-page test as the safety net.
- `eleventy.config.js` passthrough-copies `public/`, which does not exist in the repository; confirm the build tolerates this (assumption: warning, not error) when tests require clean exit codes.
- The sitemap template iterates `collections.all`; verify the resulting sitemap output rather than assuming how generated archive pages enter that collection.
- Verified fact: `_includes/layouts/post.njk` renders only the title, author, and body — no previous/next post links exist today. Preserving "individual-post navigation" therefore means keeping post page rendering and the existing listing links that navigate to posts unchanged.

## Implementation plan

Status: Draft

Use Eleventy's build-time pagination for `collections.posts` in the blog archive template: configure the data so page 1 holds the newest posts (expected to be the pagination `reverse` option, verified against the installed Eleventy during execution), keep the existing `/blog/` permalink for the first page, and use the approved stable pattern for subsequent pages. Because `_includes/postslist.njk` hard-codes a reverse and would double-reverse a display-ordered chunk, the archive renders its own page-item list while the include stays untouched for the home and tag pages. Wrap the previous/next links in a named `<nav>` landmark with meaningful link text, omitting a direction's link at the corresponding boundary and rendering no nav at all when only one page exists. Generate plain HTML only, with no client-side JavaScript.

Keep the pagination change scoped to the archive. Verify the home page, tags, feed, sitemap, and post pages through production build output from the real content. Because the fixture ships only two posts, the multi-page coverage builds a temporary copy of the real templates, includes, and configuration with generated extra posts, runs the actual Eleventy build, and asserts page sizes (twenty maximum), page 1 holding the newest posts, complete ordered coverage without omissions or duplicates, stable routes, and previous/next presence and boundaries. Production content is not modified. Use the real build path rather than mocking the pagination or rendering behavior.

The change is additive, but incorrect pagination can omit or duplicate posts, alter ordering, create broken links, or unexpectedly affect collection-driven outputs. Test those outputs before accepting the change. The blast radius stays limited to the archive template and tests while `postslist.njk` remains untouched; editing that shared include would ripple into the home and tag pages and is out of bounds. If generated routes or other outputs regress, revert the archive pagination/template changes and adjust the implementation without changing the existing collection consumers.

Execution order: confirm the later-page URL pattern first because it is public and stable. Then implement archive pagination and navigation together, add production-output coverage at the same boundary, and update the existing maintained documentation once the behavior is implemented. A template change that builds cleanly over the real content is a safe stopping point between implementation and test work. Tests that exercise multiple pages block completion; unrelated output preservation checks ensure the scoped change remains isolated.

### Implementation decisions and open questions

- The archive uses Eleventy build-time pagination; no runtime JavaScript or client-side state is introduced.
- The first page retains `/blog/`; the later-page URL pattern remains unresolved pending confirmation. Recommendation: `/blog/page/<number>/`, with the concatenated upstream pattern `/blog/page2/` as the considered alternative.
- The archive renders its page items directly in display order (newest first). `_includes/postslist.njk` stays untouched: its hard-coded `| reverse` would double-reverse a display-ordered chunk, and changing it would ripple into the home and tag pages.
- Pagination is configured so page 1 holds the newest posts, matching today's archive ordering; the exact `reverse` semantics are confirmed against the installed Eleventy during execution.
- Multi-page test coverage uses a temporary copy of the real templates, includes, and configuration with generated posts; production content is unchanged.
- No change to post, tag, feed, or home-page collection behavior is planned.

### Documentation

Update the maintained documentation only as needed to describe archive pagination, in the same change as the behavior. `docs/development/index.md` currently states "No archive pagination specification exists."; revise that line once the paginated archive is documented, adding the description in place or as the smallest structure that serves its reader — no placeholder pages. Keep `README.md`'s list of generated outputs accurate.

### Task checklist

- [ ] Confirm the public URL pattern for later archive pages.
- [ ] Add build-time archive pagination while preserving first-page URL and ordering.
- [ ] Add accessible previous/next navigation with correct boundary behavior.
- [ ] Add production-build coverage using a temporary copy of the real templates and configuration with generated posts (production content unchanged) to exercise multiple pages.
- [ ] Verify preservation of home, tags, feed, sitemap, post pages, listing navigation to posts, and zero-JavaScript output.
- [ ] Update maintained documentation, including the archive-pagination line in `docs/development/index.md`, to match implemented behavior.

### Requirement verification

- Archive routes, page size, ordering, completeness, and previous/next boundaries: run the real Eleventy build on a temporary copy of the real templates and configuration with generated posts spanning multiple pages, then inspect the generated archive HTML and links. This deliberately does not rely on a mocked pagination result, and it does not cover screen-reader or visual behavior.
- Preserved site outputs and static behavior: inspect the production build of the real content — home list, tag pages, feed containing every post newest first, sitemap enumerating all pages (new archive URLs included by that rule), post pages rendering as today (title, author, body; no post-to-post links exist today) with listing links to posts unchanged, and no client-side script emitted. This asserts generated output behavior, not byte-for-byte identity with the pre-change build.
- Accessible navigation: assert navigation landmarks and meaningful previous/next link text in the generated HTML. Manual screen-reader usability is not covered by this automated check.

### Additional implementation verification

- Run the repository test suite and production build after the focused output checks.