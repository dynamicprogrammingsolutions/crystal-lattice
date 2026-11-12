# Server discovery API: filter, search, and bounded pagination for GET /books

Extend `GET /books` with optional `read`, `q`, and `page` parameters backed by
a pure selection function in `server/query.py`, while keeping the unfiltered
response and all CRUD endpoints exactly as they are today. Delivers R1–R4,
the server side of R7, and the API documentation slice of R8.

Parent Task: tasks/20261102-books-discovery/000-main.md

## Requirements checklist

- [ ] S1 (R2) — `read=true` returns only books whose `read` is true;
      `read=false` only those whose `read` is false; absent returns all.
      Records missing a `read` field count as unread (per decision D9).
- [ ] S2 (R3) — `q` matches a case-insensitive substring of title or author
      and combines (AND) with `read` filtering.
- [ ] S3 (R4) — `page` selects a 1-based page at a fixed page size (10, per
      D4), and list responses carry additive `page`, `per_page`, `total`, and
      `total_pages` metadata (per D8). Out-of-range pages behave per D3.
- [ ] S4 (R1, server half of R7) — A parameterless `GET /books` returns the
      current contract (`status` plus the full collection, same existing
      keys), and the `POST`/`PUT`/`DELETE` endpoints behave exactly as today;
      the existing tests pass unmodified.
- [ ] S5 (R1, per D2) — Unsupported parameter values (a `read` value other
      than `true`/`false`, or a non-integer/negative `page`) are rejected
      deterministically with a 400 and a JSON error body rather than silently
      interpreted.
- [ ] S6 (R8) — The README API note documents the parameters, defaults,
      metadata, and error behavior in the same change as the code.

## Supporting details

Facts from inspection (see parent for the full inventory):

- `server/app.py` currently returns `{"status": "success", "books": BOOKS}`
  for every `GET /books`; `POST` appends the request body verbatim, `PUT`
  merges, `DELETE` removes; ids are strings; there is no validation. Seed
  records all carry boolean `read`, but POSTed/PUT bodies may omit it — hence
  the D9 interpretation rule in S1.
- `server/query.py::list_books(books)` returns a copy of the list; it is the
  natural home for selection logic, kept free of Flask imports so it stays
  unit-testable as a pure function.
- `tests/conftest.py` provides the Flask test client; the HTTP boundary used
  for decisive evidence is the real route through `app.test_client()`.
- The existing client reads only `.data.books` from list responses, so
  additive metadata is safe for the current consumer; the exact-shape
  compatibility test in the plan is the durable tripwire.

## Implementation plan

Status: Draft

### Design

- `server/query.py` gains a pure selection function
  (e.g. `list_books(books, read=None, q=None, page=1, per_page=10)`) returning
  the page items plus metadata (`page`, `per_page`, `total`, `total_pages`).
  Matching rules: `q` is a case-insensitive substring test against title or
  author, ANDed with the `read` equality test; missing `read` counts as
  unread (D9). Pagination slices after filtering; page size default 10,
  `per_page` clamped to 1–100 (D4).
- `server/app.py` parses and validates `request.args` for `GET /books` and
  delegates to the selection function. Validation failures return
  `400` with a JSON error body (`{"status": "error", "error": ...}`) rather
  than Flask's default HTML abort page (D2). Response construction stays
  `{"status": "success", "books": page_items, **metadata}`.
- CRUD handlers and the parameterless GET path are untouched, so the current
  contract holds (S4); additive metadata on all list responses is D8.

### Order logic

Pure selection function first (with direct unit tests), then route wiring and
validation, then boundary tests including the exact-shape compatibility
assertion, then the README note last within the same change. The subtask is a
safe stopping point on its own: the API change is additive and the unfiltered
contract is guarded.

### Risks and the way back

- Blast radius is the list endpoint's response body and argument parsing only;
  CRUD handlers are untouched. The exact-shape compatibility test makes any
  accidental unfiltered-contract change fail loudly.
- Rollback: revert `server/query.py`, `server/app.py`, the added tests, and
  the README API note. No persisted data exists.

### Implementation decisions and open questions

- Resolved locally (reversible implementation choices): selection stays a
  pure function in `server/query.py`; validation errors return a JSON 400
  body; page-size default 10 lives in `query.py`.
- Open in the parent file and binding here: D2 (400 rejection), D3
  (out-of-range page), D4 (page size / `per_page`), D8 (metadata on
  unfiltered responses), D9 (missing `read`). S1, S3, and S5 are amended if
  these decisions are amended.

### Documentation

README API note (audience: API consumers): parameters, defaults, additive
metadata, and 400 behavior — kept to a short section; no new pages or
directories, per `docs/development/documentation.md`.

### Task checklist

- [ ] Extend `server/query.py` with filtering + pagination selection and
      unit tests for match rules, AND combination, slicing, and metadata.
- [ ] Wire argument parsing/validation into `GET /books` in
      `server/app.py` with the JSON 400 path.
- [ ] Add pytest cases at the HTTP boundary: read alone, `q` alone, combined,
      case-insensitivity, page boundaries, metadata values, out-of-range page
      (D3), invalid values (D2), missing-`read` records (D9).
- [ ] Add the exact-shape compatibility assertion for parameterless
      `GET /books` and run the existing suite unmodified.
- [ ] Add the README API note.
- [ ] Run `pytest tests/` and record results.

### Requirement verification

- S1–S3, S5: pytest cases through the Flask test client — the real route and
  real selection logic, so the evidence crosses the public HTTP boundary.
- S4: the exact-shape compatibility assertion plus the existing
  `tests/test_books_api.py` passing without modification. A mocked selection
  or a test client stub would not be decisive here.
- S6: inspection of the README note in the same reviewed change as the code.
- Not covered: a live WSGI/network deployment and concurrent-mutation
  behavior; the in-memory store is single-process by design.

### Additional implementation verification

- Run the client suite (`cd client && npm test`) to confirm the existing
  consumer is unaffected by the additive metadata (the D8 risk), since its
  api module and component test are the current real consumers.
