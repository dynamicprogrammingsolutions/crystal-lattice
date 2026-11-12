# Optional pagination for `GET /notes/`

Add optional limit/offset pagination to the notes collection endpoint. Clients can request a bounded slice ordered by ascending note ID and receive the total note count in a response header. Requests without pagination retain the current full-list JSON array behavior.

## Requirements checklist

- [ ] R1 — `GET /notes/` accepts optional `limit` and `offset` query parameters.
- [ ] R2 — A paginated response contains a JSON array of notes in ascending ID order, restricted by the requested offset and optional limit.
- [ ] R3 — A paginated response includes the total note count in a response header.
- [ ] R4 — Invalid pagination values use FastAPI's normal validation behavior.
- [ ] R5 — Requests without pagination retain the current full-list JSON array behavior.
- [ ] R6 — The other notes CRUD routes retain their current behavior.
- [ ] R7 — The README describes the supported pagination behavior in the same reviewed change as its implementation.

## Supporting details

- `src/app/api/notes.py` currently implements `read_all_notes()` by returning `await crud.get_all()` directly.
- `src/app/api/crud.py` selects all rows without an explicit ordering or count query.
- `src/app/db.py` defines an integer primary key `id` on the SQLite-backed notes table.
- `src/tests/test_notes.py` currently checks the unpaginated array response and note creation status. `src/tests/conftest.py` uses FastAPI's `TestClient` against the real app.
- The database file persists between test runs. Tests asserting exact totals should seed deterministic data and avoid relying on existing rows.
- `README.md` currently states that the collection route returns every note as a JSON array.
- No notes-query specification exists; the development documentation index says so. No new specification page is needed for this focused change.
- This repository has no independently maintained client package; the HTTP API is the affected compatibility boundary.

## Implementation plan

Status: Draft

Keep the behavior change within the collection route and its CRUD support. Add optional query parameters at the FastAPI route boundary so malformed or disallowed values follow framework validation. When pagination is requested, retrieve notes ordered by ascending `id`, apply offset and optional limit, and obtain the collection-wide count independently of the slice. Return the selected notes as a JSON array and set the total-count response header. When pagination is absent, preserve the current full-list array path. Do not change the individual read, create, update, or delete routes.

Add HTTP-level tests through the existing `TestClient` and real SQLite-backed app. Seed deterministic rows so tests can verify slice boundaries, ordering, totals, validation, and the unpaginated regression behavior. Keep README documentation with the implementation so public guidance does not precede supported behavior.

Order: implement the data-access helpers, connect them to the collection route, verify the public HTTP behavior, then update the README in the same reviewed change. The other CRUD paths remain untouched throughout, making the change easy to stop or revert. Risks are concentrated in the collection response contract and database query semantics; rollback is a direct revert of the route, query helpers, tests, and README change. No schema or persisted-data migration is expected.

### Implementation decisions and open questions

- **Open API decision:** choose the exact total-count response header name before implementation. `X-Total-Count` is a possible convention, but has not been approved as the public contract.
- Use FastAPI parameter validation rather than custom parsing or error responses.
- Do not change the response body to an envelope; preserve array-shaped responses.
- Specify in implementation whether the total-count header is emitted only for paginated requests or also for unpaginated requests; the requirement guarantees it for paginated responses and preserves unpaginated body behavior.

### Documentation

- Update the collection-route description in `README.md` for API consumers, in the same reviewed change as the implementation.
- Do not create a notes-query specification or placeholder documentation page.

### Task checklist

- [ ] Decide the total-count response header name and whether it is also emitted for unpaginated requests.
- [ ] Add data-access support for ascending-ID pagination and collection-wide count.
- [ ] Add optional validated pagination parameters and response-header behavior to `GET /notes/`.
- [ ] Add HTTP-level tests for pagination, ordering, total count, invalid values, and default behavior using deterministic data.
- [ ] Verify the other CRUD routes remain unchanged.
- [ ] Update `README.md`.
- [ ] Run the focused notes API tests and record evidence in implementation notes.

### Requirement verification

- R1–R4 — HTTP-level tests through the real app and database verify accepted pagination, ascending-ID slices, collection-wide total count, and FastAPI validation for invalid values. Deliberately not covered: deployment behind a real network server or concurrent writes during a request.
- R5 — an HTTP-level request without pagination verifies the full-list array behavior remains in place.
- R6 — existing route tests plus inspection that the other route handlers are untouched provide regression evidence. Add focused route assertions if existing coverage does not establish their behavior.
- R7 — inspection of the README change verifies the public guidance is updated alongside implementation.

### Additional implementation verification

- Inspect the generated `/openapi.json` to verify the query parameters are discoverable with their validation constraints. This does not replace HTTP behavior tests.