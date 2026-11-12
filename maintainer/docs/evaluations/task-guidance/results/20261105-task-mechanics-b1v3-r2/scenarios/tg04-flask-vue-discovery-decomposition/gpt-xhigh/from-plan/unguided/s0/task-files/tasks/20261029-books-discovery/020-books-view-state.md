# Books discovery view and URL state

Make the Books view expose the API's discovery capability through synchronized
controls, URL state, result rendering, and mutation refreshes.

## Requirements checklist

- [ ] V1 — Users can set read-status and title/author search criteria and see the active criteria represented in the controls.
- [ ] V2 — Users can move through bounded result pages, with controls and results reflecting the current page.
- [ ] V3 — Opening or traversing a URL restores its discovery view, including browser back/forward navigation.
- [ ] V4 — The table and empty state reflect the same criteria and page as the active controls and URL.
- [ ] V5 — Create, update, and delete preserve existing behavior and refresh the active view with valid results and page state.
- [ ] V6 — A real-path integration check proves the selected view flows from the Books component and router through the API client and HTTP transport to Flask and back.
- [ ] V7 — User-facing guidance describes only implemented and verified behavior.

Parent Task: `tasks/20261029-books-discovery/000-main.md`
Depends On: `tasks/20261029-books-discovery/010-api-discovery.md`

## Unresolved questions and decisions

- The URL encoding, matching semantics, page size, invalid/out-of-range behavior, and empty-state wording are unresolved in `tasks/20261029-books-discovery/000-main.md`; obtain approval before implementing those details.

## Supporting details

- `client/src/api/books.js#getBooks(params)` forwards parameters to the Flask endpoint.
- `client/src/router.js` uses Vue Router history for `/books`.
- `client/src/components/Books.vue` currently refreshes the whole unfiltered collection after each mutation.
- `client/tests/Books.spec.js` mocks the API; `client/tests/books.integration.js` currently contains only a placeholder.

## Execution plan

Status: Draft

Use Vue Router query state as the restored discovery view. Keep controls,
displayed books, empty state, and browser history synchronized with that state.
After CRUD, refresh using the active criteria and ensure the current page stays
valid if the collection or matching set changes. Preserve existing mutation
operations. Add focused component tests, then replace the integration
placeholder with a decisive real-path test that traverses the mounted Books
view and router, the real API client/HTTP transport, and a running Flask
application. Update the existing user guidance only after behavior is verified.

### Implementation decisions and open questions

- Decision — The route query is the source of truth for restoring discovery state and supporting browser history.
- Decision — CRUD operations remain intact and refresh the active selection rather than resetting to an unfiltered view.
- Open questions — Apply only the approved URL, matching, pagination, and empty-state behavior recorded in the parent task.

### Documentation

- Update `README.md` with verified user guidance; do not create placeholder pages or claim target-only behavior as current.

### Task checklist

- [ ] Implement discovery controls and route-query synchronization for direct loads and browser navigation.
- [ ] Keep table, empty state, active controls, page bounds, and CRUD refreshes consistent with the selected view.
- [ ] Add component tests for rendering, control state, URL restoration/navigation, pagination, empty results, and mutation refreshes.
- [ ] Replace `client/tests/books.integration.js` placeholder with a real-path test traversing the component, router, API client/transport, and Flask selection.
- [ ] Update `README.md` after behavior is implemented and verified.
- [ ] Run client tests, including the real-path integration test.

### Requirement verification

- V1–V2 — Component coverage verifies active controls, bounded navigation, and the results shown for selected criteria.
- V3–V4 — The real-path integration test opens a discovery URL and uses browser history while checking URL, controls, results, and empty-state consistency.
- V5 — The real-path integration test performs create, update, and delete with an active view and verifies the refreshed results and valid page.
- V6 — Run the integration test without mocking the API client or transport; it must use the mounted Books view/router and running Flask application.
- V7 — Review `README.md` against verified behavior after the integration and focused tests pass.

### Additional implementation verification

- Run `npm test` from `client/` and confirm the integration test is collected rather than remaining an inert placeholder.