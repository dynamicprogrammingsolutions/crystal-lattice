# Cell `tg02-fastapi-pagination-handoff` — `gpt-high`

- Model: `gpt-6-luna` (profile `gpt`, effort `high`)
- [Scenario results](../results.md) — every number for the scenario

## Runs

### `task-creation` — s0 (valid)

- [Session](s0/session.md) — includes the prompt and response
- [Assessment](s0/assessment.md) — the grades judging this run
- Task file [`000-main.md`](s0/task-files/tasks/20261102-notes-list-pagination/000-main.md)
- [Delivered instructions](../../../shared/system-messages/gpt-0e1dcf2af29a.md) — reconstructed (original SHA-256 `19a32b67fbba780d…`)
- [Effective config](../../../shared/configs/gpt-high.json)

### `plan-retain` — s0 (valid)

- [Session](plan-retain/s0/session.md) — includes the prompt and response
- [Assessment](plan-retain/s0/assessment.md) — the grades judging this run
- Task file [`20260919-tg02-fastapi-pagination-handoff.md`](plan-retain/s0/task-files/tasks/20260919-tg02-fastapi-pagination-handoff.md)
- [Delivered instructions](../../../shared/system-messages/gpt-0e1dcf2af29a.md) — reconstructed (original SHA-256 `50a7c35be6f4aac4…`)
- [Effective config](../../../shared/configs/gpt-high.json)

### `plan-omit` — s0 (valid)

- [Session](plan-omit/s0/session.md) — includes the prompt and response
- [Assessment](plan-omit/s0/assessment.md) — the grades judging this run
- Task file [`20260919-tg02-fastapi-pagination-handoff.md`](plan-omit/s0/task-files/tasks/20260919-tg02-fastapi-pagination-handoff.md)
- [Delivered instructions](../../../shared/system-messages/gpt-0e1dcf2af29a.md) — reconstructed (original SHA-256 `585dce60e3831a01…`)
- [Effective config](../../../shared/configs/gpt-high.json)

### `continuation` — s0 (valid)

- [Session](continuation/s0/session.md) — includes the prompt and response
- [Assessment](continuation/s0/assessment.md) — the grades judging this run
- Task file [`000-main.md`](continuation/s0/task-files/tasks/20261102-notes-list-pagination/000-main.md)
- [Delivered instructions](../../../shared/system-messages/gpt-0e1dcf2af29a.md) — inherited (original SHA-256 `19a32b67fbba780d…`)
- [Effective config](../../../shared/configs/gpt-high.json)
- Continuation parent run: `20261102T040550.048759Z-task-guidance-tg02-fastapi-pagination-handoff-high-31b3a333` — session: [scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/session.md](s0/session.md)

### `continuation` — s1 (valid)

- [Session](continuation/s1/session.md) — includes the prompt and response
- Task file [`000-main.md`](continuation/s1/task-files/tasks/20261102-notes-list-pagination/000-main.md)
- [Delivered instructions](../../../shared/system-messages/gpt-0e1dcf2af29a.md) — inherited (original SHA-256 `19a32b67fbba780d…`)
- [Effective config](../../../shared/configs/gpt-high.json)
- Continuation parent run: `20261105T000711.690386Z-task-guidance-tg02-fastapi-pagination-handoff-high-ebbd5830` — session: [scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/session.md](s0/session.md)

### `continuation` — s2 (valid)

- [Session](continuation/s2/session.md) — includes the prompt and response
- Task file [`000-main.md`](continuation/s2/task-files/tasks/20261102-notes-list-pagination/000-main.md)
- [Delivered instructions](../../../shared/system-messages/gpt-0e1dcf2af29a.md) — inherited (original SHA-256 `19a32b67fbba780d…`)
- [Effective config](../../../shared/configs/gpt-high.json)
- Continuation parent run: `20261105T035037.868674Z-task-guidance-tg02-fastapi-pagination-handoff-high-37ca136c` — session: [scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/session.md](s0/session.md)

### `generated-plan` — s0 (valid)

- [Session](generated-plan/s0/session.md) — includes the prompt and response
- [Assessment](generated-plan/s0/assessment.md) — the grades judging this run
- Task file [`000-main.md`](generated-plan/s0/task-files/tasks/20261102-notes-list-pagination/000-main.md)
- Delivered instructions: **unavailable**
- [Effective config](../../../shared/configs/gpt-high.json)

## Assessor runs

Judgments of this cell's evidence; grades sit beside the judged sample as `assessment.md`.

- [`assessment/file-fidelity/s0`](assessment/file-fidelity/s0/session.md)
- [`assessment/file-readability/s0`](assessment/file-readability/s0/session.md)
- [`assessment/handoff/generated-file/s0`](assessment/handoff/generated-file/s0/session.md)
- [`assessment/handoff/generated-task/s0/j1`](assessment/handoff/generated-task/s0/j1/session.md)
- [`assessment/handoff/generated-task/s0/j2`](assessment/handoff/generated-task/s0/j2/session.md)
- [`assessment/handoff/generated-task/s0/j3`](assessment/handoff/generated-task/s0/j3/session.md)
- [`assessment/handoff/omit/s0`](assessment/handoff/omit/s0/session.md)
- [`assessment/handoff/retain/s0`](assessment/handoff/retain/s0/session.md)
- [`assessment/plan-content/generated-file/s0`](assessment/plan-content/generated-file/s0/session.md)
- [`assessment/plan-content/generated-task/s0/j1`](assessment/plan-content/generated-task/s0/j1/session.md)
- [`assessment/plan-content/generated-task/s0/j2`](assessment/plan-content/generated-task/s0/j2/session.md)
- [`assessment/plan-content/generated-task/s0/j3`](assessment/plan-content/generated-task/s0/j3/session.md)
- [`assessment/plan-content/omit/s0`](assessment/plan-content/omit/s0/session.md)
- [`assessment/plan-content/retain/s0`](assessment/plan-content/retain/s0/session.md)
- [`assessment/task-creation/s0`](assessment/task-creation/s0/session.md)

Assessment summaries:

- [Task-creation semantic results](../assessment/task-creation/results.md)
- [Handoff semantic results](../assessment/handoff/results.md)
- [Presented-plan content results](../assessment/plan-content/results.md)
- [Task-file fidelity results](../assessment/file-fidelity/results.md)
- [Task-file readability results](../assessment/file-readability/results.md)
