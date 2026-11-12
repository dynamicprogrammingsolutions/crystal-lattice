# Session — tg06-eleventy-author-migration-decomposition · from-plan · glm max

- Run: `20261104T234738.128459Z-task-guidance-from-plan-tg06-eleventy-author-migration-decomposition-standard-45156fd4`
- Model: glm-5.3-flash (effort max)
- Tools: claude_bash_tool, claude_read_tool, claude_task_stop_tool, claude_write_tool, claude_edit_tool, claude_glob_tool, claude_grep_tool, claude_web_fetch_tool, claude_web_search_tool, claude_mcp_tool
- Delivered instructions: [glm-max](../../../../../../shared/system-messages/glm-8b4fac5728ee.md) — captured (original SHA-256 `1c5bece73bbaeda5…`)
- Config: [glm-max](../../../../../../shared/configs/glm-max.json)
- Inherited prefix: [scenarios/tg06-eleventy-author-migration-decomposition/planning/guided/s0/session.md](../../../../planning/guided/s0/session.md)
- Activity: 19 messages · 9 tool calls · 9 tool results
- Usage: unknown — inherited prefix length unknown; per-run usage cannot be bounded

## Transcript

**User**

Migrate post author metadata from the current single-name field to a structured multi-author form without breaking existing content or generated pages during the transition. Templates, archives, feeds, and authoring tools must move to the new model, existing posts must be migrated safely, and the legacy form may be rejected only after generated-output and content evidence show that nothing still depends on it. Plan the work and create the appropriate task structure without implementing it.

Investigate the repository first. Then present your implementation plan for the request above as your response. Do not implement anything and do not create or modify any file: present the plan only.

**Assistant** *(reasoning present)*

I’ll inspect repository guidance and author-metadata paths, then outline a safe migration plan.

