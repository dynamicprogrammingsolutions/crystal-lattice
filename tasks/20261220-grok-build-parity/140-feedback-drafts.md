# Local feedback drafts

Allow Grok Build to prepare and revise feedback through `SendFeedback` while leaving submission under user control.

## Requirements checklist

- [ ] A user can inspect a locally created or revised feedback draft with the agreed content and classification. Drafting alone sends nothing externally.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and open points

The unified schema requires `title`, `details` and `type`, with `bug`, `idea` and `missing_capability` as types. It accepts `draft_id` for an update. The original `send_feedback` description included a session-specific path. Only the schema and guidance were observed.

Determine how Crystal Lattice exposes a draft for review and which privacy, retention and storage rules apply. External delivery is outside this drafting capability.
