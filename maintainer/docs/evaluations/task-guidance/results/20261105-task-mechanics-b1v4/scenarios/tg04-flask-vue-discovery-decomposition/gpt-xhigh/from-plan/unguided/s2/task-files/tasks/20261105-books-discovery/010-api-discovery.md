# Books Discovery API

Add server-side filtering, search, and bounded pagination for Books while preserving the existing unfiltered list contract.

Parent Task: `tasks/20261105-books-discovery/000-main.md`

## Requirements checklist

- [ ] The Books list API supports the approved read-status filter, title/author search, and bounded page selection.
- [ ] `GET /books` without discovery query parameters preserves its existing response shape and unfiltered behavior.

## Questions and decisions

- The parent task's API and paging contract is unresolved: `tasks/20261105-books-discovery/000-main.md` asks for approved query keys, page size, page numbering, response metadata, and invalid/out-of-range behavior. Do not choose these public contract details independently.
- Read-status and search matching semantics are also open in the parent task; implement only the approved behavior.

## Supporting details

- `server/app.py` owns `GET /books` and currently returns `{"status": "success", "books": BOOKS}`.
- `server/query.py` currently contains only a pass-through list operation.
- `tests/test_books_api.py` covers basic list and CRUD status codes but does not verify filtering or pagination.

## Implementation plan

Status: Draft

### Design

Keep list selection in `server/query.py` and have the `/books` GET handler parse the approved discovery parameters and call it. Preserve a distinct no-query path so legacy callers still receive the current unfiltered response. For discovery requests, return the approved page of selected books with the agreed pagination information. Do not change POST, PUT, or DELETE behavior.

### Risks and recovery

The primary risk is accidental response-contract drift for callers that do not request discovery. Keep the legacy path explicit and add a regression assertion for its response shape and contents. The change is bounded to list selection and can be reverted without changing the mutation routes.

### Order logic

Wait for the parent API decisions before choosing parameter parsing, defaults, response metadata, or invalid-page handling. Then implement selection and focused route tests; this is the prerequisite for client work in `tasks/20261105-books-discovery/020-url-driven-books-page.md`.

### Implementation decisions and open questions

No API contract decisions are approved in this subtask. Resolve the referenced parent questions before implementation.

### Documentation

The client-owned user documentation will describe the user-facing behavior. Update API documentation only if an existing maintained API reference is discovered during execution; do not create a placeholder reference.

### Task checklist

- [ ] Apply the approved discovery query and response contract to server selection and routing.
- [ ] Add API tests for status filtering, title/author search, combined criteria, page boundaries, and the unchanged unfiltered response.

### Requirement verification

- Requirement 1: focused Flask route tests call `GET /books` with each approved discovery criterion and verify selected records and bounded page metadata at the HTTP boundary. They do not prove the Vue controls or URL behavior.
- Requirement 2: a no-query API regression test verifies the existing response shape and unfiltered contents. It does not cover discovery-request compatibility for clients beyond the approved contract.

### Additional implementation verification

Run the focused API test module and the existing mutation test to detect unintended CRUD route changes.