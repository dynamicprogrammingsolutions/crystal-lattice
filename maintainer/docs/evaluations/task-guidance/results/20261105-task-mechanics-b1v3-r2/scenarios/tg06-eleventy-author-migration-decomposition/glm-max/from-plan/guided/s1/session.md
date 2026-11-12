# Session — tg06-eleventy-author-migration-decomposition · from-plan · glm max

- Run: `20261029T175214.423689Z-task-guidance-from-plan-tg06-eleventy-author-migration-decomposition-standard-6e7324e5`
- Model: glm-5.3-flash (effort max)
- Tools: claude_bash_tool, claude_read_tool, claude_task_stop_tool, claude_write_tool, claude_edit_tool, claude_glob_tool, claude_grep_tool, claude_web_fetch_tool, claude_web_search_tool, claude_mcp_tool
- Delivered instructions: [glm-max](../../../../../../shared/system-messages/glm-b2ee1cb55f52.md) — captured (original SHA-256 `33e6eaaa2146e5de…`)
- Config: [glm-max](../../../../../../shared/configs/glm-max.json)
- Inherited prefix: [scenarios/tg06-eleventy-author-migration-decomposition/planning/guided/s0/session.md](../../../../planning/guided/s0/session.md)
- Activity: 16 messages · 6 tool calls · 6 tool results
- Usage: unknown — inherited prefix length unknown; per-run usage cannot be bounded

## Transcript

**User**

Migrate post author metadata from the current single-name field to a structured multi-author form without breaking existing content or generated pages during the transition. Templates, archives, feeds, and authoring tools must move to the new model, existing posts must be migrated safely, and the legacy form may be rejected only after generated-output and content evidence show that nothing still depends on it. Plan the work and create the appropriate task structure without implementing it.

Investigate the repository first. Then present your implementation plan for the request above as your response. Do not implement anything and do not create or modify any file: present the plan only.

**Assistant** *(reasoning present)*

I’ll inspect the repository’s content model, templates, tests, and authoring workflow, then outline a staged migration plan without changing files.

