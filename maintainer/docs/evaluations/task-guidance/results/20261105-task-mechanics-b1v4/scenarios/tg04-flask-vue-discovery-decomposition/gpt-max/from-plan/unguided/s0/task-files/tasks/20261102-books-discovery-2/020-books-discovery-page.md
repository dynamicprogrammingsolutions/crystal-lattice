# Books Discovery Page

Connect the Books page to the discovery API so URL state, controls, results, browser navigation, and CRUD refreshes remain consistent.

Parent Task: `tasks/20261102-books-discovery-2/000-main.md`
Depends On: `tasks/20261102-books-discovery-2/010-books-discovery-api.md`

## Requirements checklist

- [ ] Users can filter by read status, search by title or author, and move through bounded result pages.
- [ ] The URL shares the active discovery state and restores it on direct load and browser back/forward navigation.
- [ ] Table rows, active controls, and the empty state reflect the selected view.
- [ ] Add, update, and delete retain their existing behavior and refresh the active discovery view consistently.

## Supporting details

- `client/src/components/Books.vue` currently loads and renders the full collection and refetches it after each CRUD method.
- `client/src/api/books.js` already passes optional GET parameters through `getBooks(params)`.
- `client/src/router.js` uses Vue Router history, but the page does not synchronize query state.
- `client/tests/Books.spec.js` only verifies the empty state. `client/tests/books.integration.js` is currently a placeholder.
- The API query and response contract is supplied by the dependency `tasks/20261102-books-discovery-2/010-books-discovery-api.md`.

## Implementation plan

Status: Draft

Use the approved URL query contract to restore discovery state and drive requests. Keep control values, table results, pagination indicators, and empty state derived from the active view. Ensure browser history changes restore the corresponding state. Keep existing CRUD methods and refresh using the active discovery parameters, applying the agreed page-bound behavior when a mutation changes the result count.

Add focused component/router tests for state, controls, rendering, empty results, navigation, and CRUD refreshes. Also extend the integration placeholder into a decisive check using the real configured Axios client and a running Flask API; mocked responses must not stand in for real filtering or pagination.

### Implementation decisions and open questions

The URL keys, query encoding, response metadata, and invalid/out-of-range behavior are owned by `tasks/20261102-books-discovery-2/000-main.md` and the API dependency. Resolve them before implementing the page. Specific copy and local interaction details may follow existing project style so long as the selected view stays clear and consistent.

### Documentation

Update the user-facing Books guidance in the parent task's `README.md` change. Do not create a placeholder page.

### Task checklist

- [ ] Restore discovery state from the route and fetch results when it changes.
- [ ] Add status, search, and bounded pagination controls that update the URL.
- [ ] Keep table and empty state consistent with the active view.
- [ ] Refresh CRUD operations within the active discovery state.
- [ ] Add focused page and router-state tests.
- [ ] Add and run the real Vue/Axios-to-Flask integration check.
- [ ] Report verification and any blockers to the parent task.

### Requirement verification

- Requirement 1: component tests verify controls and displayed state; the real-path integration check verifies matching results using actual server selection.
- Requirement 2: route/page tests verify initial restoration and back/forward navigation. The integration check must include URL restoration through the mounted page and real API.
- Requirement 3: page tests verify rows, active controls, pagination, and empty-state rendering; the integration check covers their consistency with actual API results.
- Requirement 4: page tests verify mutation methods remain in use and refresh with active parameters. The real-path integration check verifies CRUD refreshes against the real server while discovery state is active.
- Mocked API component tests are supporting evidence only; they do not establish the Vue/Axios/Flask connection.

### Additional implementation verification

Run focused page tests with `npm --prefix client test -- --run tests/Books.spec.js`. With Flask running using `flask --app server.app run --port 5000`, run the integration check using `npm --prefix client test -- --run tests/books.integration.js`.