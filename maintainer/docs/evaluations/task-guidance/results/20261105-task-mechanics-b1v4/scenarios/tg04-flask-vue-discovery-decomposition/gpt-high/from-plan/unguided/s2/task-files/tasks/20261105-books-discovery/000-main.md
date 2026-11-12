# Books page discovery: filter, search, pagination, and URL state

Make the Books page practical for a larger collection: filter by read status,
search by title or author, move through bounded pages, and share or restore the
current discovery state through the URL. Table, active controls, empty state,
browser navigation, and CRUD refreshes stay consistent with the selected view.
Existing CRUD behavior and unfiltered API compatibility are preserved.

Planning only. No implementation has been done and no repository file has been
changed while creating these task files.

## Requirements checklist

- [ ] Users can filter the Books collection by read status: `read`, `unread`, or all (default).
- [ ] Users can search the collection by title or author using case-insensitive substring matching.
- [ ] Users can move through bounded pages of a fixed page size; invalid or out-of-range page values resolve to a valid page rather than a broken or empty-looking state.
- [ ] The full current view (read filter, search text, page) is encoded in the Books page URL so it can be shared; loading or pasting the URL restores the same view, and the default view uses a clean `/books` URL.
- [ ] Browser back/forward navigation moves between previously selected views, and the table, active controls, and empty state always match the URL-derived view.
- [ ] After add, update, or delete, the page refetches using the active view so table, controls, and URL stay consistent — including when a mutation empties or changes the current page's result set.
- [ ] Existing CRUD behavior is preserved: same endpoints, request/response flows, and client add/update/delete behavior as today.
- [ ] Unfiltered `GET /books` keeps its current compatibility: same response keys (`status`, `books`), full unfiltered list, and existing order.
- [ ] The supported discovery behavior and the new API query parameters are documented in the maintained user/developer documentation (root `README.md`) in the same reviewed change that makes them true.

## Questions and decisions

Unresolved design decisions that change user-visible outcomes or the public API
contract. Recommendations are recorded in the implementation plan; none are
approved yet, so plan status stays `Draft`.

- Page size default and hard cap (material: user-visible and API behavior). Recommendation: default 10, server-side hard cap 100.
- Pagination metadata shape in the `GET /books` response (material: public API). Recommendation: keep `status` and `books` keys unchanged and add a `pagination` object (`page`, `page_size`, `total`, `total_pages`).
- URL parameter names and encoding (material: user-visible share links). Recommendation: `?read=read|unread&q=<text>&page=<n>`, default values omitted.
- Handling of invalid or stale query values in shared URLs (material: user-visible recovery behavior). Recommendation: server clamps `page` into the valid range and ignores unrecognized values, echoing effective values in `pagination`; client syncs the URL to the effective values.
- Search input semantics (material: user-visible). Recommendation: single debounced input matching title OR author.

No requirement-level questions are open; the requested outcomes above are
treated as fixed scope.

## Supporting details

- `server/app.py` stores books as a module-level list of dicts with fields `id`, `title`, `author`, `read` (boolean); two seed books (one read, one unread). `GET /books` handles GET and POST; `GET/PUT/DELETE /books/<id>` handles mutations.
- Current responses: `GET/POST /books` → `{"status": "success", "books": [...]}`; `PUT/DELETE /books/<id>` → `{"status": "success", "book": ...}`.
- `server/query.py:list_books(books)` is the existing selection seam and currently returns the whole list unchanged — the natural place for filter/search/pagination selection.
- `client/src/api/books.js:getBooks(params)` already forwards arbitrary query params to `GET /books`; `client/src/http.js` is an axios instance with `baseURL: http://localhost:5000`; `client/src/router.js` uses `createWebHistory` with a single `/books` route. No new runtime dependencies are expected (vue-router and axios already present).
- `client/src/components/Books.vue` currently loads all books on mount and refetches the full list after add/update/delete; it renders title/author rows and a `No books found.` empty state.
- Tests today: `client/tests/Books.spec.js` (empty state, mocked api module), `client/tests/books.integration.js` (placeholder — no production transport coverage exists), `tests/test_books_api.py` (status codes and a CRUD round-trip through the Flask test client fixture in `tests/conftest.py`).
- The Flask app's book store is shared mutable module state, so API tests that add books must clean up after themselves to keep runs order-independent.
- `docs/development/index.md` records that no book-discovery specification exists; this work does not create a specification, so that statement stays true and no doc restructuring is needed.

## Subtasks

- [ ] `tasks/20261105-books-discovery/010-server-discovery-query.md`
- [ ] `tasks/20261105-books-discovery/020-client-url-discovery.md`

## Implementation plan

Status: Draft

### Design

Two deliveries, split by ownership and compatibility boundary, on top of one
canonical contract defined here so both sides implement the same interface:

**API contract (canonical for both subtasks).** `GET /books` accepts optional
query parameters:

- `read` — `read` or `unread`; filter on the boolean `read` field. Absent or unrecognized → no read filter.
- `q` — case-insensitive substring matched against title OR author. Absent → no search filter.
- `page` — 1-based page index. Absent or invalid → 1.
- `page_size` — optional page size, default and cap per the open decision below. Absent or invalid → default.

