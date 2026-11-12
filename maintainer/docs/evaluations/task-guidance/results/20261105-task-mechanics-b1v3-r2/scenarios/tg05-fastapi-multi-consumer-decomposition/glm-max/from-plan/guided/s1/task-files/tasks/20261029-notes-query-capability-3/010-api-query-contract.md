# API notes-query contract and implementation

Implement the approved public query contract — bounded pagination, stable
sorting, and optional text filtering — on `GET /notes/`, preserving the
unparameterized collection behavior, with route-level evidence and service
documentation in the same change.

Parent Task: tasks/20261029-notes-query-capability-3/000-main.md

Depends On: resolution of the parent's requirement questions (approval gate);
no other subtask.

## Requirements checklist

- [ ] `GET /notes/` supports the approved query capability with the agreed
      parameter names, semantics, defaults, bounds, and invalid-value
      behavior, applied SQL-side (route → `crud` → database), not by
      in-memory post-processing.
- [ ] Pagination is bounded: a default page size applies and the enforced
      maximum cannot be exceeded.
- [ ] Sorting is stable: supported fields and directions, a defined default
      order, and a deterministic tie-breaker.
- [ ] Text filtering is optional and matches only the agreed fields and
      semantics.
- [ ] `GET /notes/` without query parameters preserves the current
      unparameterized behavior: every note as a JSON array (ordering per the
      question-5 resolution).
- [ ] The approved contract is documented in the root `README.md` in the same
      reviewed change as the behavior.
- [ ] Route-level tests through the real app and database prove the capability
      and compatibility, and existing regressions keep passing.

## Supporting details

- Current route: `src/app/api/notes.py` `read_all_notes()` →
  `src/app/api/crud.py` `get_all()` → `database.fetch_all(notes.select())`
  (unordered full-table select). Query construction already uses `sqlalchemy`
  expressions, so filter/order/limit/offset compose on the existing select.
- Schema (`src/app/db.py`): `id` integer primary key, `title` varchar(50),
  `description` varchar(50); SQLite file DB created at import time.
- Evidence boundary: `src/tests/conftest.py` provides `TestClient(app)` —
  real route, real `databases`/SQLite. Seed notes via the public API within
  the tests; no transport mocks.
- Existing tests that must keep passing: `test_read_all_notes`,
  `test_crud_routes_exist`.
- This subtask owns the contract; `020` and `030` mirror it and must not
  redefine it. Record the approved answers to the parent's requirement
  questions here before coding.

## Tasks

- [ ] Record the approved contract (requirement-question answers) under
      `## Implementation Notes` in this file.
- [ ] Implement query handling in route + `crud` (SQL-side filter, ORDER BY
      with tie-breaker, LIMIT/OFFSET within the enforced maximum, validation
      per the approved contract).
- [ ] Add route-level tests: default pagination; maximum bound enforcement;
      stable order and tie-breaker determinism; filter matches/exclusions;
      combined parameters; bare-request compatibility.
- [ ] Update the root `README.md` service description in the same change.
- [ ] Run `src/tests`; record results and mark requirements complete only
      with passing evidence.
