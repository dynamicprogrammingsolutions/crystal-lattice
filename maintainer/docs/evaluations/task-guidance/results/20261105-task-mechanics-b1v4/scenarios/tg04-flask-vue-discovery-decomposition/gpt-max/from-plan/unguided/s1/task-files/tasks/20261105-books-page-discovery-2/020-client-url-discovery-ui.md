# Client URL-driven discovery UI on the Books page

Make the Books page fully driven by URL query state: status filter, search input, and bounded pagination controls; table and empty state consistent with the fetched page; back/forward restoration; and CRUD refreshes within the active view. This slice owns the decisive real-transport integration check for the whole feature and the UI-side documentation.

Parent Task: `tasks/20261105-books-page-discovery-2/000-main.md`

Depends On: `tasks/20261105-books-page-discovery-2/010-server-discovery-api.md`

## Requirements checklist

- [ ] **C1.** Page state (status, search, page) derives from `route.query`; invalid or garbled values fall back to defaults or clamped pages per the resolved parent questions 2 and 4, so a shared URL never breaks the page (R4).
- [ ] **C2.** The status select, search input, and pagination controls (with current page and total) reflect the active view and update the URL on change (R1, R2, R3, R5).
- [ ] **C3.** Browser back/forward restores the corresponding table, active controls, and empty state (R4).
- [ ] **C4.** Add, update, and delete keep working and refresh the current view; when the current page becomes empty (through mutation or navigation), the URL clamps to the last valid page and the view follows (R5, R6).
- [ ] **C5.** The decisive end-to-end check passes: one integration test drives the mounted component against a real running Flask server over HTTP through shared-URL restore, back/forward, filter/search/page changes, empty results, and a CRUD refresh (R1–R6 product connection).
- [ ] **C6.** The UI-side documentation is updated in the same change as the behavior: `README.md` Books-page section and the stale "No book-discovery specification exists." line in `docs/development/index.md` (R8).

## Questions and decisions

- Blocked on parent questions 1 (URL keys and default encoding), 2 (clamp rule), 4 (lenient fallback), 5 (history behavior), and 6 (empty-state copy). Implement control and URL behavior only after those answers are recorded in the parent file and the plan is marked `Approved`.
- Resolved within this slice: `route.query` as the single source of truth; env-overridable axios baseURL with an unchanged default; the search draft commits to the URL on a debounce; clamps use `replace` (no extra history entry); mocked component tests are supporting evidence only; a DOM-environment dev dependency and vitest config are added as maintained test infrastructure justified by the real integration consumer.

## Supporting details

- `client/src/api/books.js` `getBooks(params)` already forwards query parameters; the CRUD wrappers need no signature changes.
- `client/src/http.js` hardcodes `http://localhost:5000`. The baseURL becomes env-overridable with the same default so the integration harness can point at an ephemeral port without adding a test-only transport path.
- `client/src/router.js` configures a `/books` route with `createWebHistory`, but the component never uses it and no app entry file exists — tests mount the component with the router plugin directly.
- `client/tests/books.integration.js` is a comment-only placeholder that does not match vitest's default include pattern; the harness needs a collected test file plus vitest configuration.
- No vitest config and no DOM-environment dev dependency (jsdom/happy-dom) exist while `Books.spec.js` uses `mount()`. **Unverified baseline**: dependencies were not installed during planning — confirm whether the existing spec passes today before building on it, and report the pre-existing state.
- Clamp rule: after a fetch, the current page is clamped to `[1, lastPage]`; clamping replaces the URL (no extra history entry) and refetches.
- Parent questions 1, 5, and 6 directly shape the controls and URL encoding; question 2 shapes the clamp behavior this slice owns.

## Implementation plan

Status: Draft

