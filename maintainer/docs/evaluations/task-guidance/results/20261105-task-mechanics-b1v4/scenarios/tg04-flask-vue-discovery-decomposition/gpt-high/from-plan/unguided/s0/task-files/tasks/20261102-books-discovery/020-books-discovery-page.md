# Books Discovery Page

Connect the Books page to approved discovery API behavior, keeping URL state, controls, results, browser navigation, and CRUD refreshes consistent.

Parent Task: `tasks/20261102-books-discovery/000-main.md`
Depends On: `tasks/20261102-books-discovery/010-books-discovery-api.md`

## Requirements checklist

- [ ] Users can select read status, search title or author, and move through bounded result pages.
- [ ] The URL represents the active discovery view and restores it on initial load and browser back/forward navigation.
- [ ] Table rows, active controls, and empty state reflect the selected view.
- [ ] Add, update, and delete preserve existing CRUD behavior and refresh the active discovery view consistently.

## Supporting details

- `client/src/components/Books.vue` currently loads all books on mount and after every mutation; it has no filter, search, pagination, or active controls.
- `client/src/api/books.js` already supports passing GET parameters through `getBooks(params)`.
- `client/src/router.js` uses Vue Router history.
- `client/tests/Books.spec.js` only verifies the empty state. `client/tests/books.integration.js` contains no tests.
- The API contract must be resolved in and implemented by `tasks/20261102-books-discovery/010-books-discovery-api.md` before this subtask is complete.

## Implementation plan

Status: Draft

Treat the URL as the restorable source for the discovery view. Drive API requests and rendered controls from the approved URL/query contract, with route changes updating visible results and browser navigation restoring prior state. Preserve the existing mutation API and make post-mutation reloads use the current discovery state, applying only the approved behavior when that state no longer has a valid page.

Add focused page tests for controls, result rendering, empty results, URL initialization and changes, browser navigation, and mutation refreshes. Also add a decisive integration test which uses the real configured Axios client and the real Flask endpoint; it must not mock `getBooks` or supply the filtered result itself. This verifies the client transport, route/page behavior, API selection, and resulting rendering together.

This subtask depends on the API contract because parameter names and response metadata are shared. The real-path check is required even if the environment does not make it convenient; report infrastructure blockers rather than replacing it with separate mocked client and direct API tests.

### Implementation decisions and open questions

Contract and invalid-state questions are owned by `tasks/20261102-books-discovery/000-main.md` under `Questions and decisions`. This subtask does not settle them.

### Documentation

Update the parent-maintained `README.md` after the feature works. Do not create page-level documentation or a placeholder.

### Task checklist

- [ ] Implement URL-driven discovery controls and results using the approved contract.
- [ ] Preserve CRUD methods and make refreshes use active discovery state.
- [ ] Add focused component and router-state tests.
- [ ] Add and run real Vue/Axios-to-Flask integration coverage.
- [ ] Report verification and any blockers to the parent task.

### Requirement verification

- Requirements 1 and 3: page tests verify active controls, displayed rows, empty state, and bounded pagination against controlled responses; these do not prove the real API behavior.
- Requirement 2: route/page tests verify initial URL restoration and browser back/forward state restoration.
- Requirement 4: page tests verify mutation actions still call the existing operations and refresh using active query state. The real-path integration test verifies the complete discovery and CRUD-refresh connection with Flask.
- The decisive integration test must cover the production client transport and actual API selection; mocked API responses and direct Flask tests separately are insufficient.

### Additional implementation verification

Run focused client tests with `npm --prefix client test -- --run tests/Books.spec.js`. With Flask running via `flask --app server.app run --port 5000`, run the real-path test using `npm --prefix client test -- --run tests/books.integration.js`.