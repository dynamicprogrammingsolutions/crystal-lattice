# Books collection discovery

Define and deliver practical discovery for the Books page: read-status filtering, title/author search, bounded pagination, and URL-backed state that remains consistent through navigation and CRUD. Preserve existing CRUD behavior and compatibility for unfiltered API requests.

## Requirements checklist

- [ ] Users can filter the collection by read status and search by title or author.
- [ ] Users can move through bounded pages of matching books.
- [ ] The current discovery view can be shared and restored through the URL, including browser back/forward navigation.
- [ ] The displayed books, active controls, empty state, URL, and CRUD refreshes remain consistent with the selected view.
- [ ] Existing CRUD behavior and the unfiltered `GET /books` API response remain compatible.

## Questions and decisions

- Requirement question: Which read-status choices and encoding should the interface/API support, including whether an “all” choice is represented by omitting the filter?
- Requirement question: What page size should be used, and should users be able to change it?
- Requirement question: What should happen when a restored URL requests a page beyond the filtered result count?
- Design decision: Agree URL query keys/default representation and API query/metadata contract before implementation. A recommended starting point is `read`, `search`, `page`, and `page_size`, with defaults omitted from the URL, but this is not approved behavior.

## Supporting details

- The current page fetches the entire collection on mount and after each mutation. It has no search, filters, pagination, URL synchronization, or nonempty table headers.
- `client/src/api/books.js` already accepts optional query parameters in `getBooks(params = {})`.
- `server/app.py` currently ignores GET query parameters and returns `{status, books}`. `server/query.py` currently returns a list copy without selection.
- Vue Router history is configured for `/books`; the page currently does not interact with the route.
- Existing evidence is limited to a basic component empty-state test and basic API status/mutation tests. `client/tests/books.integration.js` is an integration-test placeholder.
- No maintained discovery specification or task directory existed when this plan was prepared. The top-level README is the only current product-facing documentation; update it for supported discovery behavior rather than creating a placeholder documentation structure.

## Implementation plan

Status: Draft

### Design

Keep filtering, searching, and pagination in the Flask selection path so each request returns only the requested bounded view. Extend the existing query helper and `GET /books` route while preserving the response and behavior of requests that provide no discovery parameters. The client API wrapper already forwards a params object, so it can carry the agreed discovery contract without changing the CRUD endpoints.

Treat the route query as the shareable source of discovery state. The Books page derives its controls and fetch parameters from that state, updates it when users change controls or pages, and reacts to router history changes by fetching the restored view. Render the table, active controls, and empty state from the same fetched view. After a successful mutation, refetch that view using its current discovery criteria, applying only the agreed rule for a page made invalid by changed results.

Use focused API and component coverage for local behavior, plus a client/API integration check that traverses the production HTTP client, Flask route, and selection logic together. Preserve the realistic HTTP boundary in that check; mocked API tests alone do not establish end-to-end discovery consistency.

### Boundaries and order

The server query/API contract is an independently testable owned result and blocks connecting the client to a stable contract. Implement and verify it first. Then implement the URL-driven client and its integration evidence against the actual Flask endpoint. Keep user-facing documentation with the completed behavior rather than treating documentation or integration as separate delivery subtasks. If the client work stops before integration passes, do not mark the full discovery requirements complete.

### Risks and rollback

The principal compatibility risk is changing the response shape or semantics of the existing unfiltered endpoint; retain its existing `{status, books}` response and prove that path in API tests. The principal state risk is divergence between router query, controls, and fetched results; derive the view from router state and verify browser history and post-mutation refresh through the production connection. The plan can be rolled back by reverting the discovery additions to selection, route handling, and UI while retaining the existing API wrapper and CRUD behavior.

### Implementation decisions and open questions

Resolve the requirement questions above before locking the query contract and pagination behavior. Keep filter value normalization and search matching rules within the agreed contract. Do not invent behavior for unsupported or malformed values while these decisions remain open.

### Documentation

Update the top-level `README.md` to describe the implemented discovery controls, URL-restorable state, and existing API compatibility. Keep documentation changes with the client-facing discovery delivery; do not create a separate specification or documentation page unless implementation establishes a need for one.

### Task checklist

- [ ] Complete the server query and API contract in `tasks/20261104-books-discovery/010-server-discovery-api.md`.
- [ ] Complete URL-driven UI, production-path integration, and maintained documentation in `tasks/20261104-books-discovery/020-url-driven-books-page.md`.
- [ ] Resolve the open behavior questions before implementation makes those choices.

### Requirement verification

- Requirements 1, 2, and 5: API tests exercise read-status filtering, title/author search, bounded pages, boundary/empty results, and the unchanged unfiltered response through Flask’s public test client. These tests do not establish client URL behavior.
- Requirements 1–4: a client component test verifies controls, result rows, empty state, URL updates, router back/forward restoration, and CRUD refreshes against selected state. Mocked component tests do not establish that the server honors the client’s query.
- Requirements 1–5: a client integration test named `client/tests/books.integration.js`, run with `cd client && npm test -- tests/books.integration.js`, traverses the production Axios client, a running Flask `/books` endpoint, and server selection for discovery and a mutation refresh. It must launch or reliably connect to the test Flask app as part of the test setup; it must not replace the route or selection behavior with mocks. The test covers their connection, not deployment hosting or production-scale performance.
- Documentation requirement: inspect the maintained `README.md` after implementation to confirm it describes only behavior supported by the code and verified paths.

### Additional implementation verification

Run the focused server tests with `pytest tests/test_books_api.py` and the client suite with `cd client && npm test`. Routine suite success supplements the requirement-specific evidence above; it does not replace the real client/API integration check.

## Subtasks

- [ ] `tasks/20261104-books-discovery/010-server-discovery-api.md` — owns the server-side query behavior and unfiltered API compatibility in requirements 1, 2, and 5.
- [ ] `tasks/20261104-books-discovery/020-url-driven-books-page.md` — owns the complete user-facing outcomes in requirements 1–4 and maintained documentation; requirement 5 is shared with the server task and has its decisive client/API integration check here.