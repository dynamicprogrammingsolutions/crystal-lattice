# Server discovery API: filter, search, paginate `GET /books`

Add discovery selection behind `GET /books` — read-status filter, case-insensitive title/author search, and bounded pagination with a total count — while keeping the no-parameter response and the `POST`/`PUT`/`DELETE` book contracts unchanged. This slice leaves an independently useful, tested, documented API; the client slice consumes its contract.

Parent Task: `tasks/20261105-books-page-discovery-2/000-main.md`

Depends On: none (first slice; blocked only on resolution of parent questions 1–4)

## Requirements checklist

- [ ] **S1.** `GET /books` accepts discovery parameters per the resolved contract (parent questions 1 and 4): read-status filter, search text matched case-insensitively against title or author, and 1-based page selection — all combinable (R1, R2 server side).
- [ ] **S2.** Results are returned as bounded pages with the total count of matching books available to callers, per parent questions 2–3 (default page size, pagination metadata shape) (R3 server side).
- [ ] **S3.** Invalid or out-of-range parameters behave per the resolved parent questions 2 and 4 (recommended: lenient normalization and an empty out-of-range page plus truthful total, never a 500).
- [ ] **S4.** `GET /books` with no discovery parameters returns exactly its current response body, and the `POST`/`PUT`/`DELETE` book routes behave exactly as today (R6, R7).
- [ ] **S5.** The maintained API documentation (`README.md`) describes the discovery parameters, metadata, and compatibility guarantee, updated in the same change as the code (R8).

## Questions and decisions

- Blocked on parent questions 1–4 (query contract, bounds, metadata shape, invalid-parameter behavior). Parameter names and values in code and tests are written only after those answers are recorded in the parent file and the plan is marked `Approved`.
- Resolved within this slice: selection logic in `server/query.py` kept pure and non-mutating; additive-only response changes on discovery requests; the decisive evidence is the HTTP-boundary test matrix, with pure-helper unit tests added only if a case is awkward to reach over HTTP.

## Supporting details

- `server/query.py::list_books(books)` is currently a shallow copy of the input — the extension seam. `BOOKS` in `server/app.py` is module-level state shared by every request and test, so selection must not mutate the source list and must be deterministic for stable pagination.
- Seeded ids are `1` (read) and `2` (unread). The existing CRUD test cleans up after itself, so discovery tests may assert against the seeded set but must not leave mutations behind.
- `GET /books` ignores query parameters today and returns `{"status": "success", "books": [...]}`; `PUT`/`DELETE` address books by id.
- `tests/conftest.py` provides a Flask test-client fixture over the global `app`. Gate: `pytest` from the repo root (Flask dependency managed by `pyproject.toml`); no server-side test configuration changes expected.

## Implementation plan

Status: Draft

Approach: extend `server/query.py` with pure selection helpers (status filter, case-insensitive substring match on title or author, pagination slice plus total for the filtered set), then wire `GET /books` in `server/app.py` to normalize query arguments, call the selection, and shape the response per the resolved metadata contract. The no-parameter path is deliberately untouched so R7 holds by construction; the equality test then proves it. Mutation endpoints are not modified, so the blast radius is the list route plus new helpers. Rollback is a straight revert of the two files; no persisted data exists.

Order: contract resolution first (it blocks parameter names in code and tests), then selection helpers, then route wiring, then the test matrix, then the README API section, then the gate run. Every step except the intentional new-coverage steps leaves the suite green, so the slice never lands partially proven.

### Implementation decisions and open questions

- Blocked on parent questions 1–4; the recommendations recorded there are not yet approved.
- Resolved within this slice: pure, non-mutating helpers in `server/query.py`; additive-only metadata on discovery responses; no standalone helper unit tests unless needed for cases the HTTP matrix cannot express cleanly.

### Documentation

Update `README.md` with the `GET /books` discovery parameters, pagination metadata, and a compatibility note. UI and URL-state documentation belongs to `020`; `docs/development/index.md` is corrected there. No new pages or directories.

### Task checklist

- [ ] Record answers to parent questions 1–4 as decisions in the parent file.
- [ ] Implement the selection helpers in `server/query.py`.
- [ ] Wire `GET /books` in `server/app.py` to the resolved contract; leave the no-parameter path content-identical.
- [ ] Extend `tests/test_books_api.py` (retaining both existing tests): each status value, title match, author match, case-insensitivity, combined filter and search, first and last page, out-of-range page, and the unfiltered body-equality compatibility test.
- [ ] Update the `README.md` API section.
- [ ] Run `pytest` from the repo root; all tests collect and pass cleanly.

### Requirement verification

- **S1–S3** — the new pytest discovery matrix through the Flask test client is the decisive evidence at the HTTP boundary (real routing plus real selection). Not covered: client rendering and URL behavior, owned by `020`'s integration check.
- **S4** — the unfiltered body-equality test plus the untouched existing CRUD round-trip test. Not covered: consumers outside this repository.
- **S5** — the README API section reviewed against implemented behavior in the same change.

### Additional implementation verification

The full `pytest` run in the task checklist doubles as the regression gate. No performance or large-dataset benchmark is required by this task; pagination bounds the response, but scale is exercised only against fixture data.
