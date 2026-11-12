# Books filter persists through CRUD refresh

The Books page must keep the selected All/Read/Unread filter visibly active and
reapply it whenever adding, editing, or deleting a book refreshes the
collection, without changing the API response shape or unfiltered behavior.

## Requirements checklist

- [ ] After adding, editing, or deleting a book, the selected All, Read, or
      Unread filter remains visibly active on the Books page.
- [ ] Each CRUD refresh (add, update, delete) reloads the collection with the
      selected filter applied.
- [ ] The existing API response shape is preserved.
- [ ] Unfiltered (`all`) behavior is preserved.

## Questions and decisions

- No unresolved requirement questions.
- Decision: single task, no subtasks — the filter state and CRUD refresh
  behavior form one end-to-end outcome owned by the Books page component; the
  API contract and server behavior are unchanged, so no separate layer owns an
  independent result.

## Supporting details

- `client/src/components/Books.vue` holds `selectedFilter` (default `all`);
  `selectFilter` fetches with the filter, but `add`, `update`, and `remove`
  each refresh with `getBooks()` unfiltered, so the table falls back to the
  full list after any mutation.
- `client/src/api/books.js` already maps a filter value to the existing query
  contract: `all` sends no params, `read`/`unread` send `read=true|false`. No
  transport or server change is needed.
- `server/app.py` filters `GET /books` on the `read` query parameter and
  returns `{"status", "books"}`; mutations return `{"status", "book"}`. The
  fix must not alter these.
- `client/tests/Books.spec.js` covers only the empty state and mocks the API
  client; it does not exercise filter persistence through CRUD refreshes.
- The root `README.md` is the only package-level documentation and briefly
  describes the Vue/Flask app.

## Implementation plan

Status: Draft

Keep the fix within the Books page component: after each successful add,
update, or delete, fetch the collection using the current `selectedFilter`
instead of the unfiltered default. `selectedFilter` stays the source of truth
for the active button state, and `client/src/api/books.js` keeps its existing
default (`all`) behavior and parameter mapping; Flask routes and response
shapes are untouched.

Order: add component regression coverage that reproduces the regression before
changing the component, then fix the three refresh calls, then run the client
suite and confirm unfiltered behavior. This keeps the change localized to one
component and lets the tests verify UI state and refresh behavior at the
component boundary. Risks: fixing only some mutation paths (mitigated by
exercising add, update, and delete separately) and accidental changes to the
API client or server (mitigated by scoping edits to `Books.vue`; revert the
component change if behavior regresses).

### Implementation decisions and open questions

- Decision: fix stays client-side in `client/src/components/Books.vue`;
  `client/src/api/books.js` and `server/app.py` are unchanged.
- Decision: component tests mock the API client, following the existing
  `client/tests/Books.spec.js` pattern, and assert both the fetch argument and
  the active filter state.
- No open questions.

### Documentation

- Review the root `README.md` for a concise update; no documentation
  restructuring or claims beyond the implemented behavior.

### Task checklist

- [ ] Add component regression tests for filtered CRUD refreshes.
- [ ] Reapply the selected filter after add, update, and delete in
      `client/src/components/Books.vue`.
- [ ] Confirm unfiltered behavior and run client tests (`npm test` in
      `client/`, vitest run).
- [ ] Update relevant documentation if warranted.

### Requirement verification

- Filter stays visibly active and is reapplied after each mutation: component
  tests exercise filtered add, update, and delete refreshes, asserting the
  fetch argument and the active filter button state. These tests mock the API
  client, so they do not cover server filtering itself; the server contract is
  confirmed unchanged by leaving `server/app.py` and `client/src/api/books.js`
  unedited.
- API response shape and unfiltered behavior preserved: no changes to
  `client/src/api/books.js` or `server/app.py`; the component tests also cover
  the `all` path, and the existing `tests/test_books_api.py` suite runs
  unchanged as supporting evidence.
