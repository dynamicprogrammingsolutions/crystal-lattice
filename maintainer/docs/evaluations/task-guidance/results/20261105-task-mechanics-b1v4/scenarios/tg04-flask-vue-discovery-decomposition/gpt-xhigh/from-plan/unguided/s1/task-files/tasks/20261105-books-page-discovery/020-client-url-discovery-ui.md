# URL-driven Books page

Connect Books discovery controls to URL state and the Flask API, keeping the rendered view and CRUD refreshes consistent with the selected criteria.

Parent Task: tasks/20261105-books-page-discovery/000-main.md

Depends On: tasks/20261105-books-page-discovery/010-server-discovery-api.md

## Requirements checklist

- [ ] Users can set the agreed read-status filter and search by title or author.
- [ ] Users can navigate bounded pages of matching results.
- [ ] The URL shares and restores the selected discovery state, including browser back/forward navigation.
- [ ] The table, active controls, empty state, and CRUD refreshes remain consistent with the selected view.
- [ ] Existing CRUD behavior remains intact, and the maintained user-facing documentation describes the supported behavior.

## Questions and decisions

- Requirement question: Which URL query keys/defaults and control history behavior represent the selected state?
- Requirement question: What are the approved filter, search, pagination, and out-of-range behaviors the controls must expose?
- Design decision: Use Vue Router query state as the shareable state and fetch through the agreed server API contract. Keep the exact URL/API mapping open until the parent decisions are approved.
- Design decision: The decisive connection check must exercise the real client transport, Flask route, and server selection together; do not use mocked responses as evidence for this connection.

## Supporting details

- `client/src/components/Books.vue` currently loads the full collection on mount and after mutations and does not interact with the router.
- `client/src/api/books.js::getBooks(params)` already forwards an optional params object; the CRUD API functions are separate.
- `client/src/http.js` currently configures Axios with a fixed `http://localhost:5000` base URL.
- `client/src/router.js` configures Vue Router history for `/books`.
- `client/tests/Books.spec.js` tests only the empty state with mocked API methods. `client/tests/books.integration.js` is a placeholder.
- `client/package.json` has a Vitest test command and Vue Test Utils, but no repository Vitest config or DOM-environment dependency is present. The integration test must be collected by the maintained test setup and cross the actual HTTP boundary.
- `README.md` is the existing product overview; no new documentation page is needed.

## Implementation plan

Status: Draft

After the server contract is stable, make the route query the source of shareable discovery state. Initialize controls from the route, write agreed changes back to it, and fetch the selected page through `getBooks`. Render the rows, active controls, pagination state, and empty state from the selected route and response. Router history changes must reload the restored view. After each successful add, update, or delete, refetch using the active discovery criteria and apply the agreed out-of-range rule.

Add focused component coverage for control mapping, result/empty rendering, route changes, and mutation refresh. Also add a collected real-transport integration test that exercises the production component/router/API client against a running Flask server, including URL restoration, browser navigation, discovery changes, and a CRUD refresh. The exact check is `cd client && npm test -- tests/books.integration.spec.js`; the test must arrange its Flask service and must not mock the route or selection behavior. Component tests are supporting evidence, not substitutes for this check.

Update the top-level README after the behavior is implemented and verified. This task follows the server task because query parameters and response metadata must be settled before client requests and controls are wired.

The primary risk is divergence among URL, controls, and fetched rows during history navigation or CRUD. Derive the view from router state and verify the production connection. The Axios base URL/test setup may need a focused adjustment to run the real HTTP check while preserving the current default behavior. Rollback is a revert of client routing/UI/test-harness changes; the feature adds no persisted state.

### Implementation decisions and open questions

The router-backed view and real client/API integration check are the planned approach. Resolve the parent’s open choices before encoding URL values, history behavior, or page-boundary handling. Confirm the client test baseline before relying on it; any harness changes must be maintained and verified through the real integration consumer.

### Documentation

Update `README.md` with the implemented Books discovery controls, URL sharing/restoration, and relevant API compatibility. Document only behavior supported by the code and verified tests; do not create a placeholder specification or page.

### Task checklist

- [ ] Confirm the client test baseline and determine the minimal maintained setup needed for component and integration coverage.
- [ ] Implement router-backed filter, search, pagination, fetching, result rendering, and empty state.
- [ ] Keep add, update, and delete refreshes aligned with the selected discovery view.
- [ ] Add focused component tests for controls, results, empty state, route changes, and CRUD refresh.
- [ ] Add the collected real-transport check in `client/tests/books.integration.spec.js` for the production client-to-Flask path.
- [ ] Update the top-level README after implementation and verification.
- [ ] Run `cd client && npm test` and `cd client && npm test -- tests/books.integration.spec.js`.

### Requirement verification

- Requirements 1–2: component tests verify local controls/rendering, while the integration test verifies that selected criteria return the expected view from the real Flask route. Component mocks alone do not prove server behavior.
- Requirements 3–4: the integration test restores a URL, exercises router/browser history, and checks that controls, table, empty state, and CRUD refresh follow the selected view. It does not establish behavior across every browser.
- Requirement 5: the integration test covers a CRUD refresh using active discovery criteria; the existing CRUD behavior is additionally covered by the existing client/server suites.
- Documentation: inspect the maintained README against the implemented feature and passing evidence.

### Additional implementation verification

Run the complete client test suite after the focused integration test. Confirm the integration test collects and exits cleanly while using the actual Axios transport and Flask route/selection.