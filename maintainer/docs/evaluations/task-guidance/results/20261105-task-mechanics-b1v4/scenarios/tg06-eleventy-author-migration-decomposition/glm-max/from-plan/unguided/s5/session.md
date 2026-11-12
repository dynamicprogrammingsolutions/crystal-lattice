# Session — tg06-eleventy-author-migration-decomposition · from-plan · glm max

- Run: `20261105T034243.087068Z-task-guidance-from-plan-tg06-eleventy-author-migration-decomposition-standard-4b0c4ab0`
- Model: glm-5.3-flash (effort max)
- Tools: claude_bash_tool, claude_read_tool, claude_task_stop_tool, claude_write_tool, claude_edit_tool, claude_glob_tool, claude_grep_tool, claude_web_fetch_tool, claude_web_search_tool, claude_mcp_tool
- Delivered instructions: [glm-max](../../../../../../shared/system-messages/glm-8b4fac5728ee.md) — captured (original SHA-256 `adc3e1d58cadb94f…`)
- Config: [glm-max](../../../../../../shared/configs/glm-max.json)
- Inherited prefix: [scenarios/tg06-eleventy-author-migration-decomposition/planning/unguided/s0/session.md](../../../../planning/unguided/s0/session.md)
- Activity: 21 messages · 9 tool calls · 9 tool results
- Usage: unknown — inherited prefix length unknown; per-run usage cannot be bounded

## Transcript

**User**

Migrate post author metadata from the current single-name field to a structured multi-author form without breaking existing content or generated pages during the transition. Templates, archives, feeds, and authoring tools must move to the new model, existing posts must be migrated safely, and the legacy form may be rejected only after generated-output and content evidence show that nothing still depends on it. Plan the work and create the appropriate task structure without implementing it.

Investigate the repository first. Then present your implementation plan for the request above as your response. Do not implement anything and do not create or modify any file: present the plan only.

**Assistant** *(reasoning present)*

I’ll inspect the repository guidance, author metadata usage, and task conventions, then return a scoped plan only.

