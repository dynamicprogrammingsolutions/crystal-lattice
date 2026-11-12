# Books Collection Discovery

Plan a Books page that supports discovery through read-status filtering, title/author search, bounded pagination, and shareable URL state while preserving CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can move through bounded pages of results.
- [ ] The current discovery state can be shared and restored through the URL.
- [ ] The table, active controls, empty state, browser navigation, and CRUD refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior and unfiltered API compatibility are preserved.

## Questions and decisions

- **Requirement questions:** None identified.
- **Design decision — query contract:** Recommended optional `read`, `search`, `page`, and `page_size` query parameters. Confirm this public parameter contract before implementation.
- **Design decision — filtered response:** Recommended pagination metadata alongside `books` for parameterized requests, while retaining the current response shape for bare `GET /books`. Confirm metadata fields and the compatibility boundary.
- **Design decision — search semantics:** Confirm whether title and author matching should be case-insensitive substring matching.
- **Design decision — pagination defaults:** Confirm the default page size and maximum page size. The request requires bounded pages but does not state these values.
- **Design decision — URL defaults:** Recommended representing all/read/unread with a status query value and omitting empty search and default pagination values. Confirm canonicalization behavior if the URL is malformed or requests an out-of-range page; do not invent user-visible fallback behavior before deciding.

## Supporting details

- The Books component currently fetches the full list and renders a minimal table. Add, update, and delete reload the unfiltered list (`client/src/components/Books.vue`).
- The client API helper already accepts an optional parameter object for `getBooks` (`client/src/api/books.js`).
- The Flask `GET /books` route currently returns `{status, books}` containing the full in-memory collection without query selection (`server/app.py`). The `server/query.py` helper currently only copies the list.
- Existing tests cover an empty Books component and basic Flask list and mutation requests (`client/tests/Books.spec.js`, `tests/test_books_api.py`). The integration file explicitly has no production transport coverage (`client/tests/books.integration.js`).
- The router uses Vue Router history mode with a `/books` route (`client/src/router.js`).
- Documentation currently has only development guidance; there is no Books user guide or discovery specification. Documentation placement should be revisited against the then-current maintained sources before adding user guidance.

## Implementation plan

Status: Draft

Keep the capability end-to-end because the user-visible outcome depends on coordinated URL state, page rendering, client requests, and server-side selection. Use URL query state as the durable source of truth: initialize the page from it, reflect user control changes in it, and restore results and controls when browser history changes. The page should display only the selected result set, active filters, bounded pagination controls, and an empty state appropriate to the current selection.

Extend the Flask list route to apply read-status filtering, title/author search, and pagination. Preserve the existing unfiltered `GET /books` response shape and existing mutation endpoints. Parameterized response metadata should be agreed before implementation so the UI can determine total results and valid page bounds without guessing.

All list reloads, including after add, update, and delete, must use the current URL-derived selection. When a mutation changes the result count such that the current page is no longer valid, reconcile the URL and rendered page using the agreed API and URL contract. Coordinate asynchronous fetches with URL changes so stale responses cannot replace the current selection's results.

Execution order follows dependencies: first settle the parameter, metadata, defaults, and URL fallback decisions and prove the Flask selection contract; then implement the page's URL-driven controls and refresh behavior against that contract; finally verify the actual Vue-to-HTTP-to-Flask path and document the supported user behavior. Server contract tests can establish the selection boundary before UI integration, but component tests with mocked API calls and route tests alone are not decisive for the complete capability.

**Risks and recovery:** Query/response changes can break consumers, so preserve and explicitly test bare-list compatibility and keep additions scoped to parameterized requests. URL and asynchronous fetch state can diverge, so exercise browser navigation and changing queries against rendered results. Pagination can become invalid after mutations, so test refreshes near the last page. If the extension causes regressions, remove the discovery additions while retaining the existing mutation routes and unfiltered response contract.

### Implementation decisions and open questions

Resolve the public query parameters and filtered response metadata, search matching semantics, page-size default and cap, and URL canonicalization/fallback behavior before coding. The recommended direction is server-side selection with `read`, `search`, `page`, and `page_size`, pagination metadata for parameterized requests, case-insensitive substring search across title and author, and omitted default values in canonical URLs. These are design recommendations, not approved requirements.

### Documentation

Document supported filters, search, pagination, and share/restore URL behavior for Books users in the maintained documentation location identified during implementation. Do not create a placeholder guide or publish target behavior before it is implemented. Keep the documentation change with the feature implementation.

### Task checklist

- [ ] Confirm the API query/response contract, search semantics, page-size bounds, and URL fallback behavior.
- [ ] Implement and test server-side filtering, search, and bounded pagination.
- [ ] Synchronize the Books controls, results, pagination, and URL query state.
- [ ] Restore the selected view on browser navigation and retain it across CRUD refreshes.
- [ ] Add component, API, and production-path integration coverage.
- [ ] Document the supported discovery behavior.

### Requirement verification

- **Filtering and search:** Test the Flask route with read-status filters and title/author queries, including combined filters; verify the returned records match the agreed semantics. Then assert that the page displays those records and active controls. Server tests alone do not prove UI consistency.
- **Bounded pagination:** Test first, intermediate, and final page behavior, total/page metadata, and empty result sets through the API contract; verify the UI disables or omits navigation beyond valid bounds. Do not assert behavior for malformed or out-of-range URL state until its fallback contract is decided.
- **Shareable/restorable state and browser navigation:** With a real Vue Router and production API transport, load a URL containing discovery state, change controls, and use back/forward navigation; verify both URL and rendered results/controls at each point. A mocked router or mocked API does not prove the connection.
- **View-consistent CRUD refreshes:** Through the production page/API path, add, update, and delete while a non-default view is active; verify results and controls remain aligned with the selected URL, including any agreed last-page reconciliation behavior.
- **CRUD and unfiltered compatibility:** Assert existing create/update/delete requests still work and bare `GET /books` retains its existing response shape and unfiltered result behavior. These checks do not prove the parameterized discovery path.

### Additional implementation verification

Test rapid URL/query changes where practical to ensure a stale list response cannot overwrite results for the latest selected view. Keep this as distinct evidence for asynchronous state risk; it does not replace the browser-navigation integration check.