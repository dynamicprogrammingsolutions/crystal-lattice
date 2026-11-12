# Paginate the Blog Archive

Generate a paginated static blog archive while preserving existing site behavior.

## Requirements checklist

- [ ] Keep `/blog/` as the first archive page.
- [ ] Generate stable later archive pages with no more than twenty posts per page.
- [ ] Provide accessible previous/next navigation between archive pages.
- [ ] Preserve the home page, tag pages, feed, sitemap, individual-post navigation, post order, and zero-JavaScript output.

## Questions and decisions

- **Design decision — later-page URL pattern:** The requirement calls for stable URLs but does not specify their exact shape. Recommendation: use a readable Eleventy pagination permalink such as `/blog/page/2/`, retaining `/blog/` for page one. Confirm this public URL choice before implementation.

## Supporting details

- `content/blog.njk` currently renders all posts at `/blog/`.
- `_includes/postslist.njk` reverses the supplied post list; preserve the current rendered order when slicing pages.
- `content/index.njk`, `content/tag-pages.njk`, `content/feed.xml.njk`, and `content/sitemap.xml.njk` consume post collections independently and should remain unaffected.
- `tests/archive-output.test.js` currently contains only a placeholder comment; `npm test` uses Node’s built-in test runner, and `npm run build` invokes Eleventy.
- The project README describes the static site, but there is no archive-pagination documentation or specification. Document verified public behavior in the existing README only if useful; do not create a placeholder documentation page.

## Implementation plan

Status: Draft

### Design

Use Eleventy’s built-in pagination in the blog archive template, with a page size of twenty and a stable permalink scheme that keeps the first output at `/blog/`. Keep the paginated data scoped to this archive so tags, the home page, feed, sitemap, and post pages continue to use their existing collection behavior. Preserve the existing list rendering order when selecting each page’s posts.

Render a semantic navigation region on each archive page. Include a previous link except on the first page and a next link except on the last page. Keep the navigation as generated HTML; do not add client-side JavaScript.

Add production-build tests that exercise the generated site rather than bypassing Eleventy. Use enough posts in test fixtures or test setup to cross page boundaries, and assert that archive pages collectively contain each post once, respect the page limit and existing order, and link to the correct adjacent pages. Also assert the preserved output boundaries named in the requirements.

### Risks and rollback

- Pagination may unintentionally affect other collection consumers or sitemap entries. Keep pagination scoped to `content/blog.njk` and verify those outputs in the production build.
- Reversing posts before rather than after pagination could change page membership or order. Test both the per-page order and concatenated archive order against the current rendered sequence.
- Generated URLs are public and may be bookmarked or indexed. Resolve the URL-pattern decision before implementation; if output is incorrect, revert the archive template change and regenerate the site.
- If archive navigation is missing at a boundary or lacks accessible semantics, the static archive remains usable only with avoidable friction. Verify first, intermediate, and final pages in generated output.

### Order logic

First settle the later-page URL pattern because it is a public contract. Then implement pagination in the archive alone, followed by generated-output tests that establish page membership, navigation, and preservation of other site outputs. Update user-facing documentation only after the behavior is implemented and verified. The work can stop safely after the template and tests pass; documentation should not claim behavior before then.

### Implementation decisions and open questions

- Keep pagination local to the blog archive and use Eleventy’s built-in pagination.
- Preserve the existing list’s rendered order while distributing posts across pages.
- Decide the exact stable later-page URL pattern before implementation; recommendation is `/blog/page/<number>/`.
- Use semantic, accessible previous/next navigation, without client-side JavaScript.

### Documentation

- After implementation, update the README if a concise statement of archive pagination benefits site users. Do not add a standalone page solely for this feature.
- Keep the task checklist and implementation notes aligned with actual implementation and verification.

### Task checklist

- [ ] Confirm and record the stable later-page URL pattern.
- [ ] Configure archive-only Eleventy pagination with twenty posts per page.
- [ ] Add accessible previous/next navigation with correct boundary behavior.
- [ ] Add production-build coverage for page count, page size, post uniqueness, order, and navigation.
- [ ] Verify the home page, tags, feed, sitemap, post navigation, and static no-JavaScript output remain intact.
- [ ] Update maintained user documentation if appropriate.
- [ ] Record completion evidence and any deviations in implementation notes.

### Requirement verification

- Archive pagination requirements: run the production build with enough posts to produce multiple pages, then inspect generated HTML to verify `/blog/` is page one, each page has at most twenty posts, the pages cover each post exactly once in the preserved order, and previous/next links are present only where applicable. This does not test hosted deployment or search-engine indexing.
- Accessible navigation requirement: assert semantic navigation markup, descriptive previous/next link text, and correct destinations in generated output for first, intermediate, and final pages. Automated output checks do not replace manual assistive-technology review if that is required by project policy.
- Preservation requirements: production-build checks compare the home page, tag pages, feed, sitemap, individual-post navigation, and generated HTML for absence of client-side scripting. These checks cover the fixture’s generated output, not external consumers.

### Additional implementation verification

- Run `npm test` and `npm run build` after the focused production-output tests pass.
- Review the generated output and repository diff to ensure no unrelated collection or template changes.