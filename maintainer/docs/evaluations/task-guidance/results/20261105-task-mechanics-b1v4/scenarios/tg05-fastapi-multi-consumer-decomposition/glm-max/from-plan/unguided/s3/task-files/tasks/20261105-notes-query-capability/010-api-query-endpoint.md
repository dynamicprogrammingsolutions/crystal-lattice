# API: queryable notes collection endpoint

Implement the approved notes-query contract — bounded pagination, stable
sorting, optional text filtering — on `GET /notes/`, preserving the
unparameterized collection behavior, and update the root README in the same
change.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

## Requirements checklist

- [ ] `GET /notes/` accepts optional query parameters implementing the contract decisions recorded as approved in the parent task (pagination, sort, text filter), with no undocumented deviations.
- [ ] Pagination bounds are enforced server-side: a supplied `limit` must fall within the approved range and `offset` must be non-negative; violations are rejected (planned: 422 via request validation).
- [ ] Sorting accepts only the approved field allowlist and direction syntax, and ordering is deterministic — equal keys resolve through the approved explicit tie-break; violations are rejected.
- [ ] Text filtering composes with sorting and pagination: filter applied first, then ordering, then slicing.
- [ ] A request with no query parameters returns the current behavior: 200 with the full collection as a JSON array, unchanged in shape and content.
- [ ] Root `README.md` describes the new capability and continues to state the unparameterized array behavior, updated in the same change as the code.
- [ ] API-level automated evidence covers pagination slicing and bounds rejection, sort ascending/descending plus tie determinism, filtering on `title` and `description` including case-insensitivity, a combined query, invalid values, and the unchanged unparameterized response.

## Supporting details

- Route: `src/app/api/notes.py` `read_all_notes()` currently takes no
  arguments and returns `crud.get_all()`; router is mounted at prefix
  `/notes` by `src/app/main.py`.
- Data layer: `src/app/api/crud.py` `get_all()` is
  `database.fetch_all(notes.select())` — no ordering, no slicing, no
  filtering today.
- Schema (`src/app/db.py`): `notes(id, title, description)`; no timestamp
  columns, so the sortable-field allowlist can only be these three. Database
  is `sqlite:///./notes.db`, relative to the process working directory,
  created at import time and shared by all existing tests — new tests must
  seed controlled rows and clean up so pagination/sort assertions are
  deterministic.
- Harness: `src/tests/conftest.py` builds a FastAPI `TestClient` over the
  real app; lifespan connects/disconnects the database around each test
  client's context.
- Existing tests that must keep passing: `test_read_all_notes` (200 with a
  list) and `test_crud_routes_exist` (201 on create).
- FastAPI generates OpenAPI from the route signature, so query parameters
  appear in the served schema automatically; no generated-docs source needs
  changing.

## Implementation plan

Status: Draft

### Design

Add typed, optional query parameters to `read_all_notes` using
`fastapi.Query` validation, and extend `crud.get_all(limit=None,
offset=None, sort=None, q=None)` to compose the SQLAlchemy select:

- `q` (when present): case-insensitive substring predicate against
  `title` OR `description`, built with `lower()` comparison so behavior
  does not depend on sqlite's default `LIKE` case folding.
- `sort` (when present): parsed as `<field>` or `-<field>` against the
  approved allowlist, producing `order_by(field.asc() | field.desc(),
  notes.c.id.asc())` — the fixed `id` ascending term guarantees
  deterministic order for equal keys.
- `limit`/`offset` (when present): `.offset(...)` then `.limit(...)`; a
  `None` limit adds no `LIMIT` clause, which is what preserves the
  unparameterized "all rows" result.

When every parameter is absent the query is byte-identical to today's
`notes.select()`, making the compatibility requirement structural. Bounds
and allowlist enforcement live at the route layer via `Query` constraints
and an explicit sort-value check, so invalid input is rejected before the
data layer runs.

Test data strategy: each new test seeds a known set of rows through the API
and removes them afterward (shared file-backed DB), including duplicate
titles to exercise the tie-break.

Risks: user-driven `ORDER BY` (mitigated by the allowlist); `LIKE`
wildcard characters inside `q` (decide literal-vs-wildcard handling when
the filter semantics are approved, and pin it in tests); non-ASCII case
folding on sqlite (tests pin ASCII semantics and the README claim stays
within that scope); changing default ordering would break compatibility and
is explicitly avoided. Rollback is reverting this subtask's single additive
commit; the unparameterized path is only threaded with optional values.

### Implementation decisions and open questions

- Resolved locally: invalid values are rejected through FastAPI's standard
  validation response (422), consistent with the framework's convention.
- Resolved locally: the fixed `id`-ascending tie-break applies whenever
  `sort` is present, regardless of direction.
- Open (gated on parent contract approval): parameter names, numeric
  bounds, allowlist contents, direction syntax, filter field set and
  case/wildcard semantics, response shape. Nothing here is implemented
  before those are settled.

### Documentation

- Root `README.md`: extend the collection-route paragraph to describe the
  optional query parameters and state that a request without parameters
  still returns every note as a JSON array. Update in the same reviewed
  change as the code; no new pages or directories.

### Task checklist

- [ ] Confirm the parent contract decisions are approved and recorded; adjust this plan to the approved values.
- [ ] Add validated query parameters to `read_all_notes` in `src/app/api/notes.py`.
- [ ] Extend `crud.get_all` in `src/app/api/crud.py` to compose filter, allowlisted order with tie-break, and offset/limit.
- [ ] Add API tests in `src/tests/test_notes.py` covering: unparameterized regression; limit/offset slicing; limit/offset bounds rejection; sort asc/desc with duplicate-title tie determinism; invalid sort rejection; `q` matching title and description case-insensitively; combined filter + sort + pagination.
- [ ] Update root `README.md`.
- [ ] Run the `src/tests` suite and confirm existing tests still pass.

### Requirement verification

- Each checklist requirement is verified by the API tests in
  `src/tests/test_notes.py` executed through `TestClient` over the real
  app, the smallest reliable evidence at the public HTTP boundary: real
  routing, handler, crud, and sqlite storage, with no mocked layer between
  request and response.
- Bounds and allowlist rejection are verified by asserting the documented
  error status on invalid values through the same boundary.
- Deliberately not covered here: real-network socket transport and the
  CLI/client consumers — owned by `tasks/20261105-notes-query-capability/030-cli-query-options.md`'s
  end-to-end check; non-sqlite database engines.

### Additional implementation verification

- Optional manual smoke: run `uvicorn` locally, `curl` a paginated, sorted,
  filtered request, and confirm the response body and status — a cheap
  sanity pass over a real server process beyond the in-process test client.
