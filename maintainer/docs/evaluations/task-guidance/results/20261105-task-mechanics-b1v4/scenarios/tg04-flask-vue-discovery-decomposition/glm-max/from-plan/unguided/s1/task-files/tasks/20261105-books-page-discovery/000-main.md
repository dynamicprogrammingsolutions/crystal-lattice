# Books page discovery: filter, search, pagination, URL state

Make the Books page practical for a larger collection: read-status filtering, case-insensitive title/author search, bounded pagination, and shareable/restoreable URL state. The table, active controls, empty state, browser navigation, and CRUD refreshes must stay consistent with the selected view, while existing CRUD behavior and unfiltered `GET /books` compatibility are preserved. Planning only — execution requires plan approval and resolution of the open questions below.

## Requirements checklist

- [ ] **R1 — Read-status filter.** The Books page can filter books by read status (all / read / unread).
- [ ] **R2 — Title/author search.** The Books page can search by title or author; matching is case-insensitive and combinable with the status filter.
- [ ] **R3 — Bounded pagination.** Filtered/searched results are presented in fixed-size pages with controls to move between pages, and the view shows where the user is (current page, total matching count).
- [ ] **R4 — URL state.** The selected discovery state (status filter, search text, page) is encoded in the URL. Opening a shared URL, or moving back/forward through browser history, restores the same table, active controls, and empty state.
- [ ] **R5 — View consistency.** The table rows, active filter/search controls, pagination controls, and empty state always reflect the selected view, including after out-of-range page clamping and after any CRUD refresh.
- [ ] **R6 — CRUD preserved within the view.** Add, update, and delete behave as today, and each mutation refreshes the page consistently with the active discovery state.
- [ ] **R7 — API compatibility.** `GET /books` without discovery parameters keeps its existing response contract, and the `PUT`/`DELETE /books/<id>` contract is unchanged.

## Scope

- Server slice: discovery selection and pagination behind `GET /books`, untouched unfiltered path, pytest coverage, API-side documentation.
- Client slice: URL-driven state, controls, table/empty state, CRUD refresh, component tests, the real-transport end-to-end check, UI-side documentation.
- Out of scope: sorting, persistence beyond the URL, changes to book fields or schema, server-side persistence (stays in-memory), new routes or pages.

## Questions and decisions

Feature-wide questions that must be answered before the plans below leave `Draft`. Recommendations are recorded; none are approved.

1. **Query contract (API + URL).** Parameter names and shape: `status` (`all` / `read` / `unread`), `q` (search text), `page` (1-based), optional `page_size` for API callers. Defaults omitted from the URL so bare `/books` is the default view. *Requirement question — changes the public API and URL contract.*
2. **Pagination bounds and out-of-range pages.** Default page size 20; optional `page_size` capped at 100; an out-of-range page returns an empty page plus total, and the client clamps to the last valid page (updating the URL). *Requirement question — API and user-visible behavior.*
3. **Pagination metadata shape.** Additive `total` / `page` / `page_size` fields on all list responses (recommended; additive fields preserve compatibility for existing consumers) versus metadata only when discovery parameters are sent. *Requirement question — API contract.*
4. **Invalid parameter handling.** Lenient fallback: unrecognized `status` treated as `all`, `page`/`page_size` clamped into range (recommended, keeps shared or garbled URLs working) versus a strict 400. *Requirement question — API behavior.*
5. **History behavior.** `push` for filter and page changes, debounced `push` for committed search text, so back/forward steps through past views. Recommended; directly serves R4. *Design decision — user-visible history.*
6. **Empty-state copy.** Keep the single existing "No books found." message for both an empty collection and no-match results (recommended, conservative) versus a distinct "no results for the current filters" variant. *Design decision — user-visible copy.*

Decided in the approved planning conversation (recorded here so they are not re-litigated):

- Filtering, searching, and paging happen **server-side**; the client never loads the full collection for a paged view.
- The work splits into a server API slice (`010`) and a client URL-driven slice (`020`, which owns the end-to-end verification); `020` depends on `010`.
- Selection logic lives in `server/query.py`; `server/app.py` keeps HTTP routing and response shaping.
- The decisive full-product check is one real-transport integration test (mounted component + axios + running Flask server), not per-side mocked checks.

## Supporting details

Facts from repository inspection (2026-11-05):

- `client/src/components/Books.vue` loads all books on mount via `getBooks()`, renders a title/author table with a `v-else` "No books found." state, and `add`/`update`/`remove` each mutate then re-fetch the full list. The component does not touch the router.
- `client/src/api/books.js` `getBooks(params)` already forwards arbitrary query parameters, so client transport needs no structural change.
- `client/src/http.js` hardcodes `baseURL: "http://localhost:5000"`. The end-to-end harness needs either that exact port or an env-overridable baseURL (same default preserves behavior).
- `client/src/router.js` uses `createWebHistory` with a single `/books` route; vue-router 4 query APIs are available.
- `server/app.py` serves an in-memory `BOOKS` list; `GET/POST /books` returns `{"status": "success", "books": [...]}` unfiltered; `PUT/DELETE /books/<book_id>` mutate by id.
- `server/query.py::list_books(books)` currently returns a shallow copy — the natural home for filter/search/pagination selection.
- `tests/conftest.py` provides a Flask `client` fixture over the global `app`; `BOOKS` is module-level state, so discovery tests must stay independent of mutations left by other tests (seeded ids are `1` read, `2` unread).
- `tests/test_books_api.py` has two tests (list status, CRUD round-trip). `client/tests/Books.spec.js` has one empty-state test with the API module mocked.
- `client/tests/books.integration.js` is only a placeholder comment and does **not** match vitest's default include pattern, so nothing collects it today. The end-to-end harness must add a collected test file and vitest configuration.
- Client devDependencies include vitest and `@vue/test-utils` but **no DOM environment package** (jsdom/happy-dom), and there is no vitest config, so mounting components may need a new dev dependency and an `environment` setting. *Assumption to verify at execution start — dependencies were not installed during planning.*
- `docs/development/index.md` states "No book-discovery specification exists." — stale once this lands. `README.md` is the only maintained overview document.

