# Server-side book discovery: filter, search, and bounded pagination

Implement the canonical `GET /books` discovery contract from the parent plan in
`server/query.py` + `server/app.py`, preserving the unfiltered response and all
CRUD behavior. This is the independently useful API half of the parent
capability: any HTTP consumer can filter, search, and page without the client.

Parent Task: tasks/20261105-books-discovery/000-main.md

Depends On: none (first subtask; 020 depends on this one)

## Requirements checklist

- [ ] `GET /books` accepts `read` (`read`|`unread`), `q` (case-insensitive substring on title OR author), `page` (1-based), and `page_size` (bounded) query parameters implementing the parent plan's canonical contract, including the agreed handling of absent, invalid, and out-of-range values.
- [ ] Unfiltered `GET /books` (no query params) keeps its current compatibility: `status` and `books` keys, the full unfiltered list, and the existing order.
- [ ] CRUD behavior is unchanged: `POST /books`, `PUT /books/<id>`, and `DELETE /books/<id>` keep their current request handling and response shapes.
- [ ] API tests through the real Flask test client prove: each parameter alone, filter+search+page combined, first/last page boundaries, out-of-range and invalid values, and unfiltered compatibility including after CRUD mutations.

## Supporting details

- Selection seam: `server/query.py:list_books(books)` currently returns the whole list; extend or replace it with a parameterized pure selector so `app.py` only parses request args and shapes the response.
- Response today: `{"status": "success", "books": [...]}`; keep both keys and add the `pagination` object decided in the parent task.
- The book store is shared mutable module state on `app`; tests that POST books must delete them afterward to stay order-independent (existing `tests/test_books_api.py::test_book_mutations` already follows this pattern).
- Seed data has one read and one unread book, which is convenient for read-filter assertions.
- The Flask test client fixture lives in `tests/conftest.py`; it imports the real app, so route + selection are both exercised.

## Implementation plan

Status: Draft

### Design

`server/query.py` gains a pure selection function (e.g. `select_books(books, read=None, q=None, page=1, page_size=DEFAULT)`) that applies the read filter, then the case-insensitive title-or-author substring match, then slices the stable ordered list and returns `(page_books, pagination_meta)`. `server/app.py` parses query args with the agreed coercion rules, calls the selector, and returns `{"status": "success", "books": ..., "pagination": ...}`. Mutations keep appending/updating/removing the same dicts; the selector reads whatever is in the store at request time. New books created by tests may omit fields; the selector treats a missing `read` as unread and missing title/author as non-matching rather than crashing.

### Order logic

Contract constants (default/cap page size, param names) come from the parent
plan's resolved decisions. Selection logic and its unit-level behavior land
first, then route wiring, then the API tests — each step leaves the suite
green, and the compatibility test is written alongside the first param change
so a regression cannot slip in unnoticed.

### Risks and the way back

- Shared mutable store can make tests order-dependent; mitigate with strict POST/DELETE cleanup per test.
- Substring matching on missing/None fields could raise; guard in the selector.
- Additive-only response change keeps old consumers safe; rollback is a plain revert of this subtask's commits.

### Implementation decisions and open questions

- Selector stays pure and framework-free (no Flask imports) so it is unit-testable — resolved.
- Default and cap page size, invalid-value coercion: per parent plan decisions, pending user resolution — open.

### Documentation

None in this subtask. API parameter claims are published only with the parent
README update in 020, after the behavior exists.

### Task checklist

- [ ] Resolve pending parent decisions affecting defaults/coercion.
- [ ] Add selection function to `server/query.py` with filter → search → bounded pagination.
- [ ] Wire param parsing + `pagination` metadata into the `/books` route in `server/app.py`.
- [ ] Add/extend `tests/test_books_api.py` for parameters, combinations, boundaries, invalid values, and unfiltered compatibility after mutations.
- [ ] Run `pytest` and confirm the existing CRUD tests still pass.

### Requirement verification

- Discovery params (R1) — decisive: pytest through the real Flask test client hitting `GET /books?...`, asserting filtered result sets and `pagination` metadata. Deliberately not covered here: browser rendering and client transport (owned by 020).
- Search (R2) — decisive: same client; title match, author match, case-insensitivity, non-match.
- Bounded pagination (R3) — decisive: same client; first page, last page, out-of-range clamp, invalid `page`/`page_size`.
- Unfiltered compatibility (R8) — decisive: no-param GET returns the full list with `status`/`books` before and after CRUD calls.
- CRUD unchanged (R7 server side) — decisive: existing `test_book_mutations` plus unchanged response-shape assertions.

### Additional implementation verification

None beyond the suite run; no other distinct material risks identified for this slice.
