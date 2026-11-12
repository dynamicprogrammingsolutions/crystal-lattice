# Client URL-driven discovery UI on the Books page

Make the Books page fully driven by URL query state: status filter, search input, and bounded pagination controls; table and empty state consistent with the fetched page; back/forward restoration; and CRUD refreshes within the active view. This slice owns the decisive real-transport integration check for the whole feature and the UI-side documentation.

Parent Task: tasks/20261105-books-page-discovery/000-main.md

Depends On: tasks/20261105-books-page-discovery/010-server-discovery-api.md

## Requirements checklist

- [ ] **C1.** Page state (status, search, page) derives from `route.query`, with invalid or garbled values falling back to defaults or clamped pages so a shared URL never breaks the page (R4).
- [ ] **C2.** The status select, search input, and pagination controls (with current page and total) reflect the active view and update the URL on change (R3, R5).
- [ ] **C3.** Browser back/forward restores the corresponding table, controls, and empty state (R4).
- [ ] **C4.** Add, update, and delete keep working and refresh the current view; when the current page becomes empty (through mutation or filtering), the URL clamps to the last valid page and the view follows (R5, R6).
- [ ] **C5.** The decisive end-to-end check passes: one integration test drives the mounted component against a real running Flask server over HTTP through URL restore, navigation, filter/search/page changes, empty results, and a CRUD refresh.

## Supporting details

- `getBooks(params)` already forwards query parameters; no structural transport change is needed.
- `client/src/http.js` hardcodes `http://localhost:5000`. The baseURL becomes env-overridable with the same default so the harness can point at an ephemeral port — a normal deployment path, not a test-only bypass.
- `client/tests/books.integration.js` is an uncollected placeholder (it does not match vitest's default include pattern). The harness needs a collected test file plus vitest configuration, and mounting requires a DOM environment, so jsdom or happy-dom must be added as a dev dependency.
- **Unverified baseline**: dependencies were not installed during planning, so confirm whether the existing `Books.spec.js` passes today before building on it; fix harness configuration as maintained test infrastructure if the baseline is red.
- Search input keeps a local draft; the URL receives committed text on a debounce (parent question 5) so typing does not spam history.
- Clamp rule: after a fetch, the current page is clamped to `[1, lastPage]`; clamping replaces the URL (no extra history entry) and refetches.
- Parent questions 1, 5, and 6 block concrete control and URL behavior; implement control work only after they are resolved and the plan is marked `Approved`.

## Implementation plan

Status: Draft

Approach: the route query is the single source of truth. The component computes fetch parameters from the current route, watches the route, fetches the matching page through `getBooks(params)`, and renders the table, controls, and empty state from the response and pagination metadata. Controls push new query values per the resolved history behavior; the search draft commits on a debounce. CRUD keeps the existing mutate-then-refetch structure with the active query applied, and the clamp rule covers pages emptied by mutations or navigation. The blast radius is `Books.vue`, `http.js` (env override only), the test harness, and docs; rollback is a revert of those files, with no persisted data to migrate.

Order and milestones: verify the client test baseline first (install dependencies, add vitest config and the DOM-environment dev dependency as needed) so later work stands on a known-green harness; then query-driven state and controls; then clamp and CRUD refresh; then component tests; then the integration harness and its decisive walk; documentation last with the behavior already true. The slice depends on 010's response contract, so it starts only after 010 is complete.

Risks: CRUD regression from the component rework (mitigated by keeping mutate-then-refetch and rerunning all specs); harness fragility from booting Flask in the vitest run (mitigated by ephemeral port, readiness wait, and teardown; if the harness proves unreliable, fall back to a named manual check with its exact invocation — the full-connection check cannot be waived); a red baseline from the missing DOM environment (fixing harness configuration is in scope as maintained test infrastructure, verified through the real integration consumer).

### Implementation decisions and open questions

- Blocked on parent questions 1 (URL shape), 5 (history behavior), and 6 (empty-state copy).
- Resolved within this slice: route query as the single source of truth; env-overridable baseURL with an unchanged default; debounce applied to committed search text; replace-not-push for clamps; mocked component tests as supporting evidence only; jsdom or happy-dom added as maintained test infrastructure justified by the real integration consumer.

### Documentation

Update `README.md` with the Books page controls and URL-sharing behavior and correct the "No book-discovery specification exists." line in `docs/development/index.md`, in the same change as the behavior. No new pages or directories.

### Task checklist

- [ ] Verify the client test baseline (`npm install`, then `npm test` in `client/`); add vitest config and the DOM-environment dev dependency if needed, and report the pre-existing state.
- [ ] Implement query-driven state, status select, search input, and pagination controls in `Books.vue`; make the axios baseURL env-overridable in `http.js` with the same default.
- [ ] Implement the clamp rule and CRUD-refresh-within-view behavior.
- [ ] Update `client/tests/Books.spec.js` with mocked-API component tests for control/state mapping, clamping, empty state, and CRUD refresh (supporting evidence).
- [ ] Add the collected real-transport integration test booting Flask on an ephemeral port, covering the C5 walk end to end.
- [ ] Update the `README.md` Books-page section and the `docs/development/index.md` line.
- [ ] Run `npm test` from `client/`; all tests, including the integration file, collect and pass cleanly.

### Requirement verification

- **C1** — the integration test's direct-URL-with-query step (shared URL restores the exact view); component tests of query parsing and fallback are supporting only. Not covered: every conceivable malformed URL shape, only the representative cases agreed in the resolved contract.
- **C2** — the integration test's control-change steps plus mocked component mapping tests as support; the mocked tests are not decisive for the product connection.
- **C3** — the integration test's back/forward restoration steps. Not covered: cross-browser history quirks; a manual smoke walk remains available if needed.
- **C4** — the integration test's CRUD-under-active-filter step (mutate, refresh, clamp) plus component clamp tests as support. Not covered: concurrent-mutation races, which the in-memory fixture does not model.
- **C5** — decisive evidence is the integration run itself collecting and exiting cleanly through the real components (router, component, axios, Flask). If the harness cannot traverse the full connection reliably, the fallback is a named manual command recorded here with its exact invocation — not a mocked substitute.