## Implementation plan

Status: Draft

Planning is recorded; execution starts only after approval and resolution of questions 1–4 (question 5–6 answers are needed before client control work).

### Design

Two end-to-end slices sharing one query contract.

**010 — Server discovery API.** `server/query.py` grows pure selection helpers: case-insensitive substring match on title or author, read-status filter, and pagination (slice plus total for the filtered set). `server/app.py` parses and validates `GET /books` query parameters per the resolved contract, calls the selection, and shapes the response with additive pagination metadata per question 3. The no-parameter path returns exactly today's body, so R7 holds by construction and by test. `PUT`/`DELETE /books/<id>` are untouched.

**020 — Client URL-driven discovery.** `route.query` becomes the single source of truth for status/search/page. `Books.vue` derives its state from the current route, watches it, fetches the matching page through the existing `getBooks(params)`, and renders table, controls, and empty state from the response plus pagination metadata. Controls write back to the URL with the history behavior from question 5; the search input keeps a local draft and pushes committed text on a debounce. When a fetch reports fewer pages than the current page, the component replaces the URL with the last valid page and refetches. CRUD keeps its mutate-then-refetch flow, now with the active query. The axios baseURL becomes env-overridable (same default) so the integration harness can boot Flask on an ephemeral port. The decisive check is a real-transport integration test — collected via vitest config — that mounts Books against the running Flask server and walks URL restore, filter/search/page changes, empty results, and a CRUD refresh. `Books.spec.js` component tests with a mocked API remain supporting evidence for control/state mapping.

### Order logic and milestones

010 comes first because 020 consumes its response contract; questions 1–4 block 010 first. 010 is a safe stopping point: an independently useful, tested, documented API with the unfiltered path intact. 020 completes the user-facing capability and owns the full-product verification and the remaining doc updates.

### Risks and the way back

- **Response-shape compatibility (010).** Additive metadata fields should not break existing consumers, but the guarantee is enforced, not assumed: an explicit unfiltered body-equality test gates the slice. Rollback: revert the response shaping; selection helpers are additive and inert without callers.
- **CRUD regression (020).** Reworking `Books.vue` around route state touches the mutation refresh paths. Mitigation: keep the mutate-then-refetch structure and rerun the existing spec plus new CRUD-refresh tests. Rollback: revert the component; the fixture keeps data in memory, so there is no migration concern.
- **Test-harness fragility (020).** Booting Flask inside the vitest run adds port and process moving parts. Mitigation: ephemeral port, env-overridable baseURL, explicit readiness wait, teardown. If the harness proves unreliable, fall back to a named manual check with its exact invocation — the full-connection check may not be waived or made conditional on harness convenience.
- **Unverified client test baseline.** The existing spec may need jsdom/happy-dom and vitest config before any component test runs. Verify the baseline first and report if it is already red.

### Implementation decisions and open questions

- Open: questions 1–6 above. Questions 1–4 are requirement-level and block 010; questions 5–6 are design-level and needed before 020's control work. Recommendations are recorded; none approved.
- Resolved: server-side selection; route query as the client's single source of truth; selection home in `server/query.py`; env-overridable axios baseURL with an unchanged default; one decisive real-transport integration test owned by 020; least-expensive evidence elsewhere (pytest at the HTTP boundary, mocked component tests as supporting only).

### Documentation

- 010 updates `README.md` with the `GET /books` discovery parameters, pagination metadata, and a compatibility note, keeping claims true in the same change as the code.
- 020 updates `README.md` with the Books page controls and URL-sharing behavior and replaces the stale "No book-discovery specification exists." line in `docs/development/index.md` with a pointer to the documented behavior. No new pages or directories; the smallest structure that serves the reader.

### Task checklist

- [ ] Execute tasks/20261105-books-page-discovery/010-server-discovery-api.md, then run `pytest` from the repo root cleanly.
- [ ] Execute tasks/20261105-books-page-discovery/020-client-url-discovery-ui.md, then run `npm test` from `client/` cleanly, including the integration test file.

### Requirement verification

- **R1, R2, R3 (server behavior)** — pytest discovery tests in `tests/test_books_api.py` through the Flask test client (real routing plus selection): each status value, title match, author match, case-insensitivity, combination, page boundaries, out-of-range page, capped page size. Deliberately not covered here: browser rendering and URL behavior (owned by 020).
- **R7 (compatibility)** — pytest asserting the unfiltered `GET /books` body matches the seeded books exactly (same fields and shape), plus the untouched existing CRUD round-trip test. Not covered: hypothetical consumers outside this repository.
- **R4, R5, R6 (product connection)** — the decisive check is 020's real-transport integration test: mounted Books component, axios, and a running Flask server, covering shared-URL restore, back/forward restoration, control/table/empty-state consistency, and CRUD refresh under an active filter and page. Mocked component tests support but do not replace it. Not covered: cross-browser manual UX checks.
- **Documentation** — README and `docs/development/index.md` changes reviewed in the same change as the code that makes them true.
