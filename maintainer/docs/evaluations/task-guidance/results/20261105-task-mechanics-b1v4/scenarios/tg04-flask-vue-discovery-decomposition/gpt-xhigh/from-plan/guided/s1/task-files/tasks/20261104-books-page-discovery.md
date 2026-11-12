# Books page discovery: filter, search, pagination, and URL state

Make the Books page practical for a larger collection. Users filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes stay consistent
with the selected view. Existing CRUD behavior and unfiltered API
compatibility are preserved.

## Requirements checklist

- [ ] Books can be filtered by read status.
- [ ] Books can be searched by title or author.
- [ ] Users can move through bounded pages of results.
- [ ] The current discovery state is shareable and restorable through the URL.
- [ ] The table, active controls, empty state, browser navigation, and CRUD
      refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior is preserved.
- [ ] The unfiltered `GET /books` response shape is preserved.

## Questions and decisions

- Approve the API contract for parameterized requests (recommended in the
  implementation plan below): optional `read`, `search`, `page`, and
  `page_size` query parameters, with pagination metadata added to
  parameterized responses while parameterless requests keep the current
  `{status, books}` shape. This extends the public API, so it needs approval.
- Page-size defaults and bounds, and whether search matches case-insensitively
  as a substring, are unspecified in the request and affect public behavior;
  they need a decision before the contract is fixed.
- Read-status choices are proposed as "all / read / unread"; confirm this
  matches the intended filter semantics.

## Supporting details

- `client/src/components/Books.vue` fetches the full collection on mount and
  after every add/update/remove, and renders a two-column table with a
  "No books found." empty state.
- `client/src/api/books.js` already forwards optional query parameters:
  `getBooks(params)` issues `GET /books` with `params`.
- `server/app.py` serves the full `BOOKS` list for `GET /books`, appends on
  `POST /books`, and updates/removes via `PUT`/`DELETE /books/<book_id>`.
  `server/query.py:list_books(books)` currently returns a shallow copy and is
  the natural seam for selection logic.
- `client/src/router.js` uses `createWebHistory` with a single `/books`
  route; URL query state can ride on the existing route.
- Existing coverage: `client/tests/Books.spec.js` mounts `Books` with the API
  module mocked and asserts only the empty state;
  `client/tests/books.integration.js` is a placeholder with no production
  transport coverage; `tests/test_books_api.py` asserts bare `GET /books`
  returns 200 and that create/update/delete return 200.
- Python tests run through pytest (`tests/conftest.py` builds the Flask test
  client); `pyproject.toml` declares only `flask` as a dependency.
- Documentation: no book-discovery page exists (`docs/development/index.md`
  states this). `docs/development/documentation.md` was read during planning;
  new user-facing claims must land in the same reviewed change as the
  behavior that makes them true.
- Client tooling: Vue 3.5, vue-router 4.4, axios 1.7, Vitest 2.1,
  @vue/test-utils 2.4 (`client/package.json`).

## Implementation plan

Status: Draft

Keep the capability end-to-end: discovery state spans the Books page, URL
router state, API query handling, and server-side data selection, and no
layer delivers the requested outcome independently.

### Design

Treat the URL query as the durable discovery state. Parse it on initial load
and on browser navigation, and update it when the user changes filters or
pagination. The page derives everything it renders from that state: active
controls, results, pagination bounds, and the appropriate empty state. Fetch
results from Flask with query parameters so filtering and pagination are
applied to the collection before it is returned. Preserve the existing
unfiltered route response and the existing mutation endpoints.

Component responsibilities:

- Server selection lives at the `server/query.py` seam, applied by the
  `/books` route for parameterized requests only.
- The client API layer keeps passing optional parameters through
  `getBooks(params)`.
- `Books.vue` owns deriving view state from the route query and rendering the
  controls, table, empty state, and pager from it.
- `client/src/router.js` carries the query on the existing `/books` route.

For mutations, reload using the current URL-derived selection rather than
resetting to the full collection. If a mutation makes the current page
invalid, reconcile pagination with the returned result metadata so the
displayed page and URL remain valid. Keep URL changes coordinated with
fetches so browser back/forward restores the visible results and controls.

Compatibility: parameterless `GET /books` keeps the current `{status, books}`
shape; existing `POST`/`PUT`/`DELETE` behavior is untouched.

### Order logic

Sequence by contract and dependency: first establish the query/response
contract and server selection behavior; then connect page state, URL
synchronization, controls, and refresh behavior; finally verify the complete
path and document supported behavior. Server selection must be testable
before the UI depends on it. End-to-end verification must cover the UI/API
connection, not just mocked page behavior and isolated route tests: the
decisive check for the product connection is a production-path integration
test that traverses the page, the client transport, and the Flask route
together.

### Risks and the way back

- Stale results during rapid URL changes and invalid page state after
  collection changes are the main risks. Keep the URL as the source of truth
  and test transitions (covered under additional verification below).
- Blast radius is limited to the discovery additions: the way back is to
  revert the discovery UI and parameterized API additions while retaining the
  existing CRUD routes and unfiltered response behavior.

### Implementation decisions and open questions

- Recommended contract: optional `read`, `search`, `page`, and `page_size`
  query parameters; retain the current `{status, books}` response for
  requests without parameters. For filtered/paginated requests, include
  pagination metadata so the client can bound navigation.
- Decision needed: whether this query-parameter and response-metadata
  contract is acceptable, since it extends the public API for parameterized
  requests.
- Decision needed: defaults and bounds for page size, and whether search
  should be case-insensitive substring matching. These affect public
  behavior and are not specified in the request.
- Represent "all / read / unread" as the status choices; preserve empty
  search and default page state consistently in the URL.

### Documentation

Document the supported discovery controls and URL behavior with the Books
application guidance. Update existing maintained documentation if a suitable
page is identified during implementation; do not add placeholder pages or
directories merely to complete a preferred layout. New user-facing claims
land in the same reviewed change as the behavior that makes them true.

### Task checklist

- [ ] Define and test the filtered/paginated Flask API contract.
- [ ] Implement server-side status, title/author search, and bounded
      pagination.
- [ ] Synchronize page controls, API requests, and URL query state.
- [ ] Preserve the selected view through browser navigation and CRUD
      refreshes.
- [ ] Add focused component, API, and production-path integration coverage.
- [ ] Document the implemented discovery behavior.

### Requirement verification

- Filter, search, pagination, and bounded navigation: exercise Flask query
  behavior and assert the page's rendered results and controls for
  representative combined filters; tests should cover boundary pages and
  no-result matches. This deliberately does not cover CRUD behavior or the
  unfiltered response shape, which have their own evidence below.
- URL sharing, restoration, and browser navigation: use a real Vue Router in
  component integration coverage; verify query updates and back/forward
  restoration against rendered state. Mocked-API component tests alone are
  not decisive for the end-to-end connection.
- CRUD refresh consistency: through the production page/API path, mutate
  data while a non-default selection is active and verify the refreshed
  results and URL state remain coherent.
- Compatibility: assert bare `GET /books` retains its existing response shape
  and that existing create/update/delete behavior still succeeds. This does
  not establish correctness for filtered requests; those need separate
  assertions.

### Additional implementation verification

- Verify URL-as-source-of-truth transitions: rapid consecutive query changes
  do not leave stale results rendered, and a mutation that empties or shrinks
  the current page reconciles to a valid page in both the UI and the URL.
  If this proves problematic, revert the discovery UI/API additions while
  retaining existing CRUD routes and unfiltered response behavior.
