# Add optional pagination to `GET /notes/`

Add optional limit/offset pagination to the notes collection endpoint while
preserving its existing unpaginated response behavior.

## Requirements checklist

- [ ] Paginated `GET /notes/` requests return a bounded slice of notes in
  ascending ID order and include the total note count in a response header.
- [ ] Requests without pagination continue returning the full list as a JSON
  array.
- [ ] Invalid pagination values use normal FastAPI validation.
- [ ] Other CRUD routes remain unchanged.

## Questions and decisions

- The count header's name is not specified. **Question:** Should it be
  `X-Total-Count`? That is a conventional choice, but it establishes a public
  HTTP contract and must be confirmed before implementation.

## Supporting details

- The collection route is `read_all_notes` in `src/app/api/notes.py` and
  currently returns `crud.get_all()` (`src/app/api/crud.py`) directly; the CRUD
  query has no ordering or pagination.
- The database is SQLite via `databases`/`sqlalchemy` (`src/app/db.py`) with an
  auto-incrementing integer `id` primary key, so ascending ID ordering is the
  natural deterministic order.
- Existing tests in `src/tests/test_notes.py` use FastAPI's `TestClient`
  (`src/tests/conftest.py`), providing a route-level boundary for request,
  response body, headers, and validation behavior.
- The root `README.md` is the available user-facing API documentation and
  currently states the collection route returns every note as a JSON array; no
  `docs/index.md` is present.
- The stack (`pyproject.toml`) includes `fastapi` and `httpx`; no pagination
  dependency exists or is needed.

## Implementation plan

Status: Draft

Add optional `limit` and `offset` query parameters to the collection route,
keeping the existing array response shape. For paginated requests, retrieve
notes in ascending ID order, apply the requested slice, and return the total
count in the agreed response header. Keep changes within the collection-route
path and its supporting query behavior so that read-by-ID, create, update, and
delete behavior remains untouched.

Use ordinary FastAPI parameter validation rather than custom validation
handling. The permitted values and defaults should follow the user-approved
parameter contract; do not invent additional bounds or error behavior beyond
normal framework validation.

The change is additive to the collection endpoint. Its main risk is an
accidental change to unpaginated ordering or CRUD behavior; focused route tests
should cover the full-list compatibility case and prove paginated ordering,
slicing, count, and validation through the HTTP route. If implementation causes
regressions, revert the collection route and supporting query changes without
affecting other CRUD paths.

Sequence the work by first resolving the count-header contract, then
implementing collection query behavior, adding route-level regression coverage,
and updating the README in the same change. Tests and documentation depend on
the agreed request/response contract. The work can stop safely after
implementation and focused route tests if broader checks are unavailable; the
docs update remains part of completion.

### Implementation decisions and open questions

- The proposed implementation boundary is the collection endpoint and the
  query support it needs; other CRUD routes are out of scope.
- The response remains an array, not a pagination envelope.
- The response header name requires confirmation before implementation.

### Documentation

Update the root `README.md` to describe the supported pagination parameters,
ordering, and total-count header once the header contract is confirmed. Keep
the documentation change with the behavior change; do not add a new
documentation structure for this focused API update.

### Task checklist

- [ ] Confirm the total-count header name and parameter contract.
- [ ] Implement optional collection pagination with ascending-ID ordering.
- [ ] Add route tests for compatibility, slicing, count header, and validation.
- [ ] Update the root README for the confirmed API behavior.

### Requirement verification

- Full-list compatibility: a route-level `GET /notes/` request without
  pagination returns a JSON array containing the full list.
- Pagination and total: route-level requests with limit/offset verify ascending
  IDs, the requested slice, and the total-count response header.
- Validation: route-level requests with invalid parameter values verify
  FastAPI's normal validation response.
- CRUD isolation: existing CRUD route coverage and focused regression checks
  verify other routes remain unchanged. These checks do not claim broader
  database or deployment behavior beyond the test application's actual route
  path.

### Additional implementation verification

- Run the focused notes API tests, then the project test suite if available. No
  tests or implementation have been run for this plan.
