# Author model and dual-form rendering

Owns parent requirements R1, R2, R3, and the transition half of R6: define the
structured authors front matter model, make templates, the feed, and the
listing include render it through the real production build, and keep the
legacy `author` string working unchanged during the transition.

Parent Task: tasks/20261102-multi-author-migration/000-main.md

Depends On: none (first subtask)

## Requirements checklist

- [ ] A structured `authors` front matter model is implemented and is the
      source of truth for author metadata in templates and the feed, with the
      shape approved under parent Q2.
- [ ] The post layout renders every author for single- and multi-author
      posts, verified against production-build output.
- [ ] The feed emits every author for each entry, verified against
      production-build output.
- [ ] A post still using the legacy `author` string builds and renders its
      author equivalently to the pre-change baseline (transition support).
- [ ] Archive and home listing pages build correctly under the new model; if
      parent Q1 resolves to display authors, they render structured authors
      through the shared `_includes/postslist.njk` include.

## Questions and decisions

Execution waits on parent Q1–Q3 (canonical wording and recommendations in
`tasks/20261102-multi-author-migration/000-main.md`): Q1 whether listing pages
gain author display, Q2 the exact structured schema, Q3 the generated HTML and
feed markup. This subtask restates them because its checklist and decisive
tests depend on all three; no other blocking questions exist at this level.

## Supporting details

- `_includes/layouts/post.njk:2` renders `{{ author }}` directly;
  `content/feed.xml.njk:5` emits `post.data.author`;
  `_includes/postslist.njk` renders no author and is included by
  `content/blog.njk` (archive, permalink `/blog/`) and `content/index.njk`
  (home).
- Today's generated output for the two shipped posts is an
  `<p class="author">Ada Example</p>` / `Grace Example` paragraph on each post
  page and `<author>Ada Example</author>` / `<author>Grace Example</author>`
  in the feed. A pre-change baseline snapshot of the production build is the
  equivalence reference and must be captured before any template edit.
- `tests/author-output.test.js` and `tests/archive-output.test.js` are
  comment-only stubs; `npm test` runs `node --test tests/*.test.js`. These two
  files are the intended home for this subtask's tests.
- Both shipped posts have exactly one author, so multi-author rendering must
  be proven with fixture content: a temporary copy of `content/` with an added
  multi-author post, built to a temporary output directory so the production
  `_site` is untouched. The fixture build is still a real Eleventy build over
  the real templates.

## Implementation plan

Status: Draft

Design. Add a single normalization point in `eleventy.config.js` that resolves
each post's author data to the structured model approved under Q2, accepting
both the new `authors` front matter and the legacy `author` string. Templates
and the feed read only the normalized value, never raw front matter, so legacy
retirement in subtask 030 is a one-point change plus a validation gate rather
than a template sweep. Per Q3, existing single-author posts keep rendering
their author equivalently to the baseline; an approved feed markup change is
treated as an intentional, verified upgrade, not transition breakage.

Ordered steps:

1. Capture the baseline: run `npm run build` and snapshot `_site` output for
   the two post pages, feed, archive, and home to a temporary location
   (untracked, outside the repository).
2. Implement the normalization point and update
   `_includes/layouts/post.njk`, `content/feed.xml.njk`, and (per Q1)
   `_includes/postslist.njk`.
3. Write integration tests in `tests/author-output.test.js` (post pages and
   feed for shipped content, plus fixture builds for a multi-author post and
   a legacy-form post) and `tests/archive-output.test.js` (the archive/home
   listing path through the real build), all using real Eleventy builds with
   temporary output directories.
4. Verify: `npm test` collects and exits cleanly, and the production build
   output for existing posts matches the baseline (author rendering
   equivalent; feed changed only as approved under Q3).
5. Add the README authoring note describing the supported front matter as
   current behavior, including that legacy input is still accepted.

Risks and the way back. Blast radius: `eleventy.config.js`, the post layout,
feed template, postslist include, and two test files — each change small and
git-revertable. A feed markup change can reach external consumers; that is
covered by the Q3 approval and evidence, and rollback reverts this subtask's
commits. A normalization regression could misrender authors; real-build
assertions for single-, multi-, and legacy-form posts catch it. Fixture
builds must never write into the repository's `_site`; temporary output
directories prevent that.

Order logic. The baseline is captured before any template edit; templates
change before tests assert the new behavior; and step 4's equivalence check is
the stop-point that authorizes subtask 020. Nothing here removes legacy
acceptance — that is subtask 030, gated on later evidence.

### Implementation decisions and open questions

- Decision: normalization lives in `eleventy.config.js` as the single
  dual-form interpreter for author data.
- Decision: tests reuse the two existing stub files and run real Eleventy
  builds; fixture content is a temporary copy, never committed.
- Blocked on approval: parent Q1–Q3 (see "Questions and decisions" above).

### Documentation

README gains a short current-behavior note on structured `authors` front
matter and the still-active legacy acceptance. Read
`docs/development/documentation.md` before editing README; no new documentation
files or placeholder pages.

### Task checklist

- [ ] Capture pre-change production-build baseline (temporary, untracked).
- [ ] Implement normalization; update post layout, feed, and (per Q1)
      postslist include.
- [ ] Add real-build integration tests: shipped content, multi-author
      fixture, legacy-form fixture, archive/home listing path.
- [ ] Equivalence check against baseline passes; `npm test` exits cleanly.
- [ ] README authoring note added.

### Requirement verification

- Structured model and rendering (R1, R2): `tests/author-output.test.js`
  asserts author markup on built post pages and feed entries for the shipped
  single-author posts and a fixture multi-author post, all produced by the
  real Eleventy build. Not covered: browser rendering, external feed
  consumers.
- Legacy support (R6): the same test file asserts a fixture post still using
  `author: "Name"` builds and renders equivalently to the baseline. Not
  covered: malformed front matter other than the two supported forms.
- Listing pages (R3): `tests/archive-output.test.js` asserts the archive and
  home pages build through the real build path and, if Q1 resolves to
  display, show structured authors via the shared include. Not covered:
  pagination variants (none exist in this site).
