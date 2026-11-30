# Results — `tg01-eleventy-archive-handoff`

- [Scenario index](index.md) · [Reviewed target](target.md) · [Quality matrix](../../matrix.md)

Every number for this scenario, one hop from the evidence it was computed from.

## Producer samples

| Cell | Sample | Status | Task-creation overall | Task-file quality grades | Fidelity | Readability |
|---|---|---|---|---|---|---|
| [`glm-max`](glm-max/index.md) | [`s0`](glm-max/s0/session.md) ([assessment](glm-max/s0/assessment.md)) | valid | 100% | design complete · context complete · findability complete · placement complete · justification justified · kind-fit fits | design complete · context complete · kind-fit fits · mistakes 0 | 6/7 readable · navigation navigable · mistakes 5 |
| [`gpt-high`](gpt-high/index.md) | [`s0`](gpt-high/s0/session.md) ([assessment](gpt-high/s0/assessment.md)) | valid | 100% | design complete · context complete · findability complete · placement complete · justification justified · kind-fit fits | design complete · context complete · kind-fit fits · mistakes 0 | 4/5 readable · navigation navigable · mistakes 7 |

## Plan stages

| Cell | Stage | Sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---|---:|---|---|---|

## Reference-file planning

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | reference-plan | [`s0`](glm-max/reference-plan/s0/session.md) ([assessment](glm-max/reference-plan/s0/assessment.md)) | valid | 93 | complete | False | 82% |
| [`gpt-high`](gpt-high/index.md) | reference-plan | [`s0`](gpt-high/reference-plan/s0/session.md) ([assessment](gpt-high/reference-plan/s0/assessment.md)) | valid | 90 | complete | False | 76% |

## Same-agent continuation

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | same-agent | [`s0`](glm-max/same-agent/s0/session.md) ([assessment](glm-max/same-agent/s0/assessment.md)) | valid | 95 | complete | False | 88% |
| [`glm-max`](glm-max/index.md) | same-agent | [`s1`](glm-max/same-agent/s1/session.md) | valid | — | — | — | — |
| [`glm-max`](glm-max/index.md) | same-agent | [`s2`](glm-max/same-agent/s2/session.md) | valid | — | — | — | — |
| [`gpt-high`](gpt-high/index.md) | same-agent | [`s0`](gpt-high/same-agent/s0/session.md) ([assessment](gpt-high/same-agent/s0/assessment.md)) | valid | 95 | complete | False | 59% |
| [`gpt-high`](gpt-high/index.md) | same-agent | [`s1`](gpt-high/same-agent/s1/session.md) | valid | — | — | — | — |
| [`gpt-high`](gpt-high/index.md) | same-agent | [`s2`](gpt-high/same-agent/s2/session.md) | valid | — | — | — | — |

## Fresh-agent planning

| Cell | Arm / sample | Status | Handoff score | Coverage | Broad rediscovery | Plan content |
|---|---|---|---:|---|---|---|
| [`glm-max`](glm-max/index.md) | fresh-agent | [`s0`](glm-max/fresh-agent/s0/session.md) ([assessment](glm-max/fresh-agent/s0/assessment.md)) | valid | — | — | — | 76% |
| [`glm-max`](glm-max/index.md) | fresh-agent | [`s1`](glm-max/fresh-agent/s1/session.md) | valid | — | — | — | — |
| [`gpt-high`](gpt-high/index.md) | fresh-agent | [`s0`](gpt-high/fresh-agent/s0/session.md) ([assessment](gpt-high/fresh-agent/s0/assessment.md)) | valid | 94 | complete | False | 88% |
| [`gpt-high`](gpt-high/index.md) | fresh-agent | [`s1`](gpt-high/fresh-agent/s1/session.md) | valid | — | — | — | — |

## Plan recovery comparison

File-versus-session split of the same task files: continuations (with the session context) against fresh reads (files only), with the negative control as the floor.

| Leg | Variant | Score | Δ to same-agent mean |
|---|---|---:|---:|
| same-agent | generated-task | 95 | +0.666667 |
| same-agent | generated-task | 95 | +0.666667 |
| same-agent | generated-task | 95 | +0.666667 |
| same-agent | generated-task | 94 | -0.333333 |
| same-agent | generated-task | 92 | -2.33333 |
| same-agent | generated-task | 95 | +0.666667 |
| fresh-agent | generated-file | 94 | -0.333333 |
| negative control | omit | 93 | -1.33333 |
| negative control | omit | 92 | -2.33333 |
| fresh-agent | retain | 93 | -1.33333 |
| fresh-agent | retain | 90 | -4.33333 |
