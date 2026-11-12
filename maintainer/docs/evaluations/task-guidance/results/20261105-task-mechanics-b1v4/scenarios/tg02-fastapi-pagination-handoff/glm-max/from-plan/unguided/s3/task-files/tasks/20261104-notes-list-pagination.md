# Optional pagination for `GET /notes/`

Add optional limit/offset pagination to the notes collection endpoint. Clients can request a bounded slice ordered by ascending note ID and receive the total note count in a response header. Requests without pagination retain the current full-list JSON array behavior.

## Requirements checklist

- [ ] R1 — `GET /notes/` accepts optional `limit` and `offset` query parameters.
- [ ] R2 — A paginated response contains a JSON array of notes in ascending ID order, skipping the first `offset` notes and returning at most `limit` notes; either parameter may be provided alone, an omitted `limit` means no row cap, and an omitted `offset` means 0.
- [ ] R3 — A paginated response includes the collection-wide total note count in a response header.
- [ ] R4 — Invalid pagination values use FastAPI's normal validation behavior.
- [ ] R5 — Requests without pagination retain the current full-list JSON array behavior, unchanged in status code, body shape, ordering, and headers.
- [ ] R6 — The other notes CRUD routes retain their current behavior.
- [ ] R7 — The README describes the supported pagination behavior in the same reviewed change as its implementation.

## Questions and decisions

- No unresolved requirement questions.
- Material decision pending approval before execution: the exact total-count header name. Recommendation: `X-Total-Count`. It is part of the public HTTP contract, so it needs explicit approval together with the plan (see the plan's implementation decisions).
- Decided in the approved planning conversation: the total-count header is emitted on paginated responses only; unpaginated responses keep their current behavior.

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

The change is additive and confined to the collection route and its CRUD support: two new optional query parameters and one new response header on paginated responses of `GET /notes/`. No path, method, status-code, or body-shape change is made for any request, no envelope is introduced, and no schema, dependency, or persisted-data change is required. The individual read, create, update, and delete routes stay untouched.

Route layer (`src/app/api/notes.py`): `read_all_notes()` gains `limit: int | None` and `offset: int | None` as FastAPI `Query` parameters constrained to non-negative integers (`ge=0`), plus a `Response` parameter. When both parameters are absent, the handler returns `await crud.get_all()` exactly as today — no ordering change, no header. When either is present, it fetches the slice and the collection-wide count through the new CRUD helpers, sets the total-count header, and returns the notes as a plain JSON array.

Data layer (`src/app/api/crud.py`): add `get_slice(offset, limit)` building `notes.select().order_by(notes.c.id.asc()).offset(offset)` with `.limit(limit)` applied only when `limit` is not `None`, and add `count()` returning the collection-wide `count(*)` as an integer. `get_all()` and all other CRUD functions are untouched, so the unpaginated path keeps SQLite's current row order and the rest of the API keeps its queries.

Verification uses the existing `TestClient` against the real app and SQLite database, crossing the public HTTP boundary with no mocks. Tests seed deterministic rows and delete them afterwards so total-count assertions stay stable against the persistent `notes.db`. Coverage: slice ordering and bounds for limit-only, offset-only, and both; header presence and value on paginated responses; header absence and full-list array on unpaginated responses; FastAPI's standard 422 responses for non-integer and negative values; and the existing regression tests for the other routes.

Order logic: add the data-access helpers first (purely additive), connect them to the route second, add tests third, and update the README in the same reviewed change so public guidance becomes true when the code lands. The whole change is one milestone; nothing is independently shippable between steps, and stopping mid-way leaves the API unchanged.

Risks and the way back: the blast radius is one route handler plus additive CRUD helpers. Rollback is a direct revert of the route change, the new helpers, the tests, and the README paragraph; no data migration exists. The header name is public contract and must be approved before implementation to avoid breaking early clients. Paginated responses guarantee ascending-ID order while unpaginated responses keep SQLite's natural order; this asymmetry is accepted because current unpaginated behavior must be preserved. The shared database file can make exact-count assertions flaky; seeding and teardown mitigate this.

### Implementation decisions and open questions

- **Open, needs approval:** the exact total-count header name. Recommendation: `X-Total-Count`. Naming is part of the public HTTP contract, so it is not resolved here.
- Decided: the header is emitted on paginated responses only; the unpaginated path calls `crud.get_all()` unchanged, with no new header and no added ordering.
- Decided: either parameter alone triggers pagination; an omitted `limit` means no row cap and an omitted `offset` means 0.
- Decided: responses stay JSON arrays; no envelope is introduced.
- Decided: validation relies on FastAPI's native parameter validation (`int` type, `ge=0`), producing the framework's standard 422 response; no upper bound is imposed on `limit` because none was requested.
- Decided: the total count is computed independently of the slice and always reflects the whole collection.

### Documentation

- Update the collection-route description in `README.md` for API consumers, in the same reviewed change as the implementation.
- Do not create a notes-query specification or placeholder documentation page; `docs/development/index.md` stays accurate as is.

### Task checklist

- [ ] Confirm the total-count header name (open decision; `X-Total-Count` recommended).
- [ ] Add ascending-ID slice and collection-wide count helpers to `src/app/api/crud.py`.
- [ ] Add optional validated `limit`/`offset` query parameters and the paginated total-count header to `GET /notes/`, keeping the no-pagination path on `crud.get_all()`.
- [ ] Add HTTP-level tests for pagination ordering and bounds, total count, header absence when unpaginated, invalid values, and default behavior, using seeded and cleaned-up deterministic data.
- [ ] Verify the other CRUD routes remain unchanged.
- [ ] Update `README.md`.
- [ ] Run the focused notes API tests and record evidence in implementation notes.

### Requirement verification

- R1–R4 — HTTP-level tests through the real app and database verify accepted pagination, ascending-ID slices, collection-wide total count, and FastAPI validation for invalid values. Deliberately not covered: deployment behind a real network server or concurrent writes during a request. The header assertion uses the header name approved at plan time.
- R5 — an HTTP-level request without pagination verifies the full-list array behavior and the absence of the new header.
- R6 — existing route tests plus inspection that the other route handlers are untouched provide regression evidence. Add focused route assertions if existing coverage does not establish their behavior.
- R7 — inspection of the README change verifies the public guidance is updated alongside implementation.

### Additional implementation verification

- Inspect the generated `/openapi.json` to verify the query parameters are discoverable with their validation constraints. This does not replace HTTP behavior tests.
- Run the notes test file twice without deleting `./notes.db` to confirm exact-count assertions survive a pre-populated database.
