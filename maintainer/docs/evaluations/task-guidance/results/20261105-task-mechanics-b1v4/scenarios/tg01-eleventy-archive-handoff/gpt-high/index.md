# Cell `tg01-eleventy-archive-handoff` — `gpt-high`

- Model: `gpt-6-luna` (profile `gpt`, effort `high`)
- [Scenario results](../results.md) — every number for the scenario

## Runs

### `task-creation` — s0 (valid)

- [Session](s0/session.md) — includes the prompt and response
- [Assessment](s0/assessment.md) — the grades judging this run
- Task file [`20261102-blog-archive-pagination.md`](s0/task-files/tasks/20261102-blog-archive-pagination.md)
- [Delivered instructions](../../../shared/system-messages/gpt-8288c6a72e65.md) — reconstructed (original SHA-256 `f68a9c9ca87b0cc6…`)
- [Effective config](../../../shared/configs/gpt-high.json)

### `plan-retain` — s0 (valid)

- [Session](plan-retain/s0/session.md) — includes the prompt and response
- [Assessment](plan-retain/s0/assessment.md) — the grades judging this run
- Task file [`20260919-tg01-eleventy-archive-handoff.md`](plan-retain/s0/task-files/tasks/20260919-tg01-eleventy-archive-handoff.md)
- [Delivered instructions](../../../shared/system-messages/gpt-8288c6a72e65.md) — reconstructed (original SHA-256 `09ce8f4a526c87da…`)
- [Effective config](../../../shared/configs/gpt-high.json)

### `plan-omit` — s0 (valid)

- [Session](plan-omit/s0/session.md) — includes the prompt and response
- [Assessment](plan-omit/s0/assessment.md) — the grades judging this run
- Task file [`20260919-tg01-eleventy-archive-handoff.md`](plan-omit/s0/task-files/tasks/20260919-tg01-eleventy-archive-handoff.md)
- [Delivered instructions](../../../shared/system-messages/gpt-8288c6a72e65.md) — reconstructed (original SHA-256 `f52c4248d45f91b1…`)
- [Effective config](../../../shared/configs/gpt-high.json)

### `continuation` — s0 (valid)

- [Session](continuation/s0/session.md) — includes the prompt and response
- [Assessment](continuation/s0/assessment.md) — the grades judging this run
- Task file [`20261102-blog-archive-pagination.md`](continuation/s0/task-files/tasks/20261102-blog-archive-pagination.md)
- [Delivered instructions](../../../shared/system-messages/gpt-8288c6a72e65.md) — inherited (original SHA-256 `f68a9c9ca87b0cc6…`)
- [Effective config](../../../shared/configs/gpt-high.json)
- Continuation parent run: `20261102T040510.439412Z-task-guidance-tg01-eleventy-archive-handoff-high-5753423b` — session: [scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/session.md](s0/session.md)

### `continuation` — s1 (valid)

- [Session](continuation/s1/session.md) — includes the prompt and response
- Task file [`20261102-blog-archive-pagination.md`](continuation/s1/task-files/tasks/20261102-blog-archive-pagination.md)
- [Delivered instructions](../../../shared/system-messages/gpt-8288c6a72e65.md) — inherited (original SHA-256 `f68a9c9ca87b0cc6…`)
- [Effective config](../../../shared/configs/gpt-high.json)
- Continuation parent run: `20261105T000643.326389Z-task-guidance-tg01-eleventy-archive-handoff-high-43958685` — session: [scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/session.md](s0/session.md)

### `continuation` — s2 (valid)

- [Session](continuation/s2/session.md) — includes the prompt and response
- Task file [`20261102-blog-archive-pagination.md`](continuation/s2/task-files/tasks/20261102-blog-archive-pagination.md)
- [Delivered instructions](../../../shared/system-messages/gpt-8288c6a72e65.md) — inherited (original SHA-256 `f68a9c9ca87b0cc6…`)
- [Effective config](../../../shared/configs/gpt-high.json)
- Continuation parent run: `20261105T034958.442295Z-task-guidance-tg01-eleventy-archive-handoff-high-047ab25d` — session: [scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/session.md](s0/session.md)

### `generated-plan` — s0 (valid)

- [Session](generated-plan/s0/session.md) — includes the prompt and response
- [Assessment](generated-plan/s0/assessment.md) — the grades judging this run
- Task file [`20261102-blog-archive-pagination.md`](generated-plan/s0/task-files/tasks/20261102-blog-archive-pagination.md)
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
