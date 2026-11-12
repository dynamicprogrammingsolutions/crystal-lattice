# Server discovery API

Add read-status filtering, title/author search, and bounded pagination to `GET /books` while preserving its unfiltered behavior and existing CRUD routes.

Parent Task: tasks/20261105-books-page-discovery/000-main.md

## Requirements checklist

- [ ] `GET /books` supports the agreed read-status and title/author search criteria.
- [ ] `GET /books` returns bounded pages of matching books with the metadata needed by the client.
- [ ] Requests without discovery parameters preserve the current unfiltered response contract and behavior.
- [ ] Existing CRUD routes and behavior remain unchanged.

## Questions and decisions

- Requirement question: Which status values, search semantics, page sizing/bounds, invalid-input behavior, and page metadata does the API support?
- Requirement question: What happens when the requested page is outside the available results?
- Design decision: Agree the query parameter and filtered-response contract with the client task before implementation; preserve the no-parameter response independently of the selected filtered response shape.

## Supporting details

- `server/app.py` owns the Flask `/books` route and stores books in the module-level `BOOKS` list.
- `server/query.py::list_books(books)` currently returns a copy of the full input.
- `tests/test_books_api.py` covers basic API availability and a CRUD round trip but not discovery or response compatibility.
- The existing `tests/conftest.py` exposes a Flask test client, suitable for route-level discovery evidence.

## Implementation plan

Status: Draft

Extend `server/query.py` with non-mutating selection for the agreed status, search, and pagination rules. Wire query parsing and response shaping into `GET /books` in `server/app.py`. Keep the request without discovery parameters on the existing `{status, books}` full-list path, and do not change the PUT/DELETE routes.

Resolve the shared API contract first, then implement selection, route handling, focused Flask tests, and the API details in the maintained README as part of the overall feature documentation owned by the client task. This task is the prerequisite for client work because the UI must consume a stable contract.

The main risk is accidental change to unfiltered response compatibility or source ordering/data. Prove the existing response directly, keep selection non-mutating, and revert the route/helper changes to restore the current list behavior if needed.

### Implementation decisions and open questions

The query and route remain the server ownership boundary. Parameter names, matching rules, pagination bounds, invalid-input behavior, and filtered metadata remain open in the parent task and must be agreed before implementation.

### Documentation

No separate server documentation page is needed. The client task updates the top-level README once the complete supported discovery behavior is implemented.

### Task checklist

- [ ] Agree the discovery query and filtered-response contract with the parent task.
- [ ] Implement non-mutating status/search/pagination selection in `server/query.py`.
- [ ] Add GET query parsing and filtered response shaping without changing the unfiltered response or CRUD routes.
- [ ] Add route-level tests for supported criteria, combined results, page bounds, and unfiltered compatibility.
- [ ] Run `pytest tests/test_books_api.py`.

### Requirement verification

- Requirements 1–3: focused tests through Flask’s public test client verify the agreed discovery criteria, bounded results, and metadata. They do not verify the client URL or rendering behavior.
- Requirements 3–4: an exact unfiltered response assertion and existing CRUD round-trip coverage verify preserved API behavior. They do not cover client-side refreshes.

### Additional implementation verification

Review that selection does not mutate `BOOKS` and that pagination uses deterministic collection order. No performance benchmark is required by the approved scope.