# Books Discovery API

Implement server-side filtering, title/author search, and bounded pagination for the Books collection while preserving unfiltered `GET /books` compatibility and existing CRUD behavior.

Parent Task: `tasks/20261102-books-discovery-2/000-main.md`

## Requirements checklist

- [ ] Parameterized `GET /books` supports read-status filtering, title/author search, and bounded pagination under the approved contract.
- [ ] Parameterized responses provide the pagination information needed by the page.
- [ ] Parameterless `GET /books` retains its existing response compatibility.
- [ ] Existing create, update, and delete behavior is preserved.

## Supporting details

- `server/app.py` currently returns the full collection for every GET request and does not inspect query parameters.
- `server/query.py` currently contains only `list_books(books)`, which returns a copy of the list.
- `tests/test_books_api.py` checks basic GET and mutation status codes but does not assert response compatibility or discovery behavior.

## Implementation plan

Status: Draft

Implement discovery selection in the server layer and expose it through `GET /books` using the approved contract. Keep the no-parameter response and mutation routes compatible. Add focused tests through the Flask test client for each filter, combined criteria, pagination boundaries and metadata, invalid or out-of-range behavior as agreed, and the parameterless response.

This subtask supplies the API consumed by the page subtask. Its route tests do not establish that the client sends the intended parameters or keeps controls and URL state synchronized; the parent integration check remains necessary.

### Implementation decisions and open questions

The query names and values, response shape, page bounds, and invalid/out-of-range behavior are owned by `tasks/20261102-books-discovery-2/000-main.md` and must be resolved before coding.

### Documentation

Document the supported discovery behavior in the parent task's `README.md` update. Do not create a separate API document unless the approved scope calls for one.

### Task checklist

- [ ] Implement server-side filtering, search, and pagination under the agreed contract.
- [ ] Add focused Flask route tests for discovery and parameterless compatibility.
- [ ] Confirm existing CRUD API tests continue to pass.
- [ ] Report API verification and any unresolved issue to the parent task.

### Requirement verification

- Requirements 1–2: Flask test-client tests exercise the public route and real selection logic for filtering, search, combined criteria, pagination, and required metadata.
- Requirement 3: a Flask test-client assertion verifies the parameterless response retains its existing shape and contents.
- Requirement 4: existing mutation route tests continue to pass; this task does not change mutation behavior.
- These API tests do not prove client URL or rendering consistency; the parent task requires the real page/Axios/Flask check.

### Additional implementation verification

Run the focused API tests with `pytest tests/test_books_api.py`.