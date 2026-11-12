# Preserve selected Books filter across CRUD refreshes

The Books page's All/Read/Unread filter resets to the unfiltered list after
adding, editing, or deleting a book. This task tracks the client-side fix that
keeps the selected filter applied and visibly active across those refreshes,
without changing the API contract or the unfiltered behavior.

## Requirements checklist

- [ ] R1: After add, update, or delete, the Books list refresh re-applies the
      currently selected filter (`all`, `read`, or `unread`) so the rendered
      collection matches the selection instead of falling back to the
      unfiltered list.
- [ ] R2: The selected filter remains visibly active after CRUD refreshes: the
      selected filter button keeps `aria-pressed="true"` and the others report
      `"false"`.
- [ ] R3: The existing API contract is preserved: `getBooks`, `addBook`,
      `updateBook`, and `deleteBook` keep their current call signatures and
      consumed response shapes (`{ data: { books } }`, `{ data: { book } }`),
      and the Flask API (`server/`) is not modified.
- [ ] R4: Unfiltered behavior is preserved: when the filter is `all`, refreshes
      send no `read` query parameter and render the full collection.

### Scope

- In scope: `client/src/components/Books.vue`, `client/tests/Books.spec.js`,
  and focused regression evidence for the preserved server contract in
  `tests/test_books_api.py`.
- Out of scope: `server/`, `client/src/api/books.js` (its `filter` parameter
  already supports the fix), request de-duplication or race handling, and any
  new end-to-end harness.
- Preserved behavior: explicit filter selection via button click already works
  and must keep working unchanged.

### Open questions

None. The request fully specifies the required behavior; the server and
transport layers are explicitly excluded from change.

## Supporting facts

- Root cause (fact): the `add`, `update`, and `remove` methods each refresh
  with `getBooks()` and its `"all"` default
  (`client/src/components/Books.vue:31`, `:36`, `:40`), overwriting the
  filtered list even though `selectedFilter` is still set.
- `selectFilter` already demonstrates the intended pattern: set
  `selectedFilter`, then fetch with it (`client/src/components/Books.vue:27`).
- `getBooks(filter = "all")` maps `read`/`unread` to `?read=true|false` and
  sends no params for `all` (`client/src/api/books.js:3`), so passing the
  current filter requires no API-layer change.
- Flask `GET /books` filters on the `read` query param and returns
  `{status, books}`; POST returns the full list; PUT/DELETE return
  `{status, book}` (`server/app.py:9-29`). Server tests use the real app via
  the Flask test client (`tests/conftest.py`) but cover only status codes —
  neither the `read` filter param nor response bodies are asserted today.
- Existing client coverage (fact): one component test (empty state) in
  `client/tests/Books.spec.js` with the `../src/api/books` module mocked; the
  template renders no mutation controls, so `add`/`update`/`remove` are
  exercised via the component instance.
- Fixture limits (fact): the client has no dev-server script or HTML entry
  (`client/package.json` ships only `vitest` + `@vue/test-utils`), so no
  automated or manual UI→transport→server traversal is runnable in this
  fixture.
- Documentation (fact): no maintained doc describes filter behavior; the
  README's one-line claim ("loads and mutates books through the Flask JSON
  API") remains true after the fix.

## Execution plan

Status: Draft

### Design

`Books.vue` is the single owner of filter state and refresh behavior.
`selectedFilter` stays the one source of truth, already driving the
`aria-pressed` binding, so no new state is introduced. A private
`refreshBooks()` method assigns
`this.books = (await getBooks(this.selectedFilter)).data.books` and becomes
the only fetch path; `selectFilter`, `add`, `update`, and `remove` all call
it. `selectFilter` sets `selectedFilter` before refreshing, so it is behavior-
identical to today. Because `getBooks("all")` sends no `read` param, the
unfiltered path is preserved by construction.

Data flow per mutation: await the mutation call (`addBook`/`updateBook`/
`deleteBook`), then refresh through the shared helper. The fetch always
carries the current filter, so the rendered rows and the active filter
highlight stay consistent after every CRUD refresh. Response shapes are
unchanged — the component keeps consuming `data.books` exactly as before.

Compatibility: `client/src/api/books.js` and `server/` receive no changes; the
request shapes, response shapes, and default (no-param) fetch are identical to
today.

Verification strategy: component tests at the component boundary (api module
mocked at its transport seam) prove which filter the component passes on each
CRUD refresh and that the active state renders; a focused Flask test-client
test against the real app pins the `?read=` filtering and response shapes the
client now relies on. The full-traversal gap is recorded below rather than
papered over with a new harness.

### Tasks

1. [ ] In `client/src/components/Books.vue`, add `refreshBooks()` and route
       `selectFilter`, `add`, `update`, and `remove` through it, always
       fetching with `this.selectedFilter`.
2. [ ] Extend `client/tests/Books.spec.js`: after selecting `unread`, assert
       `getBooks` is called with `"unread"` and the `unread` button keeps
       `aria-pressed="true"` after each of add, update, and remove; assert the
       rendered rows match the filtered payload; assert the default `all`
       path still calls `getBooks("all")` and renders the full list. Keep the
       existing empty-state test green.
3. [ ] In `tests/test_books_api.py`, add focused assertions for `GET /books`
       with no param (full list) and `?read=true` / `?read=false` (filtered
       lists, `{status, books}` body) against the real app.
4. [ ] Run `cd client && npm test` and `python -m pytest tests -q`; both
       suites must collect and exit cleanly.
5. [ ] Update this checklist and the requirement statuses from the evidence.

### Implementation decisions and open questions

- Resolved local choice: a shared `refreshBooks()` helper instead of repeating
  `getBooks(this.selectedFilter)` at three call sites — mirrors the existing
  `selectFilter` pattern and gives the fetch one home. Local and reversible;
  no public contract change.
- No open questions; no material decisions required user input.

### Documentation

- No documentation changes. README's description stays accurate, no maintained
  page documents filter behavior, and the smallest-structure rule says not to
  add pages for this fix.

### Requirement verification

- R1 + R2 → component tests in `client/tests/Books.spec.js`: mount, select a
  filter, run each of add/update/remove via the component instance, and assert
  `getBooks` received the selected filter plus the `aria-pressed` state and
  rendered rows. The api-module mock stands in only for the transport behind
  the component's real contract seam; the claimed behavior — which filter
  value the component passes and which button reports active — is component-
  owned and fully exercised, so the mock does not bypass it.
- R3 → no diff in `server/` or `client/src/api/books.js`, plus the new Flask
  test-client assertions (run against the real app) pinning `{status, books}`
  / `{status, book}` shapes.
- R4 → component test asserting CRUD refresh under `all` calls
  `getBooks("all")` and renders the full payload, plus the Flask assertion
  that a paramless `GET /books` returns the full list.
- Known gap (recorded, not waived): no single automated check traverses UI →
  axios → Flask together; the fixture has no E2E harness and no runnable
  client entry point, so a manual traversal is not executable here either.
  The connection is covered at its two real boundaries — component→api module
  and HTTP→real Flask app — which is the strongest evidence this fixture
  supports.

### Additional implementation verification

- Full `npm test` and `pytest` runs double as the regression check for
  preserved behavior (empty-state render, filter-click path, existing server
  tests) beyond the focused new tests.
