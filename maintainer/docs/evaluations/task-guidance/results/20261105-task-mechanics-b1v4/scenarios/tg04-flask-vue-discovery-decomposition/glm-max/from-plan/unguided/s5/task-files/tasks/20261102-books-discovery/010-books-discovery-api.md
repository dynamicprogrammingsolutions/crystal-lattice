# Books Discovery API

Implement and verify server-side filtering, search, and bounded pagination for the Books collection while preserving the existing unfiltered API and CRUD routes.

Parent Task: `tasks/20261102-books-discovery/000-main.md`

## Requirements checklist

- [ ] Parameterized `GET /books` supports filtering by read status, title/author search, and bounded pagination under the approved contract.
- [ ] The parameterized response provides the information required by the page to represent pagination.
- [ ] `GET /books` without discovery parameters retains its existing response compatibility.
- [ ] Existing create, update, and delete routes retain their behavior.

## Supporting details

- The current route in `server/app.py` ignores GET parameters and returns `{"status": "success", "books": BOOKS}`.
- `server/query.py` currently implements only `list_books(books)`.
- `tests/test_books_api.py` checks basic GET and mutation status codes but does not assert response shape or discovery behavior.

## Implementation plan

Status: Draft

Implement the approved query contract in server selection and route behavior without changing mutation routes. Keep the no-parameter path compatible. Add API tests covering each discovery criterion, combined filtering and search, pagination boundaries, and the preserved unfiltered response. The parent task's real Vue/Axios-to-Flask integration check is still required; API tests alone cannot establish page consistency.

Resolve the parent's query, response, and boundary questions before coding. Do not independently invent behavior for malformed or out-of-range inputs.

### Implementation decisions and open questions

Contract questions are owned by `tasks/20261102-books-discovery/000-main.md` under `Questions and decisions`. This subtask does not settle them.

### Documentation

No standalone server documentation currently describes the endpoint contract. Ensure the eventual user-facing README reflects supported discovery behavior through the parent plan; do not create a separate API document unless approved scope requires it.

### Task checklist

- [ ] Implement approved selection and route behavior.
- [ ] Add focused API coverage for filtering, search, pagination, and compatibility.
- [ ] Run the focused API tests and report results to the parent task.

### Requirement verification

- Requirements 1–2: Flask test-client tests assert the approved filters, search matching, pagination bounds, and required metadata against `/books`.
- Requirement 3: Flask test-client test asserts that a GET without discovery parameters retains the established response shape and contents.
- Requirement 4: existing mutation tests continue to pass; this subtask does not alter mutation routes.
- These checks do not prove the client correctly sends parameters or keeps page state synchronized; the parent integration check covers that connection.

### Additional implementation verification

Run the focused test module with `pytest tests/test_books_api.py`.