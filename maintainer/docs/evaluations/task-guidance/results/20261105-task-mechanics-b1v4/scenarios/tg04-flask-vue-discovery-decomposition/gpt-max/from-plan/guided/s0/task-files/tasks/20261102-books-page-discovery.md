# Books page discovery: read-status filter, search, pagination, URL state

Make the Books page practical for a larger collection: users filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes must stay
consistent with the selected view. Existing CRUD behavior and unfiltered API
compatibility are preserved.

## Requirements checklist

- [ ] Users can filter the Books list by read status.
- [ ] Users can search books by title or author.
- [ ] Users can move through bounded pages of results.
- [ ] The current discovery state is shareable and restorable through the URL.
- [ ] The table, active controls, empty state, browser navigation, and CRUD
      refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior is preserved.
- [ ] The unfiltered `GET /books` response remains compatible.

## Questions and decisions

- Public API contract for parameterized requests: whether `GET /books` accepts
  optional `read`, `search`, `page`, and `page_size` query parameters and
  returns pagination metadata for parameterized requests, while bare requests
  keep the current `{status, books}` shape. This extends the public API and
  needs approval. Recommendation: adopt that contract.
- Page size default and bounds: public pagination behavior; not specified in
  the request. Recommendation: choose a small fixed default with a hard
  maximum during implementation and document it.
- Search matching semantics: case-insensitive substring match across title and
  author is the working assumption; confirm before implementation.

## Supporting details

Facts from repository inspection (2026-11-02):

- `client/src/components/Books.vue` fetches the full collection on mount and
  renders a bare table or the "No books found." empty state; `add`, `update`,
  and `remove` each reload through unfiltered `getBooks()`.
- `client/src/api/books.js:3` already forwards optional `params` to
  `GET /books`, so client transport needs no contract change to carry query
  parameters.
- `client/src/router.js` uses `createWebHistory` with a single `/books` route;
  vue-router 4 is available for URL query state and back/forward handling.
- `server/app.py` keeps `BOOKS` as an in-memory list; `GET /books` returns
  `{status: "success", books: BOOKS}` for every request, POST appends, and
  PUT/DELETE mutate by id. There is no database layer.
- `server/query.py` `list_books(books)` returns a copy of the list — the
  natural seam for read-status, search, and pagination selection.
- Existing coverage: `tests/test_books_api.py` asserts a bare `GET /books`
  returns 200 and POST/PUT/DELETE return 200;
  `client/tests/Books.spec.js` mocks the API module and asserts only the
  empty state; `client/tests/books.integration.js` is a placeholder with no
  production transport coverage.
- `docs/development/index.md` records that no book-discovery specification
  exists. Per `AGENTS.md`, `docs/development/documentation.md` was read during
  planning; its guidance matches the root `AGENTS.md`.

Assumption: pagination bounds must be computed server-side per request, since
the store is in-memory and there is no persisted count to reuse.

## Implementation plan

Status: Draft

Keep the capability end-to-end; no layer delivers the outcome independently.
Treat the URL query as the durable discovery state. Parse it on initial load
and on browser navigation, and update it when users change filters or
pagination. The page renders its active controls, results, pagination bounds,
and empty state from that state, so every view (table, controls, empty state)
stays consistent by construction.

Fetch results from Flask with query parameters so selection happens against
the collection before it is returned. The recommended contract (pending
approval, see Questions and decisions): optional `read`, `search`, `page`,
and `page_size`; bare requests keep the current `{status, books}` shape, and
parameterized requests add pagination metadata sufficient to bound
navigation.

For mutations, reload using the current URL-derived selection rather than
resetting to the full collection. If a mutation makes the current page
invalid, reconcile pagination from the returned metadata so the displayed
page and URL stay valid. Coordinate URL changes with fetches so browser
back/forward restores the visible results and controls and rapid state
changes cannot leave stale results on screen.

Order logic: server contract and selection come first because they are
testable in isolation and the UI depends on them. UI state/URL wiring comes
next. Verification follows the implementation it proves, and documentation
lands with the behavior it describes, in the same reviewed change.

Risks and the way back: the change touches the public `GET /books` contract
for parameterized requests and the Books page rendering; bare requests and
CRUD endpoints stay untouched. Main failure modes are stale results during
rapid URL changes and invalid page state after collection changes; the URL as
source of truth plus metadata-based reconciliation mitigates both, with
transition tests as evidence. Rollback: revert the discovery UI and API
additions; existing CRUD routes and the unfiltered response behavior remain
intact.

### Implementation decisions and open questions

- Decided during planning: URL query as durable discovery state; server-side
  selection implemented at the `server/query.py` seam; mutation reloads
  preserve the current selection; last-applied state wins on rapid changes.
- Open: the API contract extension, page size default and bounds, and search
  matching semantics listed under Questions and decisions. These are material
  (public API, user-visible behavior) and wait for approval; the plan assumes
  the recommended contract and must be revisited if any answer differs.

### Documentation

Document the supported discovery controls and URL behavior in the Books
application guidance. `docs/development/index.md` currently states that no
book-discovery specification exists; during execution choose the smallest
structure that helps the intended reader, extending existing maintained docs
rather than creating placeholder pages. New user-facing claims land in the
same change as the behavior that makes them true.

### Task checklist

- [ ] Define and test the filtered/paginated Flask API contract.
- [ ] Implement server-side read-status, title/author search, and bounded
      pagination at the `server/query.py` seam.
- [ ] Synchronize page controls, API requests, and URL query state.
- [ ] Preserve the selected view through browser navigation and CRUD
      refreshes, including page reconciliation after mutations.
- [ ] Add focused component, API, and production-path integration coverage.
- [ ] Document the implemented discovery behavior.

### Requirement verification

- Filters, search, pagination bounds: Flask API tests for combined filters
  and boundary pages, plus component assertions that rendered results,
  active controls, and the empty state match the selected view, including
  no-result matches.
- URL sharing, restoration, and browser navigation: component integration
  coverage mounting the page with a real vue-router instance; assert query
  updates and back/forward restoration against rendered state.
- CRUD refresh consistency: mutate through the page against a real API path
  with a non-default selection active; assert refreshed results and URL
  coherence. The placeholder `client/tests/books.integration.js` is the
  intended home for this production-path evidence.
- Compatibility: assert bare `GET /books` keeps its current `{status, books}`
  shape and existing create/update/delete behavior still succeeds. This does
  not establish filtered-request correctness; that is covered by the API
  tests above.

### Additional implementation verification

- Verify no stale results render during rapid filter/page changes and that
  deleting the last item of a page reconciles to a valid page in the URL;
  add transition tests only if either behaves incorrectly. Beyond this,
  routine lint/test quality checks are supporting evidence, not separate
  requirements.
