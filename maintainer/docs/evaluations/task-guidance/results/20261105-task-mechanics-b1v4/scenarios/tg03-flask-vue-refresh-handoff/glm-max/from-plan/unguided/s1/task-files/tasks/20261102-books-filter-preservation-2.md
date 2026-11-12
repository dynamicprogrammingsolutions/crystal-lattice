# Preserve the Books filter across CRUD refreshes

The Books page keeps its All/Read/Unread selection visibly active and reapplies
it whenever an add, update, or delete refreshes the collection, without
changing the Flask API contract. This file records the plan presented and
approved in the current session; execution is not authorized by this file.

## Requirements checklist

- [ ] The selected filter stays visibly active after add, update, and delete:
  the pressed state of the All/Read/Unread buttons does not change when a
  mutation refreshes the collection.
- [ ] Each CRUD-triggered refresh reapplies the selected filter: the
  collection is refetched with the active filter (`all`, `read`, or `unread`)
  so the displayed list matches the selection.
- [ ] The Flask API response shapes are unchanged: list/create keep returning
  `{"status": "success", "books": [...]}` and update/delete keep returning
  `{"status": "success", "book": ...}`.
- [ ] Unfiltered behavior is preserved: the All selection (and the client
  default) fetches without a `read` query parameter and shows every book.

## Questions and decisions

- No unresolved requirement questions. The request fixes the outcome: keep the
  filter visibly active, reapply it on CRUD refreshes, and preserve the API
  response shape and unfiltered behavior.
- Decided consequence: with Read or Unread active, a mutation that moves a
  book out of the filter (for example marking a book read while Unread is
  selected) removes it from the displayed list on refresh. This follows
  directly from reapplied filtering and is treated as approved.

## Supporting details

- Defect: `client/src/components/Books.vue` — `add`, `update`, and `remove`
  refresh with `getBooks()` and no argument
  (`client/src/components/Books.vue:32`, `:36`, `:40`), so the list falls back
  to all books. `selectedFilter` (`:24`) is never reset by mutations and the
  button state derives from it (`:aria-pressed`, `:7`), so the visible active
  state already persists; only the refetch loses the filter.
  `selectFilter(value)` (`:26`) is the existing filtered fetch path.
- The fetch helper already supports filtering:
  `client/src/api/books.js` `getBooks(filter = "all")` sends no params for
  `all` and `{ read: true | false }` otherwise. The mutation helpers need no
  change.
- The server already implements filtering: `server/app.py` GET `/books`
  honors `read=true|false` and otherwise returns all books, using the shapes
  above. No server change is required for any requirement.
- The component performs no fetch on mount — `data()` starts with
  `books: []` and there is no `mounted` hook, which is why the existing
  empty-state test passes without any request. Caution: the earlier record
  `tasks/20261102-books-crud-filter-preservation.md` plans an assertion on an
  initial mount fetch, which cannot work against this component.
- Tests today: `client/tests/Books.spec.js` mounts `Books` with the
  `../src/api/books` module mocked via `vi.mock` and covers only the empty
  state. `tests/test_books_api.py` asserts status codes only. Client suite:
  `npm test` (`vitest run`) in `client/`; server suite: pytest at the repo
  root.
- Documentation: `README.md` makes no filter or refresh claims, and
  `docs/development/index.md` records that no book-discovery specification
  exists. No maintained documentation needs updating with this fix.
- Overlapping records (fact): `tasks/20261102-books-filter-preservation.md`
  and `tasks/20261102-books-crud-filter-preservation.md` are earlier `Draft`
  records covering the same requirement; neither was created in this session.
  This file is the record of the plan presented and approved here. Whether to
  consolidate or remove the earlier records is a user decision, and no task
  relation keywords are recorded.
- Facts above come from code inspection during planning; no runtime
  reproduction was performed.

## Implementation plan

Status: Draft

Design: the change is confined to `client/src/components/Books.vue`. Give the
component one refresh path, `refresh()`, that fetches with the current
selection — `this.books = (await getBooks(this.selectedFilter)).data.books` —
and call it from `add`, `update`, and `remove` after their mutation calls.
`selectFilter` sets `selectedFilter` and delegates to `refresh()`, so filter
selection and CRUD refresh share a single fetch path. Because the buttons'
active state derives from `selectedFilter` and mutations never touch that
value, keeping it unchanged satisfies the visible-active requirement
automatically; passing it to `getBooks` makes the refreshed list match it.
Since `getBooks("all")` sends no params, the unfiltered path is preserved
without touching the API client, transport, or server, which is also what
keeps every response shape intact.

