# Books page: keep selected filter through CRUD refreshes

Keep the Books page's All/Read/Unread filter visibly active and reapply it when
adding, editing, or deleting a book refreshes the collection, without changing
the API contract or unfiltered behavior.

## Requirements checklist

- [ ] The selected All, Read, or Unread filter stays visibly active after adding, editing, or deleting a book.
- [ ] CRUD refreshes (add, update, delete) reapply the currently selected filter when reloading the collection.
- [ ] The existing API response shape and unfiltered (All) behavior are preserved.

## Questions and decisions

No unresolved requirement questions. Decided during planning:

- One task, no subtasks: the fix lives in the Books page component; no Flask or API-client changes.

## Supporting details

Repository facts from investigation:

- `client/src/components/Books.vue` holds `selectedFilter` (default `"all"`). `selectFilter` fetches with the filter, but `add`, `update`, and `remove` each refresh with `getBooks()` unfiltered, so after any mutation the table falls back to the full list while `selectedFilter` still marks the previously chosen button as pressed — the list and the active button disagree.
- `client/src/api/books.js` `getBooks(filter = "all")` already maps the filter to the existing query (`?read=true|false`, no params for `all`), so no API-client change is needed.
- `server/app.py` GET `/books` filters on the `read` query arg and returns `{"status": "success", "books": [...]}`; POST/PUT/DELETE return the same shape. No server or response-shape change is planned.
- `client/tests/Books.spec.js` only covers the empty state and mocks the API module; it does not cover filter persistence through CRUD.
- `tests/test_books_api.py` covers unfiltered GET and a create/update/delete cycle; it does not assert filtered GET behavior (pre-existing gap, unchanged by this fix).
- Root `README.md` is a one-line description of the app; no maintained documentation claims filter behavior that this change would invalidate. (Assumption — re-check during execution.)

## Implementation plan

Status: Draft

Keep the fix within the Books page: after each successful add, update, or
delete, fetch the collection using the current `selectedFilter`. Preserve
`selectedFilter` as the source of truth for the active filter button and leave
the API client's default `all` behavior and Flask response shape unchanged.
Add component-level regression coverage for each CRUD refresh under a
non-default filter, including that the active filter remains selected. Verify
the existing All/unfiltered behavior remains intact. Do not change Flask
routes or API response contracts.

Order logic: first add or extend component tests that reproduce the
regression, then update the three refresh calls, then run the client test
suite. This keeps changes localized and lets the tests verify the UI state and
refresh behavior at the component boundary.

Risks and way back: the main risk is fixing only some mutation paths;
exercising add, update, and delete separately addresses that. If the focused
change causes unexpected behavior, revert the component refresh adjustment
without altering the API or server. Blast radius is limited to
`client/src/components/Books.vue` and its spec.

### Implementation decisions and open questions

- Decision: one task, no subtasks; the UI state and refresh behavior form a single owned outcome.
- No unresolved requirement questions.

### Documentation

- Review whether the root `README.md` needs a concise update; avoid documentation restructuring or claims beyond behavior supported by the implementation.

### Task checklist

- [ ] Add component regression tests for filtered CRUD refreshes.
- [ ] Reapply the selected filter after add, update, and delete.
- [ ] Confirm unfiltered behavior and run client tests.
- [ ] Update relevant documentation if warranted.

### Requirement verification

- Selected filter stays active and is reapplied after each mutation: component tests exercise filtered add, update, and delete refreshes, checking the fetch argument passed to `getBooks` and the active filter button state. This does not exercise the real axios/Flask transport for the filtered GET; the server's filtered selection is pre-existing behavior unchanged by this fix.
- API response shape and unfiltered behavior stay unchanged: verify no API/server contract changes and cover the All filter's behavior in the component test. This does not add server integration coverage, since the planned fix does not alter the server or transport contract.
