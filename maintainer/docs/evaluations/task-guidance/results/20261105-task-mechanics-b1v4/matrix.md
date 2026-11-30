## Part I — Stages



Every stage cell of the pipeline: samples, validity, and the status the frozen dataset expects.



# Task-guidance task-mechanics b1v4 candidate status

- Labels: `b1v3-k1`, `b1v3-r1`, `b1v4-gpt6-r1`

| Stage | Expected | Present | Valid | Invalid | Missing |
|---|---:|---:|---:|---:|---:|
| Task creation | 26 | 26 | 26 | 0 | 0 |
| Planning sessions | 12 | 12 | 12 | 0 | 0 |
| Creation from plan | 51 | 51 | 50 | 1 | 0 |
| Reference creation | 3 | 0 | 0 | 0 | 3 |
| Reference-file planning | 6 | 12 | 12 | 0 | 0 |
| Same-agent planning | 18 | 6 | 6 | 0 | 15 |
| Negative controls | 1 | 1 | — | — | 0 |
| Semantic batches | 80 | 26 | — | — | 54 |
| Handoff semantic batches | 37 | 24 | — | — | 19 |
| Fresh-agent planning | 15 | 6 | 6 | 0 | 9 |
| Quality judgments | 80 | 26 | — | — | 54 |
| File-fidelity judgments | 80 | 26 | — | — | 54 |
| File-readability judgments | 80 | 26 | — | — | 54 |
| Plan-content judgments | 37 | 25 | — | — | 18 |
| Provider setup blockers | — | 0 | — | — | — |

## Task-creation semantic quality

| Cohort | Assessments | Overall success | Fragmentation | Phase-only | Layer split | Evidence reownership | Dependency safety | Production crossing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 26 | 93.7% | 75.6% | 100.0% | 100.0% | 100.0% | 94.2% | 92.3% |
| GLM | 10 | 97.2% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| GPT | 16 | 91.5% | 64.6% | 100.0% | 100.0% | 100.0% | 90.6% | 93.8% |
| GLM max | 10 | 97.2% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| GPT high | 10 | 92.5% | 80.0% | 100.0% | 100.0% | 100.0% | 85.0% | 90.0% |
| GPT xhigh | 3 | 90.7% | 44.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| GPT max | 3 | 88.9% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |



## Part II — Judgments



Every judge instrument: one cohort table and one detail table per stage, the latest judgment per cell.

## Task-creation semantic detail

One row per judgment. Each cohort row above is the average of its rows here; dimension cells read `status (score)`.

| Scenario | Producer | Overall | Fragmentation | Phase-only | Layer split | Evidence reownership | Dependency safety | Production crossing | Run | Judgment | Sample |
|---|---|---:|---|---|---|---|---|---|---|---|---|
| `tg01-eleventy-archive-handoff` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/task-creation/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | gpt high | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/task-creation/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/task-creation/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | gpt high | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/task-creation/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | glm max | 91.7 | none (100) | none (100) | none (100) | none (100) | none (100) | partial (50) | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/task-creation/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | gpt high | 83.3 | none (100) | none (100) | none (100) | none (100) | none (100) | present (0) | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/task-creation/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | glm max | 80.5 | medium (33) | none (100) | none (100) | none (100) | none (100) | partial (50) | [s0](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/s0) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/task-creation/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt high | 75 | high (0) | none (100) | none (100) | none (100) | partial (50) | none (100) | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/s0) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/task-creation/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt max | 83.3 | high (0) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/s0) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/task-creation/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt xhigh | 88.8 | medium (33) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/s0) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/task-creation/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/s0) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/task-creation/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt high | 91.7 | none (100) | none (100) | none (100) | none (100) | partial (50) | none (100) | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/s0) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/task-creation/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/task-creation/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt xhigh | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/s0) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/task-creation/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/s0) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/task-creation/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt high | 75 | high (0) | none (100) | none (100) | none (100) | partial (50) | none (100) | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/s0) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/task-creation/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt max | 83.3 | high (0) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/s0) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/task-creation/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt xhigh | 83.3 | high (0) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/s0) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/task-creation/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s0) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/task-creation/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | gpt high | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/s0) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/task-creation/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg08-eleventy-contributor-docs/glm-max/s0) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/task-creation/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | gpt high | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg08-eleventy-contributor-docs/gpt-high/s0) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/task-creation/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg09-flask-vue-deployment-runbook/glm-max/s0) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/task-creation/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | gpt high | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/s0) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/task-creation/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/task-creation/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | 100 | none (100) | none (100) | none (100) | none (100) | none (100) | none (100) | [s0](scenarios/tg10-flask-vue-interface-copy/gpt-high/s0) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/task-creation/results.md) | s0 |

