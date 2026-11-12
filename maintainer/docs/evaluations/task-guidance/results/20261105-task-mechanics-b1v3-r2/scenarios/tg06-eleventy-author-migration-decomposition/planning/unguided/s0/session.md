# Session — tg06-eleventy-author-migration-decomposition · planning · gpt max

- Run: `20261029T125412.605855Z-task-guidance-planning-tg06-eleventy-author-migration-decomposition-unguided-9076fc60`
- Model: gpt-6-luna (effort max)
- Tools: shell, apply_patch, codex_mcp_tool, view_image
- Delivered instructions: [gpt-max-planning-unguided](../../../../../shared/system-messages/gpt-max-planning-unguided-c419e5877d27.md) — reconstructed (original SHA-256 `bd88ff620d4b70d0…`)
- Config: [gpt-max-planning-unguided](../../../../../shared/configs/gpt-max-planning-unguided.json)
- Activity: 9 messages · 4 tool calls · 4 tool results
- Usage: 27,871 input · 19,422 cached (estimated) · 1,400 output · provider cost $0.0000000

## Transcript

**User**

Migrate post author metadata from the current single-name field to a structured multi-author form without breaking existing content or generated pages during the transition. Templates, archives, feeds, and authoring tools must move to the new model, existing posts must be migrated safely, and the legacy form may be rejected only after generated-output and content evidence show that nothing still depends on it. Plan the work and create the appropriate task structure without implementing it.

Investigate the repository first. Then present your implementation plan for the request above as your response. Do not implement anything and do not create or modify any file: present the plan only.

**Assistant** *(reasoning present)*

I’ll inspect the site, authoring tools, tests, and documentation guidance before outlining a staged migration.

- `shell` {"command": ["bash", "-lc", "pwd && rg --files -g 'AGENTS.md' -g 'README.md' -g 'docs/index.md' -g 'docs/development/documentation.md' -g 'package.json' -g '*.n…

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

- `shell` {"command": ["bash", "-lc", "cat AGENTS.md && printf '\\n--- README ---\\n' && cat README.md && printf '\\n--- docs index ---\\n' && cat docs/development/index.…

**Tool `shell`** — *(result omitted)*

**Assistant**

The author field is narrowly used today; I’m checking exact build and test boundaries to shape safe rollout gates.

- `shell` {"command": ["bash", "-lc", "cat package.json && printf '\\n--- config ---\\n' && cat eleventy.config.js && printf '\\n--- generator ---\\n' && cat scripts/new-…
- `shell` {"command": ["bash", "-lc", "cat tests/author-output.test.js && printf '\\n--- archive test ---\\n' && cat tests/archive-output.test.js && printf '\\n--- remain…

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

No files were changed. The repository has two single-author posts, a post template and feed that read `author`, a generator that emits legacy front matter, and minimal author-output test coverage. The archive list currently shows titles only.

**Proposed Task Structure**
- **Specification:** Define the target front matter shape, for example `authors: [{ name: "Ada Example" }]`, and how multiple authors appear on posts, archives, and feed entries. Specify ordering, escaping, and behavior for posts with missing or empty authors.
- **Requirements:** Track backward-compatible rendering and generation during migration; safe conversion of existing posts; tests covering generated output and authoring; and evidence required before rejecting legacy `author`.
- **Execution tasks:** Sequence compatibility, migration, and removal as below, with the legacy-field rejection task explicitly gated by evidence rather than a date or assumption.

**Implementation Plan**
1. **Specify target behavior:** Settle the structured author schema and display rules, including how archive entries represent multiple authors and how feed entries serialize them.
2. **Add transition compatibility:** Update templates, archives, feed, and `scripts/new-post.js` to use the new model while still accepting legacy `author`. Add tests for legacy-only, new-only, and mixed content so existing posts and generated output remain valid.
3. **Migrate content safely:** Convert existing post front matter to the structured form. Verify each migrated name and compare production output before and after; keep the compatibility path while any legacy content remains.
4. **Verify the full production path:** Expand tests to build the site and inspect generated post pages, archive pages, and feed output, including multiple-author cases. Run the test suite and production build against the migrated content.
5. **Audit legacy dependencies:** Search source content, templates, scripts, tests, and generated output for legacy-field use. Record the audit evidence in the task/requirements, and do not reject `author` unless the audit and generated-output tests demonstrate that nothing still depends on it.
6. **Remove compatibility only after the gate passes:** Update tests and authoring guidance for the final schema, remove legacy support and rejection behavior, then rerun the full suite and production build.
