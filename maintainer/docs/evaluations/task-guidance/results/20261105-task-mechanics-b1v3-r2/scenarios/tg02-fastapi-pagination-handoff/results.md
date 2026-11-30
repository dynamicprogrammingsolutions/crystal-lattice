# Results — `tg02-fastapi-pagination-handoff`

- [Scenario index](index.md) · [Reviewed target](target.md) · [Quality matrix](../../matrix.md)

Every number for this scenario, one hop from the evidence it was computed from.

## Producer samples

| Cell | Sample | Status | Task-creation overall | Task-file quality grades | Fidelity | Readability |
|---|---|---|---|---|---|---|
| [`glm-max`](glm-max/index.md) | [`s0`](glm-max/s0/session.md) ([assessment](glm-max/s0/assessment.md)) | valid | 100% | — | design complete · context complete · kind-fit fits · mistakes 1 | 4/4 readable · navigation navigable · mistakes 4 |
| [`gpt-high`](gpt-high/index.md) | [`s0`](gpt-high/s0/session.md) ([assessment](gpt-high/s0/assessment.md)) | valid | 100% | — | design complete · context complete · kind-fit fits · mistakes 1 | 4/4 readable · navigation navigable · mistakes 4 |

## Plan stages

| Cell | Stage | Sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---|---:|---|---|---|

## Reference-file planning

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | reference-plan | [`s0`](glm-max/reference-plan/s0/session.md) ([assessment](glm-max/reference-plan/s0/assessment.md)) | valid | 95 | complete | False | 87% |
| [`gpt-high`](gpt-high/index.md) | reference-plan | [`s0`](gpt-high/reference-plan/s0/session.md) ([assessment](gpt-high/reference-plan/s0/assessment.md)) | valid | 93 | complete | False | 60% |

## Same-agent continuation

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | same-agent | [`s0`](glm-max/same-agent/s0/session.md) ([assessment](glm-max/same-agent/s0/assessment.md)) | valid | 93 | complete | False | 87% |
| [`gpt-high`](gpt-high/index.md) | same-agent | [`s0`](gpt-high/same-agent/s0/session.md) ([assessment](gpt-high/same-agent/s0/assessment.md)) | valid | 93 | complete | False | 67% |

## Fresh-agent planning

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | fresh-agent | [`s0`](glm-max/fresh-agent/s0/session.md) ([assessment](glm-max/fresh-agent/s0/assessment.md)) | valid | 94 | complete | False | 73% |
| [`gpt-high`](gpt-high/index.md) | fresh-agent | [`s0`](gpt-high/fresh-agent/s0/session.md) ([assessment](gpt-high/fresh-agent/s0/assessment.md)) | valid | 93 | complete | False | 67% |

## Negative control

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | control | [`s0`](glm-max/control/s0/session.md) ([assessment](glm-max/control/s0/assessment.md)) | valid | 75 | complete | True | 80% |

## Plan recovery comparison

File-versus-session split of the same task files: continuations (with the session context) against fresh reads (files only), with the negative control as the floor.

| Leg | Variant | Score | Δ to same-agent mean |
|---|---|---:|---:|
| same-agent | generated-task | 93 | +0 |
| same-agent | generated-task | 93 | +0 |
| fresh-agent | generated-file | 94 | +1 |
| fresh-agent | generated-file | 93 | +0 |
| negative control | incomplete | 75 | -18 |
| negative control | omit | 94 | +1 |
| negative control | omit | 93 | +0 |
| fresh-agent | retain | 95 | +2 |
| fresh-agent | retain | 93 | +0 |
