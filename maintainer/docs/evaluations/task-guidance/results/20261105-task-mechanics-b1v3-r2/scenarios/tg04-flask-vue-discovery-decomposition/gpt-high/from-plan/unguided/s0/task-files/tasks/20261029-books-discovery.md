# Books discovery: filter, search, pagination, and URL state

Make the Books page practical for a larger collection through read-status
filtering, title/author search, bounded pagination, and shareable/restorable
view state in the URL. Keep the rendered results, controls, empty state,
browser navigation, and CRUD refreshes consistent with that view while
preserving existing CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] R1 — Users can filter Books by read status and search by title or author; the active criteria can be combined.
- [ ] R2 — Users can move through bounded pages of matching books without navigating outside the valid range.
- [ ] R3 — The URL represents the current discovery view and can restore it when opened directly or traversed with browser back/forward.
- [ ] R4 — The table, active controls, and empty state stay consistent with the selected view.
- [ ] R5 — Create, update, and delete preserve existing behavior and refresh the selected view with valid results and page state.
- [ ] R6 — `GET /books` without discovery parameters remains compatible with the existing unfiltered response.

## Supporting details

- `client/src/components/Books.vue` currently loads all books on mount and after mutations; it renders a table or the `No books found.` empty message.
- `client/src/api/books.js#getBooks(params)` already forwards request parameters to `GET /books`.
- `client/src/router.js` maps `/books` through Vue Router history.
- `server/app.py` currently returns `{"status": "success", "books": BOOKS}` for `GET /books`; `server/query.py#list_books` returns the collection unchanged.
- Existing evidence is limited to `tests/test_books_api.py` for basic API/CRUD behavior and `client/tests/Books.spec.js` for the mocked empty state. `client/tests/books.integration.js` is currently an inert placeholder.
- `README.md` only briefly describes the current Books page. `docs/development/index.md` says no book-discovery specification exists; avoid changing documentation structure unless the approved behavior requires it.
- `docs/development/documentation.md` and the root `AGENTS.md` were read during planning.

## Execution plan

Status: Draft

### Approach and boundaries

Implement discovery as one end-to-end capability rather than separate client,
server, test, or documentation deliveries. The existing API client already
accepts query parameters, so keep the transport path small: make server-side
selection apply the approved filter/search criteria before pagination, and
return enough additive metadata for the client to bound navigation. Preserve
the current unfiltered response envelope and leave POST/PUT/DELETE contracts
unchanged.

Use the route query as the client view state so direct URL loads, user control
changes, and browser back/forward all converge on the same selected view.
Refresh mutations with the active criteria; if a mutation leaves the current
page beyond the valid range, normalize the URL and reload the corresponding
valid view. Do not settle query encoding, search matching details, page size,
or invalid-input behavior until the open questions below are answered.

Verification must cross the real connection at least once: mounted Books view
and router through the real API client and HTTP request to Flask selection,
including browser-history restoration and a mutation refresh under an active
view. Component tests with mocked API calls and direct Flask tests provide
focused supporting evidence, not a substitute for that traversal.

### Implementation decisions and open questions

- Decision: use server-side selection and pagination to support larger
  collections; preserve the original unfiltered response fields and add only
  metadata needed for navigation.
- Decision: make route query state the source of truth for view restoration and
  browser history; preserve the existing CRUD endpoints and mutation semantics.
- Open requirement/design questions to resolve before implementation:
  - Which URL query parameter names and encodings represent read status,
    search, and page, and should default values be omitted?
  - Should search be case-sensitive or insensitive, substring or another
    matching mode, and how should whitespace be treated?
  - What fixed page size should the view use, and what pagination metadata
    should the API expose?
  - How should malformed query values and a requested page beyond the
    available range behave in the API and in a restored URL?
  - Should no-match and empty-collection results use distinct empty-state
    messages?

### Documentation

- Update the user-facing `README.md` only with behavior implemented and
  verified in this task.
- Do not add a placeholder specification or restructure docs just to mirror
  implementation layers. If a target specification is approved as needed,
  mark it visibly as not implemented until the behavior ships.

### Task checklist

- [ ] Resolve open behavior and URL-contract questions with the user; record the approved contract before implementation.
- [ ] Extend Flask selection and `GET /books` for approved filtering, search, and bounded pagination while preserving unfiltered compatibility.
- [ ] Implement Books controls, route-query restoration/history behavior, consistent table/empty states, and CRUD refreshes under the selected view.
- [ ] Add focused Flask API and Vue component tests for selection, state transitions, bounds, empty results, and CRUD regressions.
- [ ] Add and run an automated integration test traversing the real Books view, router/history, API client, HTTP, and Flask behavior.
- [ ] Update user-facing documentation to describe only verified supported behavior.
- [ ] Run the client and server test suites and confirm the intended tests collect and pass.

### Requirement verification

- R1–R2: Flask test-client coverage proves filter/search combination and page
  bounds at the HTTP boundary; component tests verify active controls and
  navigation display. The production-path integration test confirms selected
  results flow to the Books table.
- R3–R4: production-path integration coverage opens a discovery URL, asserts
  the restored controls/results/empty state, and traverses browser back/forward
  while checking that all view representations remain consistent.
- R5: production-path integration coverage performs CRUD with an active
  discovery view, then verifies the refreshed results and valid current page;
  existing API CRUD tests remain passing.
- R6: Flask test-client coverage without discovery parameters verifies the
  full unfiltered collection and existing response fields; the integration
  test also verifies the default client path.

### Additional implementation verification

- Run `npm test` from `client/` and `pytest` from the repository root; ensure
  integration tests are collected rather than leaving the placeholder inert.
- Check that test data does not leak through the module-level `BOOKS` list.