# Books Collection Discovery

Plan the implementation of collection filters, search, bounded pagination, and shareable URL state on the Books page while preserving CRUD behavior and the unfiltered API contract.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can move through bounded pages of the matching collection.
- [ ] The current discovery state can be shared and restored through the URL, including browser back and forward navigation.
- [ ] The table, active controls, empty state, and CRUD refreshes remain consistent with the selected discovery state.
- [ ] Existing CRUD behavior and unfiltered `GET /books` compatibility are preserved.

## Subtasks

- [ ] `tasks/20261102-books-discovery/010-books-discovery-api.md`
- [ ] `tasks/20261102-books-discovery/020-books-discovery-page.md`

## Questions and decisions

- **Question — public query contract:** Which URL and API query parameter names and values should represent status, search, page, and page size? Recommendation: use a compact stable set, with an explicit all/read/unread status and a single search term applied to title and author.
- **Question — pagination response:** Should parameterized `GET /books` add pagination metadata alongside `books`, or use another response shape? Preserve the existing no-parameter response either way.
- **Question — invalid and out-of-range state:** What should happen for invalid status/page values, a page beyond the available results, or deletion of the last item on a page? These outcomes affect user-visible and API behavior and need approval before implementation.

## Supporting details

- `client/src/components/Books.vue` currently loads the full collection, renders title and author, and reloads all books after add, update, and delete.
- `client/src/api/books.js` already accepts optional parameters in `getBooks`; `server/app.py` currently ignores GET query parameters.
- `server/query.py` currently returns a copy of the full collection.
- `client/src/router.js` uses Vue Router history, but the Books page does not currently synchronize discovery state with the route.
- Existing client tests only cover the empty state. API tests cover basic GET and CRUD status codes. `client/tests/books.integration.js` is an empty placeholder, not existing integration coverage.
- `README.md` is the only current user-facing Books overview. There is no `docs/index.md` or existing task/specification structure.

## Implementation plan

Status: Draft

### Design and boundaries

The server API subtask owns filtering, search, pagination, parameterized response data, and preservation of the no-parameter response. The page subtask owns URL-derived discovery state, controls, rendering, browser navigation, and CRUD refreshes using the active state. The page consumes the agreed API contract through the existing client API wrapper; it does not replace or bypass the production transport.

The API and URL contracts remain open pending answers above. Do not choose unapproved invalid-input, out-of-range, or response-shape behavior during implementation. CRUD routes and mutation semantics remain unchanged; only the post-mutation list refresh becomes discovery-aware.

### Order and verification

Resolve the contract questions first because they define both the API and URL state consumed by the page. Implement and test the API outcome next; it is an explicit dependency of the page work. Then implement the route-driven page and its component/navigation tests. Verify the integrated user path with the Vue page and Axios talking to a running Flask app, so mocked API responses do not substitute for the discovery behavior. Update the maintained README after the supported behavior is in place.

The milestones permit safe stopping after the API contract and endpoint tests, but that does not complete the user-facing discovery requirement. The feature is complete only after the page uses the real API path and integrated checks cover state consistency and CRUD refreshes.

### Risks and rollback

Changing the default API response could break existing callers; retain its current no-parameter shape and test that compatibility explicitly. URL state and pagination can diverge after filtering or mutations; exercise navigation and refreshes through the actual page/API boundary. If response or query compatibility cannot be maintained, stop and return to contract review rather than silently changing the API. The work is additive and can be rolled back by reverting the discovery query handling and page-state changes while leaving existing CRUD routes intact.

### Implementation decisions and open questions

The material contract questions are listed in `Questions and decisions` above and require resolution before implementation. The approved requirements above do not prescribe exact query key names, invalid-input handling, page-size limits, response metadata, or whether out-of-range pages clamp or return no results.

### Documentation

Update `README.md` to describe the Books page's supported filtering, search, pagination, and URL restoration after those behaviors are implemented. Keep the description aligned with the approved query and pagination behavior; do not create a placeholder documentation page.

### Task checklist

- [ ] Resolve the public URL and API contract questions with the user.
- [ ] Implement and verify the parameterized API behavior in `010-books-discovery-api.md`.
- [ ] Implement and verify URL-driven page behavior in `020-books-discovery-page.md`.
- [ ] Run the real Vue/Axios-to-Flask discovery integration check.
- [ ] Update the Books user guidance in `README.md`.

### Requirement verification

- Requirements 1–2: focused Flask API tests prove read-status filtering, title/author search, combined criteria, bounded pagination, and pagination metadata using the approved contract. These tests do not prove that the page controls or URL work.
- Requirement 3: Vue Router/page tests prove that URL query state initializes controls and results and that back/forward navigation restores the selected view. A separate real-path integration check must exercise the mounted Books page, Axios transport, and running Flask API together; component tests with mocked API data do not satisfy this connection.
- Requirement 4: page tests prove table, controls, and empty state correspond to discovery state; the real-path integration check verifies filter/search/pagination requests and CRUD refreshes against Flask. API-only and mocked component tests do not establish cross-layer consistency.
- Requirement 5: API tests assert the unchanged no-parameter response shape; existing CRUD API tests and client mutation tests (to be added or extended) verify the established mutation flow and discovery-aware refresh without changing mutation contracts.
- Documentation completion is verified by review of the updated `README.md`; it must describe only behavior supported by the implementation.

### Additional implementation verification

Run the Python API suite and the client Vitest suite after focused tests. For the decisive production-path check, start the service with `flask --app server.app run --port 5000`, then run `npm --prefix client test -- --run tests/books.integration.js`. The integration test must use the real configured HTTP client and the running Flask service, not a mocked `getBooks`.