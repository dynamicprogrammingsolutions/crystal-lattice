# Server discovery API

Add server-side read-status filtering, title/author search, and bounded pagination for Books while preserving the existing unfiltered API behavior.

Parent Task: `tasks/20261104-books-discovery/000-main.md`

## Requirements checklist

- [ ] `GET /books` supports the approved read-status and title/author search criteria.
- [ ] `GET /books` returns a bounded page with the metadata needed by the client.
- [ ] Requests without discovery parameters retain the existing response shape and unfiltered behavior.
- [ ] CRUD routes and their existing behavior remain unchanged.

## Questions and decisions

- Requirement question: What read-status values and representation should the API accept?
- Requirement question: What is the agreed page size and whether it is configurable?
- Requirement question: What metadata and out-of-range page behavior does the client need?
- Design decision: Agree query parameter names, matching/normalization rules, and response metadata with the URL-driven client before implementation. The parent’s suggested parameter names are recommendations, not fixed requirements.

## Supporting details

- `server/app.py` owns the Flask `/books` route and stores books in the module-level `BOOKS` list.
- `server/query.py` currently exposes `list_books(books)` and returns a copy of the entire input.
- `tests/test_books_api.py` covers only route availability and basic CRUD status codes; it has no filtering or compatibility assertions.
- Keep selection behavior in the query helper and request/response handling in the route, consistent with current ownership.

## Implementation plan

Status: Draft

Implement the approved discovery contract in `server/query.py` and `server/app.py`. Make selection order deterministic for pagination and leave the source collection and CRUD operations intact. For requests without discovery parameters, retain the current `{status, books}` response and full-list semantics. For discovery requests, provide the agreed page and metadata contract without introducing a breaking response change to the unfiltered path.

This subtask precedes the client integration because the client must consume a stable API contract. Its focused Flask tests are independently useful evidence for server selection, but do not prove the Books page uses the contract correctly.

Risks are accidental changes to unfiltered response compatibility, ordering, or shared in-memory data during selection. Keep selection non-mutating and cover compatibility directly. Reverting the route/helper discovery changes restores the current endpoint behavior without requiring CRUD changes.

### Implementation decisions and open questions

Resolve the API-related questions in the parent task before implementation. Confirm the resulting contract with the client owner before the client task begins.

### Documentation

No standalone server documentation is needed. The parent task assigns the user-facing behavior description to the top-level README after the client capability is implemented.

### Task checklist

- [ ] Agree the discovery query, page metadata, and out-of-range contract.
- [ ] Implement selection and route behavior without changing CRUD endpoints.
- [ ] Add focused API coverage for criteria, combined results, pagination boundaries, and unfiltered compatibility.
- [ ] Run `pytest tests/test_books_api.py`.

### Requirement verification

- Requirements 1–3: `pytest tests/test_books_api.py` uses Flask’s public test client to verify supported criteria, bounded/empty pages, and the exact existing unfiltered response behavior.
- Requirement 4: the same focused API suite reruns existing create/update/delete route behavior. It does not verify client-side refresh or URL synchronization; those are owned by the parent’s client/API integration evidence.

### Additional implementation verification

Review selection for non-mutating behavior and deterministic pagination. No performance or large-dataset benchmark is required by this task.