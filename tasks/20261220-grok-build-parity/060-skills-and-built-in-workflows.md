# Skills and built-in review workflows

Provide skill discovery, manual invocation and the Grok Build terminal code-review experience.

## Requirements checklist

- [ ] The initial context advertises eligible skills with the agreed metadata, respecting trust and automatic invocation settings.
- [ ] Explicit selection attaches the correct skill instructions to the task, including the manual `/code-review` workflow.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/050-system-instructions-and-context.md

## Evidence and recommendation

The context capability supplies trusted roots and the user-message structure. `plugins/skill-shared` covers discovery, filesystem checks and parsing. Keep Grok-specific selection and rendering with the integration.

In `code-review.json`, the query and `<manually_attached_skills>` are separate content items. The manual skill emphasizes maintainability and structural simplification. Compare `review-skill.txt` and `slash-headless-chat.json`. The TUI’s fuzzy `/review` selection toggled permission classification and `/pr` opened preferences. These are distinct from the explicit skill. Git publication guidance belongs to `Shell`. Desktop and hosted review commands have separate evidence.
