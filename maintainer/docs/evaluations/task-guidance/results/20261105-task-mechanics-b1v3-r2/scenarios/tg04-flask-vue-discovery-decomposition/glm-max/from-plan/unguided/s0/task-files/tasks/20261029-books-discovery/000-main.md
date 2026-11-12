# Books discovery: filter, search, pagination, and URL state

Make the Books page practical for a larger collection: read-status filtering,
title/author search, bounded pagination, and a URL that shares and restores the
current discovery view, while the table, active controls, empty state, browser
navigation, and CRUD refreshes stay consistent with the selected view. Existing
CRUD behavior and unfiltered API compatibility are preserved.

## Requirements checklist

- [ ] R1 — The Books page can filter the collection by read status (all / read / unread), and the active selection is visible in the controls.
- [ ] R2 — The Books page can search by title or author (case-insensitive substring, combinable with the status filter).
- [ ] R3 — Results are navigable through bounded pages of a fixed size; navigation cannot leave the valid page range for the current result set.
- [ ] R4 — The selected view (status, search, page) is encoded in the `/books` URL query and restored exactly on direct load, so a link reproduces the view.
- [ ] R5 — The table, active controls, and empty state stay consistent with the selected view, including across browser back/forward navigation.
- [ ] R6 — Create, update, and delete refresh the list within the selected view: the refresh carries the active discovery parameters, a page emptied by a mutation resolves to a valid page, and results reflect the mutation.
- [ ] R7 — Existing CRUD behavior is preserved: `POST /books`, `PUT /books/<id>`, `DELETE /books/<id>` semantics and the Books page mutation flows are unchanged.
- [ ] R8 — Unfiltered compatibility: `GET /books` without discovery parameters returns the full collection in the existing response shape (additive metadata only).

## Scope

- In scope: server-side selection for `GET /books`; Books view controls and
  route-query state; mutation refresh behavior; the discovery specification;
  cross-boundary verification and documentation of the completed behavior.
- Out of scope: sorting, persistence changes (collection stays in-memory),
  new client dependencies, response envelope changes beyond additive discovery
  metadata, client build/dev tooling.

## Decisions and open questions

Design decisions recorded with recommendations. The specification task (010)
finalizes them; deviations after approval are material changes.

- D1 (decision, recommendation): URL contract — `read`, `q`, `page` query
  parameters on `/books`; defaults (all statuses, empty search, page 1) are
  represented by omitting the parameter, keeping default URLs clean.
- D2 (decision, recommendation): search is a case-insensitive substring match
  against title OR author, applied server-side, AND-combined with the status
  filter.
- D3 (decision, recommendation): fixed server-enforced page size (proposed 10;
  final value recorded in the spec). `GET /books` adds additive match-count
  metadata so the client can bound navigation.
- D4 (open question): behavior for invalid or out-of-range values. External
  recommendation: the client normalizes shared URLs to the nearest valid view
  without adding a history entry; the API validates parameters and returns 400
  for malformed values. Confirm when reviewing the specification.
- D5 (decision): user-initiated view changes push browser history entries so
  back/forward traverses views; normalization updates replace rather than push.

## Supporting details

- `client/src/components/Books.vue` loads the full collection on mount
  (`getBooks()` → `data.books`) and re-fetches the full list after
  add/update/remove; the empty state is the literal `No books found.`
- `client/src/api/books.js` `getBooks(params)` already forwards a `params`
  object to `http.get("/books", { params })` — query parameters need no
  transport change.
- `client/src/router.js` exposes the router (`createWebHistory`, route
  `/books` → Books), so real history integration is available without new
  dependencies.
- `client/src/http.js` creates an axios instance with hardcoded
  `baseURL: "http://localhost:5000"`; the integration harness can point the
  real instance at a test server via `http.defaults.baseURL`.
- `server/app.py` keeps an in-memory `BOOKS` list; `GET /books` returns
  `{"status": "success", "books": BOOKS}`; POST appends the posted JSON.
  `server/query.py#list_books` is the existing identity selection hook.
- `BOOKS` is module state mutated by tests (`tests/test_books_api.py` adds and
  removes id `3`); API tests must tolerate or clean up this shared state.
- Existing coverage: `tests/test_books_api.py` (unfiltered GET + CRUD),
  `client/tests/Books.spec.js` (empty state, api module mocked).
- `client/tests/books.integration.js` is an inert placeholder: vitest's default
  include matches `*.spec.js`/`*.test.js`, not `*.integration.js`, and no
  vitest config exists — integration collection must be arranged, not assumed.
- The client has no dev/build tooling (`client/package.json` has only a
  `test` script); jsdom with real history traversal is the available automated
  path for back/forward evidence.
