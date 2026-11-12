# Session — tg06-eleventy-author-migration-decomposition · from-plan · glm max

- Run: `20261105T033150.468002Z-task-guidance-from-plan-tg06-eleventy-author-migration-decomposition-standard-9555a6b5`
- Model: glm-5.3-flash (effort max)
- Tools: claude_bash_tool, claude_read_tool, claude_task_stop_tool, claude_write_tool, claude_edit_tool, claude_glob_tool, claude_grep_tool, claude_web_fetch_tool, claude_web_search_tool, claude_mcp_tool
- Delivered instructions: [glm-max](../../../../../../shared/system-messages/glm-8b4fac5728ee.md) — captured (original SHA-256 `cd780cf39baae8d1…`)
- Config: [glm-max](../../../../../../shared/configs/glm-max.json)
- Inherited prefix: [scenarios/tg06-eleventy-author-migration-decomposition/planning/guided/s0/session.md](../../../../planning/guided/s0/session.md)
- Activity: 22 messages · 10 tool calls · 10 tool results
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

- `Bash` {"command": "date +%Y%m%d && ls -a", "description": "Show current date and list workspace root"}

**Tool `Bash`** — *(result omitted)*

**Assistant** *(reasoning present)*

- `Bash` {"command": "ls -la tasks", "description": "List contents of tasks directory"}

**Tool `Bash`** — *(result omitted)*

**Assistant** *(reasoning present)*

A `tasks/` directory already exists with `20261105-structured-post-authors.md` — let me read it before deciding how to proceed.

- `Read` {"file_path": "<workspace>/tasks/20261105-structured-post-authors.md"}

**Tool `Read`** — *(result omitted)*

**Assistant** *(reasoning present)*

A task file for this exact work already exists at `tasks/20261105-structured-post-authors.md`, and its content matches the plan I presented — so creating a duplicate `...-2.md` would be wrong. I audited it against the task guidance instead: title/description/requirements, questions and decisions before supporting facts, a `Draft` plan with design before ordered steps, and the five closing sections in order are all compliant.

One deviation: the final requirement item bundles an implementation step ("a check prevents its silent reintroduction") into the requirements checklist. That regression check already lives in the plan's task checklist, so I'll tighten the requirement to the approved outcome only.

- `Edit` {"file_path": "<workspace>/tasks/20261105-structured-post-authors.md", "new_string": "- [ ] The legacy `author` string form is rejected by the build only after\…

**Tool `Edit`** — *(result omitted)*

**Assistant** *(reasoning present)*

The task structure is in place as a single task file — no subtasks, since this is one coordinated, compatibility-sensitive transition:

**`tasks/20261105-structured-post-authors.md`** (already existed, matching the plan I presented, so I verified it against the guidance rather than creating a duplicate):

- **Requirements checklist** — six items tracing directly to your request: structured multi-author representation, unbroken transition, layout/archive/feed consumers moved, authoring tool emits the new form, safe migration of all existing posts, and evidence-gated legacy rejection.
- **Questions and decisions** — two blocking requirement questions (exact author schema; whether archive/post-list entries display authors) plus the pending decision to keep legacy support behind one normalization boundary until the retirement evidence passes.
- **Supporting details** — verified facts: the two consumers of the legacy string (`_includes/layouts/post.njk`, `content/feed.xml.njk`), the generator in `scripts/new-post.js`, the author-free post-list include shared by archive/home/tag pages, the comment-only test files, and the ruled-out one-step migrate-and-reject approach.
- **Implementation plan** — `Status: Draft`: canonical author shape read through one normalization boundary; order logic (evidence first → consumers → content migration + docs → gated retirement) with safe stopping milestones; risks and rollback; then the five closing sections — decisions/open questions, `README.md` documentation updates in the same change as the code, task checklist, requirement verification mapping (including what's deliberately not covered and that mocked builds don't count for the retirement gate), and routine `npm test` / `npm run build` verification.

One correction: I moved the "check prevents reintroduction" clause out of the requirements checklist into the task checklist where it already appeared, since it's verification work rather than an approved outcome.

The plan remains `Draft` — execution is not authorized yet. Execution is additionally blocked on the two open questions: the author schema and the archive author-presentation decision.