Approach: the route query is the single source of truth. The component computes fetch parameters from the current route, watches the route, fetches the matching page through `getBooks(params)`, and renders the table, controls, and empty state from the response and pagination metadata. Controls push new query values per the resolved history behavior; the search draft commits on a debounce. CRUD keeps the existing mutate-then-refetch structure with the active query applied, and the clamp rule covers pages emptied by mutations or navigation. The blast radius is `Books.vue`, `http.js` (env override only), the test harness, and docs; rollback is a revert of those files, with no persisted data to migrate.

Order and milestones: verify the client test baseline first so later work stands on a known harness state; then query-driven state and controls; then clamp and CRUD refresh; then component tests; then the integration harness and its decisive walk; documentation last, once the behavior is true. This slice starts only after `010` is complete, because query names and response metadata come from its contract.

Risks: CRUD regression from the component rework (mitigated by keeping mutate-then-refetch and rerunning all specs); harness fragility from booting Flask inside the vitest run (mitigated by an ephemeral port, readiness wait, and teardown); a red baseline from the missing DOM environment (fixing harness configuration is in scope as maintained test infrastructure). If the harness cannot traverse the full connection reliably, fall back to the named manual check recorded below — the full-connection check may not be waived or substituted with mocks.

### Implementation decisions and open questions

- Blocked on parent questions 1, 2, 4, 5, and 6.
- Resolved within this slice: route query as single source of truth; env-overridable baseURL with unchanged default; debounced commit of search text; replace-not-push for clamps; mocked component tests as supporting evidence only; jsdom or happy-dom added as maintained test infrastructure verified through the real integration consumer.
- If the automated harness is abandoned, record the fallback manual command here with its exact invocation (Flask run command, env var for the base URL, and the vitest command driving the mounted component against it).

### Documentation

Update the `README.md` Books-page section (controls, URL sharing, pagination bounds) and correct the `docs/development/index.md` line, in the same change as the behavior. Document only behavior delivered and exercised; no new pages or directories.

### Task checklist

- [ ] Verify the client test baseline (`npm install`, then `npm test` in `client/`); add vitest config and the DOM-environment dev dependency if needed, and report the pre-existing state.
- [ ] Implement query-driven state, the status select, the search input, and pagination controls in `Books.vue`; make the axios baseURL env-overridable in `http.js` with the same default.
- [ ] Implement the clamp rule and CRUD-refresh-within-view behavior.
- [ ] Extend `client/tests/Books.spec.js` with mocked-API component tests for control/state mapping, clamping, empty state, and CRUD refresh (supporting evidence).
- [ ] Add the collected real-transport integration test booting Flask on an ephemeral port, covering the C5 walk end to end.
- [ ] Update the `README.md` Books-page section and the `docs/development/index.md` line.
- [ ] Run `npm test` from `client/`; all tests, including the integration file, collect and pass cleanly.

### Requirement verification

- **C1** — the integration test's direct-URL-with-query step (a shared URL restores the exact view); component tests of query parsing and fallback are supporting only. Not covered: every conceivable malformed URL shape, only the representative cases agreed in the resolved contract.
- **C2** — the integration test's control-change steps, plus mocked component mapping tests as support; the mocked tests are not decisive for the product connection.
- **C3** — the integration test's back/forward restoration steps. Not covered: cross-browser history quirks; the manual fallback walk remains available if needed.
- **C4** — the integration test's CRUD-under-active-filter step (mutate, refresh, clamp) plus component clamp tests as support. Not covered: concurrent-mutation races, which the in-memory fixture does not model.
- **C5** — decisive evidence is the integration run itself collecting and exiting cleanly through the real components (router, component, axios, Flask). If the harness cannot traverse the full connection reliably, the fallback manual command recorded above is the evidence — never a mocked substitute.
- **C6** — the README and `docs/development/index.md` changes reviewed against implemented, tested behavior.

### Additional implementation verification

Run the complete client suite (`npm test` from `client/`) as the regression gate. It supplements, but does not replace, the C5 integration check. If a deployment or browser-level smoke walk is wanted beyond jsdom's history emulation, record it here with its exact invocation.
