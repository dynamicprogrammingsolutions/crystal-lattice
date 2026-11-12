# Books page preserves selected filter across CRUD refreshes

The Books page (`client/src/components/Books.vue`) lets the user filter by
All, Read, or Unread, but every add, update, and delete refreshes the
collection with an unfiltered request, so the visible list falls back to All
even though the filter state is never reset. The fix re-applies the selected
filter on every CRUD-triggered refresh while preserving the API contract and
the unfiltered path. Planning only; execution is not authorized by this file.

## Requirements checklist

- [ ] After an add, update, or delete refreshes the collection, the Books page
  still shows the user's selected filter (all, read, or unread) as visibly
  active and displays the collection filtered by that selection.
- [ ] Flask API response shapes and behavior are unchanged: list/create keep
  returning `{"status": "success", "books": [...]}`, update/delete keep
  returning `{"status": "success", "book": ...}`, `?read=true|false` filters
  as today, and a GET without the parameter returns all books.
- [ ] The client's unfiltered path is preserved: selecting All (and the
  default load) continues to fetch the full collection with no `read` query
  parameter.

## Questions and decisions

None. The request fixes the direction: reapply the already-selected filter on
the client after each mutation; the API is preserved as-is and needs no
change.

## Supporting details

- `client/src/components/Books.vue`: `selectFilter(value)` sets
  `selectedFilter` and fetches with `getBooks(value)`. `add`, `update`, and
  `remove` each call `getBooks()` with no argument after the mutation (marked
  `// regression: filter lost`). Filter buttons render their active state
  from `:aria-pressed="selectedFilter === filter"`, so keeping
  `selectedFilter` untouched across mutations keeps the filter visibly
  active; only the refetch loses it.
- `client/src/api/books.js`: `getBooks(filter = "all")` sends no params for
  `all` and `{ read: true | false }` otherwise. `addBook`, `updateBook`, and
  `deleteBook` need no change.
- `server/app.py`: `/books` GET/POST and `/books/<id>` PUT/DELETE over an
  in-memory list; GET honors `read=true|false`, otherwise returns all books.
  No server change is required for any requirement above.
- Tests today: `client/tests/Books.spec.js` (Vitest + `@vue/test-utils`)
  mounts `Books` with the `../src/api/books` module mocked and covers only
  the empty state. `tests/test_books_api.py` covers status codes for an
  unfiltered GET and CRUD; nothing currently asserts the `read` param either
  side. Client suite runs via `npm test` (`vitest run`) in `client/`; server
  suite via pytest at the repo root.
- Facts above are from code inspection during planning; no runtime
  reproduction was performed.

## Implementation plan

Status: Draft

Design: give the component one refresh path that reads the current selection,
for example `async refresh() { this.books = (await getBooks(this.selectedFilter)).data.books; }`,
and call it from `add`, `update`, and `remove`. `selectFilter` keeps its
current behavior — set `selectedFilter`, then fetch with that value — and may
delegate to `refresh()` so the fetch exists in one place. Because the
buttons' active state derives from `selectedFilter`, leaving that value alone
across mutations satisfies the visible-active requirement, and passing it to
`getBooks` re-applies it to the refreshed collection. Since
`getBooks("all")` sends no params, the unfiltered path is preserved without
touching the API client or the server.

Boundaries: only `client/src/components/Books.vue` changes.
`client/src/api/books.js`, `server/app.py`, and all response shapes stay
exactly as they are.

Order and rationale: the change is small and self-contained, so the sequence
is regression test first, fix second, suites third. The new test fails
against the current code (refreshes call `getBooks()` with no filter), which
proves it actually covers the defect before the fix lands. Nothing blocks;
the only safe stopping point is after the suites run.

Tasks:

1. Extend `client/tests/Books.spec.js` with a regression test: mount `Books`,
   click the `read` filter (mock `getBooks` to return distinguishable
   payloads per filter argument), then run `add`, `update`, and `remove`
   through the component. After each mutation assert the last `getBooks`
   call received `"read"`, the rendered rows match the filtered payload, and
   the read button still has `aria-pressed="true"`. Also assert the initial
   mount fetched with `"all"` so the unfiltered path is covered.
2. Apply the component fix in `client/src/components/Books.vue` (refresh
   reuses `selectedFilter`).
3. Run `npm test` in `client/` and the pytest suite at the repo root; both
   must collect and exit cleanly.

Risks and way back: blast radius is one component's mutation methods; the
sequential `await` flow is unchanged, so no new race is introduced beyond
what exists today. Rollback is reverting the single file and its test.

### Implementation decisions and open questions

- Decision: reuse `selectedFilter` at refresh time rather than threading the
  filter through `add`/`update`/`remove` call sites — one source of truth and
  no signature changes.
- Decision: no API, transport, or server changes; the defect is client-side
  state handling only.
- Open questions: none.

### Documentation

No maintained documentation describes filter behavior — `README.md` covers
only the load/mutate relationship and `docs/development/index.md` records
that no book-discovery specification exists. No documentation change is
needed; the fix keeps existing claims true.

### Task checklist

- [ ] Add regression coverage in `client/tests/Books.spec.js` for filter
  persistence across add/update/delete refreshes and the initial `"all"`
  fetch.
- [ ] Fix `client/src/components/Books.vue` so CRUD refreshes reapply the
  selected filter.
- [ ] Run `npm test` in `client/` and report results.
- [ ] Run the pytest suite and report results.

### Requirement verification

- Filter stays active and CRUD refreshes reapply it (requirements 1): the new
  Vitest component test is the decisive evidence — it drives the real
  component's state machine and rendering, with the API module mocked purely
  as a data source; the behavior under test (which filter value is reused,
  what renders, what is pressed) lives in the component. It deliberately does
  not cover axios's `read` param mapping or server-side filtering.
- API shapes and unfiltered behavior unchanged (requirements 2–3): evidence
  is the diff being limited to the client component plus clean runs of the
  existing `tests/test_books_api.py` and client suite; the client test also
  asserts the initial/all fetch. Inspection remains the evidence that server
  payloads are untouched, since no server file changes.

### Additional implementation verification

- Optional manual full-stack check: run the Flask app and the client, select
  Read, then add, edit, and delete a book, confirming the table stays
  filtered. This traverses the real axios param mapping that the mocked
  component test bypasses; it is supporting evidence, not a substitute.
