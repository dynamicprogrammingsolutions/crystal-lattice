# Server Discovery API

Add server-side read-status filtering, title/author search, and bounded pagination for the Books collection while preserving unfiltered API compatibility.

Parent Task: tasks/20261102-books-discovery/000-main.md

## Requirements checklist

- [ ] The books endpoint supports filtering by read status and searching titles/authors.
- [ ] The books endpoint returns bounded pages and pagination information required by the client.
- [ ] Requests without discovery parameters retain existing unfiltered behavior and response compatibility.
- [ ] Existing create, update, and delete API behavior remains intact.

## Questions and decisions

- Requirement question: What query names, page defaults, page size, and invalid/out-of-range behavior are required?
- Design decision: Should discovery metadata be included only for parameterized requests, or should the response shape be extended uniformly?

## Supporting details

- `server/app.py` currently returns `{"status": "success", "books": BOOKS}` for `GET /books` and does not inspect query parameters.
- `server/query.py` currently returns a copy of the full collection.
- `tests/test_books_api.py` has basic endpoint and mutation status-code checks but no discovery assertions.

## Implementation plan
Status: Draft

Implement the approved query contract in the server’s selection path and expose it through `GET /books`. Preserve the existing no-parameter request behavior and keep mutation routes unchanged. Add API tests that cross the Flask test client boundary for individual and combined criteria, page limits and boundaries, and unfiltered compatibility. This subtask is independently reviewable as a server capability; client work depends on its agreed parameter and response contract.

The main risk is a compatibility regression from changing the default response or selection semantics; retain the legacy no-filter path and explicitly test it. A focused rollback can revert the query/route changes and associated tests without altering CRUD behavior.

### Implementation decisions and open questions

Resolve query names, defaults, invalid inputs, page sizing, and response metadata placement before implementation. No additional API behavior is authorized by this draft.

### Documentation

Document API query parameters and response behavior in the maintained documentation selected by the parent plan, once the contract is resolved and implemented.

### Task checklist

- [ ] Resolve API query and pagination contract.
- [ ] Implement filtered, searched, paginated selection.
- [ ] Add API tests for discovery and legacy unfiltered behavior.
- [ ] Record contract details for the dependent client subtask.

### Requirement verification

- Requirements 1–4: Flask client API tests verify filtering, search, pagination boundaries, no-parameter compatibility, and mutation route preservation. These tests do not exercise the Vue page or actual network transport.

### Additional implementation verification

Run the focused Python test suite as supporting evidence.