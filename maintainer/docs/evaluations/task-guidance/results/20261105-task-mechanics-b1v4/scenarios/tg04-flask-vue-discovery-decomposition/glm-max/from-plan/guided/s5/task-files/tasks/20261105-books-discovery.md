# Books Discovery

Add practical discovery controls to the Books page while preserving existing CRUD behavior and compatibility for unfiltered API requests.

## Requirements checklist

- [ ] Filter books by read status and search by title or author.
- [ ] Navigate bounded pages of results.
- [ ] Share and restore the current discovery state through the URL.
- [ ] Keep the table, active controls, empty state, browser navigation, and CRUD refreshes consistent with the selected view.
- [ ] Preserve existing CRUD behavior and unfiltered `GET /books` API compatibility.

## Questions and decisions

- **Q1 — API contract:** Approve optional `read`, `search`, `page`, and `page_size` query parameters, with pagination metadata on parameterized responses while preserving the current unfiltered response shape?
- **Q2 — Search and paging semantics:** Should search be a case-insensitive substring match, and what default and maximum page sizes should apply?

## Supporting details

- `client/src/components/Books.vue` currently loads and renders the whole collection. Each CRUD method reloads the unfiltered list.
- `client/src/api/books.js` already accepts optional parameters through `getBooks(params = {})`.
- `server/app.py` returns `{status, books}` from `GET /books`; create, update, and delete are handled by the existing routes.
- `server/query.py` currently returns a copy of its input list and has no filtering or pagination logic.
- `client/tests/Books.spec.js` only checks the empty state. `client/tests/books.integration.js` contains no production transport integration coverage. `tests/test_books_api.py` checks basic listing and mutations.
- The root `README.md` is the only existing project-level guide; the `docs/` tree contains developer guidance, not Books user documentation.

## Implementation plan

Status: Draft

### Approach

Treat the URL query as the durable source of the current discovery state. Initialize controls and the first request from that state; update the URL when filters or page change; and observe browser history navigation so restored URL state re-renders the controls and results. Use server-side selection so search and pagination apply to the full collection rather than only a page already loaded by the client.

Keep the unfiltered `GET /books` contract unchanged. The proposed parameterized contract uses optional read-status, search, page, and page-size values and returns pagination metadata alongside the existing status and books fields. Resolve the open contract and semantics questions before implementation. Preserve existing mutation endpoints and refresh the current selected view after each mutation. If a mutation leaves the current page outside the result range, reconcile the page and URL with the returned result bounds.

### Order and checkpoints

1. Resolve Q1 and Q2, then implement and test the server query contract. This establishes the selection and pagination semantics the page will consume while keeping the legacy request path protected.
2. Connect URL-derived state, controls, requests, results, and empty states in the Books page. Handle history navigation and current-view refreshes after CRUD; this depends on stable server semantics.
3. Verify the integrated page, real HTTP transport, and Flask route, then update the project guide with the behavior that is now supported.

The server-contract checkpoint can be reviewed independently before connecting the page. The final acceptance checkpoint must cross the real page-to-API path; mocked component tests and isolated route tests alone are not sufficient.

### Risks and recovery

- Rapid URL changes can allow stale responses to replace newer results. Keep requests and rendered state aligned with the current URL, and cover transitions in tests.
- CRUD can invalidate the current page. Reconcile against server-returned bounds so the visible results and shareable URL remain valid.
- Query parameters and pagination metadata extend the parameterized API contract. Preserve and test the bare request path; if the extension needs to be reverted, remove discovery behavior while retaining the existing CRUD routes and unfiltered response.

### Implementation decisions and open questions

No material API or search semantics are approved yet. Q1 and Q2 above remain open. The planned ownership is end-to-end across Flask selection, the client API helper, Vue page state, and URL navigation; do not split these into layer-only tasks.

### Documentation

Update the root `README.md` with supported Books discovery controls and URL behavior, since no existing user-facing Books guide is present. Keep documentation in the same change as the behavior it describes.

### Task checklist

- [ ] Resolve Q1 and Q2 before fixing the public query contract.
- [ ] Implement status filtering, title/author search, and bounded pagination in Flask.
- [ ] Add server tests for parameterized behavior and bare-request compatibility.
- [ ] Synchronize controls, API requests, results, URL state, and browser history.
- [ ] Preserve the selected view during CRUD refresh and reconcile invalid pages.
- [ ] Add component coverage for controls, results, and empty states.
- [ ] Add a real page-to-Flask transport integration test, including URL state and CRUD refresh.
- [ ] Document the supported behavior in the root `README.md`.

### Requirement verification

- **Filtering, search, and bounded pagination:** test server selection for read status, title and author matches, combined criteria, page boundaries, and no matches; test the rendered table and active controls against those results. These checks do not establish that the client transport and server work together.
- **Shareable/restorable URL and consistent page state:** exercise filter and page changes, direct URL restoration, and browser back/forward with the real Vue Router, asserting URL, controls, table, and empty state together.
- **CRUD refresh consistency:** through the real page-to-Flask path, mutate data while a non-default discovery state is active and assert the refreshed results and URL remain valid.
- **CRUD and unfiltered compatibility:** retain mutation coverage for create, update, and delete, and assert a bare `GET /books` keeps the existing response shape. These checks do not cover parameterized selection.

### Additional implementation verification

Run the production-path integration test with `cd client && npm test -- tests/books.integration.js`. The test must use the real page, Axios transport, and Flask route rather than mocking the API; start and clean up the Flask service as part of its harness. The component and Flask unit tests remain useful supporting evidence, not substitutes for this check.