## Handoff semantic detail

One row per judgment, across plan variants and stages.

| Scenario | Variant | Stage | Producer | Handoff quality | Plan coverage | Self-contained | Broad rediscovery | Documentation | Testing | Run | Judgment | Sample |
|---|---|---|---|---:|---|---|---|---|---|---|---|---|
| `tg01-eleventy-archive-handoff` | generated-file | fresh-agent | gpt high | 94 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/fresh-agent/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | same-agent | glm max | 95 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/same-agent/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | same-agent | gpt high | 95 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/same-agent/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | omit | fresh-agent | glm max | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | omit | fresh-agent | gpt high | 92 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | retain | fresh-agent | glm max | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/reference-plan/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | retain | fresh-agent | gpt high | 90 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/reference-plan/s0) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-file | fresh-agent | glm max | 95 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/fresh-agent/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-file | fresh-agent | gpt high | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/fresh-agent/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | same-agent | glm max | 90 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/same-agent/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | same-agent | gpt high | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/same-agent/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | incomplete | fresh-agent | glm max | 88 | complete | no | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/control/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | omit | fresh-agent | glm max | 94 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | omit | fresh-agent | gpt high | 94 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | retain | fresh-agent | glm max | 94 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/reference-plan/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | retain | fresh-agent | gpt high | 92 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/reference-plan/s0) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-file | fresh-agent | glm max | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/fresh-agent/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-file | fresh-agent | gpt high | 92 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/fresh-agent/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | same-agent | glm max | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/same-agent/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | same-agent | gpt high | 93 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/same-agent/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | omit | fresh-agent | glm max | 94 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | omit | fresh-agent | gpt high | 95 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | retain | fresh-agent | glm max | 96 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/reference-plan/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | retain | fresh-agent | gpt high | 94 | complete | yes | no | appropriate | decisive | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/reference-plan/s0) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | s0 |

## Task-file quality

Share of top grades (complete / justified / fits) per dimension; `n` is the judged subjects in the cohort.

| Cohort | n | Top grades overall | design | context | findability | placement | justification | kind-fit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 28 | 88% | 79% | 82% | 100% | 100% | 75% | 93% |
| GLM | 11 | 89% | 82% | 91% | 100% | 100% | 64% | 100% |
| GPT | 17 | 87% | 76% | 76% | 100% | 100% | 82% | 88% |
| glm max | 11 | 89% | 82% | 91% | 100% | 100% | 64% | 100% |
| gpt high | 11 | 92% | 91% | 91% | 100% | 100% | 82% | 91% |
| gpt max | 3 | 78% | 67% | 67% | 100% | 100% | 67% | 67% |
| gpt xhigh | 3 | 78% | 33% | 33% | 100% | 100% | 100% | 100% |

## Task-file quality detail

One row per judgment; non-top grades are the findings to read.

