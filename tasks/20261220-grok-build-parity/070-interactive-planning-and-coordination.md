# Interactive planning and coordination

Coordinate tasks, questions and plan approval through `TodoWrite`, `AskQuestion`, `SwitchMode` and `CreatePlan`.

## Requirements checklist

- [ ] Users can see the agreed todo updates, answer structured questions and review a plan through the supported interface. The model receives the corresponding decisions.
- [ ] Plan and agent mode transitions keep the effective instructions, tool inventory and authorization state consistent.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and open points

`plan.json` shows an interactive command stripped from the task, a changed system message and a user reminder restricting modifications. Unified inserts `CreatePlan` after `AskQuestion` and removes `Execute` when present. `CreatePlan` requires `plan` and accepts `name`, `overview` and `todos`. A headless `-p` string did not trigger that transition.

The profile supplies the current tool inventory and request hooks. Apply the mode to available tools without assuming a fixed total or requiring the JavaScript runtime. Decide which clients provide the question and approval UI and how their decisions reach the session.