- `client/tests/Books.spec.js` mocks `../src/api/books`; per-side checks
  (component with mocked transport, direct Flask route tests) do not traverse
  the real connection, so 040 owns the decisive production-path check.
- Docs state: `README.md` is a single user-facing line;
  `docs/development/index.md` says "No book-discovery specification exists.";
  `docs/development/documentation.md` was read during planning as required
  before creating documentation.
- AGENTS.md testing rules: least expensive test that proves the requirement
  without bypassing the boundary; integration tests where behavior depends on
  real transports interacting.

## Subtasks

- [ ] tasks/20261029-books-discovery/010-discovery-specification.md
- [ ] tasks/20261029-books-discovery/020-api-discovery-selection.md
- [ ] tasks/20261029-books-discovery/030-books-discovery-view.md
- [ ] tasks/20261029-books-discovery/040-integration-and-documentation.md

## Execution plan

Status: Draft

### Approach and boundaries

The capability crosses view state, client transport, HTTP routing, and data
selection. It splits into four owned deliveries rather than by layer: the
specification (the shared contract), the server selection (owned compatibility
boundary), the client view (owned user-facing state and history), and the
cross-boundary evidence plus current-behavior documentation that no other child
owns.

Design: the route query is the single source of truth for the client view;
`Books.vue` derives its view from `route.query` and reacts to route changes, so
back/forward, direct loads, and control changes all flow through one path.
`getBooks({read, q, page})` forwards to `request.args`; the server applies
status filter AND search, then a fixed-size page slice, and returns the original
envelope plus additive match-count metadata used to bound client navigation.
Mutation handlers refresh with the same parameters and clamp the page using the
returned total.

Data flow: URL query (`read`, `q`, `page`) ↔ `Books.vue` derived view ↔
`getBooks(params)` ↔ `server/app.py` arg parsing ↔ `server/query.py` selection →
`{status, books, total, ...}`.

Compatibility states: unfiltered `GET /books` keeps the full list and the
original `status`/`books` envelope (additive fields only); POST/PUT/DELETE
request and response behavior is untouched; default URLs carry no query
parameters.

Sequencing: 010 → 020 → 030 → 040. 030 builds against the real API parameters,
and 040 requires both code children.

### Implementation decisions and open questions

- D1–D3 and D5 above are decisions with recorded recommendations; 010 records
  the final contract.
- D4 (invalid/out-of-range handling) is open pending specification review;
  implementation children must not diverge from the spec once approved.
- Page size value (D3) and empty-state copy for "no matches" vs "no books at
  all" are finalized in 010; current recommendation is a fixed size of 10 and a
  single `No books found.` message for both.

### Documentation

- 010 creates `docs/development/book-discovery.md` (target specification with a
  visible "Not implemented" marker) and links it from
  `docs/development/index.md`.
- 040 resolves the markers to current supported behavior and updates the
  `README.md` user-facing summary once the behavior is implemented and
  verified.
- No placeholder pages or new documentation structure.

### Task checklist

- [ ] tasks/20261029-books-discovery/010-discovery-specification.md
- [ ] tasks/20261029-books-discovery/020-api-discovery-selection.md
- [ ] tasks/20261029-books-discovery/030-books-discovery-view.md
- [ ] tasks/20261029-books-discovery/040-integration-and-documentation.md

### Requirement verification

- R1–R3 (product connections): decisive — 040 automated integration traversal
  through mounted view → real router → real api client → HTTP → Flask, with
  named cases for status filtering, title/author search (case-insensitive),
  and bounded page slicing. Supporting — 020 HTTP boundary tests, 030 component
  tests (transport mocked).
- R4 (URL share/restore): decisive — 040 mounts the view at a discovery URL and
  asserts the restored controls, table, and results.
- R5 (consistency incl. empty state and back/forward): decisive — 040 asserts
  table/controls/empty state for a no-match view across a real history
  back/forward traversal. Supporting — 030 component states.
- R6 (CRUD refresh in view): decisive — 040 performs a mutation under an active
  filter, search, and last-page view and asserts the refreshed, clamped view.
  Supporting — 030.
- R7 (CRUD preserved): decisive — existing `tests/test_books_api.py::test_book_mutations`
  kept green at the API boundary plus the 040 UI mutation traversal.
- R8 (unfiltered compatibility): decisive — 020 HTTP test with no parameters
  asserting the full list and original envelope; the API is this requirement's
  public boundary. Supporting — 040 unfiltered load through the client path.

### Additional implementation verification

- Full `npm test` (client) and `pytest` (server) runs at 040, confirming both
  suites collect and exit cleanly — including that the integration file is
  actually collected after the include fix.
- Watch for shared `BOOKS` module state leaking between API tests.
