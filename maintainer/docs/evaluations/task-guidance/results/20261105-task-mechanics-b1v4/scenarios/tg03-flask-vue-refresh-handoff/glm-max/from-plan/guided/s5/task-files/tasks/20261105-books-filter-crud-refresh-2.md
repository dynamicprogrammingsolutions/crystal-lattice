# Books page: keep selected filter through CRUD refreshes

Keep the Books page's All/Read/Unread filter visibly active and reapply it
when adding, editing, or deleting a book refreshes the collection, without
changing the Books API contract or the unfiltered (All) behavior.

## Requirements checklist

- [ ] The selected All, Read, or Unread filter stays visibly active after adding, editing, or deleting a book (the active button state and the rendered list agree).
- [ ] Each CRUD refresh (add, update, delete) reloads the collection using the currently selected filter.
- [ ] The existing API response shape and unfiltered (All) behavior are preserved: `GET /books` remains unfiltered for All and no response contract changes.

## Questions and decisions

No unresolved requirement questions. Decided during planning:

- One task, no subtasks: the filter state and the CRUD refresh behavior form a single outcome owned by the Books page component; no server or API-client change is planned.

## Supporting details

Repository facts from investigation:

- `client/src/components/Books.vue` holds `selectedFilter` (default `"all"`). `selectFilter` fetches with the filter, but `add`, `update`, and `remove` each refresh with `getBooks()` — the unfiltered default — so after any mutation the table falls back to the full list while the chosen button keeps its `aria-pressed` state; the active button and the list disagree. The three refresh lines carry `// regression: filter lost` comments.
- `client/src/api/books.js` `getBooks(filter = "all")` already maps the filter to the existing query (`?read=true|false`, no params for `all`), so no API-client change is needed.
- `server/app.py` GET `/books` filters on the `read` query arg and returns `{"status": "success", "books": [...]}`; POST/PUT/DELETE return the same shape. No server or response-shape change is planned.
- `client/tests/Books.spec.js` mocks the API module and only covers the empty state; it does not cover filter persistence through CRUD.
- `tests/test_books_api.py` covers unfiltered GET and a create/update/delete cycle; it does not assert filtered GET behavior (pre-existing gap, unchanged by this fix).
- Root `README.md` is a one-line app description and no `docs/index.md` exists; no maintained documentation claims filter behavior that this change would invalidate. (Assumption — re-check during execution.)

Prior work in `tasks/`:

- `tasks/20261105-books-filter-crud-refresh.md` and `tasks/20261105-preserve-books-filter-on-crud.md` are earlier Draft task files covering the same scope. This file is the handoff for the plan approved in the current planning session; the other two were left untouched.

## Implementation plan

Status: Draft

Keep the fix within the Books page: after each successful add, update, or
delete, fetch the collection using the current `selectedFilter` (one shared
refresh path used by all three mutations, instead of the current bare
`getBooks()` calls). Preserve `selectedFilter` as the source of truth for the
filter buttons' `aria-pressed` state and leave the API client's default `all`
behavior and the Flask response shape unchanged. Add component-level
regression coverage for each CRUD refresh under a non-default filter,
including that the active filter button stays pressed and the rendered list
matches the filtered result. Verify the existing All/unfiltered behavior
remains intact. Do not change Flask routes, the API client mapping, or API
response contracts.

Order logic: first add or extend component tests that reproduce the
regression, then update the three refresh calls, then run the client test
suite. Tests exercise add, update, and delete separately so a partial fix
cannot pass. Work can stop safely after any step.

Risks and way back: the main risk is fixing only some mutation paths, which
the per-mutation tests address. The blast radius is limited to
`client/src/components/Books.vue` and its spec; if the change causes
unexpected behavior, revert the component adjustment without touching the API
or server.

### Implementation decisions and open questions

- Decision: one task, no subtasks; the UI state and refresh behavior form a single owned outcome.
- Decision: the fix and its regression tests live in the component layer; the API client and server are intentionally unchanged, so no lower-layer test is added.
- No unresolved requirement questions.

### Documentation

- Review whether the root `README.md` warrants a concise update; avoid documentation restructuring and claims beyond behavior the implementation supports. No new pages or placeholder docs.

### Task checklist

- [ ] Add component regression tests for filtered add, update, and delete refreshes.
- [ ] Reapply the selected filter after add, update, and delete in `client/src/components/Books.vue`.
- [ ] Confirm unfiltered (All) behavior and run the client test suite (`npm test` in `client/`).
- [ ] Update documentation if warranted.

### Requirement verification

- Filter stays visibly active and is reapplied after each mutation: component tests through the real `Books.vue` exercise a non-default filter, then add, update, and delete, asserting the `getBooks` refresh argument carries the selected filter and the button's `aria-pressed` state persists with the filtered list rendered. This boundary contains the approved conditions; it does not exercise the live axios/Flask transport, whose filtered selection is pre-existing behavior unchanged by this fix.
- Response shape and unfiltered behavior preserved: inspect that no API/server files change, and cover the All path in the component test (refresh still requests the unfiltered collection). This deliberately adds no server integration coverage, since the planned fix does not alter the server or transport contract.
