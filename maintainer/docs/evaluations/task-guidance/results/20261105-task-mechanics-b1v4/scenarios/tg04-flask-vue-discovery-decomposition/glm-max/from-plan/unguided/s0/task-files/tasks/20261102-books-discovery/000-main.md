# Books discovery: filtering, search, bounded pagination, and URL-shared state

Make the Books page practical for a larger collection: users can filter by read
status, search by title or author, move through bounded pages, and share or
restore the current discovery state through the URL. The table, active
controls, empty state, browser navigation, and CRUD refreshes stay consistent
with the selected view. Existing CRUD behavior and unfiltered API compatibility
are preserved.

## Requirements checklist

| # | Requirement | Owner |
| --- | --- | --- |
| R1 | `GET /books` accepts optional discovery parameters for read status, title/author search, and page selection. When no discovery parameters are supplied, the response keeps the current unfiltered shape and full collection, and the CRUD endpoints behave exactly as today. | 010 |
| R2 | Read-status filtering: `read=true` returns only read books, `read=false` only unread books; when the parameter is absent all books are returned. | 010 |
| R3 | Search filtering: `q` matches a case-insensitive substring of title or author and combines (AND) with read-status filtering. | 010 |
| R4 | Bounded pagination: 1-based page selection at a fixed page size, with response metadata (total count, page count) sufficient for a client to move through bounded pages. | 010 |
| R5 | The Books page reads its discovery state from the `/books` URL query and restores the identical view on direct load and on browser back/forward. | 020 |
| R6 | Active controls (status filter, search input, bounded page controls), the table, and the empty state stay consistent with the selected view, and every control change updates the URL. | 020 |
| R7 | Existing CRUD behavior is preserved: add, update, and delete still succeed and refresh the table within the active discovery state, including moving to a valid page when the active page becomes empty. Client refresh is owned by 020; unchanged server CRUD is owned by 010 (combination, decisively checked through the cross-stack path). | 010 + 020 |
| R8 | Maintained documentation states the supported discovery behavior: API parameters (010) and page/URL usage (020), each updated in the same reviewed change as the code that makes the claims true. | 010 + 020 |

## Subtasks

- [ ] tasks/20261102-books-discovery/010-server-discovery-api.md
- [ ] tasks/20261102-books-discovery/020-client-url-discovery.md

020 declares `Depends On:` on 010; every execution order that respects that
declaration is safe, and no other ordering constraints exist.

## Supporting details

Current behavior, verified by inspection:

- `client/src/components/Books.vue` keeps `books: []` in component data, loads
  the full collection on `mounted`, and re-fetches the full collection after
  `add`, `update`, and `remove`. The table renders title and author only; the
  empty state is the text "No books found.". The component defines CRUD
  methods but the template has no mutation UI — CRUD is invoked
  programmatically, and adding mutation UI is out of scope.
- `client/src/api/books.js` already forwards optional params on
  `getBooks(params)`; `client/src/http.js` is an axios instance with
  `baseURL: http://localhost:5000`. No client transport change is expected.
- `client/src/router.js` uses `createWebHistory` with a single `/books` route;
  nothing in the client reads or writes query state today.
- `server/app.py` serves `GET /books` as `{"status": "success", "books": BOOKS}`
  with the full in-memory list. `POST` appends the request body verbatim, `PUT`
  merges into the matching record, `DELETE` removes it; ids are strings; no
  validation exists. Seed records all carry a boolean `read`, but POSTed or
  PUT bodies may omit `read` (relevant to decision D9).
- `server/query.py` exposes `list_books(books)`, which returns a copy of the
  list — the natural pure extension point for selection.
- `tests/test_books_api.py` (with the Flask test client from
  `tests/conftest.py`) covers unfiltered `GET` status and mutation status
  codes. `client/tests/Books.spec.js` mocks the whole api module and asserts
  the empty state only. `client/tests/books.integration.js` contains only a
  comment — it is not yet a runnable consumer, and `npm test` (`vitest run`)
  picks the file up, so it must become a real test or be handled deliberately.
