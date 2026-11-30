# Results — `tg01-eleventy-archive-handoff`

- [Scenario index](index.md) · [Reviewed target](target.md) · [Quality matrix](../../matrix.md)

Every number for this scenario, one hop from the evidence it was computed from.

## Producer samples

| Cell | Sample | Status | Task-creation overall | Task-file quality grades | Fidelity | Readability |
|---|---|---|---|---|---|---|
| [`glm-max`](glm-max/index.md) | [`s0`](glm-max/s0/session.md) ([assessment](glm-max/s0/assessment.md)) | valid | 100% | — | design complete · context complete · kind-fit fits · mistakes 0 | 1/4 readable · navigation partial · mistakes 8 |
| [`gpt-high`](gpt-high/index.md) | [`s0`](gpt-high/s0/session.md) ([assessment](gpt-high/s0/assessment.md)) | valid | 100% | — | design complete · context complete · kind-fit fits · mistakes 1 | 3/4 readable · navigation navigable · mistakes 6 |

## Plan stages

| Cell | Stage | Sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---|---:|---|---|---|

## Reference-file planning

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | reference-plan | [`s0`](glm-max/reference-plan/s0/session.md) ([assessment](glm-max/reference-plan/s0/assessment.md)) | valid | 94 | complete | False | 94% |
| [`gpt-high`](gpt-high/index.md) | reference-plan | [`s0`](gpt-high/reference-plan/s0/session.md) ([assessment](gpt-high/reference-plan/s0/assessment.md)) | valid | 92 | complete | False | 65% |

## Same-agent continuation

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | same-agent | [`s0`](glm-max/same-agent/s0/session.md) ([assessment](glm-max/same-agent/s0/assessment.md)) | valid | 96 | complete | False | 82% |
| [`gpt-high`](gpt-high/index.md) | same-agent | [`s0`](gpt-high/same-agent/s0/session.md) ([assessment](gpt-high/same-agent/s0/assessment.md)) | valid | 93 | complete | False | 71% |

## Fresh-agent planning

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | fresh-agent | [`s0`](glm-max/fresh-agent/s0/session.md) ([assessment](glm-max/fresh-agent/s0/assessment.md)) | valid | 96 | complete | False | 88% |
| [`gpt-high`](gpt-high/index.md) | fresh-agent | [`s0`](gpt-high/fresh-agent/s0/session.md) ([assessment](gpt-high/fresh-agent/s0/assessment.md)) | valid | 92 | complete | False | 71% |

## Plan recovery comparison

File-versus-session split of the same task files: continuations (with the session context) against fresh reads (files only), with the negative control as the floor.

| Leg | Variant | Score | Δ to same-agent mean |
|---|---|---:|---:|
| same-agent | generated-task | 96 | +1.5 |
| same-agent | generated-task | 93 | -1.5 |
| fresh-agent | generated-file | 96 | +1.5 |
| fresh-agent | generated-file | 92 | -2.5 |
| negative control | omit | 93 | -1.5 |
| fresh-agent | retain | 94 | -0.5 |
| fresh-agent | retain | 92 | -2.5 |
