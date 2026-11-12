# Books page filter persists through CRUD refreshes

The Books page can show All, Read, or Unread books, but after adding, editing,
or deleting a book the collection refresh falls back to the unfiltered list.
Keep the selected filter visibly active and reapply it whenever CRUD refreshes
the collection, preserving the existing API response shape and unfiltered
behavior.

## Requirements checklist

- [ ] Keep the selected All, Read, or Unread filter visibly active after
      adding, editing, or deleting a book.
- [ ] Reapply the selected filter whenever a CRUD operation (add, edit,
      delete) refreshes the collection.
- [ ] Preserve the existing API response shape and unfiltered behavior.

## Questions and decisions

- No unresolved requirement questions.
- Decision: single task, no subtasks — the filter state and CRUD refresh
  behavior form one outcome owned by the Books page component; the API client
  contract and Flask behavior are unchanged, so no layer split adds an
  independently owned result.

## Supporting details

- `client/src/components/Books.vue` holds `selectedFilter` (default `all`).
  `selectFilter` fetches with the filter, but `add`, `update`, and `remove`
  each refresh via `getBooks()` with no argument, so after any mutation the
  table shows the unfiltered collection while the previously selected filter
  button stays pressed — the list and the active filter disagree.
- `client/src/api/books.js` already maps a filter to the existing query
  contract: `all` sends no params; `read`/`unread` send `read=true|false`.
  Passing the current filter from the component is sufficient; no transport
  change is needed.
- `server/app.py` filters `GET /books` on `read=true|false` and returns
  `{"status", "books"}`; POST returns `{"status", "books"}`; PUT/DELETE return
  `{"status", "book"}`. These shapes must be preserved; no server change is
  planned.
- `client/tests/Books.spec.js` covers only the empty state and mocks
  `../src/api/books`; it does not exercise filter persistence through CRUD
  refreshes.
- `tests/test_books_api.py` covers unfiltered `GET /books` and the mutation
  round-trip; the fix does not change server behavior.
- The root `README.md` is a brief description of the Vue Books page and the
  Flask JSON API; there is no root `docs/index.md`.

## Implementation plan

Status: Draft

Keep the fix within the Books page component: after each successful add,
update, or delete, fetch the collection using the current `selectedFilter`
instead of the unfiltered default. `selectedFilter` remains the source of
truth for the active filter button, and `client/src/api/books.js` keeps its
existing default (`all`) behavior and parameter mapping, so the API response
shape and unfiltered behavior are preserved; Flask routes are untouched.

Order logic: add or extend component tests first to reproduce the regression,
then change the three refresh calls together, then run the client suite and
confirm unfiltered behavior. Exercising add, update, and delete separately
guards against fixing only some mutation paths. The blast radius is the Books
component's three refresh calls and its tests; the API client defaults, Flask
routes, and response shapes stay untouched. If the change causes unexpected
behavior, revert the refresh adjustment in `client/src/components/Books.vue`;
no server or API rollback is needed.

### Implementation decisions and open questions

- Decision: fix stays client-side in `client/src/components/Books.vue`;
  `client/src/api/books.js` and `server/app.py` are unchanged.
- Decision: component tests mock the API client, following the existing
  `client/tests/Books.spec.js` pattern, asserting both the fetch argument and
  the active filter state.
- No open questions.

### Documentation

- Review whether the root `README.md` needs a concise update; avoid
  documentation restructuring or claims beyond behavior supported by the
  implementation.

### Task checklist

- [ ] Add component regression tests for filtered CRUD refreshes (add,
      update, and delete each under a non-default filter).
- [ ] Reapply the selected filter after add, update, and delete in
      `client/src/components/Books.vue`.
- [ ] Confirm unfiltered (All) behavior is unchanged and run the client test
      suite (`npm test` in `client/`).
- [ ] Update relevant documentation if warranted.

### Requirement verification

- Filter stays visibly active and is reapplied after each mutation: component
  tests mount Books, select a non-default filter, perform each mutation, and
  assert `getBooks` was called with that filter and the selected button
  remains pressed. Boundary: Vue component with the API module mocked
  (existing harness pattern); real HTTP transport and server filtering are
  deliberately not covered, since the fix does not change them.
- API response shape and unfiltered behavior preserved: no edits to
  `client/src/api/books.js` or `server/app.py`; the component tests also cover
  the `all` path, and `tests/test_books_api.py` runs unchanged as supporting
  evidence. No end-to-end browser coverage exists in the repository, so none
  is claimed.
