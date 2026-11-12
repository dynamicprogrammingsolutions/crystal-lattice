# HTTP API: notes collection query contract and endpoint

Owns the public HTTP half of the notes-query capability: finalize the query contract (bounded pagination, stable sorting, optional text filtering), implement it on `GET /notes/`, prove it at the service boundary, and land the user-facing contract documentation in the same change. Completing this subtask is what makes the contract stable for the client and CLI subtasks.

Parent Task: tasks/20261029-notes-query-capability/000-main.md

Depends On: none (first subtask; 020 and 030 depend on this one).

## Requirements checklist

- [ ] A1. `GET /notes/` accepts query parameters for bounded pagination, stable sorting, and optional text filtering exactly as recorded under Implementation Notes after the contract decision is approved (names, defaults, bounds, errors, sort keys, tie-break, match semantics, and interaction with the unparameterized legacy behavior).
- [ ] A2. Pagination is bounded: out-of-range or invalid values are rejected with a documented error status; ordering is deterministic (documented tie-break) so repeated identical queries return identical order.
- [ ] A3. An unparameterized `GET /notes/` behaves exactly as before this change: 200, full collection, JSON array, same item shape.
- [ ] A4. Root `README.md` documents the new collection-query contract in the same change as the endpoint, and `docs/development/index.md` is refreshed in the same change so its "No notes-query specification exists" note stays accurate (pointer to the documented contract, or removal if it would be misleading).
- [ ] A5. Service tests prove A1–A3 through `TestClient(app)` against the real app and SQLite schema.

## Supporting details

- `src/app/api/notes.py` `read_all_notes()` currently returns `crud.get_all()` (`src/app/api/crud.py`: `database.fetch_all(notes.select())`). Query building belongs in `crud.py` so ordering/filtering/paging execute in SQLite (`order_by`/`where`/`limit`/`offset` on the SQLAlchemy select).
- Note fields: `id` (int primary key), `title`, and `description`; SQLite text columns are `String(50)` in `src/app/db.py`. The Pydantic request fields are unconstrained `str` values in `src/app/api/models.py`.
- Existing service tests (`src/tests/test_notes.py`) only assert a list response and a 201 create; run with `TestClient(app)` from `src/tests/conftest.py`. Suite needs `PYTHONPATH=src` (no pytest config in repo). Importing `app.db` creates `notes.db` in the cwd.
- `docs/development/index.md` records that no notes-query specification exists; per documentation guidance the smallest structure is used — the contract lives in root `README.md`, not a new spec page.

## Execution plan

Status: Draft

First resolve and record the approved contract decisions in this file's `Implementation Notes`; specifically, decide how bounded pagination coexists with the required unparameterized full-collection response. Do not assume a finite default limit applies to requests with no query parameters. Then implement the approved contract with FastAPI query declarations and a database-side query path for filtering, sorting, and pagination. Tests seed data through the existing API routes (real schema), then cover: the unparameterized regression (A3), approved defaults, pagination windows and bounds, invalid-input responses, stable ordering (including the approved tie-break), approved text matching and no-match behavior, and a combined query. Update root `README.md` in the same change set.

### Implementation decisions and open questions

- Contract specifics are not yet approved. The parent plan records the necessary open decision: any default behavior must preserve the unparameterized full collection. Record the final names, defaults, bounds, validation responses, sorting, tie-break, and match semantics here before implementation or consumer work.

### Documentation

- Root `README.md`: replace the "returns every note as a JSON array" claim with the parameterized collection description (defaults, bounds, approved sort modes and tie-break, text-match semantics, error status) in the same change as the code.
- `docs/development/index.md`: refresh the "No notes-query specification exists" note in the same change so maintained documentation does not contradict the newly documented contract (repository documentation policy: affected maintained docs are updated when behavior changes).

### Task checklist

- [ ] Record approved contract decisions in this file
- [ ] Implement query parameters + `crud` query builder
- [ ] Add service tests for A1–A3
- [ ] Update root `README.md` and `docs/development/index.md` in the same change
- [ ] Run the service suite (`PYTHONPATH=src python -m pytest src/tests`) and confirm clean pass

### Requirement verification

- A1/A2 → new service tests through `TestClient(app)` over the real SQLite schema: pagination windows and bounds, approved invalid-input responses, every approved sort mode, deterministic tie-break with duplicate primary-sort values, approved text-match semantics, and combinations. This is the service-boundary decisive check; the production path is re-traversed by 030.
- A3 → service test asserting unparameterized response is unchanged (200, full array, same items), plus the existing `test_read_all_notes` still passing as regression evidence.
- A4 → README diff present in the same change set; wording checked against implemented behavior.
- A5 → evidence is the suite run itself (collects and exits cleanly).

### Additional implementation verification

- Confirm `GET /notes/{id}/` and other CRUD routes are untouched (existing tests plus a spot check), since the router is shared.