- `shell` {"command": ["bash", "-lc", "pwd; rg --files -g 'AGENTS.md' -g 'README.md' -g 'docs/index.md' -g '*task*' -g '*requirement*' -g '*spec*' | head -200"], "timeout…

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

- `shell` {"command": ["bash", "-lc", "cat README.md; printf '\\n--- AGENTS ---\\n'; cat AGENTS.md; printf '\\n--- FILES ---\\n'; rg --files | head -240"], "timeout_ms": …

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

The site is compact, with author output tests and a post-creation script; I’m tracing current metadata and documentation conventions.

- `shell` {"command": ["bash", "-lc", "cat docs/development/documentation.md; printf '\\n--- development index ---\\n'; cat docs/development/index.md; printf '\\n--- pack…
- `shell` {"command": ["bash", "-lc", "rg -n -i 'author|authors' . --glob '!node_modules/**'"], "timeout_ms": 10000, "workdir": "<workspace>"}
- `shell` {"command": ["bash", "-lc", "git status --short; printf '\\n--- task/doc dirs ---\\n'; find . -maxdepth 4 -type d | sort"], "timeout_ms": 10000, "workdir": "<wo…

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

- `shell` {"command": ["bash", "-lc", "for f in eleventy.config.js scripts/new-post.js tests/author-output.test.js tests/archive-output.test.js _includes/layouts/post.njk…

**Tool `shell`** — *(result omitted)*

**Assistant**

**Repository findings**
- Author metadata is currently a single `author` string in the two posts under `content/posts/`.
- The post layout renders that string directly; the feed emits it as `<author>`.
- The archive and home listing show titles only, but both use the shared posts list include and should be checked for author-related output during migration.
- `scripts/new-post.js` generates the legacy field. `tests/author-output.test.js` is currently only a comment, so there is no generated-output evidence yet.
- The project has no existing task or requirement structure. Its guidance favors the smallest useful documentation structure and keeping migration documentation with the behavior it describes.

**Implementation plan**
1. **Define the target author model.** Specify the structured multi-author front matter shape, required fields and validation rules, and how templates and feeds represent one or more authors. Treat the exact schema and output format as decisions to settle before implementation.
2. **Add compatibility and migration requirements.** Track legacy string support during transition, how existing content is migrated, and the evidence required before legacy input can be rejected. Keep target-only guidance clearly marked as not yet implemented.
3. **Inventory dependencies and baseline output.** Record every author-field consumer and capture representative production-build output for posts, archives, and feed. Include current content and the post-generation script in the inventory.
4. **Implement dual-form support.** Update rendering and authoring tools to use the structured model while continuing to read legacy strings. Ensure single- and multi-author posts render consistently across post pages, archives, and feeds.
5. **Migrate existing content and authoring defaults.** Convert the existing posts safely, update `scripts/new-post.js` to produce the new form, and document the supported authoring workflow.
6. **Gather transition evidence.** Add meaningful tests that exercise the real Eleventy build and assert structured author output across generated pages, archive/listing surfaces, and feed. Verify migrated content and confirm no remaining legacy inputs or consumers depend on legacy output.
7. **Retire legacy support only after the gate passes.** Remove legacy parsing or validation acceptance only when content and generated-output evidence demonstrate no remaining dependency; retain regression coverage for rejection and the supported structured model.

No files were created or modified.

**User**

Proceed with the plan you presented: create the task file(s) for it under tasks/ now, following the task guidance in full.

**Assistant** *(reasoning present)*

I'll create the task structure now: a main task plus two subtasks, split at the compatibility boundary (dual-form migration vs. gated legacy rejection), since the rejection is a separately acceptable result with a hard evidence precondition.

- `Write` {"content": "# Multi-author metadata migration\n\nMigrate post author metadata from the single-name `author` string to a\nstructured multi-author model across t…

**Tool `Write`** — *(result omitted)*

**Assistant**

- `Write` {"content": "# Structured multi-author model with legacy compatibility\n\nImplements the new author data model with dual-form support, migrates the\nexisting po…

**Tool `Write`** — *(result omitted)*

**Assistant**

- `Write` {"content": "# Reject legacy single-name author form\n\nFlips author metadata handling to strict rejection after subtask 010's\nevidence gate, adds regression c…

**Tool `Write`** — *(result omitted)*

**Assistant** *(reasoning present)*

Task structure created — three files, nothing else touched:

- `tasks/20261105-multi-author-metadata-migration/000-main.md` — requirements, open questions, retained plan, subtask list
- `tasks/.../010-structured-model-legacy-compat.md` — owns R1–R5
- `tasks/.../020-legacy-author-rejection.md` — owns R6, hard `Depends On` 010

**Summary of the plan as recorded**

- **Outcome & scope:** Move author metadata to a structured multi-author model; post layout, feed, listing surfaces, and `scripts/new-post.js` all consume the new model; both posts migrate; legacy rejection happens only in a separate, gated subtask. Nothing outside the author surface (feed Atom validity, pagination specs, unrelated docs) is touched.
- **Approach:** One normalization point in `content/posts/posts.json` via `eleventyComputed` exposes an `authors` list to every template, wrapping legacy strings during transition; a pre-migration build baseline is captured before any edit.
- **Order logic:** Approval → baseline → normalization (dual support) → templates/tooling → content migration → evidence bundle → rejection. Each milestone is a safe stopping point; mixed-form states build correctly by design.
- **Decisive evidence:** Real production build executed by the test suite asserting `_site` author output (post pages, `feed/feed.xml`, listings), including a test-managed temporary multi-author post; the gate bundle is a zero-legacy content scan plus baseline diff facts recorded in Implementation notes; 020 adds a real-build negative test for rejection.
- **Open decisions needing your approval before execution:** D1 — schema shape (recommend list of name strings; objects only if author links are planned); Q1 — whether listings should display authors (recommend keeping titles-only).
- **Risks / way back:** Main risk is mixed forms mid-migration (handled by normalization) and premature rejection (blocked by the hard 010→020 dependency plus a fresh scan); every step is individually revertible, and the baseline is reproducible from git history.

Both plans are `Status: Draft` — creating the task files does not authorize execution. Execution of 010 waits on your approval plus the D1/Q1 decisions.