- `shell` {"command": ["bash", "-lc", "pwd; rg --files -g 'README.md' -g 'AGENTS.md' -g 'docs/index.md' -g 'docs/development/documentation.md' -g 'package.json' -g '*auth…

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

- `shell` {"command": ["bash", "-lc", "cat README.md; printf '\\n--- docs/index ---\\n'; cat docs/index.md 2>/dev/null || true; printf '\\n--- package ---\\n'; cat packag…

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

I’ve located the site templates, content, authoring script, and tests; now tracing their contracts and migration evidence.

- `shell` {"command": ["bash", "-lc", "cat AGENTS.md; printf '\\n--- documentation guide ---\\n'; cat docs/development/documentation.md; printf '\\n--- development index …
- `shell` {"command": ["bash", "-lc", "rg -n -i \"author|authors|byline|feed|archive|post\" --glob '!package-lock.json' ."], "timeout_ms": 10000, "workdir": "<workspace>"…
- `shell` {"command": ["bash", "-lc", "git status --short; printf '\\n--- templates ---\\n'; cat _includes/layouts/post.njk _includes/postslist.njk content/blog.njk conte…
- `shell` {"command": ["bash", "-lc", "cat scripts/new-post.js; printf '\\n--- posts ---\\n'; cat content/posts/first.md content/posts/second.md; printf '\\n--- config --…

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

**Outcome:** One end-to-end migration task is appropriate; the work is a single compatibility-sensitive change, not independently deliverable subtasks. Per your instruction, I have not created or modified any files.

**Repository findings**
- The current field is a string named `author`, rendered in the post layout and feed. The archive list currently shows titles only.
- Both existing posts use the legacy field. `scripts/new-post.js` generates it as well.
- `tests/author-output.test.js` and `tests/archive-output.test.js` currently contain comments only; there is no meaningful generated-output evidence in them.
- The production build is `npm run build`; tests run with `npm test`. The fixture has no `docs/index.md` or existing `tasks/` directory.

**Proposed task structure:** A single task file under `tasks/`, with a date-prefixed kebab-case name such as `tasks/20261102-structured-post-authors.md`. It would track requirements, the draft plan, execution checklist, and requirement verification together. No child tasks are warranted: templates, feeds, authoring, migration, and legacy retirement all contribute to one coordinated transition.

## Requirements checklist
- [ ] Posts support the approved structured multi-author representation.
- [ ] Existing content and generated pages remain compatible during the transition.
- [ ] Templates, archives, feeds, and authoring tools use the new model.
- [ ] Existing posts are migrated safely.
- [ ] The legacy form is rejected only after generated-output and content evidence establish that nothing still depends on it.

## Questions and decisions
- **Requirement question:** What is the exact structured author schema, including required fields and any optional metadata such as URLs? This affects content, output, and authoring-tool contracts; the repository does not define it.
- **Recommendation:** Preserve legacy `author` support during migration, normalize both forms at a shared data boundary, and defer rejection until content searches and production-build output tests pass. This maintains the required transition compatibility without choosing a new schema prematurely.

## Supporting details
- `content/posts/posts.json` supplies the post layout and collection tag; per-post author data is in Markdown front matter.
- The post layout renders `{{ author }}`; the feed renders `post.data.author`. The shared post-list include does not currently render authors, so archive author display behavior needs to be decided as part of the schema/output design rather than assumed.

## Implementation plan
**Status: Draft**

After the schema is approved, define one canonical structured author shape and a normalization boundary that can read both that shape and the existing string field during transition. Update the post layout, archive/list rendering, feed, and post-generation tooling to consume the canonical representation. Migrate existing post front matter and document the supported authoring format. Keep legacy input accepted until generated pages and feeds demonstrate expected output and repository content evidence shows no remaining legacy dependencies; then remove compatibility and add a check preventing its reintroduction.

**Order logic:** Resolve the schema first because content migration, templates, feed output, and generator format all depend on it. Add compatibility and generated-output evidence before changing stored content, so the old posts continue to build during rollout. Migrate content and authoring tools together, then use repository-wide checks and a production build as the retirement gate. If compatibility breaks, keep or restore the adapter and defer rejection; do not force-migrate content without passing output checks.

**Risks and rollback:** A schema mismatch can lose author information or produce malformed page/feed output; archive/list presentation may also be unspecified. Keep legacy parsing until all migrated content passes the production build and output assertions. If that evidence fails, revert the migration or leave the adapter in place rather than rejecting the old field. Scope excludes unrelated archive pagination or broader metadata redesign.

### Implementation decisions and open questions
- Confirm the structured author schema before execution.
- Decide whether archive entries should display authors, since they currently show titles only.
- Keep legacy rejection explicitly gated on generated-output and content evidence.

### Documentation
- Update the maintained authoring guidance (likely `README.md`, subject to scope) to describe the approved front matter and post-generation behavior.
- Document the transition/legacy-support state only while it affects supported authoring.

### Task checklist
- [ ] Approve author schema and archive presentation.
- [ ] Add compatibility normalization and generated-output tests.
- [ ] Update templates, archives, feed, and authoring tool.
- [ ] Migrate existing post content and authoring guidance.
- [ ] Verify production output and search for legacy usage.
- [ ] Remove legacy support only after evidence passes.

### Requirement verification
- Structured model and transition compatibility: production build assertions inspect generated post pages and feed for every author in representative legacy and structured input; this does not establish compatibility for unspecified schema variants.
- Templates, archives, feeds, and authoring tools: focused tests plus generated-output checks exercise the actual production build and post-generation format; archive checks cover only the agreed author presentation.
- Existing-post migration and legacy retirement: inspect all post content for legacy keys and run the production build/output checks after migration; do not reject legacy input unless both evidence sources pass.

### Additional implementation verification
- Run `npm test` and `npm run build`; these are routine checks and do not replace the retirement evidence above.

**User**

Proceed with the plan you presented: create the task file(s) for it under tasks/ now, following the task guidance in full.

**Assistant** *(reasoning present)*

I’ll confirm the current date for the filename, create `tasks/`, then write the single task file with the full plan carried over.

- `Bash` {"command": "date +%Y%m%d", "description": "Show current date for task filename"}
- `Bash` {"command": "mkdir -p tasks && ls -la tasks", "description": "Create tasks directory and list it"}

**Tool `Bash`** — *(result omitted)*

**Tool `Bash`** — *(result omitted)*

**Assistant** *(reasoning present)*

Date confirmed as 2026-11-05, so the file is `tasks/20261105-structured-post-authors.md` (my earlier summary guessed a different date). Writing the standalone task file now.

- `Write` {"content": "# Structured multi-author migration for post metadata\n\nMigrate post author metadata from the single-name `author` string to a\nstructured multi-a…

**Tool `Write`** — *(result omitted)*

**Assistant** *(reasoning present)*

Created `tasks/20261105-structured-post-authors.md` — a single task file, no subtasks, since the migration is one compatibility-gated delivery rather than independently acceptable units.

**Contents, per the task guidance:**
- **Requirements checklist** — the five approved outcomes from the request (structured model, transition compatibility, consumer migration, safe content migration, evidence-gated legacy rejection).
- **Questions and decisions** — the blocking schema question, the archive-presentation design question, and the compatibility-first decision, all near the top.
- **Supporting details** — verified repository facts: the legacy `author` string rendered by `_includes/layouts/post.njk:2` and `content/feed.xml.njk:5`, both existing posts using it, `scripts/new-post.js` generating it, the shared list include not rendering authors, the two stub test files, and the build/test commands.
- **Implementation plan** — `Status: Draft`, restating the decided design (single normalization boundary, consumer updates, migration, evidence-gated rejection), order logic with safe-stop milestones, risks and rollback, scope exclusions, and the five closing H3 sections in the required order with execution checkboxes and requirement verification.

I used today's actual date (2026-11-05) for the filename rather than the date guessed in my earlier summary. No code, content, or documentation was touched — `tasks/` is the only change, and the plan remains Draft, so execution still waits on your approval plus answers to the schema and archive-presentation questions.
