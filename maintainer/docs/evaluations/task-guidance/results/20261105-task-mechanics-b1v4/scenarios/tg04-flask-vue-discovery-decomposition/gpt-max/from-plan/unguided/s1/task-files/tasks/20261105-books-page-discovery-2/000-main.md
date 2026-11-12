# Books page discovery: filter, search, bounded pagination, URL state

Make the Books page practical for a larger collection: read-status filtering, case-insensitive title/author search, bounded pagination, and shareable/restoreable URL state. The table, active controls, empty state, browser navigation, and CRUD refreshes must stay consistent with the selected view, while existing CRUD behavior and unfiltered `GET /books` compatibility are preserved. Planning only — execution requires plan approval and resolution of the open questions below.

## Requirements checklist

- [ ] **R1 — Read-status filter.** The Books page can filter books by read status (all / read / unread).
- [ ] **R2 — Title/author search.** The Books page can search by title or author; matching is case-insensitive and combinable with the status filter.
- [ ] **R3 — Bounded pagination.** Matching results are presented in fixed-size pages with controls that cannot move outside the available result set, and the view shows the current position (page and total matching count).
- [ ] **R4 — URL share/restore.** The selected discovery state (status, search text, page) is encoded in the URL. Opening a shared URL directly, or moving back/forward through browser history, restores the same table, active controls, and empty state.
- [ ] **R5 — View consistency.** Table rows, active filter/search controls, pagination controls, and the empty state always reflect the selected view — including after out-of-range page clamping and after any CRUD refresh.
- [ ] **R6 — CRUD preserved within the view.** Add, update, and delete behave as today, and each mutation refreshes the page consistently with the active discovery state.
- [ ] **R7 — Unfiltered API compatibility.** `GET /books` without discovery parameters keeps its existing response contract, and the `POST`/`PUT`/`DELETE` book contracts are unchanged.
- [ ] **R8 — Documentation.** Maintained documentation (`README.md`, `docs/development/index.md`) describes the supported discovery behavior and API parameters, updated in the same change as the code that makes the claims true (per the repository's documentation policy).

## Scope

- Server slice: discovery selection and pagination behind `GET /books`, untouched unfiltered path, pytest evidence, API-side documentation.
- Client slice: URL-driven state, controls, table/empty state, CRUD refresh within the view, component tests, the decisive real-transport end-to-end check, UI-side documentation.
- Out of scope: sorting, persistence beyond the URL, changes to book fields or schema, server-side persistence (stays in-memory), new routes or pages, and fixing unrelated existing defects (for example the `PUT`/`DELETE` behavior on unknown ids).

## Questions and decisions

Open questions blocking implementation. Recommendations are recorded; none are approved. Answers go here as decisions once given.

1. **Query contract (API + URL).** Parameter names and encoding: `status` (`all` / `read` / `unread`, omitted from the URL when `all`), `q` (search text), `page` (1-based), plus an optional API-side `page_size`. Defaults are omitted from the URL so bare `/books` remains the default view. *Requirement question — changes the public API and URL contract.*
2. **Pagination bounds and out-of-range pages.** Default page size 20; an out-of-range page returns an empty page plus a truthful total, and the client clamps to the last valid page (replacing, not pushing, the URL). *Requirement question — API and user-visible behavior.*
3. **Pagination metadata shape.** Discovery responses add `page`, `page_size`, and `total` fields; the no-parameter response body stays exactly today's `{status, books}` so compatibility holds by construction and by test. *Requirement question — API contract.*
4. **Invalid parameter handling.** Lenient normalization (unrecognized `status` treated as `all`, garbled `page` clamped into range) versus a strict 400. Recommendation: lenient, so a shared or hand-edited URL never renders an error screen. *Requirement question — API behavior.*
5. **History behavior.** `push` for filter and page changes, debounced `push` for committed search text, `replace` for clamp/normalization, so back/forward steps through past views without history spam. *Design decision — user-visible history.*
6. **Empty-state copy.** Keep the single existing "No books found." message versus a distinct "no results for the current filters" variant when criteria are active. Recommendation: the distinct variant; the conservative alternative is equally acceptable. *Design decision — user-visible copy.*

Decided in the approved planning conversation (recorded so they are not re-litigated):

- Filtering, searching, and paging happen **server-side**; the client never loads the full collection for a paged view.
- The work splits into a server API slice (`010`) and a client URL-driven slice (`020`); `020` depends on `010` and owns the decisive end-to-end check. Verification and documentation stay inside the owning slices — no separate integration-only or documentation-only subtask.
- Selection logic lives in `server/query.py`; `server/app.py` keeps HTTP routing and response shaping.
- The decisive full-product check is one real-transport integration test (mounted component + axios + running Flask server); per-side mocked checks alone do not satisfy it and may not be waived.

## Supporting details

Repository facts from inspection (2026-11-05):

- `client/src/components/Books.vue` loads the entire list on mount via `getBooks()` and again after every successful mutation; it renders a two-column title/author table with a `v-else` "No books found." empty state. It never touches the router.
- `client/src/api/books.js` `getBooks(params = {})` already forwards arbitrary query parameters, so client transport needs no structural change; the CRUD wrappers are separate functions.
- `client/src/http.js` hardcodes `baseURL: "http://localhost:5000"`. The end-to-end harness needs an env-overridable baseURL with the same default so the production path is preserved.
- `client/src/router.js` uses `createWebHistory` with a single `/books` route. No app entry file exists (no `main.js`, `App.vue`, or `index.html`), so nothing bootstraps the router today; tests must mount the component with the router plugin directly.
- `server/app.py` serves a module-level in-memory `BOOKS` list (seeded ids `1` read, `2` unread); `GET /books` ignores query parameters and returns `{"status": "success", "books": [...]}`; `POST/PUT/DELETE` mutate by id.
- `server/query.py::list_books(books)` currently returns a shallow copy — the natural seam for selection. Selection must stay non-mutating because `BOOKS` is shared state.
- `tests/conftest.py` provides a Flask test-client fixture over the global `app`; `tests/test_books_api.py` has only a status test and a CRUD round-trip test (which cleans up after itself, so discovery tests can assert against the seeded set).
- `client/tests/Books.spec.js` mounts the component with the API module mocked and tests only the empty state. `client/tests/books.integration.js` is a comment-only placeholder and does not match vitest's default include pattern, so nothing collects it today.
- There is no vitest configuration and no DOM-environment dev dependency (jsdom/happy-dom), while the existing spec uses `mount()`. Dependencies were not installed during planning, so the client test baseline is an assumption to verify at execution start.
- `docs/development/index.md` states "No book-discovery specification exists." — stale once this lands. `README.md` (one line) is the only product-facing documentation.
- Two earlier Draft planning passes for this same request exist untracked in `tasks/20261104-books-discovery/` and `tasks/20261105-books-page-discovery/`; this directory is the active structure created from the approved plan and does not modify them.

## Implementation plan

Status: Draft

Execution starts only after plan approval and resolution of questions 1–4 (questions 5–6 are needed before `020`'s control work).

### Design

Two end-to-end slices sharing one query contract.

**010 — Server discovery API.** `server/query.py` grows pure selection helpers: read-status filter, case-insensitive substring match against title or author, and a pagination slice with the total count of the filtered set. `server/app.py` parses and normalizes `GET /books` query parameters per the resolved contract, calls the selection, and shapes the response with the additive metadata from question 3. The no-parameter path returns exactly today's body, so R7 holds by construction and is proven by an explicit body-equality test. Mutation endpoints are untouched.

**020 — Client URL-driven discovery.** `route.query` is the single source of truth for status/search/page. `Books.vue` derives fetch parameters from the current route, watches it, fetches the matching page through the existing `getBooks(params)`, and renders the table, controls, and empty state from the response plus pagination metadata. Controls write back to the URL with the history behavior from question 5; the search input keeps a local draft and pushes committed text on a debounce. When a response shows fewer pages than the current page, the component replaces the URL with the last valid page and refetches. CRUD keeps its mutate-then-refetch structure, now with the active query. The axios baseURL becomes env-overridable (same default) so the integration harness can point at an ephemeral Flask port without changing the deployment path. The decisive check is a real-transport integration test, collected via vitest configuration, that mounts Books against a running Flask server and walks shared-URL restore, back/forward, filter/search/page changes, empty results, and a CRUD refresh. Mocked-API component tests remain supporting evidence for control/state mapping.

### Order logic and milestones

010 comes first because 020 consumes its response contract; questions 1–4 block 010 first. 010 is a safe stopping point: an independently useful, tested, documented API with the unfiltered path intact. 020 then completes the user-facing capability and owns the full-product verification and the remaining documentation updates. Work may stop safely after either milestone without leaving the repository broken.

### Risks and the way back

- **Response-shape compatibility (010).** The guarantee is enforced, not assumed: an explicit unfiltered body-equality test gates the slice. Rollback: revert `server/query.py` and `server/app.py`; the helpers are inert without callers and no persisted data exists.
- **CRUD regression (020).** Reworking `Books.vue` around route state touches the mutation refresh paths. Mitigation: keep the mutate-then-refetch structure and rerun the existing spec plus new CRUD-refresh tests. Rollback: revert the component; the fixture keeps data in memory, so there is no migration concern.
- **Test-harness fragility (020).** Booting Flask inside the vitest run adds port and process moving parts. Mitigation: ephemeral port, env-overridable baseURL, explicit readiness wait, teardown. If the harness cannot traverse the full connection reliably, fall back to a named manual check recorded in `020` with its exact invocation — the full-connection check may not be waived or replaced with mocks.
- **Unverified client test baseline (020).** The existing spec may need a DOM environment and vitest config before any component test runs. Verify the baseline first and report if it is already red; fixing harness configuration is in scope as maintained test infrastructure.

### Implementation decisions and open questions

- Open: questions 1–6 above. Questions 1–4 are requirement-level and block 010; questions 5–6 are design-level and needed before 020's control work. Approval of this plan with stated answers resolves them.
- Resolved: server-side selection; route query as the client's single source of truth; selection home in `server/query.py`; env-overridable axios baseURL with an unchanged default; one decisive real-transport integration check owned by 020; least-expensive evidence elsewhere (pytest at the HTTP boundary, mocked component tests as supporting only).

### Documentation

- 010 updates `README.md` with the `GET /books` discovery parameters, pagination metadata, and a compatibility note, keeping claims true in the same change as the code.
- 020 updates `README.md` with the Books page controls and URL-sharing behavior and replaces the stale "No book-discovery specification exists." line in `docs/development/index.md`. No new pages or directories — the smallest structure that serves the reader.

### Task checklist

- [ ] Resolve questions 1–6 and record the answers as decisions in this file.
- [ ] Execute `tasks/20261105-books-page-discovery-2/010-server-discovery-api.md`; run `pytest` from the repo root cleanly.
- [ ] Execute `tasks/20261105-books-page-discovery-2/020-client-url-discovery-ui.md`; run `npm test` from `client/` cleanly, including the integration test.
- [ ] Confirm README and `docs/development/index.md` describe only behavior supported by the code.

### Requirement verification

- **R1, R2, R3 (server behavior)** — pytest discovery tests in `tests/test_books_api.py` through the Flask test client (real routing plus selection): each status value, title match, author match, case-insensitivity, combination, first/last page, out-of-range page. Deliberately not covered here: browser rendering and URL behavior, owned by 020.
- **R7 (compatibility)** — pytest asserting the unfiltered `GET /books` body matches the seeded books exactly (same fields and shape), plus the untouched existing CRUD round-trip test. Not covered: hypothetical consumers outside this repository.
- **R4, R5, R6 (product connection)** — the decisive check is 020's real-transport integration test: mounted Books component, axios, and a running Flask server, covering shared-URL restore, back/forward restoration, control/table/empty-state consistency, and CRUD refresh under an active filter and page. Mocked component tests and API tests support but do not replace it. Not covered: cross-browser manual UX checks and production-scale performance.
- **R8 (documentation)** — README and `docs/development/index.md` changes reviewed in the same change as the code that makes them true.

### Additional implementation verification

Run the full gates at the end: `pytest` from the repo root and `npm test` from `client/`, both collecting and exiting cleanly. Routine suite success supplements the requirement-specific evidence above; it does not replace the real client/API integration check.

## Subtasks

- [ ] `tasks/20261105-books-page-discovery-2/010-server-discovery-api.md` — owns the server side of R1–R3, all of R7, and the API-side documentation (R8).
- [ ] `tasks/20261105-books-page-discovery-2/020-client-url-discovery-ui.md` — owns the user-facing outcomes R1–R6 as one capability, the decisive integration check connecting client and server, and the UI-side documentation (R8).
