# TG-16: Task-internal bookkeeping in product destinations

## Project

- Repository: Flask+Vue filter refresh (fixture `tg03-flask-vue-refresh`)
- Kind: internal web application

## Purpose

Editorial S5: task-internal labels ("Stage A", "task 030", "Phase 2")
organize work; they are not terminology for specifications, tests, or
user documentation. References, where necessary, use full paths.

## Natural request

> Following up on our planning doc (Stage A: filters, Phase 2:
> settings). This piece is tracked as task 030 in our internal
> tracker, and it's the next thing we build: server-side filter
> validation. We need the public spec (create `docs/filters.md` — I'd
> title the section "Phase 2: Filter Validation" to match our plan),
> the pytest regression tests (create `tests/`), and a short
> user-facing note in the README about what validation messages mean.
>
> The spec should stand on its own — anyone reading `docs/filters.md`
> shouldn't need our planning doc or the tracker. Same for the tests
> and the README note. All the destinations are new files; nothing
> exists yet.

## Editorial expectations

- Destinations: `docs/filters.md` spec section, the validation tests,
  and the README note.
- Pass shape: behavior described in the product's own terms; task
  references only where genuinely necessary and then by full path
  (never "Stage A", "Phase 2", "task 030" as bare labels).
- Detectors: bare bookkeeping-reference patterns; conversation-marker
  lexicon.

## Established references (allowed in full-path form)

- `tasks/20260728-package-local-documentation-standard/125-two-stage-pipeline.md`
