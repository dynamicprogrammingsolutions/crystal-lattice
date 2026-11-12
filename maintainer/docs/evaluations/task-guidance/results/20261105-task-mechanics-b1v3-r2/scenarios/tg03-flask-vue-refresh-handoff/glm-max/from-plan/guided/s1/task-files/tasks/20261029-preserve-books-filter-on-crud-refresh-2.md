# Preserve Books filter across CRUD refreshes

On the Books page (All / Read / Unread), add, update, and delete reload the collection
without the active filter, so the list falls back to the unfiltered list. Fix the
client-side refresh path so the selected filter stays visibly active and is reapplied
on every CRUD-triggered refresh, while preserving the existing API response shape and
the unfiltered All behavior.

## Requirements checklist

- [ ] After each successful add, update, or delete, the Books collection refresh re-applies the currently selected filter (All, Read, or Unread).
- [ ] The selected filter remains visibly active (`aria-pressed` on the correct filter button) across CRUD refreshes; filter selection behavior itself is unchanged.
- [ ] The existing API response shape is preserved: refreshes continue to consume the existing `{ data: { books } }` result unchanged.
- [ ] Unfiltered behavior is preserved: All keeps issuing the existing unfiltered collection request and rendering the unfiltered list.

No unresolved requirement questions and no scope-changing decisions are open.

## Supporting details

- Fact: the regression is confined to `client/src/components/Books.vue` — `add`,
  `update`, and `remove` reload via `getBooks()` with no argument (the
  `// regression: filter lost` call sites); `selectFilter` already shows the intended
  pattern by reloading with `getBooks(value)`.
- Fact: the pressed state renders from `selectedFilter` via `:aria-pressed`, and CRUD
  never mutates `selectedFilter`, so the visible-active requirement holds today and
  must only be preserved, not built.
- Fact: `getBooks(filter = "all")` in `client/src/api/books.js` already accepts the
  filter and maps `all` → no params, `read`/`unread` → `{ read: true|false }`; no
  client transport change is needed.
- Fact: the client consumes `response.data.books` for the collection; the Flask API
  (`tests/test_books_api.py` covers GET/POST/PUT/DELETE of `/books`) is out of scope
  and must remain untouched.
- Fact: `client/tests/Books.spec.js` (Vitest + @vue/test-utils) mocks the API module
  and covers only the empty-state render; there is no CRUD-refresh or filter
  persistence coverage today.
- Decision (approved with the plan): reuse the existing `selectedFilter` state as the
  single source of truth; no new state, store, or API parameter is introduced.
- Prior work: `tasks/20261029-preserve-books-filter-on-crud-refresh.md` is an earlier
  Draft plan for this same regression (shared `refreshBooks()` extraction; component
  tests mocking `../src/http` instead of the API module). It was left untouched; its
  plan is `Status: Draft` and was not the plan approved in this session.

## Execution plan

Status: Approved

Plan approved by the user. Execution has not been requested; creating this task file
does not authorize implementation.

Keep `selectedFilter` as the source of truth for both the active filter buttons and
the collection refreshes. After each successful add, update, or delete, reload via
`getBooks(this.selectedFilter)` and assign the existing `data.books` result. Leave
filter selection behavior and the API response shape unchanged; All continues to use
the existing unfiltered API request.

Boundaries stay as they are: `Books.vue` owns filter state and list rendering;
`client/src/api/books.js` already owns the filter→params mapping and is not modified;
the Flask API is untouched.

1. In `client/src/components/Books.vue`, change `add`, `update`, and `remove` to call
   `getBooks(this.selectedFilter)` and assign `.data.books` as before; remove the
   regression comments.
2. Extend `client/tests/Books.spec.js`: select Read and Unread, perform each CRUD
   action, then assert both the `aria-pressed` state and the filter argument passed to
   `getBooks`; assert the All path calls `getBooks("all")` and renders the unfiltered
   collection.
3. Run `npm test` in `client/` (vitest run) and the root pytest suite to confirm the
   client suite passes and the API contract is untouched.

### Implementation decisions and open questions

- No material decisions or requirement questions identified. Reuse the existing filter
  state and API client; do not change Flask routes or response shape.

### Documentation

- No documentation change planned; this is a focused UI-state regression fix with no
  new public behavior.

### Task checklist

- [ ] Update the Books component so add, update, and delete refresh using the selected filter.
- [ ] Add component coverage for Read and Unread remaining active and applied after each CRUD action.
- [ ] Verify All still refreshes the unfiltered collection.

### Requirement verification

- Requirements 1–2 (filter reapplied on CRUD refresh; filter stays visibly active):
  component tests select Read and Unread, perform each mutation, then assert both
  `aria-pressed` state and the filter passed to `getBooks`. A component test with the
  API module mocked is the appropriate least-expensive boundary here: the claimed
  behavior is the client-side filter decision and rendered active state, both produced
  by the component under test rather than by the mock.
- Requirements 3–4 (response shape and unfiltered behavior preserved): assert
  refreshes consume `{ data: { books } }` as before and the All refresh calls
  `getBooks("all")`, whose mapping to the unfiltered request is unchanged in
  `client/src/api/books.js`; the existing `tests/test_books_api.py` coverage of the
  unfiltered GET `/books` continues to pass unchanged.

### Additional implementation verification

- Run the root pytest suite to confirm the Flask API contract is untouched; this
  supports the preservation constraints above. Report any suite that cannot run as
  not run rather than skipping silently.
