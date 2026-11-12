# Blog archive pagination

Paginate the blog archive at `/blog/` into pages of at most 20 posts with
accessible previous/next navigation, preserving every other site output and the
static zero-JavaScript build. The design below was presented in planning and the
user instructed to proceed with it; this file records it for execution.
Creating this file does not authorize implementation.

## Requirements checklist

- [ ] `/blog/` remains the first archive page, listing the archive in the
      current order (newest first) with at most 20 posts.
- [ ] Each additional archive page contains at most 20 posts and is published
      at a stable URL: `/blog/2/`, `/blog/3/`, and so on.
- [ ] Across all archive pages, every post appears exactly once, in preserved
      order: page 1 holds the newest posts and later pages continue toward the
      oldest, each page newest first within itself.
- [ ] Archive pages provide accessible previous/next navigation: a `nav`
      landmark with link text that states the direction, each link present only
      when a page exists in that direction.
- [ ] The home page, tag pages, feed, sitemap, and individual-post pages and
      their navigation are unchanged by this work.
- [ ] The build output remains static; archive pagination requires no
      client-side JavaScript and adds no scripts.
- [ ] `README.md` describes the paginated archive behavior in the same change
      that makes it true (approved documentation policy).
- [ ] Automated production-build evidence covers the paginated archive and the
      preserved outputs, and the full suite passes (approved testing policy).

## Questions and decisions

- **Decision (approved):** later pages live at `/blog/<n>/` with `n` starting at
  2; page 1 keeps `/blog/`. This was proposed in planning and the user approved
  proceeding with that plan. It is user-visible URL structure; any change
  requires user re-approval and returns the plan to `Draft`.
- **Decision:** page 1 holds the newest posts and later pages continue oldest
  (the current display order, carried across pages). Traces directly to the
  "preserve post order" requirement.
- **Decision:** the archive template renders its own list markup instead of
  changing `_includes/postslist.njk`. The shared include reverses internally and
  is consumed by the home page and tag pages; keeping it untouched protects
  those outputs. Local, reversible implementation choice.
- **Decision:** navigation link text is "Newer posts" (previous) and "Older
  posts" (next) inside `<nav aria-label="Blog archive">`. Local, reversible
  implementation choice; acceptance is the accessible-nav requirement above.
- **Decision:** the feed and sitemap templates are not modified. The sitemap
  iterates `collections.all`, and Eleventy adds only the first page of a
  paginated template to collections, so `/blog/` appears there exactly as
  today; verify this in the built output rather than assuming it.
- No unresolved requirement questions.

## Supporting details

- `content/blog.njk` currently has `permalink: /blog/` and renders the entire
  `collections.posts` collection through `_includes/postslist.njk`.
- `_includes/postslist.njk` renders `postslist | reverse`, so the displayed
  order is newest first (`collections.posts` is date-ascending). Consumers:
  `content/index.njk` passes `collections.posts | head(-3)`; `content/tag-pages.njk`
  passes `collections[tag]`. Neither may change.
- `content/feed.xml.njk` iterates `collections.posts | reverse`; it is
  independent of the archive template.
- `content/sitemap.xml.njk` iterates `collections.all`.
- Fixture content is two posts (`first` 2026-01-01, `second` 2026-01-02, both
  tagged `posts` via `content/posts/posts.json`). With a size of 20 the real
  site builds a single archive page, so multi-page behavior must be exercised
  through synthetic posts in a temporary fixture, not by adding content to the
  repository.
- Eleventy 3 pagination supports `data: collections.posts`, `size: 20`,
  `reverse: true`, and an `alias`; `pagination.pageNumber`,
  `pagination.href.previous`, and `pagination.href.next` drive the permalink and
  navigation. A conditional templated permalink keeps page 0 at `/blog/`.
  Nunjucks arithmetic (`pagination.pageNumber + 1`) works in the permalink; no
  new Eleventy filter is needed and `eleventy.config.js` stays untouched.
- `tests/archive-output.test.js` contains only a placeholder comment. The test
  script is `node --test tests/*.test.js`. `@11ty/eleventy ^3.0.0` is declared
  but not installed; `npm install` is required before any build or test run.
- Documentation policy (AGENTS.md, `docs/development/documentation.md`) was
  read. No documentation structure is being created or moved, so only the
  README's supported-behavior text changes. `docs/development/index.md` notes
  no archive pagination specification exists, which stays true — no spec is in
  scope for this request.

## Implementation plan

Status: Draft

### Design

`content/blog.njk` is the only template that changes. It becomes Eleventy's
pagination source of truth for the archive:

- Pagination config: `data: collections.posts`, `size: 20`, `reverse: true`,
  alias `pageposts`. Reversal happens before slicing, so each page's slice is
  already newest first and the template renders the slice directly — one
  reversal total, matching today's displayed order.
- Permalink: `/blog/{% if pagination.pageNumber > 0 %}{{ pagination.pageNumber + 1 }}/{% endif %}`,
  producing `/blog/` for page 0 and `/blog/2/`, `/blog/3/`, … thereafter.
- Page body: the same `Archive` heading, an archive-owned
  `<ol class="postlist">` over `pageposts`, then the navigation block.
- Navigation: only when at least one direction exists —
  `<nav aria-label="Blog archive">` containing, conditionally,
  `pagination.href.previous` as "Newer posts" and `pagination.href.next` as
  "Older posts". Zero JavaScript.

