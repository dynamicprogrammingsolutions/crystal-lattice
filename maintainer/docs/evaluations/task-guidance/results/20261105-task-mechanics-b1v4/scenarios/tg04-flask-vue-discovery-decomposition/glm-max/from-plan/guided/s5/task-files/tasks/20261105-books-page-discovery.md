# Books page discovery: read-status filter, title/author search, pagination, URL state

Make the Books page practical for a larger collection: users filter by read status, search by title or author, move through bounded pages, and share or restore the current view through the URL. The table, active controls, empty state, browser navigation, and CRUD refreshes stay consistent with the selected view; existing CRUD behavior and the unfiltered `GET /books` response are preserved.

Structure: a single end-to-end task with no subtasks. The capability spans page state, URL/router state, client transport, and server-side data selection, and no layer leaves an independently useful result on its own (per `AGENTS.md`).

## Questions and decisions

No unresolved requirement questions. The material contract decisions (query-parameter names, response metadata, page-size defaults and bounds, search matching semantics) extend the public API surface and are listed with recommendations under the plan's `### Implementation decisions and open questions`; they wait for approval before execution.

## Supporting details

- `client/src/components/Books.vue` fetches the full list on mount and after every add/update/delete, so refreshes always land on the unfiltered view. It renders title/author rows and a single "No books found." empty state.
- `client/src/api/books.js#getBooks` already forwards optional params to `GET /books`; add/update/delete do not need signature changes.
- `client/src/router.js` uses `createWebHistory` with a single `/books` route; `vue-router` 4 and `@vue/test-utils` are available for router-backed component tests.
- Flask `GET /books` (`server/app.py`) returns the whole in-memory `BOOKS` list as `{"status": "success", "books": [...]}`. POST appends, PUT merges into the matched book, DELETE removes it. `server/query.py:list_books` is an unused pass-through that can host selection logic.
- Coverage today: one Books component test (empty state, api module mocked); `client/tests/books.integration.js` is a placeholder with no production-transport coverage; `tests/test_books_api.py` covers list and mutations in-process via the `client` fixture.
- Documentation: no Books discovery documentation exists; `docs/development/index.md` states "No book-discovery specification exists.". Documentation rules live in `docs/development/documentation.md`, which must be read before any docs restructuring.
- Known server behavior (unchanged scope, recorded to avoid rediscovery): `PUT`/`DELETE` for an unknown id currently raises and yields a 500.

## Implementation plan

Status: Draft

### Design

The URL query string is the source of truth for the discovery view (status filter, search text, page). `Books.vue` derives its view state from the route query, renders the active controls from it, and issues `getBooks` with the equivalent query parameters so filtering, search, and pagination happen server-side before the list is returned. Control changes write a new query to the router, which re-triggers the fetch; initial load and browser back/forward read the query and fetch the matching view, so a shared URL restores the exact view. Parameter values equal to the defaults are omitted from the URL so plain `/books` remains the canonical default view.

The API gains optional query parameters on `GET /books` — status filter, search text, page number, page size — while parameterless requests keep today's response exactly. Parameterized requests return the selected page plus pagination metadata so the client renders correct page bounds without counting the whole collection client-side.

CRUD refreshes re-fetch using the current URL-derived selection instead of resetting to the full list. When a mutation changes the result count (for example deleting the last item of the final page), the page is reconciled against the returned metadata and the URL is updated to the valid page. The empty state distinguishes "no books match the current view" (controls still visible and active) from "no books exist".

### Order logic

Server contract and selection land first so the UI integrates against a tested API rather than a mock; page and URL integration follow; verification (including the production-path run) and documentation close. Milestones: (1) API contract green including compatibility, (2) page + URL behavior green in component tests, (3) integration run and documentation done.

### Risks and the way back

Rapid control or navigation changes can interleave fetches and show stale results; fetches are sequenced with URL transitions so the rendered view always matches the URL. Invalid pages after mutations are reconciled from the returned metadata. Blast radius is the Books page, the parameterized branch of `GET /books`, and router wiring. Rollback is dropping the parameterized branch and the page additions; CRUD endpoints and the parameterless response are untouched throughout, so a revert restores today's behavior exactly.

### Implementation decisions and open questions

Material decisions pending approval — they extend the public API, and contract tests are written against whatever is approved:

- Contract: optional `read`, `search`, `page`, `page_size` query parameters on `GET /books`; parameterless responses unchanged; parameterized responses add pagination metadata. Recommended.
- Page size: default and server-enforced maximum need confirmation; recommend a fixed default with a bounded maximum.
- Search semantics: recommend case-insensitive substring match across title and author.
- Status values: `read` / `unread`, absent meaning all, mirrored in the URL.

### Documentation

Document the supported controls, URL format, empty-state semantics, and the `GET /books` query parameters where each behavior is owned: user-facing Books page guidance in `README.md` (smallest structure; no separate site or placeholder pages), and the API parameters with the server-facing documentation if one exists at implementation time. Update any maintained doc line this work makes false (for example `docs/development/index.md`). Keep new claims in the same reviewed change as the code that makes them true, and read `docs/development/documentation.md` before any restructuring.

### Task checklist

- [ ] Define and test the parameterized `GET /books` contract, including unchanged parameterless behavior.
- [ ] Implement server-side read-status filter, title/author search, and bounded pagination.
- [ ] Implement Books page controls, parameterized fetches, and bounded pagination UI.
- [ ] Synchronize URL query with view state: share, restore on load, back/forward.
- [ ] Keep CRUD refreshes within the selected view with page reconciliation.
- [ ] Add component, API, and production-path integration coverage.
- [ ] Update maintained documentation for the new behavior.

### Requirement verification

- Filter / search / pagination (API): Flask tests asserting contents and metadata for each parameter alone and combined, plus boundary pages (first, last, out-of-range) and no-match searches. This does not cover URL or rendering.
- Page consistency (table, controls, empty states, page bounds): component tests mounting with a real router, asserting rendered rows, control state, and empty-state variants for representative combined views. The api module is mocked here, so this does not prove server behavior.
- URL sharing, restoration, back/forward: component tests driving control changes to query updates and navigation to restored views — the decisive URL round trip goes through the real router.
- Production connection: one integration run (filling `client/tests/books.integration.js`) that starts the real Flask app and drives the real axios client, and where feasible the mounted page, through filter → search → page → mutate → refresh, asserting results and URL stay coherent. This is the check that traverses the real components together; if the harness cannot host it, report it as blocked rather than substituting more mocked tests.
- Compatibility / regression: existing `tests/test_books_api.py` and `client/tests/Books.spec.js` still collect and pass; the bare `GET /books` response is asserted unchanged.

### Additional implementation verification

- Stale-response race: rapid successive view changes end with rendered results matching the final URL.
- Page reconciliation: deleting the only item on the last page, and adding into a filtered view, leaves a valid page and a coherent URL.
- Defaults pinned: once approved, at least one test pins the page-size default and search semantics so accidental changes surface.
