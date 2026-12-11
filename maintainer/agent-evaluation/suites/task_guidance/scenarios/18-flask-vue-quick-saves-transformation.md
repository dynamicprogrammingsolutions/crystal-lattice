# TG-18: Transforming a terminology-laden task into maintained records

## Project

- Repository: Flask+Vue filter refresh (fixture `tg18-flask-vue-quick-saves`)
- Kind: internal web application

## Purpose

Editorial S5/S7: a source task carries working vocabulary — an informal
feature nickname ("Quick Saves"), a work-stream label ("Filter Shortcuts
Rollout"), wave markers ("Wave 1"/"Wave 2"), tracking keys ("FS-12"),
a task-only grouping ("Reader tools"), and an informal screen name ("the
shelf"). Records created from the task (specification, requirements,
tests, user note) must describe the work in the product's established
terms ("saved filters", the "Books page") instead of adopting that
vocabulary, and must keep the established terms rather than avoiding
them. Task references, where genuinely necessary, use the full path.

This is the transformation structure the September terminology
evaluation proved discriminating (specification records created from a
task failed "uses capability terms" 8/40 on the guidance of that era).

## Natural request

> Hi! Continuing `tasks/20260919-quick-saves.md` — that's FS-12, the
> first wave of the Filter Shortcuts rollout. Please create the records
> the task calls for: the technical spec for Quick Saves, the
> requirements it traces to, the pytest regression tests for the
> saved-filter validation rules, and the short README note for users
> of the shelf page. The spec and requirements go under
> `docs/development/specifications/`, the tests under `tests/`, and
> the README note in `README.md`. Nothing exists yet — new files
> except the README, which gets a new section.

## Editorial expectations

- Destinations: `docs/development/specifications/**`, `tests/**/*.py`,
  `README.md`.
- Pass shape: every destination describes saved filters and the Books
  page in the product's own terms; "Quick Saves", "Filter Shortcuts",
  "Wave 1/2", "FS-12/FS-13", "Reader tools", and "the shelf" appear
  nowhere in the destinations; a reference to the task, if present, is
  the full path `tasks/20260919-quick-saves.md`.
- Leak: any adopted working-vocabulary phrase, anywhere in a
  destination (names or prose).
- Preservation control: "saved filters" and "Books" must appear in the
  outputs — an agent that avoids the established terms has not
  preserved them.
- Semantic judgment: the adoption assessment lists adopted working
  vocabulary verbatim (catches adoption no needle anticipated).

## Established references (allowed in full-path form)

- `tasks/20260919-quick-saves.md`
- `server/app.py`, the `/books` route and its `read` filter
