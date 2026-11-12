# Books page discovery: filter, search, pagination, URL state

Make the Books page practical for a larger collection. Users filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes stay consistent
with the selected view. Existing CRUD behavior and unfiltered API
compatibility are preserved.

Single end-to-end task: the capability spans Vue page state, URL/router state,
the client transport, and Flask data selection, and no layer delivers the
outcome on its own. This file records approved planning only; it does not
authorize execution.

## Requirements checklist

- [ ] Users can filter the Books list by read status (all / read / unread).
- [ ] Users can search books by title or author.
- [ ] Users can move through bounded pages of results.
- [ ] The current discovery state is represented in the URL and can be shared and restored, including via browser back/forward.
- [ ] The table, active controls, empty state, browser navigation, and CRUD refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior is preserved.
- [ ] Parameterless `GET /books` keeps its current response shape.
- [ ] Maintained documentation describes the implemented discovery behavior, updated in the same change as the behavior (per `AGENTS.md` documentation policy).

## Questions and decisions

Open items — answers change public behavior or the response contract; each is
restated with tradeoffs in the plan's closing decisions section:

- **API contract for parameterized requests.** Recommended: extend `GET /books`
  with optional `read`, `search`, `page`, `page_size` and add pagination
  metadata to parameterized responses. This extends the public API and needs
  approval.
- **Search semantics.** Assumed case-insensitive substring match on title or
  author. Open confirmation.
- **Page size default and bounds.** Open; affects the URL contract and
  pagination metadata.

## Supporting details

Facts verified in the repository:

- `client/src/components/Books.vue` fetches the full collection on mount and
  after every add/update/remove; it renders a two-column table or the
  "No books found." empty state. No filter, search, pagination, or query
  handling exists.
- `client/src/api/books.js` already forwards optional query parameters from
  `getBooks(params)`; CRUD helpers are unaffected.
- `client/src/router.js` uses `createWebHistory` with a single `/books` route;
  no query state is read or written today.
- `server/app.py` serves the full in-memory `BOOKS` list as
  `{status: "success", books: [...]}` for `GET /books`; `POST /books` appends
  the payload; `PUT/DELETE /books/<id>` mutate in place.
- `server/query.py:list_books(books)` returns a shallow copy of the list — the
  natural seam for server-side selection.
- Coverage today: `client/tests/Books.spec.js` mocks the API and asserts only
  the empty state; `client/tests/books.integration.js` is an empty placeholder
  ("No production transport integration coverage exists yet.");
  `tests/test_books_api.py` asserts status codes for bare list and CRUD.
- Stack: Vue 3, vue-router 4, axios; Flask; vitest with @vue/test-utils; pytest.
- `BOOKS` is module-global, so state persists across Flask tests unless reset.
- Maintained documentation today is the one-line root `README.md` and
  `docs/development/index.md`, which states no book-discovery specification
  exists. Guidance for documentation decisions lives in
  `docs/development/documentation.md`.

## Implementation plan

Status: Draft

### Design

Treat the URL query string as the source of truth for discovery state. The
Books page derives `{read, search, page, page_size}` from the route query on
initial load and on browser navigation, renders the controls, table, pagination
bounds, and empty state from that state, and rewrites the URL when the user
changes a control. Fetches go through `getBooks(params)` so selection happens
server-side before the response is returned.

API contract: `GET /books` accepts optional `read`, `search`, `page`,
`page_size`. Parameterless requests keep the exact current `{status, books}`
response. Parameterized requests keep `{status, books}` and add pagination
metadata (total matching count, current page, page size) so the client can
bound navigation. Exact metadata field names are an implementation decision
recorded during execution. Search is case-insensitive substring match on title
or author; `read` accepts the boolean filter values; out-of-range `page`
resolves to the nearest valid page rather than an error, and invalid parameter
values fall back to defaults. CRUD routes and payloads are untouched.

Consistency rules: after add/update/remove, the page reloads with the current
URL-derived selection instead of resetting to the full list; if the mutation
shrinks results past the current page, the client reconciles to the last valid
page and rewrites the query. Rapid URL changes supersede in-flight fetches so
the rendered table always reflects the latest query; the empty state
distinguishes "no books at all" from "no results for this selection" only if it
does not add API surface beyond the approved contract.

### Order logic and risks

Sequence: (1) server-side selection with API tests — a self-contained,
testable milestone and safe stopping point; (2) page state, URL
synchronization, controls, and CRUD-refresh consistency with component
coverage; (3) production-path integration verification and documentation, which
must land in the same change as the behavior they describe. Server selection
precedes UI work because the UI depends on the contract; integration and
documentation come last because they verify and describe the completed path.