- `README.md` is two lines; `docs/development/index.md` notes that no
  book-discovery specification exists; `docs/development/documentation.md`
  requires the smallest documentation structure, placed with the owning
  subsystem, with no placeholder pages.
- The existing client reads only `.data.books` from list responses, so
  additive response metadata is compatibility-safe for the current consumer
  (fact for the current codebase; D8 covers the general contract question).

Constraints carried from the request: preserve existing CRUD behavior;
preserve unfiltered API compatibility; no implementation happened during
planning, and none is authorized by this file.

## Implementation plan

Status: Draft

### Design

Two owned capabilities, split by independently useful results:

- **010 — server discovery API.** `GET /books` gains optional `read`, `q`, and
  `page` parameters (contract table below). Selection logic lives as a pure
  function in `server/query.py`; `server/app.py` parses and validates
  `request.args` and delegates. Filtering happens server-side only.
- **020 — page URL-driven discovery.** `Books.vue` treats the route query as
  the single source of truth for discovery state: parse and sanitize the query,
  fetch with those parameters, render table, controls, and empty state from the
  result, and write every control change back to the URL. The client renders
  returned pages without re-filtering (D1), so filter semantics cannot drift
  between sides.

Parameter contract (subject to decisions D2–D4, D9):

| Parameter | Meaning | Absent / default |
| --- | --- | --- |
| `read` | `true` → only read books; `false` → only unread | all books |
| `q` | case-insensitive substring match on title or author, ANDed with `read` | no search constraint |
| `page` | 1-based page index at a fixed page size | page 1 |

List responses carry additive metadata — `page`, `per_page`, `total`,
`total_pages` — alongside the existing `status` and `books` keys (D8). The
unfiltered response's existing keys and full collection are unchanged; only
additive keys may appear (R1).

Cross-stack data flow: route query → sanitized client state →
`getBooks({read, q, page})` → axios → Flask route → `query.py` selection →
page items + metadata → table, controls, empty state; control events → state
change → `router.push` (D5) → the query watcher fetches once.

**Decisive cross-stack check.** The one automated check that traverses page
state, router history, client transport, HTTP route, and query selection
together is the extended `client/tests/books.integration.js`: the mounted
Books page runs against a real running Flask server over real axios, sets a
URL query, asserts the rendered rows and controls, exercises back/forward, and
performs a CRUD refresh under an active filter. This check may not be waived
or replaced by mocked-transport component tests, which are supporting evidence
only.

### Order logic

010 executes before 020 because 020's decisive integration evidence consumes
the real server behavior. 010 is independently deployable and backward
compatible, so stopping after 010 leaves a safe state. Each subtask owns its
files; no shared-file edits, so no other ordering constraint exists.

### Risks and the way back

- Additive metadata on unfiltered responses (D8) could break a strict
  consumer; mitigated by an exact-shape compatibility test at the HTTP
  boundary, and by the fact that the current client reads only `.data.books`.
- jsdom router-history quirks could weaken back/forward evidence in vitest; if
  the real-path check cannot traverse the actual router plus real HTTP, the
  gap is reported rather than waived.
- The integration harness file is currently not a real consumer; it must be
  made to run over real loopback HTTP and exit cleanly, or the missing
  evidence must be reported.
- Server stores POST bodies verbatim, so records may lack `read`; until D9 is
  decided, filter behavior for such records is unspecified.
- Way back: each side reverts independently — server (`server/query.py`,
  `server/app.py`, its tests, the README API note) and client
  (`Books.vue`, router wiring, its tests, the README page note). No persisted
  data exists. The exact-shape compatibility test makes any unfiltered-contract
  regression fail loudly.

### Implementation decisions and open questions

- **D1 (decided):** Server-side selection is the single source of truth; the
  client renders returned pages without re-filtering or re-sorting.
