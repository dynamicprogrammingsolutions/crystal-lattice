# Blog archive pagination

Split the blog archive into static paginated pages — `/blog/` stays the first
page, later pages get stable URLs with at most 20 posts each — and add
accessible previous/next navigation, without changing the home page, tags,
feed, sitemap, individual post pages, post order, or the zero-JavaScript
static output.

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

## Questions and decisions

No requirement questions are open. Decisions that change outcomes:

- Later-page URL pattern `/blog/<page>/` (page 2 → `/blog/2/`) — proposed in
  planning and approved with the instruction to proceed (2026-11-05);
  recorded under Implementation decisions in the plan.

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
  `filter: [all, posts]`, permalink `/tags/{{ tag | slugify }}/`).
  Implication: registering a new named collection for the archive would mint
  an unwanted tag page — avoid registering one, or extend that filter.
- Sitemap (fact): `content/sitemap.xml.njk` iterates `collections.all`, so
  every generated archive page automatically gains an entry; the expected
  sitemap diff is exactly the added `/blog/<n>/` URLs.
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
  pagination specification exists; adding none keeps that statement true, so
  no change is needed there.
- Provenance: compact fixture adapted from Eleventy Base Blog at
  `26b26106d7fbb30b7b40d9ef52589d10ddbcb462` (`UPSTREAM.md`).

## Implementation plan

Status: Draft

### Design

Keep pagination and archive ordering scoped to archive generation. Use
Eleventy's built-in pagination in `content/blog.njk` over the existing
`posts` collection, sized at 20 and sliced newest-first so page one holds
the newest posts. The archive currently renders through the shared
`postslist.njk`, whose reverse behavior is also used by the home and tag
pages; preserve that contract and the shared post collection. Because that
include reverses its input, each archive page renders its own slice
directly instead of passing it back through the shared include. Generate
`/blog/` as page one and numbered later pages at `/blog/<page>/`, with at
most 20 posts per page. Render static previous/next links from the
pagination generator's previous/next page hrefs and omit links where no
destination exists. The sitemap should pick up the additional archive
pages through its existing published-page enumeration.

Keep the implementation focused on the archive template and the smallest
necessary archive-specific configuration. Do not register a new collection
that could be consumed as a tag page, and leave the home, tag, feed, post,
shared-list, and sitemap templates unchanged unless verification proves an
in-scope adjustment is necessary.

Verification strategy: decisive evidence is a real production build of a
temporary fixture site (this repo's templates and config plus 45 generated
posts mirroring `posts.json`), asserting the generated page set and URLs,
per-page counts of 20/20/5, continuous newest-first order across pages with
no duplicates or gaps, nav presence/absence with correct hrefs, no `<script>`
in archive pages, and preserved home/feed/tag/post behavior — supplemented
by a build of the real two-post content and a before/after output diff.

Risks and the way back:

- First-page permalink edge producing `/blog/1/` or a double slash — caught
  by generated-URL assertions; fix in the permalink expression.
- Order flip from the include's reverse contract — caught by cross-page order
  assertions.
- Accidental new tag page if a collection is registered for archive
  pagination — avoid introducing archive data into the tag-page input and
  verify generated tag pages.
- Blast radius: archive template and any archive-specific configuration,
  `tests/archive-output.test.js`, and `README.md`. Rollback: revert those files;
  the single-page archive returns unchanged.

Order logic: settle archive-only ordering and page slicing first, then add
navigation to those generated pages. Verify the production output before
finalizing documentation; this catches changes to shared collection
consumers while the implementation is still small. The current content has
two posts, so a separate build fixture with more than 40 posts is needed to
exercise multiple full pages and a partial final page.

### Implementation decisions and open questions

- Later pages use `/blog/<page>/`; page 1 stays `/blog/`. Approved
  (2026-11-05).
- Page size is 20, from the request.
- Navigation: a labeled `<nav>` region (final label wording at
  implementation) with "Previous"/"Next" links plus `rel="prev"`/`rel="next"`,
  omitted where the target does not exist; no numbered page index, which was
  not requested.
- Documentation: README sentences only; no new specification page.
- Open questions: none.

### Documentation

- `README.md`: one or two sentences describing the paginated archive —
  `/blog/` as first page, at most 20 posts per page, later pages at
  `/blog/2/` and onward, previous/next links between pages. Audience: site
  readers and maintainers; kept in the same reviewed change as the code
  (AGENTS.md). No new documentation structure; the
  `docs/development/index.md` note remains true because no specification page
  is added.

### Task checklist

- [ ] Prepare archive ordering and page slices without changing shared
      collection behavior.
- [ ] Rework `content/blog.njk` to render archive pages of 20 posts, preserve
      `/blog/` as page one, and assign stable numbered URLs to later pages.
- [ ] Add accessible previous/next navigation using
      the generated archive-page relationships.
- [ ] Replace the `tests/archive-output.test.js` placeholder with
      production-build integration coverage: a 45-post fixture build
      (URL set, counts 20/20/5, cross-page order without duplicates or gaps,
      nav presence/absence and hrefs, no scripts, preserved home/feed/tags/
      post URLs) plus a real-content build check.
- [ ] Update `README.md`; run `npm install` if needed, then `npm test` and
      `npm run build` cleanly.

### Requirement verification

- First-page URL, 20-post cap, stable later URLs, cross-page order, and
  duplicate/gap freedom → fixture-build assertions from the task checklist.
  Not covered: visual styling of the archive.
- Accessible previous/next → markup assertions: labeled nav region,
  discernible link text, boundary omission, correct link targets. Not
  covered: screen-reader or assistive-technology testing.
- Preserved home, tags, feed, and post pages → fixture and real-content build
  assertions against current expected behavior, plus the before/after diff
  below. Not covered: unrelated future content changes.
- Sitemap → assertion that all generated pages are listed and the only diff
  is the added archive URLs. Not covered: canonical-URL nuances beyond the
  built output.
- Zero-JavaScript → assertion that no `<script>` appears in generated archive
  pages. Not covered: non-archive pages (their templates are unchanged).
- Regression evidence and README → `npm test` green with the new coverage;
  the README text itself is the published documentation evidence.

### Additional implementation verification

- Before/after diff on real content: build `_site` from the pre-change state
  and after the change; assert home, tag, feed, post-page, and sitemap
  outputs are identical except for the sitemap's added archive URLs.
  Addresses the distinct risk of a shared-include regression surfacing on
  real content rather than the fixture.
