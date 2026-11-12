# Preserve the Books page filter across CRUD refreshes

Keep the selected All/Read/Unread filter active when a book is added, edited,
or deleted, and refresh the collection using that filter.

## Requirements checklist

- [ ] The selected filter remains visibly active after add, edit, and delete.
- [ ] After each mutation, the collection refresh uses the selected filter,
      so the visible list matches it. A book whose updated read state no
      longer matches the selected filter disappears after the refresh.
- [ ] The existing API request/response shape and unfiltered behavior remain
      unchanged.
- [ ] Focused component-test evidence shows the filter staying visibly active
      and every add, edit, and delete refresh requesting and rendering the
      filtered collection.

## Questions and decisions

None. The requested outcome and scope are established.

## Supporting details

- `client/src/components/Books.vue` stores `selectedFilter`, updates it when a
  filter button is selected, and uses it for that button's `getBooks` request.
  Its add, update, and remove methods instead call `getBooks()` without the
  selected filter.
- `client/src/api/books.js` maps `all` to no query parameters and maps `read`
  and `unread` to the existing `read` boolean parameter.
- `server/app.py` returns the same `status` and `books` response shape for
  filtered and unfiltered collection reads.
- `client/tests/Books.spec.js` currently covers only the empty state and mocks
  the Books API module. It does not cover filter persistence through CRUD.

## Implementation plan

Status: Draft

### Approach

Keep ownership in the Books component: CRUD refreshes should use the current
`selectedFilter`, retaining the filter state and the existing visual
`aria-pressed` binding. Preserve `client/src/api/books.js` and
`server/app.py`; they already provide the required filter mapping and
response contract. Add a component regression test using the existing mocked
API boundary to select a non-default filter, exercise add/edit/delete, and
verify both the active button state and filter argument on every refresh.
Route every collection refresh through one component method that fetches
with the current `selectedFilter` (for example `refreshBooks()`), so the
filter selection and the three mutation methods share it and nothing resets
the filter state. Accepted consequence of reapplying the filter: a mutation
whose result falls outside the active filter, such as adding an unread book
while Read is selected or editing a book out of the active filter, stays
hidden until the filter changes.

### Order logic

Update the component behavior and its focused regression test together. The
test is decisive for persistence across the component's filter and mutation
flows. Then run the client suite and the Python API suite to check the
component change and the unchanged server contract. No API or server change
blocks the component work.

### Risks and rollback

The change is limited to the Books component and its test. A regression could
show the wrong collection after a mutation; reverting the component and test
restores the prior behavior. Do not change the API response shape or the
unfiltered request path.

### Implementation decisions and open questions

- Decision: pass the component's selected filter into each CRUD-triggered
  collection refresh.
- No requirement questions or material design decisions remain open.

### Documentation

No documentation update is planned. The behavior belongs to the component,
and the repository has no maintained user-facing description of this
filter-refresh behavior.

### Task checklist

- [ ] Update CRUD refreshes in `client/src/components/Books.vue` to use the
      currently selected filter.
- [ ] Extend `client/tests/Books.spec.js` to verify selected-button state and
      filtered refreshes after add, edit, and delete, including an update
      that moves a book out of the selected filter.
- [ ] Run `npm test` in `client/`.
- [ ] Run `pytest tests/` to verify existing API behavior remains intact.
- [ ] Record implementation evidence and any deviations in this task file.

### Requirement verification

- Selected filter remains active and refreshes use it after each mutation:
  the Books component test selects a non-default filter, exercises all three
  mutations — including an update that moves a book out of the selected
  filter — and checks `aria-pressed`, the `getBooks` argument, and the
  rendered list for each refresh. This covers the component state and
  rendering boundary; it does not exercise real HTTP transport.
- API shape and unfiltered behavior remain unchanged: run the existing Python
  API tests, including unfiltered collection and mutation cases, and inspect
  that the API client and Flask routes remain unchanged. The existing API
  test file currently does not verify filtered GET behavior, so this evidence
  does not claim to cover that behavior.

### Additional implementation verification

None planned beyond the client and Python test suites.