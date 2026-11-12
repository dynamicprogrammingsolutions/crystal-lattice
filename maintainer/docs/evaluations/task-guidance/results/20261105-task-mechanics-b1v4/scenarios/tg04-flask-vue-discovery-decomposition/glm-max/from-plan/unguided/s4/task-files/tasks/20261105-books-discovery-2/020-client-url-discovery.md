# Client discovery: URL-driven filtering, search, and pagination on the Books page

Make the Books page URL-driven: the read-status filter, title/author search,
and bounded pagination controls stay synchronized with the route query, and
CRUD refreshes respect the selected view. Consumes the server contract from
`010-server-discovery-api.md`.

Parent Task: tasks/20261105-books-discovery-2/000-main.md

Depends On: tasks/20261105-books-discovery-2/010-server-discovery-api.md

## Requirements checklist

- [ ] Discovery state lives in the route query (`read`, `q`, `page`); absent or invalid values fall back to defaults (all / empty / 1) without errors.
- [ ] Loading or sharing a URL reproduces the same view: mapped parameters fetch the matching page through `getBooks`.
- [ ] Changing any control commits through the router (history push) and refetches; browser back and forward restore controls, table, and empty state.
- [ ] The page offers a read-status control (all / read / unread), a debounced search input matching title or author server-side, and pagination controls (previous / next, a page indicator, disabled at bounds) derived from the server's pagination metadata.
- [ ] Table rows, active control values, and the empty state ("No books found." for no matches) always reflect the selected view.
- [ ] `add`, `update`, and `remove` keep their existing semantics, refetch using the active discovery state, and step back to the last valid page — updating the URL — when a mutation empties the current page.
- [ ] Component tests (mocked transport, memory-history router) cover URL-to-parameter mapping, control-to-URL commits, back/forward consistency, bounds and disabled states, the empty state, and CRUD refresh stepping.
- [ ] `client/tests/books.integration.js` boots a real Flask server process on `localhost:5000` and verifies through the real axios transport: shared-URL restore, filter, search, pagination, and CRUD refresh. This is the feature's decisive full-path check and runs in the default `npm test` gate.
- [ ] The root `README.md` documents the page and URL behavior in the same change as the code.

## Supporting details

- **Fact** — `Books.vue` CRUD methods exist but no template control invokes them; preserve the methods and their refresh semantics without adding CRUD UI (not requested).
- **Fact** — `getBooks(params)` already forwards query parameters; the component currently reads `.data.books`.
- **Fact** — axios `baseURL` is pinned to `http://localhost:5000` (`client/src/http.js`), so the integration harness must start Flask on port 5000.
- **Fact** — `Books.spec.js` mounts the component with the API module mocked; extend rather than replace, keeping the existing empty-state test.
- **Fact** — `books.integration.js` is an empty placeholder noting that no production-transport coverage exists; filling it treats the harness as maintained test infrastructure verified through a real consumer.
- **Fact** — The paginated envelope supplied by `010`: `books` page items plus pagination metadata (`page`, `per_page`, `total`, `total_pages`); `total_pages` is at least 1; a beyond-bounds page returns an empty list with metadata, so the client clamps from metadata.

## Implementation plan

Status: Draft

### Approach

The route query is the single source of truth. A computed mapping turns
`route.query` into API parameters (omitting `read` when `all`, `q` when empty,
`page` when 1), so the same mapping drives initial load, control commits, and
CRUD refreshes. Controls commit through `router.push` only — never by mutating
local state directly — which makes back/forward work without watcher loops;
a watcher on the route performs the fetch. Search input is debounced (~300 ms)
before committing; discrete control changes commit immediately. Pagination
controls read `total_pages` from the response; previous/next disable at the
bounds and an indicator shows position. On CRUD refresh, if the active page
comes back empty while `total_pages` is smaller, the component steps back to
the last valid page through the same router commit path. No-result views keep
the existing "No books found." text. The client never guesses totals; bounds
come from server metadata.

### Steps

1. Add the URL-to-parameters mapping and the route-watcher fetch to `Books.vue`.
2. Add the read-status control, debounced search input, and pagination controls to the template.
3. Rework `add` / `update` / `remove` refreshes to use the active view state with step-back clamping.
4. Extend `Books.spec.js` with a memory-history router per the requirements checklist.
5. Implement the integration harness (spawn Flask on port 5000 in test setup, stop in teardown) and the full-path tests in `books.integration.js`.
6. Update the root `README.md` page section in the same change.
7. Run `npm test` (both files collect and exit cleanly), then `pytest` once to confirm the coupled API behavior still passes.

### Risks and the way back

- Router/watch feedback loops or double fetches are the classic failure mode;
  committing through the router only, and fetching in one watcher, guards it —
  component tests assert a single fetch per change.
- This child breaks if the `010` envelope changes; the dependency is declared,
  and the children land together or `010` first.
- Port 5000 must be free for the integration run; the harness fails loudly
  rather than silently skipping.
- Blast radius is `Books.vue`, `client/tests/*`, and README; rollback reverts
  those files. The `010` API remains valid standalone, so this child can be
  rolled back independently.

### Implementation decisions and open questions

- URL keys `read` / `q` / `page` with defaults `all` / empty / `1`; invalid
  URL values fall back to defaults rather than erroring.
- Search commits are debounced ~300 ms; filter and page changes commit
  immediately.
- Component tests use `createMemoryHistory`; the integration test exercises
  the real history implementation in jsdom.
- No open questions.

### Documentation

- Root `README.md` gains a short Books-page section (controls, URL keys,
  defaults); no new documentation pages or directories.

### Task checklist

- [ ] URL-to-parameters mapping and route-watcher fetch
- [ ] Filter, search, and pagination controls
- [ ] CRUD refresh with step-back clamping
- [ ] Component tests extended
- [ ] Integration harness and full-path tests
- [ ] README page section
- [ ] `npm test` and `pytest` run clean

### Requirement verification

- URL state, navigation, controls, empty state, and CRUD refresh at the
  component boundary — extended `Books.spec.js` (mocked transport; supporting
  evidence only).
- Decisive full-path check — `books.integration.js` against a real Flask
  process through real axios: a shared URL restores the exact view, and
  filter, search, pagination, and CRUD round-trips traverse page → transport →
  route → selection together. Per-side component tests plus API tests do not
  substitute for this check.
- Deliberately not covered: visual styling, cross-browser history quirks, and
  concurrent mutation of the shared in-memory store by multiple clients.
