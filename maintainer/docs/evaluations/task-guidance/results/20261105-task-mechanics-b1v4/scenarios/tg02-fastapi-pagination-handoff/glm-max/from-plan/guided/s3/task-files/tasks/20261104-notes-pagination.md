# Add optional pagination to `GET /notes/`

Add optional limit/offset pagination to the notes collection endpoint so clients can request a bounded ascending-ID slice and receive the total note count in a response header, while requests without pagination keep the current full-list array behavior. This file records the approved planning only: the plan below is `Draft`, and execution is not yet authorized.

## Requirements checklist

- [ ] Paginated `GET /notes/` requests return a bounded slice of notes in ascending ID order and include the total note count in a response header.
- [ ] Requests without pagination continue returning the full list as a JSON array, unchanged.
- [ ] Invalid pagination values use normal FastAPI validation (the framework's standard 422 path), with no custom validation handling.
- [ ] The other notes routes (`GET /notes/{note_id}/`, `POST /notes/`, `PUT /notes/{note_id}/`, `DELETE /notes/{note_id}/`) remain unchanged.

## Questions and decisions

- The total-count header name is not specified. **Question:** Should it be `X-Total-Count`? This is a conventional choice, but it establishes a public HTTP contract. The first requirement deliberately says "a response header" until this is resolved; the contract, the tests, and the README text all depend on the answer.

## Supporting details

Verified facts from this workspace:

- `read_all_notes` (`src/app/api/notes.py`) returns `await crud.get_all()` directly, and `get_all` (`src/app/api/crud.py`) runs `notes.select()` with no ordering, limit, or offset — today's collection response is the raw full list.
- The `notes` table (`src/app/db.py`) is sqlite with an integer primary key `id`, accessed through `databases`. The database is file-backed at `./notes.db` and created at import time.
- Tests use `fastapi.testclient.TestClient` over the real app (fixture in `src/tests/conftest.py`), so route tests exercise the real HTTP route and real sqlite queries; status codes, body, and response headers are observable there.
- Existing coverage is thin: `test_read_all_notes` asserts only a 200 status and list type, and `test_crud_routes_exist` covers POST returning 201.
- The shared file-backed sqlite database is not reset between test runs, so exact-total assertions can be polluted by rows left from earlier runs. Pagination tests should create their own known rows and derive slice and total assertions from that dataset.
- pytest 9.1.1 is available in this environment but is not declared in `pyproject.toml` (which lists only `databases[sqlite]`, `fastapi`, `httpx`, `sqlalchemy`).
- This variant has no separate client package or CLI (tracked files are the service and its tests only), so the public HTTP contract is the single compatibility boundary.
- User-facing API documentation is the root `README.md`; its statement that the collection route "returns every note as a JSON array" becomes stale once pagination ships. No `docs/index.md` exists.

## Implementation plan

Status: Draft

Design: add optional `limit` and `offset` integer query parameters to `read_all_notes`, keeping the array response shape in both modes. When either parameter is provided the request is paginated: the CRUD layer returns the notes slice in ascending ID order plus a total count of all notes (independent of limit/offset), and the route attaches the total as the response header (name pending the open question) while returning the slice as the body. When neither parameter is provided, the route keeps the current unpaginated path untouched — same query, full array, no added header.

Boundary: changes stay within the collection endpoint (`src/app/api/notes.py`) and the collection query support it needs (`src/app/api/crud.py`); read-by-ID, create, update, and delete handlers and their CRUD functions are not modified. The response remains an array, not a pagination envelope.

Validation: use ordinary FastAPI query-parameter validation rather than custom handling, so invalid values produce the framework's standard 422 response. Do not invent additional bounds, defaults, or error behavior beyond normal framework validation; the concrete constraint set (for example a positive limit, a non-negative offset, no maximum) is a local, reversible choice made during implementation.

Risks and the way back: the blast radius is the collection endpoint plus two query helpers. The main risks are an accidental ordering or shape change to the unpaginated path and fragile exact-total assertions caused by the persistent test database (see supporting details); mitigations are an explicit no-pagination compatibility test and totals derived from rows each test creates. Rollback is a plain revert of the route, CRUD-query, and README changes — no persisted data or configuration is affected, and no contract besides the response header changes.

Order logic: resolve the header contract first, since it blocks the public contract, the tests, and the README. Then implement the CRUD slice/count support and the route parameters, then add route-level tests, then update the README so its claims match shipped behavior. The work can stop safely after implementation and its focused tests; the README update remains part of completion.

### Implementation decisions and open questions

- Implementation boundary: the collection endpoint and the query support it needs; other CRUD routes are out of scope.
- The response remains an array, not a pagination envelope; the header appears on paginated responses, and unpaginated responses are unchanged, including no added header.
- The response header name requires confirmation before implementation; it is the only requirement-level open question.

### Documentation

Update the root `README.md` in the same change to describe the supported pagination parameters, ascending-ID ordering, and the total-count header once its name is confirmed, noting that requests without pagination keep the full array. This is a local factual update to existing maintained documentation — the smallest structure that helps the reader; no new pages or directories. The OpenAPI schema updates automatically from the route signature and is checked in verification.

### Task checklist

- [ ] Confirm the total-count header name with the user (blocking for contract, tests, and README).
- [ ] Add ascending-ID slice and total-count support to the collection query in `src/app/api/crud.py`, leaving the no-pagination path unchanged.
- [ ] Add optional `limit`/`offset` query parameters and the response header to `read_all_notes` in `src/app/api/notes.py`.
- [ ] Extend `src/tests/test_notes.py`: no-pagination compatibility, paginated slice with ascending IDs and total header, invalid-value 422, and CRUD-routes-unchanged regression.
- [ ] Update the root `README.md` for the confirmed API behavior.
- [ ] Run the notes route tests and the full test suite, confirming clean collection and exit.

### Requirement verification

- Paginated slice and total: a route-level `GET /notes/` request with limit/offset, run against rows the test itself created, asserts ascending IDs, the requested slice boundaries, and a response header equal to the total note count. Boundary: the real route plus real sqlite through `databases`, via `TestClient` — no mocks. Not covered: concurrent writes, large datasets, or non-sqlite backends.
- Full-list compatibility: a route-level request without pagination parameters returns the full list as a JSON array with no added header. Not covered: byte-level identity of the response beyond status, body, and headers.
- Validation: route-level requests with invalid parameter values (non-integers, and out-of-range values per the implemented constraints) return FastAPI's standard validation response. Not covered: reshaping the framework's default error body (out of scope).
- CRUD isolation: the existing route tests still pass untouched, plus focused regression checks that the other routes respond as before. Not covered: exhaustive semantic equivalence for every payload.
- Documentation: the updated `README.md` states the shipped behavior for its intended reader (API users).

### Additional implementation verification

- Run the focused notes API tests, then the full test suite; count a run as successful only when the intended tests collect and exit cleanly. Confirm the generated OpenAPI schema exposes the two optional query parameters. No tests or implementation have been run for this plan.
