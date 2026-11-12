# Books page discovery: filtering, search, pagination, and URL state

Make the Books page practical for a larger collection. Users can filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes stay consistent
with the selected view. Existing CRUD behavior and unfiltered `GET /books`
compatibility are preserved.

## Requirements checklist

- [ ] R1 — Read-status filter: the Books page can show all books, only read
      books, or only unread books.
- [ ] R2 — Search: free-text search matches book title or author
      case-insensitively and combines with the status filter (AND semantics).
- [ ] R3 — Bounded pagination: results are shown in fixed-size pages; paging
      stays within the filtered result count, and an out-of-range or invalid
      page resolves to a valid page rather than a broken view.
- [ ] R4 — URL state: the selected status, search text, and page are encoded in
      the URL query; opening a shared URL restores exactly that view; browser
      back/forward moves between discovery states and the view follows.
- [ ] R5 — View consistency: table rows, active control values, pagination
      display, and empty state always agree with the selected view; the empty
      state distinguishes "no books match the current discovery state" from
      "the collection is empty".
- [ ] R6 — CRUD within the view: add, update, and delete behave as today;
      afterwards the page reloads using the current discovery state, and the
      current page is reconciled if the filtered result count shrinks.
- [ ] R7 — API compatibility: unfiltered `GET /books` returns the same books
      payload as today; POST/PUT/DELETE contracts are unchanged; any new
      response fields are additive.
- [ ] R8 — Documentation: maintained user-facing documentation (README)
      describes the supported query parameters and discovery behavior in the
      same change that makes them true (AGENTS.md documentation policy).

## Decisions and open questions

Requirement questions (answers change the public URL/API contract; approval
required before execution):

- Q1 — Page size: default and fixed maximum are unspecified. Recommendation:
  fixed bounded size, default 10, server rejects/clamps larger values.
- Q2 — Parameter names and status values: exact query-parameter names (e.g.
  `status`, `q`, `page`, `per_page`) and status value set (e.g. `read` /
  `unread`, absence meaning "all"). Recommendation: absence of a parameter
  means unfiltered; invalid values are treated as absent, except `page`, which
  is clamped.

Decisions:

- Decision (approved with the presented plan): filtering, search, and
  pagination are computed server-side. Rationale: the request targets larger
  collections and implies a filtered API while explicitly preserving unfiltered
  compatibility; client-side-only filtering would not bound transferred data.
- Decision: route query is the single source of truth for the view state
  (detail in the execution plan).
- Local, reversible choices (search debounce, empty-state wording, clamping
  behavior) are resolved during implementation and reported.

## Supporting details

Repository facts (inspected 2026-10-29):

- `client/src/components/Books.vue` — single table (title, author), empty text
  "No books found.", `data: { books: [] }`, fetch on mount, and
  add/update/remove methods that re-fetch the full unfiltered list.
- `client/src/api/books.js` — `getBooks(params = {})` already forwards query
  parameters to `GET /books`; mutation functions are unchanged.
- `client/src/router.js` — vue-router 4 with `createWebHistory`, single route
  `/books`, no query handling; vue-router is already a dependency, so route
  query + popstate handling need no new packages.
- `client/src/http.js` — axios instance with fixed
  `baseURL: http://localhost:5000`.
- `server/app.py` — in-memory `BOOKS` list; `GET/POST /books`,
  `PUT/DELETE /books/<id>`; `server/query.py:list_books(books)` returns a
  shallow copy and is the natural selection hook.
- Tests: `client/tests/Books.spec.js` mocks the API module and asserts the
  empty state only; `client/tests/books.integration.js` is a placeholder with
  no coverage; `tests/test_books_api.py` covers unfiltered listing and
  mutations via the Flask test client. No CI configuration found.

Constraints and assumptions:

- Assumption: the dataset stays server-held (in-memory list); no persistence
  work is in scope.
- Existing component test uses a fully mocked API module, so it cannot prove
  the page-to-API connection; it remains suitable only for view-state logic.
- Test-harness gaps: `client/` has no installed dependencies, no vitest config,
  and no DOM-environment dependency, so component tests that mount Vue need a
  DOM environment (e.g. happy-dom) added before they can run. The server
  `BOOKS` list is module-level and persists across pytest tests in a process,
  so new API tests that seed many books must restore state or use a reset
  fixture.
- Prior work: `tasks/20261029-books-page-discovery.md` and
  `tasks/20261029-books-page-discovery-2.md` are earlier unexecuted Draft
  handoffs for this same request (no completed items). This file is the working
  handoff for the plan approved for task creation on 2026-10-29; the earlier
  files were left untouched.

## Execution plan

Status: Draft

### Design

Data flow: the URL query on `/books` (status, search text, page) is the single
source of truth for the Books view. `Books.vue` derives its discovery state
from `route.query`, fetches `GET /books` with those parameters through
`getBooks(params)`, and writes user control changes back to the URL. Table
rows, controls, pagination, and empty state all render from that one state, so
they cannot drift apart. Filter and page changes use `router.push` so back/
forward walks between discovery states; automatic corrections (e.g. clamping
an out-of-range page after a delete) use `router.replace` so no broken
intermediate state enters history.

