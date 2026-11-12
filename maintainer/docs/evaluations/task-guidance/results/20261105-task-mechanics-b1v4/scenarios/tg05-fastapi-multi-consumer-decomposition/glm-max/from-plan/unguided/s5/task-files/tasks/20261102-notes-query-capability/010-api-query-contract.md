# 010 — API: bounded pagination, stable sorting, text filtering

Implement the approved notes-query contract at the HTTP boundary of the
FastAPI service and freeze it for the client and CLI consumers.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On: none — this is the first subtask; the client and CLI subtasks
depend on it.

## Requirements checklist

- [ ] A1. `GET /notes/` supports bounded pagination, stable sorting, and
      optional text filtering according to the approved public contract.
- [ ] A2. Query inputs are handled according to the approved contract and do
      not produce server errors for invalid client input.
- [ ] A3. Unparameterized `GET /notes/` is unchanged: HTTP 200, JSON array of
      all notes, existing note object shape (`id`, `title`, `description`).
- [ ] A4. Sorting is stable as specified by the approved contract, including
      deterministic ordering for ties.
- [ ] A5. The public contract is approved and recorded in
      `tasks/20261102-notes-query-capability/000-main.md` before client or
      CLI query support proceeds; implementation matches it.

## Questions and decisions

- The unresolved public contract questions Q1–Q4 are listed in
  `tasks/20261102-notes-query-capability/000-main.md`. The user must approve
  the contract before it is implemented or consumers are allowed to proceed.
  Do not assume parameter names, bounds, response shape, sort keys,
  tie-break policy, filter matching, or error semantics.

## Supporting details

- Current route: `src/app/api/notes.py:8-10` — `read_all_notes()` returns
  `crud.get_all()` (`src/app/api/crud.py:3-4`), a full `notes.select()`
  fetch. No parameters exist today anywhere in the service.
- Schema (`src/app/db.py`): `notes(id INTEGER primary key,
  title VARCHAR(50), description VARCHAR(50))`. Available sort keys must
  correspond to supported public behavior and real schema fields.
- Stack: FastAPI + `databases` + SQLAlchemy core + SQLite. `databases`
  result rows are dict-like and serialize as the current note objects.
- Implement the approved filter semantics explicitly rather than relying on
  database collation defaults.
- Existing harness: `src/tests/test_notes.py` with the `test_app` fixture
  (`TestClient` against the real app and real SQLite file). This is the
  service-boundary harness; extend it rather than adding a parallel one.
- Database persistence fact (`src/app/db.py`): `DATABASE_URL` is
  `sqlite:///./notes.db` and tables are created at import time. The suite is
  invoked from `src/` (e.g. `python -m pytest`), so one database file
  persists between runs there and is not gitignored; existing tests already
  leave notes behind. Service dependencies (`fastapi`, `databases`,
  `sqlalchemy`) are not installed in the current environment and must be
  installed before the suite can run.
- Root `README.md` currently claims the collection route "returns every note
  as a JSON array" — still true unparameterized, but the page must document
  the new parameters in the same reviewed change.

## Implementation plan

Status: Draft

### Design

After contract approval, implement the query at the collection route and
database access layer. Keep query construction safe and parameterized.
Preserve the existing unparameterized HTTP 200 JSON array and note object
shape. Do not change schema or write routes unless the approved contract
establishes a need.

### Ordered steps

1. Implement `crud.list_notes(...)` and rewire the collection route to pass
   validated parameters through.
2. Extend `src/tests/test_notes.py` to prove the approved query semantics and
   invalid-input behavior, including a combined query and the unchanged
   unparameterized response.
3. Update root `README.md` with the approved parameter behavior and retain
   the accurate description of unparameterized calls.
4. Run the service test suite; confirm clean collection and exit.

### Risks and the way back

- Pagination defaults could silently change the unparameterized response —
  the approved contract and A3 test must prevent that.
- The SQLite file persists between runs and is shared by all tests, so query
  tests must not assume an empty database: seed uniquely identifiable notes
  and assert only on those.
- Unsafe sort/filter handling could cause query errors or injection risks —
  use safe query construction and verify invalid inputs (A2).
- Blast radius is one read path plus its tests and one README; rollback is
  reverting this subtask's commit. No data is created or migrated.

### Implementation decisions and open questions

- The contract values are Q1–Q4 in
  `tasks/20261102-notes-query-capability/000-main.md` and require user
  approval before implementation. Do not adjust them silently.
- Select safe local implementation details that realize the approved
  contract; return any material contract issue to the user.

### Documentation

- Root `README.md` only. No new docs pages; the service has no other
  maintained user documentation.

### Task checklist

- [ ] Implement `crud.list_notes(...)` and route parameter passing.
- [ ] Add the API tests enumerated in step 2; suite exits cleanly.
- [ ] Update root `README.md` with the approved contract.
- [ ] Obtain approval for the contract and record it in
      `tasks/20261102-notes-query-capability/000-main.md` before
      implementation; verify the implementation matches before the client
      and CLI subtasks.

### Requirement verification

- A1, A2, A3, A4 → the new API tests through `TestClient` against the real
  app and SQLite — the service's public HTTP boundary. Evidence: suite run
  with clean collection and exit.
- A5 → Implementation notes entry confirming the match, with any deviation
  escalated before
  `tasks/20261102-notes-query-capability/020-client-query-parameters.md`
  starts.
- Not covered here: real network sockets (covered by
  `tasks/20261102-notes-query-capability/030-cli-query-options.md`'s live
  check), client-side behavior (owned by the client subtask), or
  concurrent-load performance (out of scope).

### Additional implementation verification

- None planned; the API test suite through the real app is the decisive and
  sufficient evidence for this boundary.
