# Preserve Books filter across CRUD refreshes

The Books page's All/Read/Unread filter falls back to the unfiltered list after add, update, or delete, because the post-mutation reloads call `getBooks()` without the active filter. Keep the selected filter visibly active and reapply it on every CRUD-triggered refresh, without changing the API contract or unfiltered behavior.

## Requirements checklist

- [ ] After each successful add, update, or delete on the Books page, the collection refresh re-applies the currently selected filter (Read/Unread re-request with their filter; All re-requests unfiltered).
- [ ] The selected filter remains visibly active (the active filter button keeps its pressed state) through CRUD refreshes; filter selection behavior itself is unchanged.
- [ ] The existing API contract is preserved: `/books` response shape, the Read/Unread query semantics, and the unfiltered All behavior are unchanged, with no modifications to `server/app.py` or the request construction in `client/src/api/books.js`.

No unresolved requirement questions and no scope-changing decisions are open.

## Supporting details

- Fact: the regression lives in `client/src/components/Books.vue:32,36,40` — `add`, `update`, and `remove` reload via `getBooks()` with no argument, discarding the active filter.
- Fact: `selectFilter` (`client/src/components/Books.vue:26-29`) already shows the intended pattern: set `selectedFilter`, then reload via `getBooks(value)`.
- Fact: the active state is rendered from `selectedFilter` via `:aria-pressed` (`client/src/components/Books.vue:7`), so keeping `selectedFilter` unchanged automatically keeps the visible state; only the reload calls ignore it.
- Fact: `getBooks(filter = "all")` (`client/src/api/books.js:3-6`) already maps `all` → no params, `read` → `{ read: true }`, `unread` → `{ read: false }`; its signature already accepts the filter, so no transport change is needed.
- Fact: the server already honors the filter: GET `/books` filters on the `read` query param and returns `{ "status": "success", "books": [...] }` (`server/app.py:15-20`); POST/PUT/DELETE responses are never used as the refresh source — the component always re-GETs.
- Fact: `client/src/http.js` exports a shared axios instance used by all API functions, so mocking that module in component tests records the real requests produced by the real `getBooks` mapping.
- Fact: `client/tests/Books.spec.js` currently mocks `../src/api/books` and only covers the empty-state render; there is no coverage of the filter→params mapping or of CRUD refreshes.
- Fact: the Books component has no child components emitting events and no mount-time fetch; tests can invoke `add`/`update`/`remove`/`selectFilter` directly on the mounted wrapper.
- Failed approach (the current code is the regression): reloading the collection without passing the active filter after mutations.

## Execution plan

Status: Draft

### Design

`selectedFilter` stays the single source of truth for both the pressed-button state and the collection reload. Extract a shared `refreshBooks()` method in `Books.vue` that calls `getBooks(this.selectedFilter)` and assigns `(await ...).data.books`, exactly as `selectFilter` does today. `selectFilter` becomes "set `selectedFilter`, then `refreshBooks()`", and `add`, `update`, and `remove` await their mutation call and then call `refreshBooks()`. Because All maps to a param-less request inside the existing `getBooks`, the unfiltered path is preserved by construction. No changes to `client/src/api/books.js`, `client/src/http.js`, `server/app.py`, or any response shape.

Compatibility: the component's public surface (template, props-free methods, `books`/`selectedFilter` state) is unchanged; only the three reload call sites gain the filter argument via the shared method.

Verification strategy: component tests in `client/tests/Books.spec.js` mock the `../src/http` module instead of `../src/api/books`, so the real `getBooks` filter→params mapping executes and assertions can check the actual request the app would send. The mock only records requests; the claimed behavior (re-applying the filter) is produced by the component and API client under test, not by the mock. The existing empty-state test is kept and adapted to the new mock target.

### Steps

1. Update `client/src/components/Books.vue`: add `refreshBooks()` reading `this.selectedFilter`; route `selectFilter`, `add`, `update`, and `remove` collection reloads through it; remove the `// regression: filter lost` call sites.
2. Update `client/tests/Books.spec.js`: mock `../src/http` with `vi.fn()` methods resolving `{ data: { status: "success", books: [...] } }`; keep the empty-state test passing.
3. Add coverage: select Read and Unread, then for each of add, update, and remove assert the mutation request fired and the subsequent collection GET carries the active filter's params (`read: true` / `read: false`) and the button keeps `aria-pressed`; assert the All path issues a param-less GET after a mutation and on selection.
4. Run the client suite (`npm test` in `client/`) and the server suite (pytest, root `tests/`) and confirm both collect and exit cleanly.

### Implementation decisions and open questions

- Decision (local, reversible): component tests mock the shared axios instance (`../src/http`) rather than the API module, so the real `getBooks` mapping is exercised and requests are asserted at the transport boundary. This strengthens the earlier sketched verification (which asserted the filter argument at the API-module boundary) at no extra cost; the presented behavioral scope is unchanged.
- No open material questions. Server and client transport are untouched, so no compatibility or persisted-data decisions arise.

### Documentation

- None. No new public behavior is introduced; the existing `README.md` statement remains accurate. The fix restores documented intended behavior of the filter controls.

### Task checklist

- [ ] Add `refreshBooks()` to `Books.vue` and route `selectFilter`/`add`/`update`/`remove` reloads through it.
- [ ] Retarget the spec's mock to `../src/http` and keep the existing empty-state test passing.
- [ ] Add CRUD-refresh persistence coverage for Read, Unread, and All, including `aria-pressed` assertions.
- [ ] Run client vitest suite and root pytest suite; both exit cleanly.

### Requirement verification

- Requirements 1 and 2 (reapply filter on CRUD refresh; filter stays visibly active): component tests mounting `Books.vue` with the transport mocked — after each mutation the test asserts the follow-up GET `/books` request carries the active filter's params and the active button still has `aria-pressed="true"`. The component and real `getBooks` produce the behavior; the mock only records requests, so this is decisive at the component + API-client boundary.
- Requirement 3 (API contract and unfiltered behavior preserved): the All-path assertions verify a param-less GET `/books` through the real mapping; no diffs to `server/app.py` or `client/src/api/books.js`; the existing server tests in `tests/test_books_api.py` continue to pass unchanged.

### Additional implementation verification

- Run the full client suite and the root pytest suite together to catch cross-boundary regressions; report any suite that cannot run (e.g. pytest not installed) as not run rather than skipping silently.
