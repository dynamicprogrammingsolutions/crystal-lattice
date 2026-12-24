# Session titles and dashboard summaries

Generate a distinctive session title and a short summary of the agent’s reply for display outside the main exchange.

## Requirements checklist

- [ ] Title generation uses the task and dashboard summarization reflects the relevant user message and reply.
- [ ] Each result reaches its intended session display without entering the main agent history or disrupting the active turn.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

## Independent delivery

Use an existing Crystal Lattice session and configured provider. `plugins/generate-title-app` already generates titles and descriptions, and `plugins/session-title-app` manages title editing. This work can start before the Grok Build profile, tool implementations or terminal suggestions. Determine how automatic updates interact with user-edited titles and where summaries appear.

Unified `title.json` exposes a single `session_title` function with a required string of the same name and guidance for a 5–10 word title. `dashboard.json` uses a separate tool-free request containing `<user_message>` and `<agent_reply>` and asks for a 5–12 word plain-text result. The earlier client appended a dashboard reminder to the main history and reused the tools. Match requests by purpose because ordering varied. Trigger policy, cost and retention remain open.