Everything else keeps its current data flow. `collections.posts` itself is not
modified, so the home page (`head(-3)`), tag pages, and feed read it exactly as
before. The sitemap reads `collections.all`, which gains no new entries: only a
paginated template's first page joins collections, and `/blog/` already did.
With 20 or fewer posts the build produces a single `/blog/` page with no
navigation — today's behavior, byte-for-byte if the list markup matches.

Compatibility states: before and after the change, the site is fully static and
the archive URL scheme is `/blog/` plus later numbered pages; no persisted data
or external contract exists. Existing deep links to `/blog/` keep working.

### Verification strategy

The decisive evidence is the real production build crossing the real Eleventy
pagination boundary, at content volume where pagination actually engages:

1. Before any edit, `npm install`, build the site to a temporary output, and
   record hashes of the generated home, tag, feed, sitemap, and post-page files
   (the pre-change baseline).
2. Rewrite `content/blog.njk` per the design.
3. Replace the placeholder in `tests/archive-output.test.js` with production-
   build evidence: a temporary fixture directory mirroring the repo layout
   (`eleventy.config.js`, `_includes`, the existing `.njk` templates, plus ~45
   synthetic posts with ascending dates), built with the real Eleventy 3
   programmatic API. Assertions at the generated-HTML boundary:
   - exact page set `/blog/`, `/blog/2/`, `/blog/3/` with counts 20/20/5 and no
     other archive pages;
   - global order newest-to-oldest across pages with no duplicates or gaps;
   - nav hrefs and directional labels correct on every page, including
     boundary omission (no "Newer posts" on page 1, no "Older posts" on the
     last page);
   - home shows the 3 newest posts, tags render their members, the feed lists
     all posts newest first, the sitemap contains `/blog/` and post URLs, post
     pages exist with working prev/next context, and no `<script` appears in
     any generated page.
   With the repo's own two posts, additionally assert `/blog/` is a single page
   without navigation.
4. Rebuild the unmodified two-post site after the edit and diff the preserved
   outputs against the baseline hashes; they must be byte-identical.
5. Update `README.md`, then run `npm run build` and `npm test` and confirm both
   collect and exit cleanly.

### Risks and the way back

- Blast radius is `content/blog.njk`, one test file, and the README; no config,
  data, or dependency changes. Rolling back is reverting those files.
- A mis-rendered conditional permalink could publish wrong or missing page
  URLs — caught by the exact-page-set assertion.
- A double reversal (pagination `reverse` plus the shared include's internal
  reverse) could scramble order — avoided by archive-owned markup and caught by
  the order-continuity assertion.
- Pagination pages leaking into `collections.all` would alter the sitemap —
  checked by the baseline diff; if it happens, stop and raise it rather than
  hand-editing the sitemap template.
- The fixture build depends on the Eleventy 3 programmatic API surface
  (`configPath` option); if that differs in the installed version, adapt the
  fixture bootstrap and report the deviation.

### Order logic

Step 1 must precede any edit because the preservation baseline needs pre-change
output. Step 2 is the only step that changes public output and is the first safe
stop point. Evidence (step 3) and preservation proof (step 4) precede the
documentation touch (step 5) so the README never claims unverified behavior.
Each step ends in a consistent state.

### Implementation decisions and open questions

- The approved URL decision (`/blog/<n>/`, n ≥ 2) is material; it is recorded in
  Questions and decisions and must not change without re-approval.
- List markup, nav labels, and aria-label are local, reversible choices made
  here so execution needs no further input; they can be adjusted without
  reopening requirements as long as the accessible-nav requirement still holds.
- No open questions remain for the user.

### Documentation

- `README.md`: one supported-behavior sentence for the paginated archive —
  `/blog/` plus `/blog/2/`, `/blog/3/`, … at 20 posts per page with
  previous/next links, no JavaScript. Audience: site users and maintainers.
  Written in the same change as the behavior. No new spec pages or placeholder
  directories.

### Task checklist

- [ ] Install dependencies and capture the pre-change baseline build output
      hashes (home, tags, feed, sitemap, post pages) to a temporary location.
- [ ] Rewrite `content/blog.njk` with the pagination config, conditional
      permalink, archive-owned list markup, and previous/next navigation.
- [ ] Replace the placeholder in `tests/archive-output.test.js` with the
      production-build fixture evidence described in the verification strategy.
- [ ] Rebuild the two-post site and diff preserved outputs against the baseline.
- [ ] Update `README.md`.
- [ ] Run `npm run build` and `npm test`; both must collect and exit cleanly.

### Requirement verification

- First page, ≤20 posts, stable later pages, preserved order — exact page set,
  per-page counts, and order-continuity assertions on generated HTML from the
  45-post fixture build (the user-relevant boundary: the published pages).
  Not covered: visual styling.
- Accessible navigation — nav landmark, directional link text, and href
  assertions on every generated archive page. Not covered: screen-reader user
  testing.
- Preserved outputs — byte-identical baseline diff on the two-post build plus
  fixture regression assertions. Not covered: future unrelated changes.
- Zero-JavaScript static output — absence of `<script` in generated pages and
  byte-identical preserved outputs. Not covered: third-party scripts (none
  exist in the fixture).
- README currency — the sentence appears in the same change; verified by
  inspection of the README content (documentation task, not test task).
- Evidence and suite — `npm run build` and `npm test` collect and exit cleanly.

### Additional implementation verification

- Build twice and diff the two outputs to confirm later-page URLs and content
  are deterministic across builds — this is what "stable" means here.