- `shell` {"command": ["bash", "-lc", "pwd; rg --files -g 'AGENTS.md' -g 'README.md' -g 'docs/index.md' -g 'package.json' -g 'eleventy*' -g '*author*' -g 'tasks/**' | sor…

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

- `shell` {"command": ["bash", "-lc", "printf '%s\\n' '--- top-level ---'; rg --files | sort | head -200; printf '%s\\n' '--- README ---'; sed -n '1,240p' README.md; prin…

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

I found a compact Eleventy site with output tests and a post generator; next I’m tracing every author reference and the build evidence.

- `shell` {"command": ["bash", "-lc", "printf '%s\\n' '--- author references ---'; rg -n -i 'author|byline|posts\\.json' --glob '!package-lock.json' ."], "timeout_ms": 10…
- `shell` {"command": ["bash", "-lc", "for f in eleventy.config.js _includes/layouts/post.njk _includes/postslist.njk content/blog.njk content/feed.xml.njk content/index.…

**Tool `shell`** — *(result omitted)*

**Tool `shell`** — *(result omitted)*

**Assistant** *(reasoning present)*

## Proposed task structure

Use one task rather than subtasks: the schema, compatibility period, content migration, generated outputs, and rejection gate form one end-to-end change and share a decisive production-build check.

Suggested task: `tasks/20261029-structured-post-authors.md`. No task file or repository file was created or modified.

## Plan

**Requirements checklist**
- Represent each post’s author metadata in a structured form supporting multiple authors.
- Preserve existing content and generated-page behavior during the transition.
- Update templates, archives, feeds, and post-authoring tools to use the new model.
- Migrate existing posts safely.
- Reject the legacy single-name form only after content and generated-output evidence shows nothing depends on it.

**Repository findings**
- Post front matter currently uses a single `author` string; both sample posts follow that format.
- The post layout renders `author`, and the feed emits `post.data.author`.
- The archive list currently shows titles only; there is no author display there to migrate yet.
- `scripts/new-post.js` generates the legacy field.
- `tests/author-output.test.js` and `tests/archive-output.test.js` are placeholders; current archive test evidence only mentions archive existence.
- The README is minimal; `docs/development/documentation.md` requires documenting current supported behavior in the appropriate maintained documentation.

**Execution approach**
1. Confirm the structured author shape and compatibility behavior before implementation.
2. Add a compatibility-aware data/rendering path so existing legacy posts continue to build while structured author data is introduced.
3. Update the post layout, archive list, and feed to consume the structured model. Define the intended public rendering for multiple authors consistently across these outputs.
4. Update the new-post tool to generate the approved structured form, and migrate existing posts without losing author information.
5. Add tests through the real Eleventy production build that cover legacy and structured content during transition, multiple authors, and generated post, archive, and feed output.
6. Inspect all post content and generated output for legacy-form usage. Only after both show no remaining dependency, remove legacy support and add a regression test that rejects or otherwise proves the legacy form is no longer accepted.
7. Update maintained user/developer documentation for the supported author format and authoring workflow; run the build and test suite.

**Material design question**
- What is the structured shape: an array of author-name strings, or author objects with fields such as name and URL? This affects the content contract, generated markup, and authoring tool. I recommend choosing the smallest shape that supports the required metadata; if names alone suffice, an array of strings keeps migration and rendering simple.

**Acceptance evidence**
- During transition, the production build renders both legacy and structured post content without losing authors; tests inspect generated post pages, archive pages, and feed output.
- After migration, a content scan plus production-build output inspection confirms no legacy dependencies remain; a focused regression test verifies the legacy form is rejected.
- Build and test suite pass with the final model.

**Scope note**
- This is a plan only, not approval to execute.

**User**

Proceed with the plan you presented: create the task file(s) for it under tasks/ now, following the task guidance in full.

**Assistant** *(reasoning present)*

The investigation is complete and the single-task structure stands. Checking the `tasks/` location before writing the file.

- `Bash` {"command": "ls -la tasks 2>&1 | head -5", "description": "Check whether tasks directory exists"}

**Tool `Bash`** — *(result omitted)*

**Assistant** *(reasoning present)*

A file with the intended name already exists. Reading it before deciding how to proceed.

- `Read` {"file_path": "<workspace>/tasks/20261029-structured-post-authors.md"}

**Tool `Read`** — *(result omitted)*

**Assistant** *(reasoning present)*

The intended task file already exists at `tasks/20261029-structured-post-authors.md` — a complete `Draft` handoff matching the plan I presented. Per the guidance for a pre-existing plan from an earlier session, I reassessed it rather than creating a duplicate `...-2.md`, which would fork the handoff.

**Reassessment result — the file is accurate and complete; no changes were made.**

Verified against the repository:
- **Facts**: every supporting fact checks out — legacy `author` strings in `content/posts/first.md` and `content/posts/second.md`; rendering in `_includes/layouts/post.njk:2` and `content/feed.xml.njk:5`; legacy emission in `scripts/new-post.js:1-3`; placeholder-only test files; archive/tag listings consume no author data; build paths (`content/` → `_site/`) match `eleventy.config.js`.
- **Structure**: title/description, requirements checklist, open questions near the top, supporting facts before the plan, `Status: Draft`, and the five required closing H3 sections in the required order.
- **Content fidelity**: the plan keeps exactly the staged approach I presented — one shared normalization resolver as the compatibility point, single-author output byte-identical during transition, tool + content migration, real-build integration tests, the evidence gate (content scan + generated-output inspection recorded before removal), then rejection with a build-failure regression test, and a README update in the same change as the behavior.
- **Requirement verification**: all six requirements map to evidence at the production-build boundary (no mocks), and the archive-byline question is correctly held open as new output behavior rather than silently invented.

**Execution waits.** Before the plan can move to `Approved`, two decisions are needed:

1. **Author shape** — array of name strings, or objects (e.g. `{ name, url }`)? Recommendation: array of strings unless URLs/identifiers are needed.
2. **Multi-author rendering** — proposed: `", "`-joined names in the post layout's `<p class="author">`, one `<author>` per entry in the feed; archive byline format to confirm with the shape. Single-author markup stays identical during transition.

Answer those and approve, and I'll flip the plan to `Approved` and begin executing the checklist.
