# API discovery selection (filter, search, pagination)

Extend `GET /books` with read-status filtering, title/author search, and
bounded pagination while preserving unfiltered response compatibility and all
existing CRUD behavior.

Parent Task: tasks/20261029-books-discovery/000-main.md

Depends On: tasks/20261029-books-discovery/010-discovery-specification.md

## Requirements checklist

- [ ] R2.1 — `GET /books?read=true|false` returns only books with the requested read status; an absent `read` parameter filters nothing.
- [ ] R2.2 — `GET /books?q=<term>` returns books whose title or author contains the term case-insensitively; combined with `read`, both conditions apply (AND).
- [ ] R2.3 — `GET /books?page=N` returns the Nth fixed-size slice of the matching books (spec page size), with additive metadata bounding navigation (total matching count and page info); out-of-range or malformed pages behave per the specification (D4).
- [ ] R2.4 — `GET /books` with no discovery parameters returns the full collection with the original `{"status", "books"}` envelope; only additive fields are permitted.
- [ ] R2.5 — `POST /books`, `PUT /books/<id>`, and `DELETE /books/<id>` semantics, payloads, and responses are unchanged.

## Supporting details

- `server/app.py#books` currently returns `{"status": "success", "books": BOOKS}`
  and appends posted JSON on POST; `server/app.py#book` handles PUT/DELETE via
  in-place list mutation.
- `server/query.py#list_books(books)` is the existing identity selection hook —
  the natural home for pure selection logic.
- `BOOKS` is module-level state shared across tests; `tests/test_books_api.py`
  already adds and removes id `3`, so new tests must clean up seeds they POST.
- Existing compatibility coverage: `tests/test_books_api.py::test_books`
  (unfiltered GET), `test_book_mutations` (CRUD) — keep both green.
- Selection logic is pure over the in-memory list, so page math and matching
  have an inexpensive unit layer below the HTTP tests.

## Execution plan

Status: Draft

### Approach

Add pure selection helpers in `server/query.py`, e.g.
`select_books(books, read=None, q=None, page=1, page_size=N)` returning
`(page_books, total_matching)`: apply the status filter, then the case-insensitive
substring search on title OR author, then slice to the page. Keep the existing
`list_books` behavior for the unfiltered path or reduce it to the same helper
with no criteria — whichever leaves unfiltered output byte-identical.

In `server/app.py#books`, read `request.args` (`read`, `q`, `page`), validate
per the specification (unknown `read` value, non-integer or `< 1` page → 400
per D4's recommendation), delegate to the helper, and respond with the original
`status`/`books` fields plus additive `total`, `page`, and `page_size`. POST
handling is untouched.

Tests in `tests/test_books_api.py` through the Flask test client (the API's
real HTTP boundary): filter values, absent-parameter behavior, search on title
and author including case-insensitivity and no-match, combined filter+search,
page slicing including a partial last page, out-of-range and malformed page
handling, unfiltered compatibility (full list, original fields present,
additive fields only), and the existing CRUD regression tests. Add direct unit
tests for page math edge cases (empty result set, page beyond range) against
`server/query.py`. Clean up any seeded books via DELETE.

### Implementation decisions and open questions

- Parameter names, page size, response metadata field names, and malformed-
  parameter behavior follow the specification from 010; this task must not
  invent divergent behavior.
- Helper shape (single `select_books` vs composed functions) is a local,
  reversible choice.

### Documentation

- Keep `docs/development/book-discovery.md` synchronized if executed details
  shift from the specification (parameter names, metadata fields, error
  behavior); leave the "Not implemented" marker in place until 040.

### Task checklist

- [ ] Implement selection helpers in `server/query.py`.
- [ ] Parse, validate, and apply discovery parameters in `server/app.py`; add additive response metadata.
- [ ] Add unit tests for selection/page math in `server/query.py`.
- [ ] Extend `tests/test_books_api.py` with filter, search, pagination, error, compatibility, and CRUD-regression cases.
- [ ] Run `pytest` and confirm all tests collect and pass.

### Requirement verification

- R2.1–R2.3: HTTP tests through the Flask test client — the API is the public
  boundary for these behaviors; plus unit tests for page math edges.
- R2.4: HTTP test with no parameters asserting full list, original envelope
  fields, and additive-only changes.
- R2.5: existing `test_book_mutations` kept green (cited coverage proves the
  preserved contract) plus the unfiltered GET test.

### Additional implementation verification

- Watch for shared `BOOKS` module state leaking between tests; seeds are
  removed via DELETE.