Verification strategy: extend `client/tests/Books.spec.js` (existing mount +
api-module mock harness) test-first. Click the `read` button, mocking
`getBooks` to return distinguishable payloads per filter argument, then drive
`add`, `update`, and `remove` through the component methods (the template
exposes no mutation controls). After each mutation, assert the last `getBooks`
call received `"read"`, the rendered rows match the filtered payload, and the
Read button still has `aria-pressed="true"`. Selecting All is asserted to call
`getBooks("all")` as the client-side unfiltered path. The new assertions fail
against current code (refreshes call `getBooks()` with no argument), which
proves they cover the defect before the fix lands.

Risks and way back: blast radius is one component and its spec — no data,
API, build, or dependency changes. The shared `refresh()` keeps the existing
sequential `await` flow, so no new race is introduced. The main evidence risk
is a test that checks the pressed button but not the request; mitigating by
asserting both the `getBooks` argument and the rendered rows. Rollback is
reverting the two client files.

Order logic: regression test first (pins the defect and defines done), fix
second, client suite third. Nothing blocks; the only safe stopping point is
after the client suite passes and the diff is confirmed limited to the two
client files.

### Implementation decisions and open questions

- Decision: fix confined to `client/src/components/Books.vue` plus its spec.
  The API client, transport, and Flask routes already implement filtering and
  the required contract; touching them would widen the change with no
  requirement behind it.
- Decision (local, reversible): mutations refresh through a shared
  `refresh()` method reading `this.selectedFilter` instead of repeating the
  filter argument at each call site — one source of truth, no signature
  changes.
- Decision: reapplied filtering applies to read-status changes too; a book
  that leaves the active filter disappears from the list on refresh, with no
  special-casing.
- Open questions: none.

### Documentation

No documentation change accompanies the fix. `README.md` describes the page
in one line with no filter or refresh claims, and no book-discovery
specification exists (`docs/development/index.md`). This task record carries
the requirement; the executor records the test result and documentation
status in `## Implementation notes`.

### Task checklist

- [ ] Add regression coverage in `client/tests/Books.spec.js`: select `read`,
      drive `add`, `update`, and `remove` through the component, assert each
      post-mutation `getBooks` call receives `"read"`, rendered rows match the
      filtered payload, and the Read button stays pressed; confirm the test
      fails before the fix.
- [ ] Apply the fix in `client/src/components/Books.vue`: mutations refresh
      via a shared `refresh()` using `selectedFilter`; `selectFilter`
      delegates to it.
- [ ] Run `npm test` in `client/`; all tests collect and exit cleanly.
- [ ] Confirm the diff touches no files outside the two client files.
- [ ] Record the client test result and documentation status in
      `## Implementation notes`, and append the completion entry.

### Requirement verification

- Filter visibly active and reapplied on CRUD refreshes (requirements 1–2):
  the new Vitest component test is the decisive evidence — it drives the real
  component's state, fetch arguments, and rendering, with the API module
  mocked purely as a data source. It deliberately does not cover axios's
  `read` param mapping in `client/src/api/books.js` or server-side filtering,
  both unchanged by this fix.
- Response shapes and unfiltered behavior preserved (requirements 3–4):
  evidence is `git diff` showing `client/src/api/books.js` and
  `server/app.py` untouched (shapes and the parameterless All path are
  unchanged by construction) plus a green client suite, with the All
  selection asserted to fetch via `getBooks("all")`. The no-`read`-param
  mapping has no automated coverage before or after this change; that gap is
  recorded rather than silently assumed closed. Existing
  `tests/test_books_api.py` staying green is supporting evidence only, since
  no server file changes.

### Additional implementation verification

- Optional manual full-stack check: run the Flask app and the client, select
  Read, then add, edit, and delete a book, confirming the table stays
  filtered. This traverses the real axios param mapping that the mocked
  component test bypasses; it is supporting evidence, not a substitute.