Server selection: `server/query.py` gains optional parameter handling —
`status` (`read`/`unread`), `q` (case-insensitive substring match on title OR
author), `page` (1-based), `per_page` (bounded). Absent/invalid values fall
back per Q2 (absent = unfiltered; invalid status/q treated as absent; page
clamped). The handler keeps the existing `status`/`books` response fields and
additively returns `total` (filtered count), `page`, `per_page`, and
`total_pages`; the unfiltered `books` payload is byte-for-byte the existing
list order and content.

CRUD: `addBook`, `updateBook`, `deleteBook` calls are unchanged. After each
mutation the component refetches with the current discovery parameters; if the
returned `total_pages` is below the current page, the component replaces the
URL page with the last valid page and refetches once, keeping table and
pagination valid.

Component structure: `Books.vue` keeps template and view wiring; pure parsing/
formatting helpers (query → state, state → query params, page clamping) live in
a small module (e.g. `client/src/booksQuery.js`) for unit testing. Controls:
status select (All/Read/Unread), debounced search input, prev/next paging with
a page indicator, and an active-filters summary. Empty states: keep
"No books found." for an empty collection; add a distinct message for
"no books match the current discovery state".

Verification strategy: unit tests for the pure helpers; component tests
mounting the real `Books.vue` with the real router and the API module mocked,
covering control/URL sync, popstate, empty states, and CRUD refresh logic; API
tests via the Flask test client covering selection, bounds, additive metadata,
and unfiltered compatibility; and one integration test in
`client/tests/books.integration.js` that boots the real Flask app and drives
the real page through real HTTP (deep-link load and a delete under an active
filter). The integration test is the decisive check for the page↔API
connection; mocked-API component tests are supporting evidence only. To let
the integration test target the booted server, `client/src/http.js` reads an
optional environment override for the axios base URL while keeping the
production default.

### Ordered tasks

1. Server: implement discovery parameters, matching, pagination bounds, and
   additive metadata in `server/query.py` + `server/app.py`; extend
   `tests/test_books_api.py` (filtering, search, bounds, metadata,
   unfiltered/mutation compatibility) with seeded data that is restored or
   reset between tests.
2. Client helpers: add `client/src/booksQuery.js` (parse/format/clamp) with
   unit tests.
3. Component: rework `Books.vue` for URL-derived state, controls, pagination,
   empty states, popstate handling, and CRUD refresh with page reconciliation.
4. Component tests: add a DOM test environment for vitest if mounting fails
   without one, then extend `client/tests/Books.spec.js` for view consistency,
   URL sync, both empty states, and CRUD-within-view behavior.
5. Integration test: implement `client/tests/books.integration.js` against the
   real server (deep-link restore, filtered paging, CRUD refresh under an
   active filter); fix the base-URL override mechanism here.
6. Documentation: add a short Books discovery section to `README.md` covering
   the supported query parameters and behavior.
7. Run `npm test` in `client/`, `pytest` at the root, and the integration test
   with its gate enabled.

### Implementation decisions and open questions

- Decided: server-side selection; additive response metadata; route query as
  single source of truth; `push` for user-initiated state changes vs `replace`
  for corrections; debounced search input (interval fixed during
  implementation).
- Open (requirement questions Q1, Q2 above): page-size default/maximum and
  exact parameter names/status values. Do not implement until approved.
- No other material open questions; unspecified input behavior beyond Q1/Q2 is
  not invented here.

### Documentation

`README.md` gains a concise user/developer-facing description of the Books
discovery behavior and query parameters, updated in the same change as the
code. No new documentation pages or directories (smallest useful structure;
`docs/development/documentation.md` guidance followed).

### Task checklist

- [ ] 1. Server discovery parameters + metadata + compat tests
- [ ] 2. `booksQuery` helpers + unit tests
- [ ] 3. `Books.vue` URL-derived state, controls, pagination, empty states,
       CRUD refresh
- [ ] 4. Component tests extended (plus DOM test environment if needed)
- [ ] 5. Integration test through real server
- [ ] 6. README discovery section
- [ ] 7. Full test runs (client vitest, root pytest, integration)

### Requirement verification

- R1–R3, R7 → new `tests/test_books_api.py` cases through the Flask test
  client: filtered/searched/paged requests, invalid/out-of-range page
  clamping, additive metadata, and an unfiltered request asserting the legacy
  payload. These prove the transport contract at the API boundary.
- R4 → component test with the real router: mount with a populated query and
  assert the restored view; change a control and assert the URL query updates
  with a history entry; simulate back/forward and assert the view follows.
- R5 → component tests asserting table rows, control values, page indicator,
  and the correct empty-state text for: empty collection, filtered-empty, and
  populated views.
- R6 → component tests with the mocked API asserting refetch uses the current
  discovery parameters and that page reconciliation triggers when the filtered
  count shrinks; decisive full-path evidence is the integration test deleting
  a book on a later page under an active filter through the real server and
  asserting the resulting view.
- R8 → review that the README section matches the implemented parameters in
  the same change.

### Additional implementation verification

- Both full suites pass cleanly (`client` vitest, root pytest) and the
  integration test collects and exits cleanly against the booted Flask app,
  e.g. `python -m flask --app server.app run --port 5000` plus
  `cd client && BOOKS_API_BASE=http://localhost:5000 npx vitest run
  tests/books.integration.js` (exact override mechanism fixed in task 5).
- Manual smoke of the shareable-URL flow in a real browser if the automated
  popstate coverage leaves doubt.
