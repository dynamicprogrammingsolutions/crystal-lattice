# Evidence-gated rejection of legacy author form

Audit for any remaining dependence on the legacy `author` form. Only after the
audit is recorded and confirmed, reject the legacy form at build time and
finalize templates, tests, and documentation on the structured model alone.

Parent Task: tasks/20261029-author-metadata-multi-author-migration/000-main.md

Depends On:
- tasks/20261029-author-metadata-multi-author-migration/010-author-model-transition.md
- tasks/20261029-author-metadata-multi-author-migration/020-existing-post-migration.md

## Requirements checklist

- [ ] Recorded audit evidence in this file showing nothing depends on the
      legacy form: no `author:` keys in `content/`, no legacy references in
      templates, scripts, tests, or docs, and no legacy-only rendering path in
      use in generated output.
- [ ] The user confirms the audit before rejection is enabled (explicit gate
      from the request — human verification).
- [ ] After enabling rejection: a post carrying legacy `author` fails the
      build with a clear error; the structured model is the only accepted
      form. (Scope per main Q2: legacy-key error only, unless answered
      otherwise.)
- [ ] The transitional fallback code and its legacy-fixture tests are removed;
      the README transitional wording is finalized.
- [ ] Full suite and production build pass on the new model alone.

## Supporting details

- The audit is both content evidence (searches over `content/` and code) and
  generated-output evidence (build output contains no legacy-rendered
  authors).
- Rejection is implemented as a config-level check (see main D5) so the source
  boundary stays in `eleventy.config.js`; it must produce a clear build-time
  error identifying the offending post.
- Until the user confirms the audit, legacy acceptance from 010 stays intact.

## Execution plan

Status: Draft

1. Run the audit sweep and record results here with dates and the exact
   commands used:
   - `author:` search over `content/` (expect zero).
   - Legacy-reference search over `_includes/`, `content/*.njk`,
     `scripts/`, `tests/`, `README.md`, `docs/` (expect zero outside the
     fallback/rejection code itself).
   - Generated-output check: build the site and confirm no legacy-only
     rendering path remains in use.
2. Present the recorded audit to the user and wait for confirmation.
3. On confirmation: remove the fallback from the normalization filter and the
   string-wrapping path from `scripts/new-post.js`; add the config-level
   rejection check.
4. Update tests: legacy fixtures now assert a build failure with a clear
   error; all other coverage stays on the structured model.
5. Finalize the README note (legacy form no longer accepted).
6. Run `npm test` and `npm run build`; record final evidence.

### Implementation decisions and open questions

- Rejection errors at build time per offending post; error text names the
  file and the expected `authors` form.
- Open: main Q2 (whether to also error on missing/empty authors) must be
  answered before step 3; default recommendation is legacy-key-only.

### Documentation

- README transitional wording removed/replaced in the same change that makes
  rejection true. No new documentation files.

### Task checklist

- [ ] Audit sweep run and recorded with commands.
- [ ] User confirmation of the audit obtained.
- [ ] Fallback and generator string path removed; rejection check added.
- [ ] Tests updated for rejection; legacy acceptance coverage removed.
- [ ] README finalized.
- [ ] Suite and production build green on the new model alone.

### Requirement verification

- Non-dependence: the recorded audit (content + code + generated-output
  checks) is the required evidence and is preserved in this file.
- Rejection behavior: a build-error test using a legacy fixture over the real
  build path — the decisive check.
- Final state: full suite and production build exit cleanly with only the
  structured model present.
- The gate itself requires human verification: rejection is not enabled until
  the user confirms the recorded audit.

### Additional implementation verification

- After rejection, confirm the two migrated posts still build with byte-ident
  author output versus the 020 baseline (guards against rejection logic
  altering rendering).
