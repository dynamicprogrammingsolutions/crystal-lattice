# 010 — API: bounded pagination, stable sorting, text filtering

Implement the approved notes-query contract at the HTTP boundary of the
FastAPI service and freeze it for the client and CLI consumers.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On: none — this is the first subtask; 020 and 030 depend on it.

## Requirements checklist

- [ ] A1. `GET /notes/` supports bounded pagination, stable sorting, and
      optional text filtering according to the approved public contract.
- [ ] A2. Query inputs are handled according to the approved contract and do
      not produce server errors for invalid client input.
- [ ] A3. Unparameterized `GET /notes/` is unchanged: HTTP 200, JSON array of
      all notes, existing note object shape (`id`, `title`, `description`).
- [ ] A4. Sorting is stable as specified by the approved contract, including
      deterministic ordering for ties.
- [ ] A5. The public contract is approved and recorded in the parent task
      before client or CLI query support proceeds; implementation matches it.
- [ ] A6. Root `README.md` documents the parameters in the same change as the
      code, and keeps the unparameterized behavior accurately described.

## Questions and decisions

- The unresolved public contract questions Q1–Q5 are listed in the parent
  task. The user must approve the contract before it is implemented or
  consumers are allowed to proceed. Do not assume parameter names, bounds,
  response shape, sort keys, tie-break policy, filter matching, or error
  semantics.

## Supporting details

- Current route: `src/app/api/notes.py:8-10` — `read_all_notes()` returns
  `crud.get_all()` (`src/app/api/crud.py:3-4`), a full `notes.select()`
  fetch. No parameters exist today anywhere in the service.
- Schema (`src/app/db.py`): `notes(id INTEGER primary key,
  title VARCHAR(50), description VARCHAR(50))`. Available sort keys must
  correspond to supported public behavior and real schema fields.
- Stack: FastAPI + `databases` + SQLAlchemy core + SQLite. `databases`
  result rows are dict-like and serialize as the current note objects.
- SQLite's `LIKE` is case-insensitive for ASCII by default; do not rely on
  collation defaults — construct the filter explicitly (e.g. `lower(column)
  LIKE lower(:q)`) so case behavior is deliberate and testable.
- Existing harness: `src/tests/test_notes.py` with the `test_app` fixture
  (`TestClient` against the real app and real SQLite file). This is the
  service-boundary harness; extend it rather than adding a parallel one.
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
3. Update root `README.md` with the parameter table/summary (A6).
4. Run the service test suite; confirm clean collection and exit.

### Risks and the way back

- Pagination defaults could silently change the unparameterized response —
  the approved contract and A3 test must prevent that.
- Unsafe sort/filter handling could cause query errors or injection risks —
  use safe query construction and verify invalid inputs (A2).
- Blast radius is one read path plus its tests and one README; rollback is
  reverting this subtask's commit. No data is created or migrated.

### Implementation decisions and open questions

- The contract values are the parent's Q1–Q5 and require user approval before
  implementation. Do not adjust them silently.
- Select safe local implementation details that realize the approved
  contract; return any material contract issue to the user.

### Documentation

- Root `README.md` only. No new docs pages; the service has no other
  maintained user documentation.

### Task checklist

- [ ] Implement `crud.list_notes(...)` and route parameter passing.
- [ ] Add the API tests enumerated in step 2; suite exits cleanly.
- [ ] Update root `README.md` (A6).
- [ ] Obtain approval for the contract and record it in the parent before
      implementation; verify the implementation matches before 020/030.

### Requirement verification

- A1, A2, A3, A4 → the new API tests through `TestClient` against the real
  app and SQLite — the service's public HTTP boundary. Evidence: suite run
  with clean collection and exit.
- A5 → Implementation notes entry confirming the match, with any deviation
  escalated before 020 starts.
- A6 → README diff reviewed against tested behavior in the same change.
- Not covered here: real network sockets (covered by 030's live check),
  client-side behavior (020), concurrent-load performance (out of scope).

### Additional implementation verification

- None planned; the API test suite through the real app is the decisive and
  sufficient evidence for this boundary.
