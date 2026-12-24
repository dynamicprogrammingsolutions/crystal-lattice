# Autonomous goals and reusable workflows

Support goal-driven work across turns, including verification, scheduling and reusable workflows.

## Requirements checklist

- [ ] `CreateGoal` and `UpdateGoal` reflect the agreed user control, progress and completion semantics.
- [ ] The supported scheduled and reusable workflows can coordinate work, retain the necessary context and return verifiable outcomes.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/080-subagents.md, tasks/20261220-grok-build-parity/110-compaction-and-session-continuity.md, tasks/20261220-grok-build-parity/120-persistent-javascript-execution.md

## Evidence and dependencies

The combined delivery uses delegation for agent work, session continuity for long runs and persistent JavaScript for workflow modules. The goal schema exposes `active` and `complete`. The description reserves pausing for the user. The older implementation includes independent verification, scheduled prompts, `/loop` and Rhai workflows. The unified description refers to JavaScript modules and `deep-research`.

Confirm the selected release’s goal checks, supported workflow host calls, scheduling, persistence and recovery semantics. The older `goal_*` templates and `deep_research.rhai` provide examples only. Cloud automation and PR publication require separate scope decisions.
