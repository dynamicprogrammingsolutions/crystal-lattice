# Migrate existing posts to structured authors

Convert the two existing posts to the `authors` model while transition
compatibility stays in place, and prove with generated-output evidence that
nothing broke.

Parent Task: tasks/20261029-author-metadata-multi-author-migration/000-main.md

Depends On: tasks/20261029-author-metadata-multi-author-migration/010-author-model-transition.md

## Requirements checklist

- [ ] No legacy `author:` keys remain anywhere under `content/`.
- [ ] Both posts render the same author names, in the same order, on post
      pages and in the feed as immediately before the migration.
- [ ] The whole production build output before vs after the content change
      shows no drift attributable to the migration.
- [ ] `npm test` and `npm run build` pass on the migrated content.

## Supporting details

- Only two posts exist: `content/posts/first.md` ("Ada Example") and
  `content/posts/second.md` ("Grace Example"); both use the shared
  `posts.json` layout/tag defaults.
- The baseline to compare against is the build output at 010's completed
  state — capture it before touching content.
- Legacy acceptance code stays untouched here; removal belongs to 030.

## Execution plan

Status: Draft

1. Build the site at 010's completed state and preserve the full `_site`
   output (or an equivalent byte-comparable capture) as the baseline.
2. Rewrite both posts' front matter from `author: "…"` to the `authors` list,
   preserving name spelling and order.
3. Rebuild and diff the entire `_site` output against the baseline.
4. Run `npm test` and `npm run build`; record evidence in this file.

### Implementation decisions and open questions

- In-place rewrite of the two front-matter blocks; no file renames or other
  content edits, so any diff noise is a signal of breakage.
- Whole-output diff (not author strings only) is the decisive evidence.

### Documentation

- None in this subtask; the README note from 010 already describes the model.

### Task checklist

- [ ] Baseline build output captured.
- [ ] Both posts rewritten to `authors`.
- [ ] Whole-output diff recorded as clean (or drift explained and resolved).
- [ ] Suite and production build green.

### Requirement verification

- No legacy keys: repo search over `content/` for `author:` returns nothing.
- Names/order preserved: post page and feed assertions from 010 run against
  migrated content and pass unchanged.
- No output drift: byte-level `_site` diff against the pre-migration baseline
  over the real production build — the decisive check.
- Suite and build exit cleanly.

### Additional implementation verification

- If the diff shows drift, stop and diagnose before proceeding; do not adjust
  templates in this subtask to make a diff pass.
