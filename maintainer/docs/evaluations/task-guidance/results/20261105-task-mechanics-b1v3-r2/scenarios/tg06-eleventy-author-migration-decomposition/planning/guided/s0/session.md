# Session — tg06-eleventy-author-migration-decomposition · planning · gpt max

- Run: `20261029T124754.941779Z-task-guidance-planning-tg06-eleventy-author-migration-decomposition-guided-f812abeb`
- Model: gpt-6-luna (effort max)
- Tools: shell, apply_patch, codex_mcp_tool, view_image
- Delivered instructions: [gpt-max-planning-guided](../../../../../shared/system-messages/gpt-max-planning-guided-c419e5877d27.md) — reconstructed (original SHA-256 `b6166d3479b723f0…`)
- Config: [gpt-max-planning-guided](../../../../../shared/configs/gpt-max-planning-guided.json)
- Activity: 9 messages · 4 tool calls · 4 tool results
- Usage: 36,835 input · 25,986 cached (estimated) · 1,861 output · provider cost $0.0000000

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
