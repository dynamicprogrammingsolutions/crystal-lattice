# Server-side Books Discovery

Implement the approved filtering, search, and bounded pagination contract for `GET /books`, preserving the unfiltered response and existing CRUD behavior.

Parent Task: `tasks/20261105-books-discovery/000-main.md`

## Requirements checklist

- [ ] The Books list API supports the approved read-status filter, title/author search, and bounded page selection.
- [ ] `GET /books` without discovery parameters preserves its existing response shape and unfiltered behavior.
- [ ] Existing POST, PUT, and DELETE behavior remains unchanged.

## Questions and decisions

- The query names, status values, matching semantics, pagination metadata, defaults, and invalid/out-of-range behavior remain open in `tasks/20261105-books-discovery/000-main.md`. Do not choose these public contract details independently.

## Supporting details

- `server/app.py` owns `GET /books` and currently returns `{"status": "success", "books": BOOKS}`.
- `server/query.py` currently contains only a pass-through list operation.
- `tests/test_books_api.py` covers basic list and CRUD status codes but not filtering or pagination.
- The Flask test client exercises the real route and selection code.

## Implementation plan

Status: Draft

Keep selection logic in `server/query.py` and have the `/books` GET handler parse the approved discovery parameters and shape the response. Preserve a distinct no-parameter path so existing callers continue to receive the current unfiltered response. For discovery requests, return the approved page and pagination information. Do not change POST, PUT, or DELETE behavior.

First resolve the parent contract, then implement selection and route handling, adding API regression coverage alongside the behavior. This is a prerequisite for client implementation because the client needs a stable request/response contract. The change is bounded to list selection and can be reverted without changing mutation routes.

### Implementation decisions and open questions

No public API contract or boundary behavior is approved in this subtask. Resolve the parent questions before implementation. Keep local selection logic framework-free where practical.

### Documentation

The client-owned user documentation will describe supported discovery behavior. Update API documentation only if an existing maintained reference is found during execution; do not create a placeholder reference.

### Task checklist

- [ ] Resolve the parent discovery contract and boundary behavior.
- [ ] Implement approved filtering, search, pagination, and response metadata.
- [ ] Add Flask route tests for individual and combined criteria, page boundaries, and unfiltered compatibility.
- [ ] Retain regression coverage for existing mutation behavior.

### Requirement verification

- Discovery selection: Flask test-client requests exercise each approved criterion and combinations, asserting selected records and pagination metadata at the HTTP boundary. They do not prove Vue controls or URL synchronization.
- Unfiltered compatibility and CRUD: no-parameter requests assert the existing response shape and full list; existing mutation tests verify route behavior remains intact.

### Additional implementation verification

Run the focused API tests and existing mutation tests.