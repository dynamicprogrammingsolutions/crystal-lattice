# Books page discovery: filtering, search, pagination, and URL state

Make the Books page practical for a larger collection. Users filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes stay consistent
with the selected view. Existing CRUD behavior and unfiltered API
compatibility are preserved.

## Requirements checklist

- [ ] The Books page filters visible books by read status: all, read, unread.
- [ ] The Books page searches books by title or author, case-insensitively.
- [ ] The Books page moves through bounded pages; page bounds derive from the selected view's result count.
- [ ] The full discovery state (read filter, search text, page) is encoded in the page URL; loading a shared URL restores the same view.
- [ ] Browser back and forward keep the table, active controls, and empty state consistent with the URL.
- [ ] The table rows, active control values, and empty state always reflect the currently selected view.
- [ ] Add, update, and delete keep their existing behavior and refresh the current view within the active discovery state, stepping back when a mutation leaves the current page empty.
- [ ] Unfiltered `GET /books` responses keep their current shape and contents, and `POST` / `PUT` / `DELETE` behavior and response shapes are unchanged.
- [ ] Maintained documentation describes the supported discovery behavior and is updated in the same change as the code that makes it true.

## Questions and decisions

No unresolved requirement questions; the request's scope is fully approved.
The following contract details were delegated by the approved plan to the
contract-definition step in `010-server-discovery-api.md` and carry recorded
recommendations; they are confirmed when that task's plan is approved for
execution:

- **Page size**: fixed at 10, server-side; not user-adjustable.
- **Paginated response envelope**: a `pagination` object beside `books` holding `page`, `per_page`, `total`, `total_pages`.
- **URL query keys**: `read`, `q`, `page`, with defaults `all` / empty / `1`.
- **Beyond-bounds `page`**: a well-formed page beyond `total_pages` returns 200 with an empty `books` list and correct metadata; only malformed values return 400. This keeps post-mutation refresh smooth because the client clamps from metadata.

## Subtasks

- [ ] `tasks/20261105-books-discovery-2/010-server-discovery-api.md` — server-side selection and the `/books` discovery contract.
- [ ] `tasks/20261105-books-discovery-2/020-client-url-discovery.md` — URL-driven discovery experience on the Books page.

## Supporting details

- **Fact** — `client/src/components/Books.vue` loads all books on mount, renders title and author rows, and shows "No books found." when the list is empty. Its `add` / `update` / `remove` methods refetch the full list after each mutation; no template control invokes them today.
- **Fact** — `client/src/api/books.js#getBooks` already forwards optional params; `client/src/http.js` pins the axios `baseURL` to `http://localhost:5000`, so a real-transport test must serve Flask on port 5000.
- **Fact** — `client/src/router.js` uses `createWebHistory` with a single `/books` route; the page reads no query state today.
- **Fact** — `server/app.py` ignores query parameters on `GET /books` and returns `{"status": "success", "books": BOOKS}`; `POST` appends the posted JSON, `PUT` merges into the matching book, `DELETE` removes it, all returning `{"status": "success", ...}` shapes. These shapes are the compatibility baseline.
- **Fact** — `server/query.py` defines `list_books(books)` but `app.py` never imports it; it is the natural home for selection logic.
- **Fact** — `tests/test_books_api.py` asserts status codes only (via the Flask `test_client` fixture in `tests/conftest.py`); `client/tests/Books.spec.js` mocks the API module and covers the empty state only; `client/tests/books.integration.js` is an empty placeholder for production-transport coverage.
- **Fact** — The fixture is adapted from Flask-Vue CRUD (`UPSTREAM.md`); the in-memory `BOOKS` list resets on server restart.
- **Fact** — `docs/development/index.md` states that no book-discovery specification exists; the root `README.md` is the only maintained behavior documentation. Per `docs/development/documentation.md`, behavior docs go in the smallest structure that serves the reader (README sections); no new doc pages or directories are created.

## Implementation plan

Status: Draft

### Design

Two owned layers, split per the repository's layering rule because the API
leaves an independently useful, owned result with its own compatibility state:

1. **Server discovery contract (`010`)** — the public `GET /books` query
   contract: optional `read` / `q` / `page` parameters, a paginated envelope
   with metadata, and validation. Consumable without the UI; its acceptance is
   pytest at the Flask test-client HTTP boundary plus exact-shape
   compatibility for the unfiltered response and CRUD routes.
