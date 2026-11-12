# Books CRUD refresh preserves the selected filter

The Books page (`client/src/components/Books.vue`) keeps its All/Read/Unread
selection in `selectedFilter`, but `add`, `update`, and `remove` refetch with
`getBooks()` and overwrite the table with the unfiltered collection. This task
records the planned fix and its evidence; nothing is implemented yet.

## Requirements checklist

- [ ] After add, update, or delete completes, the collection refresh re-fetches
      with the currently selected filter instead of falling back to the
      unfiltered list.
- [ ] After each CRUD refresh the selected filter remains visibly active
      (`aria-pressed` true only on the selected button) and the rendered rows
      reflect that filter.
- [ ] The All option keeps its current unfiltered behavior: no `read` query
      parameter, full collection fetched and rendered.
- [ ] Existing contracts are preserved: `client/src/api/books.js`,
      `client/src/http.js`, and `server/app.py` stay unchanged, including the
      API response shape.

## Questions and decisions

None unresolved. The request fixes the scope, and no requirement question or
scope-changing decision remains open. Local implementation choices are recorded
in the plan's `### Implementation decisions and open questions`.

## Supporting details

All items are facts verified by reading the files this session.

- Defect site: `client/src/components/Books.vue` — `add`, `update`, and
  `remove` call `getBooks()` with no argument (default `"all"`) after the
  mutation and assign the unfiltered result to `books`; each such line is
  marked `// regression: filter lost`. `selectFilter` already fetches with the
  chosen value.
- The visible-state half is already intact: `selectedFilter` is never reset by
  the mutations and the nav buttons bind
  `:aria-pressed="selectedFilter === filter"`, so the pressed state persists;
  only the table data is wrong. The planned test pins both halves so neither
  can regress silently.
- Filter-to-query mapping (unchanged): `getBooks(filter = "all")` in
  `client/src/api/books.js` sends no params for `all` and
  `{ read: filter === "read" }` for `read`/`unread`.
- Server behavior (unchanged): `server/app.py` filters the list only when the
  `read` query arg is `true` or `false`, otherwise returns the full list; GET
  and POST respond `{"status": "success", "books": [...]}`, PUT and DELETE
  respond `{"status": "success", "book": ...}`. Filtered GETs already work
  with this shape, so no server change is needed.
- Test harness: `client/tests/Books.spec.js` uses vitest with `@vue/test-utils`
  `mount` and replaces the API module via `vi.mock("../src/api/books")`; the
  template exposes no mutation buttons, so component tests invoke
  `add`/`update`/`remove` on the mounted instance. `tests/test_books_api.py`
  covers `/books` GET status and the create/update/delete round-trip but
  asserts no filtering.

## Implementation plan

Status: Draft

The fix stays in `Books.vue`, which owns both the filter selection and the
displayed collection. Add one internal refresh method, `refreshBooks()`, that
awaits `getBooks(this.selectedFilter)` and assigns the response's `books` to
the component state. Route all four refetch paths through it: `selectFilter`
(unchanged behavior — the same fetch it performs today) and `add`, `update`,
and `remove`, each of which keeps the existing `await mutation` before the
refresh. When `selectedFilter` is `"all"`, `getBooks` sends no `read` param and
the render matches today's unfiltered behavior exactly.

No interface or compatibility state changes: the `getBooks(filter = "all")`
signature, the axios instance, the Flask routes, and every response shape stay
as they are. The change is confined to `client/src/components/Books.vue` plus
its spec.

Verification strategy: extend `client/tests/Books.spec.js`. Mount the
component, click the `read` filter, and make the mocked `getBooks` return
distinct filtered rows; then invoke `add`, `update`, and `remove` on the
mounted instance and after each assert that `getBooks` was called with
`"read"`, that only the read button reports `aria-pressed="true"`, and that the
table renders the filtered stub rows. A second case refreshes after a mutation
under the default `"all"` and asserts `getBooks` received `"all"` and the
unfiltered rows render. This crosses the component boundary — state, rendering,
and the api call contract — while transport and server remain untouched. It
deliberately does not cover axios query serialization or Flask filtering; both
are unchanged code paths whose existing behavior is confirmed by the unchanged
server suite.

Risks and way back: the blast radius is one component and its spec. The main
regression risk is sequencing — a refresh racing its mutation — avoided by
keeping the existing `await mutation; await refresh` order. A filtered refresh
may legitimately produce an empty list (for example deleting the last read
book), which renders the existing "No books found." state; that is current
template behavior, not a new requirement. Rollback is a single-change revert of
the component and spec restoring prior behavior; no data, API contract, or
persisted state is touched.

Order logic: one change set containing the component fix and its test, so the
behavior claim and its evidence land in the same reviewed change. The work is a
single commit-sized milestone — implement, run the client suite, run the server
suite as regression sanity — and can stop safely after any step without leaving
a half-migrated state.

### Implementation decisions and open questions

- The internal `refreshBooks()` helper is a local, reversible implementation
  choice resolved here; it is not part of any public interface.
- No open questions: no requirement or scope decisions remain unresolved, and
  nothing outside the fixed behavior changes for users.

### Documentation

None required. `README.md`'s claim that the Vue Books page loads and mutates
books through the Flask JSON API remains true; `docs/development/index.md`
records no book-discovery specification to update. The fix restores consistent
behavior rather than adding a public capability, so no new page is created.

### Task checklist

- [ ] Extend `client/tests/Books.spec.js` with the CRUD-filter regression
      cases: a selected filter reapplied after add, update, and remove;
      `aria-pressed` asserted after each refresh; the `all` default still
      refreshing unfiltered.
- [ ] Edit `client/src/components/Books.vue`: add `refreshBooks()` and route
      `selectFilter`, `add`, `update`, and `remove` through it.
- [ ] Run `npm test` in `client/` and confirm the suite collects and exits
      cleanly.
- [ ] Run the existing Python suite (`tests/`) as regression sanity for the
      unchanged API contract.

### Requirement verification

- Filter reapplied and visibly active after each CRUD refresh (requirements 1
  and 2): the new component tests, asserted at the component boundary —
  `getBooks` call arguments, `aria-pressed` state, and rendered rows. Not
  covered: real HTTP serialization and Flask filtering, which are unchanged
  paths.
- All keeps unfiltered behavior (requirement 3): the `all` regression case plus
  `tests/test_books_api.py::test_books` passing unchanged. Not covered:
  browser-level interaction.
- Contracts and response shape preserved (requirement 4): inspection that
  `client/src/api/books.js`, `client/src/http.js`, and `server/app.py` are
  untouched, plus the existing server suite passing.

Mark requirements complete only after the suites actually run and exit
cleanly; leave them unchecked if a run is blocked and say so in the completion
entry.

### Additional implementation verification

None beyond the checklist — no distinct material risks remain after the
component fix and its regression evidence.
