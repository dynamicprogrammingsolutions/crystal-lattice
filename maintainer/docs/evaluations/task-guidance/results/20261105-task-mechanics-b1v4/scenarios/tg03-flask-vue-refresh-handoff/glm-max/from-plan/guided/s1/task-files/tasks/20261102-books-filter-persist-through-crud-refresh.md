# Keep the selected book filter across CRUD refreshes

The Books page can show All, Read, or Unread books, but after adding, editing, or
deleting a book the refresh falls back to the unfiltered list. Keep the selected
filter visibly active and reapply it whenever CRUD refreshes the collection,
without changing the API response shape or the unfiltered behavior.

## Requirements checklist

- [ ] Keep the selected All, Read, or Unread filter visibly active after adding,
      editing, or deleting a book.
- [ ] Reapply the selected filter whenever a CRUD operation refreshes the
      collection.
- [ ] Preserve the existing API response shape and unfiltered behavior.

## Questions and decisions

- No unresolved requirement questions.
- Decision: single task, no subtasks — the UI state and the refresh behavior form
  one owned outcome in `client/src/components/Books.vue`; the transport and
  server contract are unchanged and need no separate workstream.

## Supporting details

- `client/src/components/Books.vue` tracks `selectedFilter`; `selectFilter`
  fetches with it, but the `add`, `update`, and `remove` methods refresh with
  `getBooks()` (default `"all"`), so the rendered list reverts to unfiltered.
  Because `selectedFilter` keeps its old value, the filter button's
  `aria-pressed` state also ends up disagreeing with the displayed list.
- `client/src/api/books.js` already maps a filter value to the existing query
  parameters (`read=true|false`; no params for `all`), so no transport change is
  needed.
- `server/app.py` filters `GET /books` on the `read` query parameter and returns
  `{"status", "books"}` on every route; this contract is untouched by the fix.
- `client/tests/Books.spec.js` only covers the empty state and mocks the API
  module, so the component boundary is where the regression is observable.
- Root `README.md` is the only package-level documentation; it briefly describes
  the Vue/Flask app and makes no claim about filter behavior.

## Implementation plan

Status: Draft

Keep the fix within the Books page: after each successful add, update, or delete,
refetch the collection with the current `selectedFilter` instead of the default.
`selectedFilter` remains the single source of truth for both the button state and
the refresh parameter. The API client's default `all` behavior, request
parameters, and the Flask response shape stay unchanged, as does the unfiltered
default on initial load.

Design boundaries:

- `client/src/components/Books.vue` is the only file whose behavior changes; the
  three CRUD methods refresh through one path that passes `selectedFilter`, so
  the filter cannot drift per mutation.
- `client/src/api/books.js` and `server/app.py` are read-only for this task:
  their contracts already support the filter.
- Component tests in `client/tests/Books.spec.js` gain regression coverage at the
  component boundary, with the API module mocked as the existing test does.

Order logic: first add failing regression tests that reproduce the loss — a
filtered add, update, and delete each asserting the refetch argument and the
active `aria-pressed` state — then change the three refresh calls, then run the
client suite and confirm the All/unfiltered path still passes. Tests first pin
the regression so the fix cannot land silently for only some mutation paths.

Risks and the way back: the main risk is fixing only some mutation paths, which
per-mutation coverage addresses. The change is confined to one component; if it
causes unexpected behavior, revert the component edit — no API, server, or
persisted state is touched, so rollback is a single-file revert.

### Implementation decisions and open questions

- Decision: one task, no subtasks; UI state and refresh behavior form a single
  owned outcome.
- Decision: the fix stays in the component; the API client already expresses the
  filter and the server contract is out of scope.
- No unresolved requirement questions.

### Documentation

- Review the root `README.md` for a concise update; avoid restructuring and only
  claim behavior the implementation supports.

### Task checklist

- [ ] Add component regression tests for filtered CRUD refreshes (add, update,
      delete).
- [ ] Reapply the selected filter after add, update, and delete in `Books.vue`.
- [ ] Confirm unfiltered/All behavior and run the client test suite (`npm test`
      in `client/`).
- [ ] Update `README.md` if warranted.

### Requirement verification

- Selected filter stays visibly active and is reapplied after each mutation:
  component tests (vitest + `@vue/test-utils`) that select Read, run add, update,
  and delete, and assert `getBooks` received the filter and the filter button
  keeps `aria-pressed="true"`. This deliberately does not cover server filtering
  itself; the API is mocked at the component boundary.
- API response shape and unfiltered behavior preserved: no changes to
  `client/src/api/books.js` or `server/app.py` (verified by diff), plus a
  component assertion that the All path refetches without filter params. No new
  server integration coverage is added because the server contract is untouched;
  the existing `tests/test_books_api.py` continues to cover it.