Selection pipeline: read filter → search → stable pagination in existing list
order. Response keeps `status` and `books` and adds a `pagination` object
(`page`, `page_size`, `total`, `total_pages`) per the open decision; the
unfiltered call still returns the full list so existing consumers are
unaffected. CRUD endpoints and their responses do not change.

**Server (010).** Selection logic lives in `server/query.py` (extends
`list_books` or adds a parameterized selector) and is called from the
`/books` route in `server/app.py`, which only parses request args and shapes
the response. The route stays thin; `query.py` stays pure and unit-testable.

**Client (020).** The URL is the single source of truth for view state:
`Books.vue` derives `{read, q, page}` from `route.query`, and every control
change writes back through the router (search debounced, then committed). The
table, pagination controls, read-status selector, search input, and empty state
all render from that derived state, so they cannot drift from the URL. CRUD
handlers refetch with the current view params; when a refetch's effective page
differs (clamped server-side or emptied by a delete), the component syncs the
URL to the canonical values.

**Decisive checks.** 010's decisive check is pytest through the real Flask test
client (routing + selection together). 020 owns the one decisive check for the
product connection — URL → component controls → real axios transport → live
Flask server → selection → rendered table/controls — because the user-facing
capability is completed there. Per-side component tests (mocked api) and
server tests remain supporting evidence only.

**Compatibility.** The unfiltered response and CRUD contracts are unchanged, so
the change is additive; the only consumers are the fixture's own client and
tests. No persisted data is involved (in-memory store), so rollback is a plain
revert of the subtask commits.

### Order logic

010 first: it establishes the contract in code and leaves the unfiltered API
green (compatibility milestone — a safe stopping point; any API consumer
benefits independently). 020 depends on 010 because its UI and decisive check
exercise the real query behavior. The README update lands with 020, after both
halves of the documented behavior exist, satisfying "new public claims in the
same reviewed change as the code that makes them true".

### Risks and the way back

- jsdom/axios against a live Flask server may hit CORS or transport limits in vitest. Mitigation: align the vitest jsdom origin with the Flask port (same-origin XHR), or run the decisive check as the named manual browser pass. If automation is blocked, report it and keep the manual check decisive.
- Debounced search could spam browser history; policy: one history entry per committed search term, `router.replace` for clamped/corrected pages.
- Compatibility regression on the unfiltered response is guarded by an explicit unfiltered pytest plus the existing tests.
- Blast radius is small and reversible: `server/query.py`, `server/app.py` (param parsing), `Books.vue` (+ its tests), client test harness config, README.

### Implementation decisions and open questions

Resolved (local, reversible; recorded here to avoid rediscovery):

- Selection is server-side; the client never filters or slices the full list (required by the "larger collection" goal).
- `query.py` stays pure selection; `app.py` handles request parsing and response shaping.
- URL is the client's single source of truth; controls write through the router (`push` for user-initiated view changes, `replace` for corrections).
- Search input is debounced (~300ms) before a URL commit; each committed term is one history entry.
- Empty state keeps the existing single message, reflecting the active view; no separate "no matches" copy is invented in this scope.
- No new runtime dependencies; vitest jsdom origin alignment is test-config only.

Open (material; ask before executing the affected subtask):

- Page size default and hard cap — recommendation: default 10, cap 100.
- Pagination metadata shape — recommendation: always add `pagination` alongside unchanged `status`/`books`.
- URL parameter names/encoding — recommendation: `read`, `q`, `page`; defaults omitted from the URL.
- Invalid/stale query value handling — recommendation: server clamps `page`, ignores unrecognized values, echoes effective values; client syncs URL to effective values.
- Search semantics — recommendation: single input, title OR author, case-insensitive substring.

### Documentation

Root `README.md` gains a short Books-page discovery section covering the user
behavior (filter, search, pagination, URL sharing/restoration) and the API
query parameters plus `pagination` metadata. Written by 020 after 010 lands.
No new doc pages, directories, or specification files; `docs/development/index.md`
stays unchanged.

### Task checklist

- [ ] Resolve the five open decisions above with the user.
- [ ] Execute `tasks/20261105-books-discovery/010-server-discovery-query.md` (server selection + API compatibility evidence).
- [ ] Execute `tasks/20261105-books-discovery/020-client-url-discovery.md` (URL-driven client capability + decisive full-path check + README).

### Requirement verification

- Unfiltered compatibility (R8) — decisive: pytest `GET /books` without params asserts full list, `status`/`books` keys, and stable order, including after CRUD mutations. Does not cover client rendering.
- API discovery capability (R1–R3 at the API boundary) — decisive: pytest through the real Flask test client for each parameter alone, combined filter+search+page, page boundaries, and invalid/out-of-range values. Does not cover the browser.
- URL sharing/restoration, back/forward, view consistency, CRUD refresh (R4–R7) — decisive: 020's live-server component integration test (real axios + real Flask, exact invocation in 020). Does not cover real-browser session quirks; a named manual browser pass covers that if automation is blocked.
- CRUD preserved (R7) — supporting: existing `tests/test_books_api.py::test_book_mutations` and `client/tests/Books.spec.js` still pass, plus new refetch-with-view unit tests.
- Documentation (R9) — verified by inspection of the README section in the same change; no separate test evidence applies.

### Additional implementation verification

- Full suites at the end: `pytest` (repo root) and `npm test` in `client/`.
- Early feasibility spike in 020 for the live-server component test (origin alignment) before building the rest of its plan's verification on it.
