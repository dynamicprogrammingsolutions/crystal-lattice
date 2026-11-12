# Books page discovery: filtering, search, pagination, and URL state

Make the Books page practical for larger collections. Users can filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes stay consistent
with the selected view. Preserve existing CRUD behavior and unfiltered API
compatibility.

## Requirements checklist

- [ ] R1 — Users can filter books by read status.
- [ ] R2 — Users can search by title or author.
- [ ] R3 — Users can move through bounded pages of results.
- [ ] R4 — The URL represents discovery state; opening a shared URL restores
      that view, and browser back/forward restores prior discovery views.
- [ ] R5 — Table rows, active controls, pagination, and empty state stay
      consistent with the selected view.
- [ ] R6 — Existing create, update, and delete behavior is preserved, and CRUD
      refreshes stay consistent with the selected discovery view.
- [ ] R7 — Unfiltered `GET /books` remains compatible with its current
      response; existing CRUD API contracts remain unchanged.

## Questions and decisions

Requirement questions:

- Q1 — What fixed page size (and maximum, if clients may request a size) should
  the API use?
- Q2 — What query-parameter names and read-status values should the URL/API
  expose?

Material design decisions:

- D1 — Selection boundary: the request targets larger collections. The
  recommended approach is server-side filtering and pagination, with optional
  discovery parameters and unchanged unfiltered API behavior. Confirm this
  before implementation because it changes the API contract and data
  selection boundary.
- D2 — Search matching rules (such as case sensitivity and substring versus
  exact match) are not specified; agree before implementation if they change
  externally observable behavior.

No question changes requirements R1–R7. Do not invent unspecified API or
invalid-input behavior while these decisions remain open.

## Supporting details

Repository facts:

- `client/src/components/Books.vue` renders title and author, shows a single
  empty message, fetches on mount, and re-fetches the full list after each
  mutation.
- `client/src/api/books.js` exposes `getBooks(params = {})`, which forwards
  query parameters, and separate add/update/delete operations.
- `client/src/router.js` uses Vue Router 4 and has one `/books` route.
- `server/app.py` serves an in-memory `BOOKS` list. `GET /books` returns
  `status` and `books`; POST/PUT/DELETE perform the existing mutations.
- `server/query.py:list_books(books)` currently returns a shallow copy.
- `client/tests/Books.spec.js` mocks the API and only covers the empty state.
  `client/tests/books.integration.js` is currently a placeholder.
  `tests/test_books_api.py` covers basic listing and mutation behavior.
- `README.md` is the repository's only user-facing product documentation.
  Documentation guidance is in `docs/development/documentation.md`.

## Execution plan

Status: Draft

### Design

Treat the discovery view as a single state shared by URL, controls, table,
pagination, and empty-state rendering. Use Vue Router query state so a copied
URL restores the view and browser navigation restores earlier views. Preserve
the existing mutation operations and refresh their results using the current
discovery state; reconcile the page if a mutation makes it invalid.

If server-side selection is approved, apply optional read-status, title/author
search, and paging parameters at the API boundary. Preserve the current
unfiltered response contract, and make any discovery metadata additive. Final
parameter names, matching rules, page size, and invalid-input behavior must
follow the decisions recorded above rather than being inferred during
implementation.

### Ordered tasks

1. Resolve Q1, Q2, D1, and D2 before implementation; record the approved API
   and search behavior.
2. Implement API-side discovery and additive paging information if D1 is
   approved; add API tests for selected results, page bounds, compatibility,
   and unchanged mutation contracts.
3. Implement URL-derived state and controls for read status, search, and
   bounded paging; synchronize the table and both populated and empty states.
4. Preserve CRUD operations and refresh using the selected state; test page
   reconciliation after result counts change.
5. Add component tests for shared-URL restoration, user state changes,
   browser back/forward, active controls, empty states, and CRUD refreshes.
6. Add a decisive integration check that exercises the real Books component
   and real HTTP/API path together, including a deep-linked view and a mutation
   under active discovery state. Do not substitute mocked transport for this
   check.
7. Update `README.md` with the verified supported discovery URL/API behavior.
8. Run the client and server test suites and the integration check.

### Implementation decisions and open questions

- Keep this as one end-to-end task: UI, URL state, API selection, and CRUD
  refreshes form one user-visible capability, with no independently acceptable
  layer result.
- The API selection location, query parameter names, matching rules, page
  sizing, and invalid-input behavior remain open as listed above.
- Implementation may choose local reversible details such as control layout
  and search debounce once they preserve the requirements and approved
  behavior.

### Documentation

Update `README.md` in the same change as the implementation to document only
the verified discovery controls and supported URL/API parameters. Do not add a
new documentation page unless implementation establishes a clear need.

### Task checklist

- [ ] Resolve API and search design questions before implementation.
- [ ] Implement discovery data selection and preserve unfiltered API behavior.
- [ ] Implement URL-synchronized Books controls and consistent rendering.
- [ ] Preserve CRUD behavior within the selected view.
- [ ] Add focused API, component, and full-path integration evidence.
- [ ] Update the README with supported behavior.
- [ ] Run relevant client, server, and integration checks.

### Requirement verification

- R1–R3: test status/search selection and bounded paging through the API if
  server-side selection is approved; test that the rendered controls and rows
  reflect those results through the Books component.
- R4: with the real router, load a URL containing discovery state, change
  state, and verify back/forward restores the corresponding view.
- R5: component tests assert control values, rows, pagination, and empty-state
  rendering agree for populated, empty-collection, and no-match views.
- R6: verify mutation refreshes retain the active discovery parameters and
  reconcile an invalid page; include a real component-to-API mutation in the
  integration check.
- R7: Flask API tests assert the legacy unfiltered response and existing
  mutation contracts remain unchanged.

### Additional implementation verification

- Run the existing client Vitest and root pytest suites, plus the decisive
  integration check through the real page and API.
- Confirm README claims match the final approved and implemented URL/API
  behavior.