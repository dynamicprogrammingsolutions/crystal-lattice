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
- [ ] The sitemap keeps listing all published pages: new archive pages appear
      in it and no other sitemap behavior changes.
- [ ] Archive browsing works with zero client-side JavaScript (static links
      only).
- [ ] Production-build regression evidence covers the new pagination and
      navigation behavior and the preserved outputs. (AGENTS.md, Testing)
- [ ] `README.md` documents the paginated archive behavior in the same change
      as the code. (AGENTS.md, Documentation)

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
- Capability (fact): Eleventy `^3.0.0` supports `pagination.before` (a filter
  applied to pagination data before slicing; available since 2.2.0) and
  exposes `pagination.pageNumber`, `pagination.href.previous`, and
  `pagination.href.next`. `node_modules` is not installed; execution starts
  with `npm install`.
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

Data flow: `collections.posts` (oldest-first) → `pagination.before` filter
reverses it to newest-first → Eleventy slices it into pages of 20 →
`content/blog.njk` renders each page with permalink `/blog/` on page 1 and
`/blog/<pageNumber + 1>/` on later pages. Each page's slice is reversed back
to the include's expected oldest-first input and rendered through the
unchanged `postslist.njk`. Navigation markup below the list uses
`pagination.href.previous` / `pagination.href.next`.

Responsibilities: archive ordering lives in one config filter; slicing, page
URLs, and nav targets come from Eleventy pagination plus `content/blog.njk`;
the shared include keeps its existing contract; no other template changes.

Compatibility: no new collection is registered (tag pages stay exactly as
they are); `postslist.njk`, `content/index.njk`, `content/feed.xml.njk`,
`content/tag-pages.njk`, and the post layout are untouched; the sitemap
picks up only the new archive URLs automatically.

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
- Accidental new tag page if a collection is registered instead — avoided by
  the `pagination.before` design; tag-page assertions catch it.
- `pagination.before` unavailable in the installed Eleventy version —
  fallback: register a `postsArchive` collection and add its name to
  `tag-pages.njk`'s `filter` (touches one preserved template; re-run the tag
  assertions). Choose this only if the primary path fails at execution.
- Blast radius: `content/blog.njk`, one filter in `eleventy.config.js`,
  `tests/archive-output.test.js`, `README.md`. Rollback: revert those files;
  the single-page archive returns unchanged.

Order logic: pagination data and slicing come first so ordering is settled
before presentation; navigation is layered on completed pagination;
coverage and documentation land last on finished behavior. With the current
≤20-post content, milestone 1 keeps `/blog/` materially unchanged, giving a
safe stop after every step.

### Implementation decisions and open questions

- Later pages use `/blog/<page>/`; page 1 stays `/blog/`. Approved
  (2026-11-05).
- Page size is 20, from the request.
- Slicing source: `collections.posts` through a `pagination.before` ordering
  filter; no custom collection, to protect tag pages.
- The archive hands each page's slice to `postslist.njk` reversed (oldest
  first) so the include's reverse contract still renders newest-first; the
  include stays untouched.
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

- [ ] Add the archive ordering filter to `eleventy.config.js` (reverse
      `collections.posts` as pagination input).
- [ ] Rework `content/blog.njk`: pagination front matter (size 20, `before`
      ordering, alias, `/blog/` first-page permalink, `/blog/<n>/` later
      pages) and render each page's slice through `postslist.njk` with the
      include's expected input order.
- [ ] Add accessible previous/next navigation using
      `pagination.href.previous` / `pagination.href.next`.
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
