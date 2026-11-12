# 010 — API: bounded pagination, stable sorting, text filtering

Implement the approved notes-query contract at the HTTP boundary of the
FastAPI service and freeze it for the client and CLI consumers.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On: none — this is the first subtask; 020 and 030 depend on it.

## Requirements checklist

- [ ] A1. `GET /notes/` accepts optional query parameters exactly as decided
      in the parent's "Questions and decisions": `limit` (integer 1–100,
      applied only when provided), `offset` (integer ≥ 0, default 0), `sort`
      (allowlisted `id`/`title`/`description`, optional leading `-` for
      descending, default `id` ascending), `q` (case-insensitive substring
      over `title` and `description`).
- [ ] A2. Invalid or out-of-range parameter values are rejected with HTTP 422
      validation errors, never a 500 or an unvalidated database error.
- [ ] A3. Unparameterized `GET /notes/` is unchanged: HTTP 200, JSON array of
      all notes, existing note object shape (`id`, `title`, `description`).
- [ ] A4. Ordering is deterministic: the declared sort key, always followed by
      `id` ascending as tie-break, so repeated identical requests return
      identical orderings (ascending and descending).
- [ ] A5. The implemented contract matches the decided contract recorded in
      the parent file. Any needed deviation goes back to the user for
      approval before subtasks 020 or 030 proceed.
- [ ] A6. Root `README.md` documents the parameters in the same change as the
      code, and keeps the unparameterized behavior accurately described.

## Supporting details

- Current route: `src/app/api/notes.py:8-10` — `read_all_notes()` returns
  `crud.get_all()` (`src/app/api/crud.py:3-4`), a full `notes.select()`
  fetch. No parameters exist today anywhere in the service.
- Schema (`src/app/db.py`): `notes(id INTEGER primary key,
  title VARCHAR(50), description VARCHAR(50))`. No timestamp columns, so the
  sort allowlist contains exactly these three.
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

The route handler declares the four parameters with FastAPI `Query`
validation carrying the bounds from A1 (`ge`/`le` for `limit` and `offset`;
`sort` restricted to the allowlist plus optional `-` prefix). A new crud
function, e.g. `list_notes(limit, offset, sort, q)`, builds the select
statement: map the sort field name to a real column via a fixed dictionary
(never interpolated into SQL), append `id` ascending as final order key,
apply the case-insensitive filter over both text columns when `q` is
provided, and apply `.offset()`/`.limit()` only when pagination was actually
requested. The handler returns the fetched rows directly — the response stays
a JSON array of the same note objects, which is what preserves A3 by
construction.

Validation is entirely at the framework layer (A2), so no custom error
formatting is introduced. No schema, migration, or write-path change exists.

### Ordered steps

1. Implement `crud.list_notes(...)` and rewire the collection route to pass
   validated parameters through.
2. Extend `src/tests/test_notes.py`: page windowing with `limit`/`offset`
   (including offset past the end → empty array), `limit` bounds rejection
   (0, 101 → 422), negative `offset` → 422, disallowed `sort` value → 422,
   sort ascending and descending with duplicate sort keys proving the `id`
   tie-break (A4), `q` matching each field and both, `q` with no matches →
   empty array, a combined pagination + sort + filter request, and an
   unparameterized request pinning A3.
3. Update root `README.md` with the parameter table/summary (A6).
4. Run the service test suite; confirm clean collection and exit.

### Risks and the way back

- A default page size would silently change the unparameterized response —
  avoided by "applies only when provided" (see parent Q2) and pinned by the
  A3 test.
- Sort/filter built from unvalidated strings could crash the database layer —
  avoided by the allowlist mapping and framework validation (A2).
- Blast radius is one read path plus its tests and one README; rollback is
  reverting this subtask's commit. No data is created or migrated.

### Implementation decisions and open questions

- The contract values themselves are the parent's Q1–Q5; this subtask does
  not reopen them. If implementation reveals a contract problem, stop and
  return to the user (A5) rather than adjusting silently.
- Local choices (exact crud function signature, dictionary-based sort
  mapping, explicit lowercasing for `q`) are decided here and recorded when
  implemented.

### Documentation

- Root `README.md` only. No new docs pages; the service has no other
  maintained user documentation.

### Task checklist

- [ ] Implement `crud.list_notes(...)` and route parameter passing.
- [ ] Add the API tests enumerated in step 2; suite exits cleanly.
- [ ] Update root `README.md` (A6).
- [ ] Verify implemented contract == decided contract; record confirmation in
      Implementation notes (A5) so 020/030 may proceed.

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
