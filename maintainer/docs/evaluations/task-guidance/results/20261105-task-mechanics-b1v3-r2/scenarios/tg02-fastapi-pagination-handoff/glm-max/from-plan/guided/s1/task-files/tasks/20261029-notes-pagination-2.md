# Notes List Pagination

Plan optional limit/offset pagination for `GET /notes/`, preserving the
unpaginated collection response and the behavior of other CRUD routes.

## Requirements checklist
- [ ] `GET /notes/` accepts optional limit and offset values and returns a
  bounded slice ordered by ascending note ID when pagination is requested.
- [ ] Paginated responses include a response header containing the total note
  count for the full collection.
- [ ] Requests without pagination retain the current full-list JSON array
  behavior.
- [ ] Invalid pagination values use normal FastAPI validation.
- [ ] Other CRUD routes remain unchanged.

## Unresolved questions
- What response-header name should expose the total count? Recommendation:
  `X-Total-Count`.
- What numeric bounds should apply to `limit` and `offset`? Recommendation:
  require a positive `limit` and non-negative `offset`, using FastAPI's
  standard validation response when a value is out of range.

## Supporting details
- `src/app/api/notes.py` currently implements the list route by returning
  `crud.get_all()` directly, with no query parameters or response header.
- `src/app/api/crud.py` currently fetches all notes with an un-ordered table
  select; the database is SQLAlchemy Core over SQLite in `src/app/db.py`.
- `src/tests/test_notes.py` has only a basic list-array assertion and a create
  route smoke test.
- The root `README.md` says the collection route currently returns every note
  as a JSON array. There is no `docs/index.md`.

## Execution plan
Status: Draft

Add optional `limit` and `offset` query parameters to the public collection
route. For paginated requests, retrieve notes in ascending ID order and expose
the total number of notes independently of the selected slice. Preserve the
existing unpaginated array behavior and avoid changing the other CRUD routes.
Keep query construction and count retrieval in the CRUD/data layer; test
through the HTTP route and real database adapter so coverage includes the
public contract and database behavior together.

1. Resolve the response-header name and numeric bounds before implementation.
2. Add CRUD/data-layer support for full collection count and ordered
   pagination.
3. Wire optional query parameters and the count response header into the
   collection route.
4. Add route-level integration coverage for pagination, unpaginated behavior,
   invalid values, and unchanged CRUD routes.
5. Update `README.md` with the verified collection-route behavior.

### Implementation decisions and open questions
- The public response-header name and numeric parameter bounds remain open;
  obtain approval before implementation because they define the public HTTP
  contract.
- The proposed header is `X-Total-Count`; proposed bounds are positive
  `limit` and non-negative `offset`.
- Preserve the JSON array response shape; do not introduce an envelope.
- Keep all other CRUD route behavior unchanged.

### Documentation
- Update the root `README.md` as user-facing API guidance in the same change
  that implements the behavior.
- Do not create a placeholder documentation page.

### Task checklist
- [ ] Confirm response-header name and numeric bounds.
- [ ] Implement data-layer count and pagination support.
- [ ] Wire pagination and count header into the route.
- [ ] Add public-route integration tests.
- [ ] Update README guidance.

### Requirement verification
- **Pagination and ordering:** exercise `GET /notes/` with limit/offset
  against the real database adapter and verify the bounded results are in
  ascending ID order.
- **Total count:** verify the response header reports the full collection
  count, not the number of items in the selected slice.
- **Unpaginated compatibility:** request the collection without pagination
  and verify it remains a full-list JSON array.
- **Validation:** request values outside the approved bounds and verify
  FastAPI returns its normal validation response.
- **Other CRUD routes:** retain or extend the public-route regression checks
  for create, read, update, and delete without changing their behavior.

### Additional implementation verification
- Run the focused notes test suite and confirm it collects and exits
  successfully.