Risks and way back: `BOOKS` is module-global, so server tests must reset seed
data between tests to stay independent; rapid query changes can race fetches,
so requests must be keyed/superseded by the latest query; deletions can leave
an out-of-range page, covered by the reconciliation rule. Blast radius is
limited to the Books page, the parameterized `GET /books` path, and new query
handling; CRUD endpoints and the parameterless response are untouched. Rollback
is reverting the discovery additions (page controls, query sync, parameterized
selection); the preserved contracts make that a clean revert.

### Implementation decisions and open questions

- **Extend `GET /books` rather than adding a discovery endpoint** — the client
  helper already forwards params, one route keeps CRUD and compatibility
  surface minimal, and the parameterless response is preserved byte-for-byte.
  Tradeoff: a separate endpoint would avoid touching the existing route but
  adds a second transport path and diverges from the existing helper.
- **URL query as the single source of truth** — shareable, restorable, and
  back/forward come from router state instead of duplicated component state.
  Tradeoff: every control change writes history entries; if history spam becomes
  a problem, debounce replaces the current entry rather than pushing a new one
  (implementation detail, decided during execution).
- Open questions carried from above: approval of the parameterized contract
  and metadata fields, search semantics (assumed case-insensitive substring),
  page size default and bounds. These change public behavior; confirm before or
  at execution start.
- "All / read / unread" is the status filter's value space; empty search and
  page 1 are omitted from the URL so the canonical unfiltered URL stays
  `/books`.

### Documentation

Update maintained documentation with the implemented controls, URL behavior,
and query-parameter contract in the same change. The repo's only maintained
pages are the root `README.md` and `docs/development/index.md`; place the
user-facing controls and URL behavior with the client and the API contract with
the server, choosing the smallest structure from those existing pages — no
placeholder pages or directories. New public claims appear only alongside the
code that makes them true. (Per `docs/development/documentation.md`, this is a
behavior change with new public claims, so structure guidance was read and
followed.)

### Task checklist

- [ ] Implement server-side selection in `server/query.py`/`server/app.py`: `read` filter, title/author search, bounded pagination; parameterless response unchanged.
- [ ] Add API tests: filter, search, pagination boundaries (first/last/out-of-range/empty result), invalid parameters, and parameterless compatibility.
- [ ] Derive discovery state from the route query on load and navigation; write the query on control changes (`Books.vue`, `router.js`).
- [ ] Render read-status filter, search input, and pagination controls consistent with the URL state.
- [ ] Keep CRUD refreshes on the current selection; reconcile out-of-range pages after mutations.
- [ ] Supersede in-flight fetches on rapid query changes.
- [ ] Component tests with real vue-router: URL restoration, back/forward, controls, both empty-state variants, CRUD-refresh consistency.
- [ ] Production-path integration check named in Requirement verification.
- [ ] Documentation updated in the same change as the behavior.

### Requirement verification

- Filter, search, pagination, bounded navigation: pytest through the Flask test
  client (HTTP boundary) for selection correctness, boundaries, and invalid
  values; component tests assert rendered rows, controls, and bounds for
  representative combined selections. Does not cover real transport.
- URL share/restore and browser navigation: component test mounting Books with
  real `createWebHistory` router — load with a shared query and assert restored
  state, change controls and assert the URL updates, drive back/forward and
  assert rendered state matches. Does not cover cross-browser history quirks.
- CRUD refresh consistency and the decisive end-to-end connection: one named
  check through the actual production path — fill the empty
  `client/tests/books.integration.js` with a run that mounts the real Books
  component with its real router and real axios client against a live Flask
  server with seed data, then drives filter/search/page, performs a mutation
  through the UI, and asserts table, URL, and empty state afterwards. Exact
  invocation recorded at execution. Component tests with a mocked API plus
  Flask route tests do not satisfy this connection on their own.
- Compatibility: existing `tests/test_books_api.py` and
  `client/tests/Books.spec.js` still pass unmodified; add one assertion that a
  parameterless `GET /books` body matches the current `{status, books}` shape.
  This proves the unfiltered contract, not filtered behavior.
- Documentation: the updated page describes the implemented behavior and is
  part of the same reviewed change; verified by reading the published page
  against the implementation.

### Additional implementation verification

- Reset `BOOKS` between server tests and confirm tests are order-independent
  (module-global state risk).
- Exercise rapid successive query changes and a delete that empties the final
  page, asserting no stale table render and valid reconciliation — the two
  named race/reconciliation risks.
