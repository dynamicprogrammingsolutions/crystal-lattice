# Structured multi-author model with legacy compatibility

Implements the new author data model with dual-form support, migrates the
existing posts and authoring tooling, and records the evidence bundle that
the legacy-rejection gate requires. Nothing in this subtask rejects or
removes legacy acceptance.

Parent Task: tasks/20261105-multi-author-metadata-migration/000-main.md

## Requirements checklist

Owned requirements from the parent (R1–R5):

- [ ] The structured multi-author model is implemented in the D1-approved
  shape and is the data model templates and tooling consume (R1).
- [ ] The post layout and feed render author data through the new model for
  single- and multi-author posts; listing surfaces are verified compatible;
  the build stays green and author output matches the pre-migration baseline
  at every step (R2).
- [ ] `scripts/new-post.js` emits the new model, and the supported author
  front-matter workflow is documented in the same reviewed change (R3).
- [ ] Both existing posts are migrated without content loss; a content scan
  shows zero legacy `author` usage afterwards (R4).
- [ ] The R5 evidence bundle (zero-legacy scan, real-build generated-output
  assertions, baseline diff facts) is recorded in Implementation notes as the
  gate for subtask 020 (R5).

## Supporting details

- Legacy consumers (complete inventory): `_includes/layouts/post.njk:2`
  renders `{{ author }}`; `content/feed.xml.njk:5` emits
  `<author>{{ post.data.author }}</author>`; `scripts/new-post.js:1-3`
  generates `author: "..."`. `_includes/postslist.njk`, `content/blog.njk`,
  and `content/index.njk` reference no author data.
- Content: `content/posts/first.md:3` is `author: "Ada Example"`;
  `content/posts/second.md:3` is `author: "Grace Example"`; only these two
  posts exist.
- Normalization point: `content/posts/posts.json` directory data supports
  `eleventyComputed`; normalize once there so templates always read a single
  `authors` list (`post.data.authors`) and never branch on form. During this
  subtask a legacy `author` string is wrapped into the list; strictness is
  020's change.
- Tests: `tests/author-output.test.js` and `tests/archive-output.test.js`
  are placeholder comments; `npm test` runs `node --test tests/*.test.js`.
  Generated-output assertions must execute the real build (`npm run build`,
  output in `_site/`) — a mocked render does not count as evidence.
- No multi-author post exists in content; multi-author evidence uses a
  test-managed temporary post created and removed within the test run, so
  the decisive check traverses the real production path.
- The feed is minimal custom XML, not Atom-valid today; Atom validity is out
  of scope. Eleventy 3; output directory `_site/`.

## Implementation plan

Status: Draft

### Decided design

Same design as the parent plan: data-layer normalization in
`content/posts/posts.json` (`eleventyComputed`) exposes `authors` on every
post, wrapping a legacy `author` string during transition; the post layout
renders the comma-joined list in the existing `<p class="author">` element;
the feed emits one `<author>` element per author per entry; `postslist.njk`
stays titles-only under Q1's default; `scripts/new-post.js` emits the new
key; both posts are migrated to the new key while legacy acceptance remains.

Baseline first: capture the production build's author output before any
edit, into a temporary (uncommitted) location, and record the author-surface
diff facts in Implementation notes. The baseline is reproducible from the
pre-migration git state if a later session needs it.

### Order logic

Approval (D1/Q1) → baseline → normalization → templates → tooling → content
migration → tests → documentation → evidence bundle. Templates switch to the
normalized list before content changes, so no intermediate state renders
wrongly; the evidence bundle is last because it must describe the completed
migration.

### Risks and the way back

Mixed legacy/new forms across posts mid-migration are the main risk;
normalization makes mixed states valid by design and a standalone build after
each content change proves it. Blast radius is the two posts, two templates,
one script, `posts.json`, and tests. Each step is individually revertible;
migrated content remains recoverable via git history.

### Implementation decisions and open questions

- D1 (schema shape) and Q1 (listing display) are unresolved and block the
  first checklist item; obtain approval before implementing. Defaults if the
  user defers: name-string list; titles-only listings.
- Post-page rendering: join author names with `", "` inside the existing
  `<p class="author">` element (recommend).
- Feed: one `<author>` element per author per entry (recommend; keeps the
  current non-Atom shape).
- Baseline artifact: build output snapshot goes to a temp location; only the
  diff facts are recorded in Implementation notes.

### Documentation

- Document the supported author front matter for content authors in the
  smallest structure that serves them (short README section or a page under
  `docs/development/`), in the same reviewed change as the code. Mark
  rejection as target-only with a visible `Not implemented` marker; that
  claim becomes current guidance only in 020. Read
  `docs/development/documentation.md` before restructuring documentation; no
  placeholder pages.

### Task checklist

- [ ] Obtain user approval for D1 (schema shape) and confirm the Q1 default.
- [ ] Capture the pre-migration baseline: run the production build and record
  author output on post pages, the feed, and listing surfaces.
- [ ] Add `eleventyComputed` normalization in `content/posts/posts.json` with
  legacy dual-form support.
- [ ] Update `_includes/layouts/post.njk` and `content/feed.xml.njk` to the
  normalized `authors` model.
- [ ] Update `scripts/new-post.js` to emit the new model.
- [ ] Migrate `content/posts/first.md` and `second.md`; verify zero legacy
  `author` usage in content.
- [ ] Implement generated-output tests in `tests/author-output.test.js`
  (real build; temp multi-author post; baseline comparison); extend
  `tests/archive-output.test.js` only as needed.
- [ ] Update the authoring documentation in the same change.
- [ ] Run the full suite and a standalone build clean; record the R5 evidence
  bundle in Implementation notes.

### Requirement verification

- Model + rendering (R1/R2) → decisive evidence: a `node --test` run whose
  author test executes the real build and asserts author output in `_site`
  post pages and `feed/feed.xml` for single-author posts and the temp
  multi-author post, plus listings still rendering titles-only. Not covered:
  Atom validity, visual rendering.
- Tooling (R3) → unit assertion on `frontMatter()` output (its own interface
  boundary; no in-repo caller exists). Not covered: external callers.
- Content migration (R4) → repo content scan with zero legacy `author` keys
  plus a successful real build with correct generated output. Not covered:
  content outside `content/`.
- Evidence bundle (R5) → verified by inspection of the recorded
  Implementation notes entries (scan output, test-run output, baseline diff
  facts). This is the precondition 020 re-checks before starting.

### Additional implementation verification

- A standalone `npm run build` after migrating only the first post proves
  the mixed-form intermediate state builds correctly under dual support.