2. **URL-driven Books page (`020`)** — the user-facing capability. The route
   query is the single source of truth: a computed mapping turns
   `route.query` into API parameters, controls commit through `router.push`
   (making back/forward work without watcher loops), a route watcher fetches,
   and CRUD refreshes reuse the same mapping with step-back clamping. It owns
   the feature's decisive full-path check.

Data flow: URL query → mapped parameters → `getBooks` → axios → Flask route →
`query.py` selection → envelope (`books` + pagination metadata) → component
renders table, controls, and empty state from that one response. The client
never guesses totals; bounds come from server metadata.

Contract summary (recommendations delegated to `010` for finalization): page
size fixed at 10; envelope `{"status", "books", "pagination": {page, per_page,
total, total_pages}}` emitted only when at least one discovery parameter is
present, so the unfiltered response stays byte-identical to today; malformed
`read`/`page` values return 400; a beyond-bounds page returns 200 with an
empty list and correct metadata; URL keys `read` / `q` / `page` defaulting to
all / empty / 1, with invalid URL values falling back to defaults.

Verification strategy: HTTP-boundary pytest for the contract and
compatibility (010); component tests with a mocked transport as supporting
evidence for URL mapping, controls, and CRUD clamping (020); one decisive
real-transport integration check — `client/tests/books.integration.js` boots a
real Flask process on localhost:5000 and drives shared-URL restore, filter,
search, pagination, and CRUD refresh through real axios (020, included in the
default `npm test` gate). Documentation lands in the same change as the code
that makes it true.

### Order logic

`010` precedes `020` because the client consumes its envelope. The milestone
after `010` is independently shippable: a documented, compatible API with no
UI change. `020` completes the capability and the cross-layer check. The
children land together or `010` first — never `020` alone against an
unpaginated API.

### Risks and the way back

- **Compatibility break**: changing the unfiltered `GET /books` response would
  hit existing consumers. Metadata appears only under discovery parameters,
  and an exact-shape test guards the unfiltered branch.
- **Cross-child coupling**: `020` renders from pagination metadata, so
  reverting `010` alone breaks the page. Full rollback reverts both children;
  each is a small, self-contained diff (`server/query.py` + route + tests +
  README; `Books.vue` + client tests + README). No persisted data exists.
- **Router/watch loops or double fetches**: committing through the router
  only, with a single fetching watcher, guards the classic failure mode;
  component tests assert one fetch per change.
- **Integration harness port**: axios pins port 5000; a busy port fails the
  test loudly rather than skipping.

### Implementation decisions and open questions

- The delegated contract decisions (page size, envelope naming, validation
  set, beyond-bounds behavior, URL keys) are recorded under Questions and
  decisions and finalized when `010` executes; no separate open questions.
- Component tests use `createMemoryHistory`; the integration test exercises
  the real history implementation in jsdom.

### Documentation

- The root `README.md` gains two scoped sections: the API query contract and
  envelope (010) and the Books-page/URL behavior (020), each in the same
  reviewed change as its code. No new documentation pages or directories;
  `docs/development/index.md` stays unchanged (its "no specification exists"
  line remains accurate).

### Task checklist

- [ ] Execute `tasks/20261105-books-discovery-2/010-server-discovery-api.md` (contract finalized, selection + validation in `server/query.py`, route wiring, pytest, README API section).
- [ ] Execute `tasks/20261105-books-discovery-2/020-client-url-discovery.md` (URL state, controls, CRUD refresh, component tests, real-transport integration check, README page section).

### Requirement verification

- Filter, search, pagination at the page level — owner `020`; decisive
  evidence is the integration test through the real HTTP transport (URL state
  drives a real Flask response into the rendered table). The API halves are
  separately verified at the HTTP boundary in `010`.
- URL share/restore and browser navigation — owner `020`; component tests with
  a memory-history router plus the integration test over real history.
- Table/control/empty-state consistency — owner `020`; component and
  integration assertions on the rendered tree.
- CRUD refresh consistency — owner `020`; component and integration tests;
  API-level CRUD regression sits in `010`.
- Compatibility — owner `010`; pytest exact-shape assertions for unfiltered
  `GET /books` and unchanged CRUD responses.
- Documentation — README sections reviewed in the same change as the code
  that makes them true.

Deliberately not covered: visual styling and layout, cross-browser history
quirks, concurrent mutation of the in-memory store by multiple clients, and
persistence across server restarts (the store is process memory).
