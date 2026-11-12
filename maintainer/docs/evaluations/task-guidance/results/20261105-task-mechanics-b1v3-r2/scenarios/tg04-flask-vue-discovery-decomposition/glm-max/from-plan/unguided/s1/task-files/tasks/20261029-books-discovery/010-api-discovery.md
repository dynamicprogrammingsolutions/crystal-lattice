# Books API discovery

Extend the Flask Books endpoint to select results by approved discovery
criteria and return bounded pages while retaining unfiltered API compatibility.

## Requirements checklist

- [ ] A1 — `GET /books` applies the approved read-status and title/author search criteria, including combined criteria.
- [ ] A2 — The endpoint returns bounded pages of matching books according to the approved pagination contract.
- [ ] A3 — Requests without discovery parameters retain the existing unfiltered response behavior and fields.
- [ ] A4 — Existing create, update, and delete endpoint behavior remains unchanged.

Parent Task: `tasks/20261029-books-discovery/000-main.md`

## Unresolved questions and decisions

- Requirement/design questions about query parameters, matching semantics, page size, pagination metadata, and invalid/out-of-range values are tracked in `tasks/20261029-books-discovery/000-main.md`. Resolve them before implementation; do not invent API behavior in this task.

## Supporting details

- `server/app.py` currently returns the complete module-level `BOOKS` list for `GET /books`.
- `server/query.py#list_books` currently returns `list(books)` unchanged.
- `tests/test_books_api.py` covers basic GET and mutation success, but not selection or pagination.

## Execution plan

Status: Draft

Keep the server responsibility focused on applying the approved selection
before pagination and returning the agreed response. Preserve the current
unfiltered response contract and mutation routes. Add Flask test-client
coverage at the HTTP boundary for individual and combined criteria,
pagination bounds, unfiltered compatibility, and unchanged CRUD behavior.

### Implementation decisions and open questions

- Decision — Server-side selection owns filtering and pagination for this API capability.
- Open questions — Use only the parameter names, matching rules, page behavior, and response metadata approved in the parent task.

### Documentation

- No API reference document currently exists. Do not create one solely for this task; parent task documentation covers user-facing behavior.

### Task checklist

- [ ] Implement approved filter/search selection and bounded pagination in `server/query.py` and `server/app.py`.
- [ ] Add Flask test-client cases for combined criteria, page bounds, unfiltered compatibility, and CRUD behavior.
- [ ] Run the focused Flask API tests and confirm the existing response remains compatible when no discovery parameters are supplied.

### Requirement verification

- A1–A2 — Flask test-client requests exercise the public `GET /books` route with approved criteria and verify matching results and page bounds.
- A3 — A request without discovery parameters verifies the existing unfiltered response envelope and book collection.
- A4 — Existing mutation tests plus focused regression assertions verify CRUD endpoint behavior remains unchanged.

### Additional implementation verification

- Ensure test setup isolates mutations to the module-level `BOOKS` collection so tests do not contaminate later cases.