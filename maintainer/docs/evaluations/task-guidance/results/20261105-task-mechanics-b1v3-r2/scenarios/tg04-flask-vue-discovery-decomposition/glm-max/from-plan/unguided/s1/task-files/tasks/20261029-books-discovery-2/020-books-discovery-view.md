# Books discovery view: controls, URL state, and CRUD coherence

Expose the API's discovery capability in the Books view: read-status and search
controls, bounded page navigation, URL-encoded state that can be shared and
restored, and CRUD refreshes that stay on the selected view — with table,
controls, empty state, and browser navigation always synchronized.

Parent Task: `tasks/20261029-books-discovery-2/000-main.md`
Depends On: `tasks/20261029-books-discovery-2/010-api-discovery-selection.md`

## Requirements checklist

- [ ] B1 — Users can set read-status and title/author search criteria and see the active criteria reflected in the controls (parent R1, R2, R5).
- [ ] B2 — Users can move through bounded result pages; controls, results, and empty state reflect the current page and stay in range (parent R3, R5).
- [ ] B3 — The selected criteria and page are written to the URL, and opening a URL directly restores that view (parent R4).
- [ ] B4 — Browser back/forward navigation updates controls, results, and empty state to the navigated view (parent R6).
- [ ] B5 — After create, update, or delete, the view refetches with the active criteria and page; the page is clamped to a valid range when the result set shrinks; CRUD behavior is otherwise unchanged (parent R7, R9).
- [ ] B6 — The empty state matches the selected view, distinguishing no books at all from no matches per approved Q5 wording (parent R5).
- [ ] B7 — The decisive real-path check proves the view flows from the mounted Books component and router through the real API client/HTTP transport to a running Flask app and back (parent R1–R6, R9 evidence owner).
- [ ] B8 — Root `README.md` user guidance describes the shipped Books discovery behavior, verified before being written (parent R10).

## Supporting details

- `client/src/components/Books.vue` fetches all books on mount and after every mutation via `client/src/api/books.js`; `getBooks(params)` already forwards query parameters, so no client transport changes are required for selection.
- `client/src/router.js` exports a `createWebHistory` router with the `/books` route; the component does not use it yet. `vue-router` 4 is installed as a dependency.
- `client/src/http.js` hardcodes axios `baseURL: "http://localhost:5000"`. For the real-path test, either run Flask on port 5000 (often occupied by AirPlay Receiver on macOS) or make the base URL configurable with the same default. Recommendation: read the base URL from an environment/config hook defaulting to `http://localhost:5000` so the integration test can target an ephemeral port; flag this small product-config change for approval with the plan.
- `client/tests/Books.spec.js` mocks the API module and covers only the empty state; `client/tests/books.integration.js` is a placeholder comment to be replaced by the real-path test. No vitest config or jsdom dependency exists and `node_modules` is not installed — expect to add the test environment (maintained test infrastructure) at execution.
- Fetching strategy: server-side selection via API params (parent plan decision); the view never filters the full collection client-side.

## Execution plan

Status: Draft

**Approach.** The route query is the source of truth for the selected view. A
mapping helper converts `route.query` to API params and back (per approved
Q2/Q3 normalization), so direct loads, control commits, and history traversal
all flow through one path: query change → watcher → `getBooks(params)` →
render rows, controls, pager, and empty state from the single response.
Controls commit through the router so every view change creates a history
entry (recommendation: `router.push` on committed changes; debounced updates
while typing search are a local choice). CRUD handlers keep their current API
calls, then refresh through the same selected-view fetch, clamping the page
from the response metadata when the result set shrinks.

**Ordered steps.**

1. After Q1–Q4 approval (and the base-URL note above), set up the client test environment if missing (jsdom/vitest config as maintained infrastructure) and confirm the existing component test runs.
2. Implement query⇄state mapping and route watching; refetch the selected page on every route-query change, including initial load.
3. Add controls: read-status selection, search input, pager with valid bounds from response metadata; empty state per view.
4. Make CRUD refreshes view-aware with page clamping; keep mutation calls unchanged.
5. Component tests (API module mocked): state initialization from query, control rendering/values, page reset on criteria change, refetch params, empty states, clamping logic.
6. Replace `client/tests/books.integration.js` with the decisive real-path test: start the real Flask app on an ephemeral port, mount `Books` with the real router and real axios client (no API mocks), and cover direct-load restore of a discovery URL, back/forward traversal, filtered/searched/paged results, empty state, and CRUD under an active view (including last-page delete clamping). Invocation: `cd client && npx vitest run tests/books.integration.js` (Flask started inside the test).
7. Write the `README.md` "using the Books page" block only after the above passes.
8. Run the full client suite from `client/`.

### Implementation decisions and open questions

- Decision — Route query is the single source of truth; controls are views over it and all fetches derive from it, so restore/navigation/CRUD share one mechanism.
- Decision — CRUD endpoints and effects unchanged; only the post-mutation refresh becomes view-aware with page clamping.
- Open questions — URL parameter names/encoding and invalid-value normalization (parent Q2/Q3), page-size source for bounds (Q1 metadata), empty-state wording (Q5). The axios base-URL configurability (same default) needs a go-ahead as a minor product-config change.

### Documentation

- Owns the `README.md` user-facing "using the Books page" block: filters, search, paging, and shareable URLs, written only for verified behavior; no new pages or structure.

### Task checklist

- [ ] Prepare/verify the client test environment (install deps; add vitest environment config if needed; existing component test green).
- [ ] Implement route-query-backed view state, controls, bounded pager, and empty state.
- [ ] Implement view-aware CRUD refreshes with page clamping.
- [ ] Add component tests for state mapping, controls, bounds, refetch params, and empty states.
- [ ] Replace the integration placeholder with the real-path test and run it via the recorded invocation.
- [ ] Update `README.md` after behavior is verified.
- [ ] Run the full client suite; report results per boundary (component vs. real-path integration).

### Requirement verification

- B1, B2 — Component tests assert active control values, pager bounds, and the rows shown for selected criteria (boundary: mounted component, API mocked).
- B3, B4 — Decisive: the real-path test loads a discovery URL directly and drives real history back/forward, asserting URL, controls, results, and empty state together (boundary: real component + router + axios + Flask over HTTP).
- B5 — Component tests assert refetches carry active criteria and clamping; the real-path test performs create/update/delete under an active view and asserts the refreshed, valid page through Flask.
- B6 — Component tests assert the per-view empty state; real-path test checks one no-match view end to end.
- B7 — The integration test runs with no API mocks against a running Flask process; its collection in the suite is the completion evidence.
- B8 — README block reviewed against verified behavior; flagged for human review at closeout.

### Additional implementation verification

- Confirm the existing empty-state test and all pre-existing client tests still pass (regression).
- Verify the Flask fixture used by the integration test isolates `BOOKS` mutations (server state is module-level and shared).
- If the base URL was made configurable, confirm the default path still targets `http://localhost:5000`.
