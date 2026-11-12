# Books Collection Discovery

Plan the Books page capability for read-status filtering, title/author search,
bounded pagination, and shareable URL state, while preserving CRUD behavior
and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can move through bounded pages of results.
- [ ] The current discovery state can be shared and restored through the URL.
- [ ] The table, active controls, empty state, browser navigation, and CRUD
  refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior and the unfiltered `GET /books` response shape
  are preserved.

## Questions and decisions

- **API contract:** Recommended optional `read`, `search`, `page`, and
  `page_size` query parameters, with pagination metadata on parameterized
  responses and the existing shape retained for parameterless requests.
  Confirm this public contract before implementation.
- **Search semantics:** Confirm whether matching should be case-insensitive
  substring search over title and author.
- **Pagination bounds:** Confirm the default and maximum page size.
- **URL representation:** Use all/read/unread status choices; decide how
  default state is represented and how malformed or out-of-range URL values
  are handled before implementation.

## Supporting details

- `client/src/components/Books.vue` currently fetches the full list on mount
  and after add/update/remove, and renders a two-column table or
  "No books found."
- `client/src/api/books.js` already forwards optional parameters through
  `getBooks(params)`.
- `server/app.py` returns `{status, books}` for `GET /books`; `POST`, `PUT`,
  and `DELETE` provide current CRUD behavior.
- `server/query.py:list_books(books)` currently returns a shallow copy.
- `client/src/router.js` uses Vue Router history mode with a single `/books`
  route.
- Existing client component coverage asserts only the empty state.
  `client/tests/books.integration.js` has no production transport coverage.
  Flask tests cover the basic list and mutation status codes.
- Documentation guidance is in `docs/development/documentation.md`; there
  is no Books discovery user guide.

## Implementation plan

Status: Draft

### Design

Keep this capability end-to-end because the user-visible result depends on
coordinated URL state, page rendering, client requests, and server-side
selection. Treat the URL query as the durable discovery state: initialize from
it, reflect control changes in it, and restore results and controls on browser
navigation. Render active controls, results, pagination bounds, and the empty
state from that selected state.

Extend server-side `GET /books` selection for read status, title/author search,
and pagination. Preserve the current response shape for parameterless requests
and existing mutation endpoints. Parameterized responses need agreed
pagination metadata so the client can determine result counts and page bounds.
Continue using `getBooks(params)` for client requests.

After CRUD operations, reload using the current URL-derived selection rather
than resetting to the full list. If a mutation makes the current page invalid,
reconcile the rendered page and URL using the agreed API contract. Coordinate
fetches with URL changes so an outdated response cannot replace the current
view.

### Order logic and risks

First settle the public query/response contract and establish server selection
with API tests. Then connect URL-driven page state, controls, and CRUD refresh
behavior. Finally verify the complete page-to-transport-to-Flask path and
document supported behavior. This order lets server behavior be validated
before the UI depends on it; the production-path check must traverse the actual
components and transport rather than rely only on mocked page and isolated
route tests.

The primary risks are stale results during rapid URL changes and invalid page
state after mutations. Test both explicitly. The blast radius is limited to
Books discovery and parameterized list requests; the rollback path is to
revert discovery additions while retaining existing CRUD behavior and the
unfiltered response contract.

### Implementation decisions and open questions

- Recommended contract: optional `read`, `search`, `page`, and `page_size`
  parameters; parameterless `GET /books` retains `{status, books}`, while
  parameterized responses add pagination metadata. Confirm before coding.
- Confirm search matching semantics and page-size default and bounds; these
  are public behavior not specified by the request.
- Confirm URL representation and handling of malformed or out-of-range
  values. Do not invent user-visible fallback behavior before deciding.

### Documentation

Document supported discovery controls and URL behavior in maintained Books
application guidance, and update it in the same change as the behavior.
Identify the appropriate existing maintained documentation location during
implementation; do not create placeholder pages or directories.

### Task checklist

- [ ] Settle and test the filtered/paginated Flask API contract.
- [ ] Implement server-side status filtering, title/author search, and bounded
  pagination.
- [ ] Synchronize page controls, API requests, and URL query state.
- [ ] Preserve the selected view through browser navigation and CRUD refreshes.
- [ ] Add focused component, API, and production-path integration coverage.
- [ ] Document the implemented discovery behavior.

### Requirement verification

- Filtering, search, and bounded pagination: test Flask query behavior and
  assert rendered results, controls, and bounds for combined selections,
  boundary pages, and no-result matches. API-only checks do not prove UI
  consistency.
- URL sharing, restoration, and browser navigation: use a real Vue Router to
  load a shared query, change controls, and navigate back/forward while
  asserting the rendered view and URL agree.
- CRUD refresh consistency and the complete product connection: add a
  production-path integration check using the real Books component, router,
  Axios client, and a live Flask server; exercise discovery and a mutation,
  then assert the URL and rendered state remain consistent. Mocked component
  and isolated API tests alone are not decisive.
- Compatibility: assert parameterless `GET /books` retains the current
  `{status, books}` shape and existing CRUD operations continue to work.
- Documentation: review the maintained page against implemented behavior.

### Additional implementation verification

- Exercise rapid successive query changes and mutations that reduce the
  current page's results, verifying stale results do not render and the
  selected page remains valid.