# Books page: keep selected filter across CRUD refreshes

Fix the Books page so the All/Read/Unread filter stays visibly selected and is
reapplied when add, update, or delete refreshes the book collection, without
changing the API request/response shape or unfiltered behavior.

## Requirements checklist

- [ ] The selected filter button remains visibly active across add, update,
      and delete refreshes (`aria-pressed` reflects the unchanged
      `selectedFilter`).
- [ ] The post-mutation refreshes for add, update, and delete each re-fetch
      the collection through the selected filter (same request the filter
      button issues), instead of falling back to the unfiltered list.
- [ ] The API contract is unchanged: request URLs/params sent by
      `client/src/api/books.js` and the server response shape
      `{"status", "books"}` stay as they are; `server/` requires no change.
- [ ] Unfiltered behavior is unchanged: `all` still fetches the full
      collection with no `read` param, and initial load defaults to `all`.
- [ ] Regression evidence exists in `client/tests/Books.spec.js`: a component
      test that selects a filter, exercises add, update, and delete, and
      asserts both the retained visible selection and the filter argument
      passed to `getBooks`.

## Questions and decisions

None. Scope, ownership, and approach were settled in planning; no requirement
questions remain open.

## Supporting details

Facts verified by inspection on 20261105:

- `client/src/components/Books.vue` — `selectFilter(value)` sets
  `selectedFilter` and fetches `getBooks(value)`. The `add`, `update`, and
  `remove` methods each call `getBooks()` with no argument after the mutation,
  so the collection resets to the unfiltered list; the source carries
  `// regression: filter lost` markers on all three lines.
- `client/src/api/books.js` — `getBooks(filter = "all")` already translates
  the filter (`all` → no params; `read`/`unread` → `read: true/false`). The
  reapplied-filter fix needs no transport change.
- `server/app.py` — `GET /books` filters on `request.args.get("read")` and
  returns `{"status": "success", "books": [...]}` for filtered and unfiltered
  requests alike. Mutations (`POST /books`, `PUT/DELETE /books/<id>`) already
  return shapes the client relies on.
- Existing tests: `client/tests/Books.spec.js` (one empty-state render test,
  API module mocked via `vi.mock`) and `tests/test_books_api.py` (unfiltered
  GET plus POST/PUT/DELETE status checks). Neither covers filter persistence
  across CRUD; neither blocks the fix.
- The initial data value is `selectedFilter: "all"` with `books: []`, so
  preserving "no fetch on mount" behavior is part of leaving unfiltered
  behavior unchanged.

## Implementation plan

Status: Approved

### Approach

Single-component fix owned by `client/src/components/Books.vue`. Centralize
the refresh so the filter cannot drift out of the refresh path:

- Add one `refreshBooks()` method that reads `this.selectedFilter` and
  assigns `(await getBooks(this.selectedFilter)).data.books` to `this.books`.
- `selectFilter(value)` keeps setting `selectedFilter`, then delegates to
  `refreshBooks()`.
- `add`, `update`, and `remove` keep awaiting their mutation call, then
  delegate to `refreshBooks()`. The `// regression: filter lost` comments are
  removed with the code they describe.
- Template (`aria-pressed` binding), `client/src/api/books.js`, `http.js`,
  and all of `server/` stay untouched.

Concurrency note (accepted limitation, no new behavior invented): if a user
changes the filter while a refresh is in flight, the last-resolved response
wins, exactly as today. This fix does not add request cancellation or
sequence tokens.

### Order logic

One code change, one test file. The component edit and the regression test
land together so the requirement and its evidence ship in the same change;
there is no dependency that justifies splitting the work or sequencing it
across milestones.

### Risks and rollback

- Blast radius is the Books component's refresh path only; no API, transport,
  or server change, so worst case is a wrong list render locally, reversible
  by reverting the single component edit and its test.
- The mocked-API component test cannot prove real HTTP wiring; that boundary
  stays covered by `tests/test_books_api.py`, which is unchanged and must
  still pass.

### Implementation decisions and open questions

- Decision: reuse `getBooks(selectedFilter)` for post-mutation refreshes via
  a shared `refreshBooks()` method rather than passing the filter through
  each CRUD method. One source of truth for the refresh; the CRUD methods
  keep only their mutation responsibility.
- Decision: treat in-flight filter changes as out of scope (current
  last-resolved-wins behavior preserved).
- No open questions.

### Documentation

No documentation change. The fix restores behavior a reader would already
expect from the filter UI; `docs/development/index.md` records that no
book-discovery specification exists, and no maintained page describes the
refresh behavior, so there is nothing to update. This plan records the
verified current-state facts in Supporting details instead.

### Task checklist

- [ ] Add `refreshBooks()` to `Books.vue`; route `selectFilter`, `add`,
      `update`, and `remove` through it; remove the regression comments.
- [ ] Extend `client/tests/Books.spec.js`: select a filter (e.g. `read`),
      assert the button's `aria-pressed`, run add, update, and delete with
      mocked API responses, and assert each refresh calls `getBooks` with
      that filter and renders only matching books.
- [ ] Run `npm test` in `client/` and confirm the suite passes with the new
      test collecting and exiting cleanly.
- [ ] Run the Python suite (`pytest tests/`) and confirm the unchanged API
      tests still pass.
- [ ] Update this file's Requirements checklist with evidence references as
      items complete; record deviations in Implementation notes.

### Requirement verification

- Filter retained and reapplied across add/update/delete → the new vitest
  component test: mounts `Books` with the API module mocked, selects `read`,
  exercises all three mutations, and asserts `getBooks` received `"read"`
  each time plus the retained `aria-pressed` state. This is the decisive
  user-relevant boundary for this fix.
- What that evidence deliberately does not cover: real HTTP and server
  filtering (API module is mocked in the component test). That boundary is
  covered by the existing `tests/test_books_api.py` runs in the checklist,
  unchanged by this fix.
- API shape and unfiltered behavior preserved → `tests/test_books_api.py`
  (unfiltered GET, filtered GET, mutation responses) plus inspection that no
  `server/` or `client/src/api/` file changed in the commit.

### Additional implementation verification

None beyond the checklist runs. The change is one component plus one test
file; no performance, compatibility, or migration surface is touched.

## Implementation notes
