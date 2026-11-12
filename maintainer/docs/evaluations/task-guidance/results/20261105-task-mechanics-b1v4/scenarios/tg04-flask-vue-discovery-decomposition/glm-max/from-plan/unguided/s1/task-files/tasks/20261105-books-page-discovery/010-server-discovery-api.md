# Server discovery API: filter, search, paginate `GET /books`

Add discovery selection behind `GET /books` — read-status filter, case-insensitive title/author search, and bounded pagination with a total count — while keeping the unfiltered response contract and the `PUT`/`DELETE /books/<book_id>` endpoints unchanged. This slice leaves an independently useful, tested, documented API; the client slice consumes its contract.

Parent Task: tasks/20261105-books-page-discovery/000-main.md

## Requirements checklist

- [ ] **S1.** `GET /books` accepts discovery parameters per the resolved contract (parent question 1): read-status filter, search text matched case-insensitively against title or author, and page selection — all combinable (R1, R2 server side).
- [ ] **S2.** Results are returned as bounded pages with the total count of matching books available to callers, per parent questions 2–3 (default page size, optional capped `page_size`, additive pagination metadata) (R3 server side).
- [ ] **S3.** Invalid or out-of-range parameters behave per the resolved parent question 4 (recommended: lenient defaults and clamping, no errors for garbled values).
- [ ] **S4.** `GET /books` with no discovery parameters returns exactly its current response body, and `/books/<id>` PUT/DELETE behavior is unchanged (R7).

## Supporting details

- Selection belongs in `server/query.py` (currently `list_books`, a shallow copy). Keep the helpers pure so the selection stays trivially inspectable; HTTP behavior is proven at the Flask test client boundary.
- `BOOKS` is module-level state shared across tests; seeded ids are `1` (read) and `2` (unread). Discovery tests must assert against the seeded set and not depend on mutations left by other tests (the existing CRUD test already cleans up after itself).
- Gate: `pytest` from the repo root (Flask dependency managed by `pyproject.toml`). No server-side test configuration changes expected.
- Parent questions 1–4 block parameter names and values in code and tests; implement only after they are resolved and the plan is marked `Approved`.

## Implementation plan

Status: Draft

Approach: extend `server/query.py` with pure selection helpers (status filter, case-insensitive substring match on title or author, pagination slice with total for the filtered set), then wire `GET /books` in `server/app.py` to parse and validate query arguments, call the selection, and shape the response. The no-parameter path is deliberately untouched so compatibility holds by construction; the equality test then proves it. Mutation endpoints are not modified, so the blast radius is limited to the list route and the new helpers. Rollback is a straight revert of the two files; the helpers are inert without callers and no persisted data exists.

Order: contract resolution first (blocks parameter names in code and tests), then selection helpers, then route wiring, then the test matrix, then documentation, then the gate run. Each step leaves the suite green except the intentional new-coverage steps, which are completed together with the compatibility test so the slice never lands partially proven.

### Implementation decisions and open questions

- Blocked on parent questions 1–4; the recommendations recorded there are not yet approved.
- Resolved within this slice: selection logic in `server/query.py`; additive-only response changes; lenient validation as the recommendation; no separate unit tests for the pure helpers unless they earn their keep during implementation, because the least expensive evidence that proves S1–S3 is the HTTP boundary matrix.

### Documentation

Update `README.md` with the `GET /books` discovery parameters, pagination metadata, and a compatibility note, and adjust the API-side text only — the UI/URL documentation belongs to 020 and `docs/development/index.md` is corrected there. No new pages or directories.

### Task checklist

- [ ] Record answers to parent questions 1–4 as decisions in the parent file.
- [ ] Implement selection helpers in `server/query.py`.
- [ ] Wire `GET /books` in `server/app.py` to the resolved contract; leave the no-parameter path content-identical.
- [ ] Extend `tests/test_books_api.py`: unfiltered body-equality compatibility test (retaining both existing tests), each status value, title match, author match, case-insensitivity, combined filter and search, first and last page, out-of-range page, capped `page_size`.
- [ ] Update `README.md` API section.
- [ ] Run `pytest` from the repo root; all tests collect and pass cleanly.

### Requirement verification

- **S1–S3** — the new pytest discovery matrix through the Flask test client is the decisive evidence at the HTTP boundary (real routing plus real selection). Not covered here: client-side rendering and URL behavior, owned by 020's integration check.
- **S4** — the unfiltered body-equality test plus the untouched existing CRUD round-trip test. Not covered: consumers outside this repository.
