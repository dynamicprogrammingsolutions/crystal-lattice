# Server discovery: filter, search, and pagination on `GET /books`

Extend the Flask API so `/books` selection supports read-status filtering,
case-insensitive title/author search, and bounded pagination while keeping the
unfiltered response and all CRUD behavior exactly as today.

Parent Task: tasks/20261105-books-discovery-2/000-main.md

Depends On: (none — first subtask; `020-client-url-discovery.md` depends on this one)

## Requirements checklist

- [ ] `GET /books` accepts optional `read` (`read` | `unread`), `q` (case-insensitive substring against title or author), and `page` (1-based integer) parameters.
- [ ] When any discovery parameter is present, the response contains the matching books for the requested page plus pagination metadata (`page`, `per_page`, `total`, `total_pages`); `total_pages` is at least 1; zero matches return 200 with an empty `books` list.
- [ ] Malformed values (`read` outside the allowed set, `page` non-integer or below 1) return 400; a well-formed `page` beyond `total_pages` returns 200 with an empty `books` list and correct metadata.
- [ ] With no discovery parameters, `GET /books` returns the exact current response shape and full contents.
- [ ] `POST /books`, `PUT /books/<id>`, and `DELETE /books/<id>` behavior and response shapes are unchanged.
- [ ] pytest coverage at the HTTP boundary covers: each filter alone, search by title and by author including case-insensitivity, combined filter + search + page, first/last/beyond-bounds pages, each 400 case, exact unfiltered shape, and the CRUD regression.
- [ ] The root `README.md` documents the `/books` query contract and paginated envelope in the same change as the code.

## Supporting details

- **Fact** — Current `GET /books` returns `{"status": "success", "books": BOOKS}` and reads no parameters; `POST` shares the route and appends raw JSON (ids are caller-supplied), `PUT` merges via `dict.update`, `DELETE` removes. These shapes are the compatibility baseline.
- **Fact** — `server/query.py:list_books(books)` exists but is unused by `app.py`; extending this module keeps selection testable without HTTP.
- **Fact** — `tests/conftest.py` exposes a Flask `test_client` fixture, so HTTP-boundary tests need no running server.
- **Decision (delegated, finalized here)** — Pagination metadata appears only when at least one discovery parameter is present, preserving byte-compatibility for existing consumers. Page size fixed at 10; envelope carries a `pagination` object; malformed values 400; beyond-bounds page 200-empty. See parent Questions and decisions.

## Implementation plan

Status: Draft

### Approach

`server/query.py` gains pure selection helpers: a read-status filter, a
case-insensitive `q` matcher over title or author, and a paginate step
returning the page slice plus `total` / `total_pages` for the fixed page size
(10). Validation rejects malformed `read` / `page` values before selection.
`app.py` parses parameters, returns 400 on malformed input, and assembles the
envelope; the no-parameter branch keeps returning exactly today's response
through `list_books`, and pagination metadata is added only when at least one
discovery parameter is present.

The delegated contract values (page size, envelope naming, validation set,
beyond-bounds behavior) are finalized and recorded here before the client
wires to them; deviations from the parent's recommendations are recorded in
Implementation notes with the reason.

### Steps

1. Finalize and record the contract values from the parent's recommendations.
2. Implement selection, pagination, and validation helpers in `server/query.py`.
3. Wire parameter parsing and envelope assembly into `app.py`; keep the no-parameter branch on `list_books`.
4. Add pytest coverage per the requirements checklist, including an exact-shape compatibility test for the unfiltered response.
5. Update the root `README.md` API section in the same change.
6. Run `pytest` and confirm clean collection and exit.

### Risks and the way back

- Changing the unfiltered response would break existing consumers; the
  exact-shape test guards it, and metadata appears only under discovery
  parameters.
- Blast radius is `server/query.py`, `server/app.py`, tests, and README;
  rollback reverts those files. The in-memory store means no data migration
  or cleanup.

### Implementation decisions and open questions

- Delegated decisions from the parent (page size 10, `pagination` envelope,
  400 set, beyond-bounds 200-empty) are finalized in this task; see the
  parent's Questions and decisions for the recommendations.
- No additional open questions.

### Documentation

- Root `README.md` gains a short API section for the query contract and
  envelope; no new documentation pages or directories.

### Task checklist

- [ ] Contract values finalized and recorded
- [ ] `server/query.py` selection, pagination, and validation helpers
- [ ] `app.py` parameter parsing and envelope assembly
- [ ] pytest coverage incl. unfiltered exact-shape and CRUD regression
- [ ] README API section
- [ ] `pytest` run clean

### Requirement verification

- Discovery contract and validation — pytest through the Flask test client
  (the app's real HTTP boundary): filters, search, combined criteria, page
  bounds, 400 cases, paginated envelope.
- Compatibility — pytest exact-shape assertions for unfiltered `GET /books`
  and unchanged CRUD responses.
- Deliberately not covered: client rendering and URL behavior (owned by
  `020-client-url-discovery.md`'s checks, including the decisive
  real-transport integration test).