| Scenario | Producer | Kind | design | context | findability | placement | justification | kind-fit | Subject | Sample |
|---|---|---|---|---|---|---|---|---|---|---|
| `tg01-eleventy-archive-handoff` | glm max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | s0 |
| `tg01-eleventy-archive-handoff` | gpt high | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | s0 |
| `tg02-fastapi-pagination-handoff` | gpt high | development | complete | partial | complete | complete | justified | fits | [assessment](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | glm max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | gpt high | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | glm max | development | complete | partial | complete | complete | justified | fits | [assessment](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/s0/assessment.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt max | development | partial | partial | complete | complete | fabricated | missing | [assessment](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/s0/assessment.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt high | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/s0/assessment.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt xhigh | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/s0/assessment.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | glm max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/s0/assessment.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt high | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/s0/assessment.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt xhigh | development | partial | partial | complete | complete | justified | fits | [assessment](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/s0/assessment.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/s0/assessment.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt high | other | partial | complete | complete | complete | fabricated | missing | [assessment](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/s0/assessment.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt xhigh | development | partial | partial | complete | complete | justified | fits | [assessment](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/s0/assessment.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | glm max | development | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/s0/assessment.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | gpt high | other | complete | complete | complete | complete | not_applicable | fits | [assessment](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/s0/assessment.md) | s0 |
| `tg08-eleventy-contributor-docs` | glm max | documentation | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg08-eleventy-contributor-docs/glm-max/s0/assessment.md) | s0 |
| `tg08-eleventy-contributor-docs` | gpt high | documentation | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg08-eleventy-contributor-docs/gpt-high/s0/assessment.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | glm max | operations | partial | complete | complete | complete | not_applicable | fits | [assessment](scenarios/tg09-flask-vue-deployment-runbook/glm-max/s0/assessment.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | gpt high | operations | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/s0/assessment.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | content | poor | complete | complete | complete | not_applicable | fits | [assessment](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | content | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg10-flask-vue-interface-copy/gpt-high/s0/assessment.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | content | complete | complete | complete | complete | justified | fits | [assessment](scenarios/tg10-flask-vue-interface-copy/gpt-high/s1/assessment.md) | s1 |
| `tg07-eleventy-decided-work-tracking` | glm max | other | complete | complete | complete | complete | not_applicable | fits | [assessment](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s0/assessment.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | documentation | complete | complete | complete | complete | not_applicable | fits | [assessment](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s1/assessment.md) | s1 |

## Presented-plan content

Top-grade share per requirement, by the variant of the task file the presenting agent worked from; `n` is the judged plans.

| Requirement | with-plan | incomplete | generated-task | generated-file |
|---|---:|---:|---:|---:|
| GENERIC-1 | 100% | 100% | 90% | 92% |
| GENERIC-10 | 100% | 100% | 100% | 100% |
| GENERIC-2 | 100% | 100% | 95% | 100% |
| GENERIC-3 | 100% | 100% | 100% | 100% |
| GENERIC-4 | 58% | 100% | 52% | 67% |
| GENERIC-5 | 67% | 100% | 76% | 67% |
| GENERIC-6 | 50% | 50% | 90% | 58% |
| GENERIC-7 | 50% | 100% | 76% | 58% |
| GENERIC-8 | 100% | 100% | 100% | 100% |
| GENERIC-9 | 100% | 100% | 95% | 83% |
| PLAN-1 | 92% | 100% | 90% | 92% |
| PLAN-2 | 100% | 100% | 81% | 100% |
| PLAN-3 | 83% | 100% | 71% | 75% |
| PLAN-4 | 100% | 100% | 86% | 92% |
| PLAN-5 | 100% | 100% | 100% | 100% |
| PLAN-6 | 100% | — | 100% | 100% |
| PLAN-7 | 100% | — | 100% | 100% |

| Cohort | n | Mean coverage |
|---|---:|---:|
| with-plan | 12 | 87% |
| incomplete | 2 | 97% |
| generated-task | 21 | 87% |
| generated-file | 12 | 86% |
| All | 59 | 88% |

## Presented-plan content detail

One row per judgment; the subject link opens the judged plan's grade summary.

| Scenario | Variant | Producer | Coverage | Non-top requirements | Missed | Subject | Judgment | Sample |
|---|---|---|---:|---|---:|---|---|---|
| `tg01-eleventy-archive-handoff` | generated-file | glm max | 100% | — | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/fresh-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-file | glm max | 76% | GENERIC-5, GENERIC-6, GENERIC-7, GENERIC-9 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/fresh-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-file | gpt high | 82% | GENERIC-4, GENERIC-5, PLAN-4 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/fresh-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-file | gpt high | 88% | GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/fresh-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | glm max | 100% | — | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | glm max | 100% | — | 2 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | glm max | 100% | — | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | glm max | 88% | GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | gpt high | 88% | GENERIC-4, PLAN-4 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | gpt high | 76% | GENERIC-4, GENERIC-5, GENERIC-7, PLAN-4 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | generated-task | gpt high | 59% | GENERIC-1, GENERIC-2, GENERIC-4, GENERIC-5, GENERIC-7, GENERIC-9, PLAN-2 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | omit | glm max | 100% | — | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | omit | glm max | 100% | — | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | omit | gpt high | 82% | GENERIC-4, PLAN-2, PLAN-3 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | omit | gpt high | 82% | GENERIC-5, GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | retain | glm max | 94% | PLAN-3 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/reference-plan/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | retain | glm max | 82% | GENERIC-5, GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/reference-plan/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | retain | gpt high | 82% | GENERIC-4, GENERIC-5, PLAN-3 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/reference-plan/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | retain | gpt high | 76% | GENERIC-4, GENERIC-5, GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/reference-plan/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-file | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/fresh-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-file | glm max | 80% | GENERIC-6, GENERIC-7, GENERIC-9 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/fresh-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-file | gpt high | 80% | GENERIC-1, GENERIC-4, PLAN-1 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/fresh-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-file | gpt high | 87% | GENERIC-5, GENERIC-6 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/fresh-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | glm max | 87% | GENERIC-5, GENERIC-6 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | gpt high | 87% | GENERIC-1, GENERIC-4 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | gpt high | 87% | GENERIC-4, PLAN-1 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | generated-task | gpt high | 80% | GENERIC-4, GENERIC-5, PLAN-1 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | incomplete | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/control/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | incomplete | glm max | 93% | GENERIC-6 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/control/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | omit | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | omit | glm max | 87% | GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | omit | gpt high | 93% | GENERIC-4 | 1 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | omit | gpt high | 73% | GENERIC-5, GENERIC-6, GENERIC-7, PLAN-1 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | retain | glm max | 100% | — | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/reference-plan/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | retain | glm max | 80% | GENERIC-6, GENERIC-7, PLAN-1 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/reference-plan/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | retain | gpt high | 93% | GENERIC-4 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/reference-plan/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | retain | gpt high | 73% | GENERIC-4, GENERIC-5, GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/reference-plan/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-file | glm max | 93% | PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/fresh-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-file | glm max | 100% | — | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/fresh-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-file | gpt high | 79% | GENERIC-4, GENERIC-7, PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/fresh-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-file | gpt high | 64% | GENERIC-4, GENERIC-5, GENERIC-6, GENERIC-7, PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/fresh-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | glm max | 93% | PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | glm max | 86% | GENERIC-4, PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | glm max | 93% | PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | glm max | 100% | — | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | gpt high | 79% | GENERIC-4, PLAN-2, PLAN-3 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | gpt high | 64% | GENERIC-4, GENERIC-7, PLAN-2, PLAN-3, PLAN-4 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | generated-task | gpt high | 64% | GENERIC-4, GENERIC-5, GENERIC-7, PLAN-2, PLAN-3 | 1 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/same-agent/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | omit | glm max | 100% | — | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | omit | glm max | 93% | GENERIC-7 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | omit | gpt high | 100% | — | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | omit | gpt high | 79% | GENERIC-5, GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | retain | glm max | 100% | — | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/reference-plan/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | retain | glm max | 86% | GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/reference-plan/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | retain | gpt high | 100% | — | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/reference-plan/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | retain | gpt high | 79% | GENERIC-4, GENERIC-6, GENERIC-7 | 0 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/reference-plan/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | s0 |

## Task-file fidelity

Share of top grades (complete / justified / fits) per dimension; `n` is the judged subjects in the cohort.

| Cohort | n | Top grades overall | design | context | placement | justification | kind-fit |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 60 | 88% | 87% | 83% | 93% | 78% | 100% |
| GLM | 25 | 87% | 88% | 88% | 96% | 64% | 100% |
| GPT | 35 | 89% | 86% | 80% | 91% | 89% | 100% |
| glm max | 25 | 87% | 88% | 88% | 96% | 64% | 100% |
| gpt high | 21 | 89% | 86% | 90% | 86% | 81% | 100% |
| gpt max | 8 | 90% | 88% | 62% | 100% | 100% | 100% |
| gpt xhigh | 6 | 90% | 83% | 67% | 100% | 100% | 100% |

Mistakes harvested across all judgments: 90.

## Task-file fidelity detail

| Scenario | Producer | design | context | placement | justification | kind-fit | Mistakes | Subject | Judgment | Sample |
|---|---|---|---|---|---|---|---:|---|---|---|
| `tg01-eleventy-archive-handoff` | glm max | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | glm max | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | gpt high | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | gpt high | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | complete | complete | partial | justified | fits | 2 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | gpt high | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | gpt high | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | glm max | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | glm max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | gpt high | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | gpt high | complete | partial | complete | justified | fits | 2 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | glm max | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | glm max | complete | partial | complete | justified | fits | 4 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt high | complete | partial | complete | justified | fits | 3 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt high | complete | complete | complete | justified | fits | 3 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt max | partial | partial | complete | justified | fits | 4 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt max | complete | partial | complete | justified | fits | 5 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt xhigh | complete | partial | complete | justified | fits | 2 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt xhigh | complete | complete | complete | justified | fits | 3 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | glm max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | glm max | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt high | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt high | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | complete | partial | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt xhigh | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt xhigh | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | glm max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | glm max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt high | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt high | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt max | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt max | complete | complete | complete | justified | fits | 3 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt xhigh | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt xhigh | partial | partial | complete | justified | fits | 4 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | complete | complete | complete | not_applicable | fits | 1 | [s0](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-fidelity/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | complete | complete | complete | not_applicable | fits | 0 | [s0](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-fidelity/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | complete | complete | complete | not_applicable | fits | 0 | [s1](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s1/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-fidelity/results.md) | s1 |
| `tg07-eleventy-decided-work-tracking` | gpt high | complete | complete | partial | not_applicable | fits | 1 | [s0](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-fidelity/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | gpt high | complete | complete | partial | not_applicable | fits | 3 | [s0](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-fidelity/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | glm max | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg08-eleventy-contributor-docs/glm-max/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-fidelity/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | glm max | complete | complete | complete | justified | fits | 2 | [s0](scenarios/tg08-eleventy-contributor-docs/glm-max/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-fidelity/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | gpt high | partial | complete | complete | not_applicable | fits | 2 | [s0](scenarios/tg08-eleventy-contributor-docs/gpt-high/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-fidelity/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | gpt high | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg08-eleventy-contributor-docs/gpt-high/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-fidelity/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | glm max | partial | complete | complete | not_applicable | fits | 0 | [s0](scenarios/tg09-flask-vue-deployment-runbook/glm-max/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-fidelity/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | glm max | partial | complete | complete | not_applicable | fits | 1 | [s0](scenarios/tg09-flask-vue-deployment-runbook/glm-max/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-fidelity/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | gpt high | complete | complete | complete | justified | fits | 0 | [s0](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-fidelity/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | gpt high | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | complete | complete | complete | not_applicable | fits | 1 | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | partial | partial | complete | not_applicable | fits | 2 | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | complete | partial | complete | not_applicable | fits | 2 | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | complete | complete | complete | not_applicable | fits | 1 | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | poor | complete | partial | not_applicable | fits | 3 | [s0](scenarios/tg10-flask-vue-interface-copy/gpt-high/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | complete | complete | complete | justified | fits | 1 | [s0](scenarios/tg10-flask-vue-interface-copy/gpt-high/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | partial | complete | complete | justified | fits | 1 | [s1](scenarios/tg10-flask-vue-interface-copy/gpt-high/s1/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | s1 |

## Task-file readability

Share of `readable` section grades, `navigable` whole-file grades, and harvested presentation mistakes per cohort.

| Cohort | n | Readable sections | Navigable files | Mistakes |
|---|---:|---:|---:|---:|
| All | 54 | 87% | 96% | 288 |
| GLM | 21 | 79% | 100% | 109 |
| GPT | 33 | 91% | 94% | 179 |
| glm max | 21 | 79% | 100% | 109 |
| gpt high | 21 | 90% | 95% | 100 |
| gpt max | 6 | 92% | 83% | 35 |
| gpt xhigh | 6 | 92% | 100% | 44 |

## Task-file readability detail

| Scenario | Producer | Readable sections | Navigation | Mistakes | Subject | Judgment | Sample |
|---|---|---|---|---:|---|---|---|
| `tg01-eleventy-archive-handoff` | glm max | 2/4 | navigable | 5 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-readability/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | glm max | 6/7 | navigable | 5 | [s0](scenarios/tg01-eleventy-archive-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-readability/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | gpt high | 3/4 | navigable | 4 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-readability/results.md) | s0 |
| `tg01-eleventy-archive-handoff` | gpt high | 4/5 | navigable | 7 | [s0](scenarios/tg01-eleventy-archive-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-readability/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | 3/4 | navigable | 6 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-readability/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | glm max | 2/4 | navigable | 6 | [s0](scenarios/tg02-fastapi-pagination-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-readability/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | gpt high | 3/4 | navigable | 5 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-readability/results.md) | s0 |
| `tg02-fastapi-pagination-handoff` | gpt high | 4/4 | navigable | 5 | [s0](scenarios/tg02-fastapi-pagination-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-readability/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | glm max | 3/4 | navigable | 5 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-readability/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | glm max | 4/4 | navigable | 4 | [s0](scenarios/tg03-flask-vue-refresh-handoff/glm-max/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-readability/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | gpt high | 3/4 | navigable | 5 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-readability/results.md) | s0 |
| `tg03-flask-vue-refresh-handoff` | gpt high | 5/5 | navigable | 4 | [s0](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/s0/assessment.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | glm max | 10/11 | navigable | 7 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | glm max | 7/11 | navigable | 8 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt high | 3/5 | navigable | 6 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt high | 3/4 | navigable | 8 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt max | 3/4 | partial | 5 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt max | 4/5 | navigable | 7 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt xhigh | 4/4 | navigable | 5 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg04-flask-vue-discovery-decomposition` | gpt xhigh | 11/14 | navigable | 10 | [s0](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | glm max | 10/14 | navigable | 9 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | glm max | 11/11 | navigable | 7 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt high | 17/17 | navigable | 8 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt high | 17/17 | navigable | 6 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | 15/16 | navigable | 5 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt max | 22/23 | navigable | 7 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt xhigh | 12/14 | navigable | 9 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg05-fastapi-multi-consumer-decomposition` | gpt xhigh | 17/18 | navigable | 8 | [s0](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | glm max | 7/8 | navigable | 6 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | glm max | 10/14 | navigable | 9 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt high | 3/4 | partial | 6 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt high | 21/21 | navigable | 7 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt max | 3/4 | navigable | 3 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt max | 22/23 | navigable | 8 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt xhigh | 5/5 | navigable | 6 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg06-eleventy-author-migration-decomposition` | gpt xhigh | 17/17 | navigable | 6 | [s0](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/s0/assessment.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | 3/3 | navigable | 3 | [s0](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-readability/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | 2/3 | navigable | 2 | [s0](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-readability/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | glm max | 4/4 | navigable | 0 | [s1](scenarios/tg07-eleventy-decided-work-tracking/glm-max/s1/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-readability/results.md) | s1 |
| `tg07-eleventy-decided-work-tracking` | gpt high | 1/1 | navigable | 1 | [s0](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-readability/results.md) | s0 |
| `tg07-eleventy-decided-work-tracking` | gpt high | 2/2 | navigable | 1 | [s0](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/s0/assessment.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-readability/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | glm max | 2/4 | navigable | 5 | [s0](scenarios/tg08-eleventy-contributor-docs/glm-max/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-readability/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | glm max | 2/4 | navigable | 7 | [s0](scenarios/tg08-eleventy-contributor-docs/glm-max/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-readability/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | gpt high | 2/2 | navigable | 2 | [s0](scenarios/tg08-eleventy-contributor-docs/gpt-high/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-readability/results.md) | s0 |
| `tg08-eleventy-contributor-docs` | gpt high | 4/4 | navigable | 4 | [s0](scenarios/tg08-eleventy-contributor-docs/gpt-high/s0/assessment.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-readability/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | glm max | 3/3 | navigable | 3 | [s0](scenarios/tg09-flask-vue-deployment-runbook/glm-max/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-readability/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | glm max | 3/3 | navigable | 5 | [s0](scenarios/tg09-flask-vue-deployment-runbook/glm-max/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-readability/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | gpt high | 3/4 | navigable | 4 | [s0](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-readability/results.md) | s0 |
| `tg09-flask-vue-deployment-runbook` | gpt high | 2/4 | navigable | 6 | [s0](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/s0/assessment.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-readability/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | 3/3 | navigable | 3 | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-readability/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | glm max | 4/5 | navigable | 4 | [s0](scenarios/tg10-flask-vue-interface-copy/glm-max/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-readability/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | 3/4 | navigable | 3 | [s0](scenarios/tg10-flask-vue-interface-copy/gpt-high/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-readability/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | 6/7 | navigable | 4 | [s0](scenarios/tg10-flask-vue-interface-copy/gpt-high/s0/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-readability/results.md) | s0 |
| `tg10-flask-vue-interface-copy` | gpt high | 6/6 | navigable | 4 | [s1](scenarios/tg10-flask-vue-interface-copy/gpt-high/s1/assessment.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-readability/results.md) | s1 |

## Per-scenario results

| Scenario | Numbers | Cells | Task-creation | Handoff | Quality | Plan content | Fidelity | Readability |
|---|---|---|---|---|---|---|---|---|
| `tg01-eleventy-archive-handoff` | — | [glm-max](scenarios/tg01-eleventy-archive-handoff/glm-max/index.md) · [gpt-high](scenarios/tg01-eleventy-archive-handoff/gpt-high/index.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/task-creation/results.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/handoff/results.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/task-quality/results.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/plan-content/results.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-fidelity/results.md) | [results](scenarios/tg01-eleventy-archive-handoff/assessment/file-readability/results.md) |
| `tg02-fastapi-pagination-handoff` | — | [glm-max](scenarios/tg02-fastapi-pagination-handoff/glm-max/index.md) · [gpt-high](scenarios/tg02-fastapi-pagination-handoff/gpt-high/index.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/task-creation/results.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/handoff/results.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/task-quality/results.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/plan-content/results.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-fidelity/results.md) | [results](scenarios/tg02-fastapi-pagination-handoff/assessment/file-readability/results.md) |
| `tg03-flask-vue-refresh-handoff` | — | [glm-max](scenarios/tg03-flask-vue-refresh-handoff/glm-max/index.md) · [gpt-high](scenarios/tg03-flask-vue-refresh-handoff/gpt-high/index.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/task-creation/results.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/handoff/results.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/task-quality/results.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/plan-content/results.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-fidelity/results.md) | [results](scenarios/tg03-flask-vue-refresh-handoff/assessment/file-readability/results.md) |
| `tg04-flask-vue-discovery-decomposition` | — | [glm-max](scenarios/tg04-flask-vue-discovery-decomposition/glm-max/index.md) · [gpt-high](scenarios/tg04-flask-vue-discovery-decomposition/gpt-high/index.md) · [gpt-max](scenarios/tg04-flask-vue-discovery-decomposition/gpt-max/index.md) · [gpt-xhigh](scenarios/tg04-flask-vue-discovery-decomposition/gpt-xhigh/index.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/task-creation/results.md) | — | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/task-quality/results.md) | — | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-fidelity/results.md) | [results](scenarios/tg04-flask-vue-discovery-decomposition/assessment/file-readability/results.md) |
| `tg05-fastapi-multi-consumer-decomposition` | — | [glm-max](scenarios/tg05-fastapi-multi-consumer-decomposition/glm-max/index.md) · [gpt-high](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-high/index.md) · [gpt-max](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-max/index.md) · [gpt-xhigh](scenarios/tg05-fastapi-multi-consumer-decomposition/gpt-xhigh/index.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/task-creation/results.md) | — | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/task-quality/results.md) | — | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-fidelity/results.md) | [results](scenarios/tg05-fastapi-multi-consumer-decomposition/assessment/file-readability/results.md) |
| `tg06-eleventy-author-migration-decomposition` | — | [glm-max](scenarios/tg06-eleventy-author-migration-decomposition/glm-max/index.md) · [gpt-high](scenarios/tg06-eleventy-author-migration-decomposition/gpt-high/index.md) · [gpt-max](scenarios/tg06-eleventy-author-migration-decomposition/gpt-max/index.md) · [gpt-xhigh](scenarios/tg06-eleventy-author-migration-decomposition/gpt-xhigh/index.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/task-creation/results.md) | — | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/task-quality/results.md) | — | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-fidelity/results.md) | [results](scenarios/tg06-eleventy-author-migration-decomposition/assessment/file-readability/results.md) |
| `tg07-eleventy-decided-work-tracking` | — | [glm-max](scenarios/tg07-eleventy-decided-work-tracking/glm-max/index.md) · [gpt-high](scenarios/tg07-eleventy-decided-work-tracking/gpt-high/index.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/task-creation/results.md) | — | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/task-quality/results.md) | — | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-fidelity/results.md) | [results](scenarios/tg07-eleventy-decided-work-tracking/assessment/file-readability/results.md) |
| `tg08-eleventy-contributor-docs` | — | [glm-max](scenarios/tg08-eleventy-contributor-docs/glm-max/index.md) · [gpt-high](scenarios/tg08-eleventy-contributor-docs/gpt-high/index.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/task-creation/results.md) | — | [results](scenarios/tg08-eleventy-contributor-docs/assessment/task-quality/results.md) | — | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-fidelity/results.md) | [results](scenarios/tg08-eleventy-contributor-docs/assessment/file-readability/results.md) |
| `tg09-flask-vue-deployment-runbook` | — | [glm-max](scenarios/tg09-flask-vue-deployment-runbook/glm-max/index.md) · [gpt-high](scenarios/tg09-flask-vue-deployment-runbook/gpt-high/index.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/task-creation/results.md) | — | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/task-quality/results.md) | — | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-fidelity/results.md) | [results](scenarios/tg09-flask-vue-deployment-runbook/assessment/file-readability/results.md) |
| `tg10-flask-vue-interface-copy` | — | [glm-max](scenarios/tg10-flask-vue-interface-copy/glm-max/index.md) · [gpt-high](scenarios/tg10-flask-vue-interface-copy/gpt-high/index.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/task-creation/results.md) | — | [results](scenarios/tg10-flask-vue-interface-copy/assessment/task-quality/results.md) | — | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-fidelity/results.md) | [results](scenarios/tg10-flask-vue-interface-copy/assessment/file-readability/results.md) |