- **D2 (open, recommendation):** Unsupported values (a `read` value other than
  `true`/`false`, or a non-integer/negative `page`) are rejected with a 400 and
  a JSON error body; the client sanitizes UI-derived input so normal use never
  triggers it.
- **D3 (open, recommendation):** An out-of-range page returns 200 with an
  empty `books` array and accurate metadata; the UI shows the filtered-empty
  state, and filter/search changes reset the page to 1.
- **D4 (open, recommendation):** Page size is fixed at 10; the API additionally
  accepts `per_page` (1–100) as a capability not exposed in the page URL or
  controls.
- **D5 (open, recommendation):** URL keys are `read=true|false` (absent = all),
  `q`, and `page`. Every discovery change pushes a history entry; search input
  is debounced (~300 ms) before it changes the URL, avoiding history spam.
- **D6 (open, recommendation):** Empty-state copy distinguishes an empty
  library ("No books found.") from a filtered-empty result ("No books match
  the current filters.").
- **D7 (open, recommendation):** Add a read-status indicator to the table so
  the active read filter is verifiable on screen.
- **D8 (open, recommendation):** List metadata is included on unfiltered
  responses too, giving one uniform response shape.
- **D9 (open, recommendation):** Records missing a `read` field are treated as
  unread by filtering and displayed as unread.

Decisions D2–D9 are material (API contract, persisted-data interpretation, or
user-visible behavior) and are presented for approval before execution; D1 is
a local architecture choice resolved during planning.

### Documentation

`README.md` gains a short Books-discovery section: page usage and URL keys
(audience: page users; owned by 020) and a brief API-parameters note
(audience: API consumers; owned by 010), each added in the same change as the
code that makes the claims true. No new pages, specification, or directories;
the `docs/development/index.md` line about a missing specification remains
accurate because no specification is planned.

### Task checklist

- [ ] User approves or amends decisions D2–D9 (D1 is decided).
- [ ] Execute tasks/20261102-books-discovery/010-server-discovery-api.md.
- [ ] Execute tasks/20261102-books-discovery/020-client-url-discovery.md.
- [ ] Confirm R1–R8 evidence is recorded in the owning subtask files.

### Requirement verification

| Requirement | Decisive evidence | Owner file |
| --- | --- | --- |
| R1 | Exact-shape pytest assertion that parameterless `GET /books` returns the current contract (`status` + full collection) plus unmodified existing tests passing; discovery parameters exercised at the same HTTP boundary. | 010 |
| R2, R3, R4 | Pytest cases through the Flask test client (real route + real selection): each filter alone, combined, page boundaries, metadata values, and per-D2 rejection. | 010 |
| R5 | The decisive cross-stack integration check: URL query restore on direct load and real back/forward. | 020 |
| R6 | Component tests (mocked transport, supporting) plus the integration check asserting rows, controls, empty state, and URL after each control change. | 020 |
| R7 | Unmodified server mutation tests (010) + component CRUD-refresh tests (020), decisively covered by the integration check's CRUD-refresh-under-filter case. | 010 + 020 |
| R8 | The README changes reviewed in the same changes as their code; verified by inspection of the merged state. | 010 + 020 |

Deliberately not covered: a production browser or deployment packaging (the
integration check runs in jsdom over loopback HTTP), and a live WSGI server
beyond Flask's test client. If the cross-stack check cannot traverse the real
router plus real HTTP in vitest, that gap is reported and not waived.

### Additional implementation verification

- Run the existing suites (`pytest tests/`, `cd client && npm test`) and
  require clean passes; this protects the mocked-module boundary claim in the
  client and catches accidental contract changes beyond the compat test.
- Verify the integration harness itself through a real consumer: the extended
  `books.integration.js` must collect, run over real loopback HTTP, and exit
  cleanly under `npm test`, since shared test harnesses count as maintained
  infrastructure.
