# URL-driven Books page

Connect discovery controls to the Flask API and route URL so users can search, filter, paginate, share/restore a view, and retain consistent CRUD refresh behavior.

Parent Task: `tasks/20261104-books-discovery/000-main.md`
Depends On: `tasks/20261104-books-discovery/010-server-discovery-api.md`

## Requirements checklist

- [ ] Users can select a read-status filter, search titles and authors, and navigate bounded pages.
- [ ] The URL represents the current discovery state and restores it when loaded directly or revisited through browser back/forward navigation.
- [ ] The table, active controls, and empty state all represent the same selected view.
- [ ] Add, update, and delete refresh the currently selected view without regressing existing CRUD behavior.
- [ ] Current user-facing documentation describes the supported discovery behavior.

## Questions and decisions

- Requirement question: Which read-status choices, default page size, and out-of-range page behavior must the controls and URL represent? See the parent task.
- Design decision: Use Vue Router query state as the shareable state and fetch from the agreed server API contract. Final query keys/default normalization depend on decisions recorded in the parent task.
- Design decision: Integration test setup must cross the real HTTP boundary from the production Axios client to Flask; do not substitute mocked route or selection behavior.

## Supporting details

- `client/src/components/Books.vue` currently loads the complete list on mount and after every successful mutation, then renders either a two-column list or “No books found.”
- `client/src/api/books.js` already accepts a params object in `getBooks`; CRUD functions are separate and need not change their public signatures.
- `client/src/router.js` configures Vue Router history with a `/books` route.
- `client/tests/Books.spec.js` mocks the API and tests only the empty state. `client/tests/books.integration.js` is currently a placeholder.
- The API task `tasks/20261104-books-discovery/010-server-discovery-api.md` establishes the server contract this client depends on.

## Implementation plan

Status: Draft

Use the route query as the canonical discovery state. Initialize and observe it through Vue Router, reflect control changes into the route, and issue `getBooks` requests using the agreed contract. Render results, active control values, pagination bounds, and the empty state from that state and response. Router history changes must trigger loading the restored query rather than leaving stale rows. Keep the existing add/update/delete API methods; after each successful mutation, refetch with current criteria and apply the agreed response to page-boundary cases.

Add component coverage for rendering, state changes, navigation, empty results, and CRUD refreshes. Add a production-path integration test in `client/tests/books.integration.js` that uses the real Axios client and Flask route/selection together. The existing repository has no integration harness; the test must arrange a running test Flask service without mocking away the route or selection. The focused invocation is `cd client && npm test -- tests/books.integration.js`. Update the maintained top-level README to describe only behavior delivered and exercised.

This client task depends on the server task because query names, result metadata, and page behavior must be settled first. Component work can proceed after that contract is fixed; mark the end-to-end discovery requirements complete only after the HTTP integration check passes. Main risk is route/control/result drift, especially during browser navigation and mutations; restore by reverting route synchronization and discovery UI changes while preserving existing CRUD calls.

### Implementation decisions and open questions

Resolve the remaining behavior questions in the parent task first. Implement only the agreed URL and API contract; do not invent malformed-query or out-of-range behavior.

### Documentation

Update `README.md` with the supported read-status/search controls, pagination, and URL state behavior once implemented. Do not document unsupported or unverified behavior.

### Task checklist

- [ ] Implement router-backed controls, fetching, result rendering, empty state, and bounded page navigation.
- [ ] Keep add/update/delete refreshes aligned with the selected discovery view.
- [ ] Add focused component tests for controls, rows, empty results, history navigation, and mutation refreshes.
- [ ] Add the real Axios-to-Flask integration check in `client/tests/books.integration.js`.
- [ ] Update the top-level `README.md`.
- [ ] Run `cd client && npm test`.
- [ ] Run `cd client && npm test -- tests/books.integration.js` and confirm it crosses the actual HTTP/API selection path.

### Requirement verification

- Requirements 1–4: component tests verify local controls, rendering, router query changes/history restoration, and CRUD refresh state. These tests do not prove that Flask filters or paginates.
- Requirements 1–4: `cd client && npm test -- tests/books.integration.js` verifies the production Axios client, Flask route, server selection, and client refresh connection together. It must exercise search/filter/page results and a mutation refresh using the actual selected view; mocks may not provide or bypass claimed server behavior. It does not establish production deployment behavior or performance.
- Requirement 5: review the maintained `README.md` against implemented and tested behavior.

### Additional implementation verification

Run `cd client && npm test` for the complete client suite. Preserve the existing API wrapper and CRUD endpoint behavior unless the agreed discovery contract requires a narrowly scoped GET change.