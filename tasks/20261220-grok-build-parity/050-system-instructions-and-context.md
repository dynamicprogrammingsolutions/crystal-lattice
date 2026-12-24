# System instructions and dynamic context

Give the model the appropriate instructions and workspace context for each supported entry point and session.

## Requirements checklist

- [ ] The system message, initial user context and task use the agreed roles, order, wrappers and content types, without repeated initialization on later turns.
- [ ] Workspace facts, Git snapshot, trusted instructions and available terminal and transcript references reflect the active environment and its access rules.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and open points

`system.txt`, `context.txt`, `interactive.json`, `headless.json` and `untrusted-chat.json` show distinct inputs. The Git snapshot is taken at session start. The user-context prefix includes built-in rules as well as trusted workspace files. The unified test included an always-applied Cursor `.mdc` rule. The original source documents more file names and precedence than the unified captures establish.

Use the profile’s request preparation mechanism. Generate only paths and capabilities that exist in the session. Skill discovery and mode transitions supply their own contributions. Decide the trust policy, allowed transcript scope and which Crystal Lattice instructions remain visible before promising exact equivalence.
