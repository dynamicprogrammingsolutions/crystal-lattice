# Notes list pagination (`limit`/`offset` + total-count header)

Add optional `limit`/`offset` pagination to `GET /notes/` so clients can request a bounded ascending-ID slice and receive the total note count in a response header. Requests without pagination keep the current full-list array behavior, invalid values use FastAPI's normal validation, and the other CRUD routes do not change. This file records requirements and the planned approach only; execution is not authorized.

## Requirements checklist

- [ ] R1 — `GET /notes/` accepts optional integer `limit` and `offset` query parameters. When neither is present, the route behaves exactly as today: the full note list returned as a JSON array.
- [ ] R2 — When pagination parameters are present, the response body is a JSON array containing the requested slice of notes ordered by ascending `id`: `offset` skips that many leading notes and `limit` caps the number returned (an omitted `limit` returns all notes from `offset` on).
- [ ] R3 — A paginated response carries the total number of notes in the collection in a response header, independent of the `limit`/`offset` values (header name per implementation decision below).
- [ ] R4 — Invalid `limit`/`offset` values (non-integers, negatives) produce FastAPI's normal validation response (422), with no custom error handling added.
- [ ] R5 — The other notes routes — read one (`GET /notes/{note_id}/`), create (`POST /notes/`), update (`PUT /notes/{note_id}/`), delete (`DELETE /notes/{note_id}/`) — keep their current behavior.
- [ ] R6 — The README documents the new optional pagination behavior in the same reviewed change as the code that makes it true (AGENTS.md documentation policy).

## Supporting details

- Current implementation: `read_all_notes()` in `src/app/api/notes.py` returns `await crud.get_all()` directly; `get_all()` in `src/app/api/crud.py` runs `notes.select()` with no ordering and no count query.
- Storage: SQLAlchemy Core table `notes` (`src/app/db.py`) with integer primary key `id`, accessed through `databases` against the SQLite file `notes.db`. `metadata.create_all` runs at import and nothing tears data down, so the database persists between test runs — pagination tests must seed deterministically (clear the table) for exact total-count assertions.
- Existing tests (`src/tests/test_notes.py`) cover only the unpaginated list shape and a 201 create, using the `TestClient` fixture in `src/tests/conftest.py`. The suite exercises the real ASGI app and database, which is the right boundary for this change.
- FastAPI query validation via `Query(default=None, ge=0)` yields the standard 422 response for non-integers and negatives with no custom code, matching R4.
- `pytest` is not declared in `pyproject.toml` (runtime dependencies only). Confirm it is available in the environment before relying on the suite; if it cannot run, report the tests as not run.
- No notes-query specification exists (`docs/development/index.md`). Per the smallest-structure documentation rule, this task creates none, and that statement remains true after the change.
- This fixture variant contains no separately maintained client package, so the public HTTP API is the only compatibility boundary affected.

## Implementation plan

Status: Draft

Route layer (`src/app/api/notes.py`): `read_all_notes` gains two optional query parameters declared with `Query(default=None, ge=0)`. If both are absent, the function returns `await crud.get_all()` exactly as today, so the current code path is untouched. If either parameter is present, it calls new CRUD helpers for the ordered slice and the total count, sets the total-count header on the injected `Response`, and returns the slice as the JSON array body. The body stays a plain array (no envelope) so existing clients parsing the array are unaffected; the header is additive.

Data layer (`src/app/api/crud.py`): add `get_slice(offset, limit)` building `notes.select().order_by(notes.c.id.asc()).offset(offset)`, plus `.limit(limit)` when a limit is present, and `count()` using `sqlalchemy.func.count()` over `notes` via `database.fetch_one`. `get_all()` is left untouched so the unpaginated response keeps its current behavior, including its current (unspecified) ordering.

Verification strategy: extend `src/tests/test_notes.py` with HTTP-level tests through the existing `TestClient` fixture, seeding deterministically (clear the notes table in setup) so total-count assertions are exact. The two existing tests remain as regression evidence for the unchanged paths.

Risks and the way back:

