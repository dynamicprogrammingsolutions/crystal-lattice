# Books API discovery selection

Extend `GET /books` so the Flask API can select books by read status, match
title/author search text, and return bounded pages with pagination metadata —
while keeping unfiltered requests compatible and mutation routes unchanged.

Parent Task: `tasks/20261029-books-discovery-2/000-main.md`

## Requirements checklist

- [ ] A1 — `GET /books` applies read-status and title/author search criteria, individually and combined, per the parent-approved contract (parent R1, R2).
- [ ] A2 — `GET /books` returns bounded pages of matching books with pagination metadata, handling out-of-range or invalid values per the approved Q3 decision (parent R3).
- [ ] A3 — Requests without discovery parameters return the existing unfiltered books list with the existing response fields (parent R8).
- [ ] A4 — Create, update, and delete routes keep their current behavior, request shapes, and responses (parent R7).

Parent-approved contract items Q1–Q4 gate A1/A2 details; do not invent
parameter names, matching rules, page size, metadata keys, or error behavior
before approval.

## Supporting details

- `server/app.py` currently returns the complete module-level `BOOKS` list as `{"status": "success", "books": BOOKS}` for `GET /books`; `PUT/DELETE /books/<book_id>` mutate by id and return `{"status": "success", "book": current}`.
- `server/query.py#list_books(books)` returns `list(books)` unchanged — extend it (or add sibling pure functions) so selection stays unit-testable without HTTP.
- `tests/test_books_api.py` covers basic GET and CRUD status codes via the `client` fixture in `tests/conftest.py` (Flask `app.test_client()`, `TESTING=True`); it does not cover selection or pagination. Tests share module-level `BOOKS` state; the existing CRUD test creates id `"3"` and deletes it, staying order-safe.
- No unfiltered-consumer inventory exists beyond the Vue client; compatibility is defined by the current response fields and list semantics (parent R8).

## Execution plan

Status: Draft

**Approach.** Keep selection pure and in `server/query.py`: one function that
takes the book list plus approved criteria (read status, search text) and
returns the matching list, and one that slices a page and returns
(`books_slice`, metadata) with page normalization/clamping per Q3. Wire
`server/app.py#books()` to parse query parameters, call the selection, and
build the response — existing envelope fields preserved, metadata keys added
per approved Q1. Leave `book()` and the POST branch untouched.

**Ordered steps.**

1. After Q1–Q4 approval, implement the pure selection + pagination functions.
2. Wire parameter parsing and response building into `GET /books` only.
3. Add Flask test-client cases at the HTTP boundary: each criterion alone,
   combined criteria, case/whitespace matching, page bounds and clamping,
   invalid values per Q3, metadata correctness, and unfiltered compatibility
   (full list, existing fields).
4. Add/keep assertions that POST/PUT/DELETE behave exactly as before.
5. Run `pytest` from the repo root; confirm all existing tests still pass.

### Implementation decisions and open questions

- Decision — Selection and pagination live as pure functions in `server/query.py`; the route only parses parameters and serializes the result.
- Decision — Unfiltered requests keep today's behavior and fields; changes to the response are additive metadata only, per approved Q1.
- Open questions — All parameter names, matching semantics, page size, metadata keys, and invalid-value handling come from the parent task's approved Q1–Q4; none is decided here.

### Documentation

- Contributes the verified `GET /books` query-parameter contract block to root `README.md` after implementation and verification (owned jointly with the parent's Documentation section; do not create a separate API reference page for this).

### Task checklist

- [ ] Implement pure selection + pagination in `server/query.py` per the approved contract.
- [ ] Wire `GET /books` parameter parsing, normalization, and response metadata in `server/app.py`.
- [ ] Add HTTP-boundary test coverage: individual and combined criteria, matching rules, page bounds/clamping, unfiltered compatibility, unchanged CRUD.
- [ ] Run `pytest`; all existing and new tests pass; report the tested boundary (Flask test client = real app, real routing, no mocks).

### Requirement verification

- A1 — Flask test-client requests with each criterion and combined criteria assert exactly the matching books (public HTTP boundary, real app).
- A2 — Requests with page/size parameters assert slice contents and metadata, including clamped/invalid values per approved Q3.
- A3 — A parameter-less request asserts the complete unfiltered list and existing response fields; existing `test_books` remains passing.
- A4 — Existing mutation tests plus focused assertions confirm POST/PUT/DELETE responses and effects are unchanged.

### Additional implementation verification

- Ensure new tests restore or isolate module-level `BOOKS` state so case order cannot contaminate results.
- Direct unit tests on the pure selection functions for clamping edge cases (empty match set, page beyond range, single-page result) as supporting evidence.
