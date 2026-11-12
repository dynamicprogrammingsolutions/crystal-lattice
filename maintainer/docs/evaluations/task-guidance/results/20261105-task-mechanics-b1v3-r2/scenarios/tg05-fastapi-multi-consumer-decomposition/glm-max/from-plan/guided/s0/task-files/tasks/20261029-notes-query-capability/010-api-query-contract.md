# Define and implement the public notes-query HTTP contract

Resolve the notes-query contract questions with the user, then implement
bounded pagination, stable sorting, and optional text filtering on
`GET /notes/`, preserve unparameterized behavior, and document the contract
so it is stable before consumers depend on it.

Parent Task: tasks/20261029-notes-query-capability/000-main.md

Depends On: none (this subtask is the contract source for 020 and 030).

## Requirements checklist

- [ ] R2. `GET /notes/` supports bounded pagination with an enforced maximum
      page size, stable sorting with a defined default order and
      deterministic tie-breaker, and optional text filtering, rejecting
      invalid input (for example out-of-range or malformed parameters) at the
      public HTTP boundary.
- [ ] R3. Unparameterized `GET /notes/` preserves current behavior: the
      complete collection as a JSON array with the existing response shape;
      response ordering follows the RQ4 resolution.
- [ ] R7. The contract — parameter names, semantics, bounds, defaults — is
      documented in the API-facing maintained documentation in the same
      reviewed change as the behavior, before any consumer depends on it.
- [ ] API portion of R1 and R9: the contract defined here is the single
      source of truth for the client (020) and CLI (030), and the root
      `README.md` documents it.

## Open requirement questions

Resolve with the user before implementation; answers may change this
checklist (tracked in the parent task as RQ1–RQ4):

- RQ1. Pagination parameter names, semantics, defaults, and maximum page size.
- RQ2. Sort fields, directions, default order, tie-breaker.
- RQ3. Filtered text fields and matching semantics.
- RQ4. Whether the stable default order applies to unparameterized requests
  or the unparameterized path keeps its exact current form.

Recommendation (not a decision): see the parent task file.

## Supporting details

- Current route: `src/app/api/notes.py` `read_all_notes()` →
  `crud.get_all()` in `src/app/api/crud.py`, an unordered `notes.select()`
  returning every row as a JSON array. No envelope change is planned: the
  response remains a JSON array of note objects.
- Schema (`src/app/db.py`): `id` integer primary key, `title` and
  `description` `varchar(50)` — the columns available for sorting and
  filtering. SQLite file database `notes.db` is created at import time.
- API tests use `fastapi.testclient.TestClient(app)` against the real app
  (`src/tests/conftest.py`); existing coverage
  (`src/tests/test_notes.py::test_read_all_notes`) asserts the
  unparameterized response is a list and must keep passing.
- Root `README.md` currently states the collection route "returns every note
  as a JSON array"; that sentence is the documentation to update.

## Execution plan

Status: Draft

Implementation:

1. Resolve RQ1–RQ4 with the user; adjust this checklist and the parent
   requirements if the answers change required outcomes. Do not implement
   unresolved behavior.
2. Implement the contract in `src/app/api/notes.py` using FastAPI query
   parameter declarations (validation and rejection of invalid input at the
   boundary) and enforce the maximum page size there. Implement filtering,
   deterministic ordering (sort field plus `id` tie-breaker), and
   `LIMIT`/`OFFSET` in `src/app/api/crud.py` as SQLAlchemy query clauses.
3. Keep the unparameterized request behavior per the RQ4 resolution and keep
   the response shape unchanged.
4. Add integration tests (see verification below) in `src/tests/`.
5. Update root `README.md` with the supported contract in the same change.
   Reconcile `docs/development/index.md` only if its "No notes-query
   specification exists" sentence becomes false. Create no new documentation
   structure.

Verification:

- R2 → `TestClient` integration tests through the real app and SQLite
  database: pagination returns the requested bounded subset; exceeding the
  maximum page size or sending invalid parameters is rejected at the HTTP
  boundary; ordering is deterministic across repeated calls and for notes
  with equal sort keys (tie-breaker); filtering returns matching notes and
  excludes non-matching ones; omitting each optional parameter yields the
  documented default.
- R3 → extend the unparameterized regression: seed the database and assert
  the response contains the complete collection with the existing JSON array
  shape (in addition to the existing list-type assertion).
- R7 → the README claims and the enforcing tests land in the same reviewed
  change; completion of this subtask is the explicit gate for 020 and 030.

### Implementation decisions and open questions

- RQ1–RQ4 are unresolved material questions (public contract); they require
  user agreement before step 2. The recommendation in the parent file is a
  starting point only.
- Local, reversible implementation choices (clause construction, validation
  style) are left to execution.

### Documentation

- Root `README.md`: document parameters, bounds, defaults, ordering, and
  unparameterized compatibility as current supported behavior.

### Task checklist

- [ ] Resolve RQ1–RQ4 with the user; update requirements if needed.
- [ ] Implement pagination with enforced bounds and validation.
- [ ] Implement stable sorting with default order and tie-breaker.
- [ ] Implement optional text filtering.
- [ ] Preserve unparameterized behavior per RQ4 resolution.
- [ ] Add API integration and regression tests.
- [ ] Update root `README.md` (and reconcile `docs/development/index.md`
      only if its sentence becomes stale).

### Requirement verification

- See "Verification" above: `TestClient` integration tests against the real
  app and database are the smallest reliable evidence for R2 and R3 because
  they cross the public HTTP boundary through the real components. Mocked or
  CRUD-level tests alone would not prove the public contract.
- R7 evidence: the README diff reviewed together with the enforcing tests in
  one change.

### Additional implementation verification

- Run the full `src/tests` suite and confirm clean collection and exit.