- Blast radius is one route function, two additive CRUD helpers, a README paragraph, and tests. No schema or persisted-data change; rollback is a straight code revert of the touched files.
- The `notes.db` file persists between test runs, so totals can drift; mitigated by deterministic seeding in the new tests.
- The response header becomes part of the public HTTP contract once shipped; renaming it later would break clients. The name is therefore an explicit decision below, approved with this plan rather than chosen incidentally.
- `pytest` may be unavailable since it is not declared in `pyproject.toml`; if so, report the suite as not run rather than silently skipping it.

Order logic: CRUD helpers land first as a pure addition with no callers, then the route change activates them, then tests, with the README edit in the same change so the public claim stays true in the reviewed commit. The work is small enough that no intermediate safe stopping point is needed beyond "helpers exist without affecting existing routes".

1. `src/app/api/crud.py` — add `get_slice(offset, limit)` and `count()`, importing what `func.count()` requires.
2. `src/app/api/notes.py` — add the two `Query` parameters and the paginated branch with the total-count header; leave the no-parameter path and all other route functions untouched.
3. `src/tests/test_notes.py` — add pagination, ordering, header, and 422 validation tests with deterministic seeding; keep the existing tests as-is.
4. `README.md` — update the collection-route paragraph to describe optional `limit`/`offset`, ascending-`id` ordering, and the total-count header.
5. Run the focused suite (`pytest src/tests`) and record results in `## Implementation notes`.

### Implementation decisions and open questions

- Header name: `X-Total-Count`, a common convention. Material because it becomes public contract; approve with this plan.
- Paginated mode triggers when either `limit` or `offset` is present; both absent means current behavior.
- The header appears only on paginated responses; unpaginated responses keep exactly the current shape (array, no added header).
- Validation: both parameters use `ge=0`. `limit=0` is valid and returns an empty array with the total header; an `offset` past the end of the collection also returns an empty array with the total header.
- The count is over the whole collection, not the requested slice (there is no filtering today).
- OpenAPI: the query parameters are auto-documented by FastAPI; the response header is not auto-declared. Accepted gap — the README is the documented source for the header. An `openapi_extra` declaration can be added if reviewers want OpenAPI parity.

No unresolved requirement questions; the items above are design decisions awaiting plan approval.

### Documentation

- `README.md`: the collection-route paragraph is updated with the paginated behavior in the same change as the code (R6). Audience: API consumers.
- No new specification or docs pages are created; the smallest structure that helps the reader is the README paragraph. `docs/development/index.md`'s statement that no notes-query specification exists stays true.

### Task checklist

- [ ] Add `get_slice(offset, limit)` and `count()` helpers to `src/app/api/crud.py`
- [ ] Add optional `limit`/`offset` query parameters and the total-count header to `read_all_notes` in `src/app/api/notes.py`
- [ ] Confirm the unpaginated path and the other four routes are unchanged
- [ ] Add pagination, ordering, header, and validation tests with deterministic seeding
- [ ] Update `README.md`
- [ ] Run `pytest src/tests` and record the evidence in `## Implementation notes`

### Requirement verification

- R1, R2, R3 — HTTP-level integration tests through the real ASGI app and SQLite database: a no-parameter request returns the full array as before; limit/offset requests return the ascending-`id` window; the header equals the seeded total on paginated responses, including empty-slice cases. Deliberately not covered: real network/server deployment and concurrent-write behavior.
- R4 — HTTP-level tests asserting 422 with FastAPI's validation response body for non-integer and negative values. Not covered: malformed query syntax beyond FastAPI's default handling.
- R5 — the existing tests (`test_read_all_notes`, `test_crud_routes_exist`) still pass and the diff shows no change to the other route functions. This is regression-by-untouched-code rather than per-route contract testing, accepted as the smallest evidence for an additive change.
- R6 — the README diff shows the new behavior documented in the same change; verified by inspection of the updated page.

### Additional implementation verification

- Fetch `/openapi.json` once after implementation to confirm `limit` and `offset` appear as optional integer query parameters with the `ge=0` constraint — a public-contract discoverability check distinct from the behavior tests.
