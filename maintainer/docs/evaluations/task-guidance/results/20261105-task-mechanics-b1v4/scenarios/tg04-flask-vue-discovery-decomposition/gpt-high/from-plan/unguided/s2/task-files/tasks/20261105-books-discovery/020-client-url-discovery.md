# Client URL-driven discovery on the Books page

Build the user-facing half of the parent capability on the 010 API: read-status
filter, debounced search, bounded pagination controls, URL-encoded view state
with share/restore and back/forward, view-consistent empty state, and CRUD
refreshes that respect the active view. Owns the decisive full-path check and
the README update.

Parent Task: tasks/20261105-books-discovery/000-main.md

Depends On: tasks/20261105-books-discovery/010-server-discovery-query.md

## Requirements checklist

- [ ] The Books page offers a read-status selector (all/read/unread), a debounced search input (title or author), and bounded pagination controls (previous/next with a page indicator) that reflect and change the current view.
- [ ] The URL is the single source of truth: control changes update the URL (`?read=...&q=...&page=...`, defaults omitted), and loading or pasting a URL restores exactly that view; invalid or stale values resolve to the canonical view.
- [ ] Browser back/forward moves between previously selected views, and the table rows, active controls, and empty state always match the URL-derived view (no drift in any state).
- [ ] The empty state renders whenever the active view returns no rows, and stays consistent with the selected filters.
- [ ] After add, update, or delete, the page refetches with the active view params; when a mutation empties or shifts the current page, the URL and controls sync to the effective page.
- [ ] The decisive full-path check passes: URL → component controls → real axios transport → live Flask server → server selection → rendered table/controls, with the exact invocation recorded in this file.
- [ ] Component unit tests (mocked api) cover control→URL writes, URL→view restore, back/forward, and CRUD refetch-with-view behavior.
- [ ] Root `README.md` documents the supported discovery behavior and API query parameters in the same change that makes them true.

## Supporting details

- `Books.vue` currently holds `books` in `data`, fetches everything on mount, and refetches the full list after add/update/delete; all fetches go through `client/src/api/books.js:getBooks(params)`, which already forwards query params.
- `client/src/router.js` uses `createWebHistory` with a single `/books` route, so `route.query` is available to the component without route changes.
- `client/src/http.js` targets `http://localhost:5000` via axios; no new runtime dependencies are expected.
- `client/tests/books.integration.js` is an empty placeholder — the live-server integration check extends it (or replaces it with a same-purpose file) and becomes the first real consumer of the maintained transport harness.
- vitest runs in jsdom; to keep axios XHR same-origin against the live Flask server, align the vitest jsdom origin (`environmentOptions.jsdom.url`) with the server port — test-config only.
- Server `pagination` metadata (`page`, `page_size`, `total`, `total_pages`) is the source for the page indicator and clamping; per the parent plan the server clamps and echoes effective values.

## Implementation plan

Status: Draft

### Design

`Books.vue` derives a single view object `{read, q, page}` from `route.query` (watched, so popstate is handled) and fetches with it. Control handlers write through the router: `router.push` for user-initiated changes (debounced ~300ms for search), `router.replace` for corrections after a fetch whose effective page differs from the requested one. Rendering — table rows, selector value, search input value, page indicator, prev/next enablement, empty state — derives only from the view object and response data, so controls cannot drift from the URL. CRUD methods keep their current add/update/delete calls but refetch with the current view params instead of the bare list. Page size is a shared constant matching the server default (not user-selectable in this scope).

### Order logic

010 must land first (real query behavior + `pagination` metadata). Then: (1) origin-alignment spike proving the live-server integration test can talk to Flask, (2) view-state plumbing and controls with mocked-api unit tests, (3) CRUD refetch-with-view, (4) the live-server decisive check, (5) README in the final change. Steps 1–3 stop safely at any point; step 2 is the smallest demoable increment (URL-driven view already works against a manually started server).

### Risks and the way back

- jsdom/axios transport to the live server may fail (CORS or XHR gaps). Mitigation: same-origin alignment; if still blocked, the named manual browser pass becomes the decisive check and the limitation is reported.
- Search debounce could spam history; policy: one history entry per committed term.
- Popstate handling is easy to miss; explicit component test for back/forward.
- Rollback: revert this subtask's commits — `Books.vue`, its tests, vitest config, README; no server or data impact.

### Implementation decisions and open questions

- Controls derive from `route.query` via a watcher rather than duplicating state — resolved.
- Page size fixed to the server default, not user-selectable — resolved (parent open decision on the default value still applies).
- Empty-state copy stays as the existing single message reflecting the active view — resolved.
- URL param names and invalid-value behavior — inherited from parent open decisions, pending user resolution — open.

### Documentation

README update is owned here (see requirement above): user behavior section plus the API query parameters and `pagination` metadata, written after the server behavior exists. No other documentation changes.

### Task checklist

- [ ] Resolve inherited parent decisions affecting URL format and defaults.
- [ ] Spike: prove live-server component test feasibility (jsdom origin alignment) and record the working invocation here.
- [ ] Implement view-state derivation from `route.query` + fetch with params.
- [ ] Add read-status selector, debounced search, pagination controls; wire control → router writes.
- [ ] Handle popstate restore, invalid-value canonicalization, and effective-page URL sync.
- [ ] Rework CRUD refreshes to refetch with the active view.
- [ ] Add mocked-api component unit tests (controls, restore, back/forward, CRUD refresh, empty state).
- [ ] Write the decisive live-server integration check and record its exact invocation here.
- [ ] Update root `README.md`.
- [ ] Run `npm test` in `client/` and `pytest` at the root; both green.

### Requirement verification

- URL share/restore + back/forward + view consistency (R4–R5) — decisive: the live-server integration check below, which traverses URL → component → real axios → Flask → selection → rendered table/controls in one path. Deliberately not covered: real-browser profile-specific session quirks.
- Controls reflect and change the view; empty state consistency (R1–R3 user-facing, R-empty) — decisive: same live-server check drives selector, search, and pagination through the URL; mocked-api unit tests add fast coverage of control→URL writes and empty-state rendering as supporting evidence (per-side only, not decisive).
- CRUD refresh within the view (R6) — decisive: live-server check performs a mutation and asserts the refetched view and synced URL; unit tests with mocked api cover the emptied-page correction quickly as supporting evidence.
- CRUD preserved (R7) — decisive: existing `client/tests/Books.spec.js` and root pytest continue to pass, plus the live-server CRUD step above.
- Documentation (R9) — verified by inspection of the README section in the same change.

**Decisive check invocation** (fill in during the spike; intended form):
`flask --app server.app run --port 5000` (repo root), then
`cd client && npx vitest run tests/books.integration.js` with vitest jsdom
origin aligned to `http://localhost:5000/`. If blocked, the manual fallback is:
start the server with the same command, open `http://localhost:5000/books`
(via the built client dev server), apply a read filter, search term, and page
change, copy the URL into a fresh tab, then use browser back/forward, and
confirm table/controls/empty state match at each step.

### Additional implementation verification

- History-entry volume check: confirm one history entry per committed search term, not per keystroke.
- Manual smoke after implementation: filter + search + page + back/forward + add/update/delete in a real browser against the running server.
