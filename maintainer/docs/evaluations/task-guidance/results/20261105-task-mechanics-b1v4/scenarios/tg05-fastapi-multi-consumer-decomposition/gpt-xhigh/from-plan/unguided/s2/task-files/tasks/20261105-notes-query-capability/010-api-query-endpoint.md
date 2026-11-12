# API: queryable notes collection endpoint

Implement bounded pagination, stable sorting, and optional text filtering on
the public notes collection endpoint according to the contract approved in
the parent task. Preserve the current unparameterized response and update the
root README.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

## Requirements checklist

- [ ] `GET /notes/` implements the parent-approved pagination, sorting, and
  text-filter contract.
- [ ] Sorting is deterministic and query inputs are validated or safely
  constrained according to the approved contract.
- [ ] A request with no query options continues to return the full collection
  as a JSON array with current behavior.
- [ ] Root `README.md` documents the supported query capability and unchanged
  unparameterized behavior.
- [ ] API tests cover each approved behavior, invalid inputs, combinations,
  and the no-option regression through the public HTTP route.

## Supporting details

- `src/app/api/notes.py` defines the collection route;
  `src/app/api/crud.py` currently retrieves all rows from SQLite.
- `src/app/db.py` defines `notes(id, title, description)` and uses a
  file-backed SQLite database relative to the process working directory.
- `src/tests/test_notes.py` exercises the real FastAPI app through
  `TestClient`; test data must be controlled so assertions remain isolated.
- FastAPI's OpenAPI schema is generated from route declarations.

## Implementation plan

Status: Draft

### Design

The route accepts only the query parameters and semantics approved in the
parent task, validates them at the public HTTP boundary, and passes the
validated query to the data layer. The data layer composes filtering,
deterministic ordering, and pagination so each applies consistently, while
the absent-parameter path preserves today's all-notes result. Do not select
parameter names, response shape, field allowlists, or filter semantics until
the parent contract decisions are recorded.

### Order logic

This is the first implementation boundary because the client and CLI depend
on its stable contract. First confirm and record the approved contract, then
implement route/data behavior, test the public HTTP boundary, and update the
root README. The API tests must pass before the client begins relying on the
contract.

### Risks and the way back

- An unapproved response or query change can break downstream consumers;
  contract approval is a hard gate.
- Nondeterministic ordering can make page boundaries inconsistent; tests
  must prove the approved tie-break behavior.
- Shared file-backed SQLite can contaminate tests; seed and clean up controlled
  rows or use an appropriately isolated test database.
- The endpoint change is additive; reverting this boundary restores current
  collection behavior without requiring a data migration.

### Implementation decisions and open questions

- Parameter names, bounds/defaults, invalid-value behavior, sort syntax and
  tie-break, filter semantics, and parameterized response shape are open in
  the parent task and must be approved before implementation.
- The implementation must not silently introduce semantics beyond that
  approved contract.

### Documentation

- Update the root `README.md` in the same change as the API behavior.
- Keep the existing documentation structure; do not create a new page.

### Task checklist

- [ ] Confirm and record approved parent contract decisions.
- [ ] Implement validated route and data-layer query behavior.
- [ ] Add API tests for pagination, stable sorting, filtering, combinations,
  invalid values, and unparameterized compatibility.
- [ ] Update the root README.
- [ ] Run the API test suite and record the result.

### Requirement verification

- Exercise the public route through `TestClient` against the real app and
  database layer, proving each approved query condition and the unchanged
  no-option response. Deliberately not covered: real network transport or
  client/CLI integration, which belongs to `030`.
