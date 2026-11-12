# Books discovery: filter, search, pagination, and URL state

Make the Books page practical for a larger collection through read-status
filtering, title/author search, bounded pagination, and shareable/restorable
view state in the URL. Keep rendered results, active controls, empty state,
browser navigation, and CRUD refreshes consistent with that view while
preserving existing CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] R1 — Users can filter books by read status and search by title or author; the active criteria can be combined.
- [ ] R2 — Users can move through bounded pages of matching books without navigating outside the valid range.
- [ ] R3 — The URL represents the current discovery view and can restore it when opened directly or traversed with browser back/forward.
- [ ] R4 — The table, active controls, and empty state stay consistent with the selected view.
- [ ] R5 — Create, update, and delete preserve existing behavior and refresh the selected view with valid results and page state.
- [ ] R6 — `GET /books` without discovery parameters remains compatible with the existing unfiltered response.

## Unresolved questions and decisions

- Requirement/design question — Which query parameter names and encodings represent read status, search, and page, and should defaults be omitted from shared URLs?
- Requirement/design question — What search matching rules apply, including case sensitivity and whitespace handling?
- Design question — What page size and pagination metadata should the API use?
- Requirement/design question — How should malformed parameters and requested pages beyond the available range be handled?
- Design question — Should an empty collection and a no-match search use distinct messages?

Resolve these with the user before implementation; this Draft does not decide
unspecified observable behavior or API details.

## Supporting details

- `client/src/components/Books.vue` currently loads all books on mount and after mutations; it renders a table or `No books found.`
- `client/src/api/books.js#getBooks(params)` already forwards parameters to `GET /books`.
- `client/src/router.js` maps `/books` through Vue Router history.
- `server/app.py` currently returns `{"status": "success", "books": BOOKS}` for `GET /books`; `server/query.py#list_books` returns the collection unchanged.
- Existing evidence is limited to basic API/CRUD coverage in `tests/test_books_api.py` and a mocked empty-state test in `client/tests/Books.spec.js`. `client/tests/books.integration.js` is an inert placeholder.
- `README.md` briefly describes the Books page. `docs/development/index.md` says no book-discovery specification exists. Keep documentation structure unchanged unless approved behavior requires otherwise.
- Root `AGENTS.md` and `docs/development/documentation.md` were read during planning.

## Subtasks

- [ ] `tasks/20261029-books-discovery/010-api-discovery.md`
- [ ] `tasks/20261029-books-discovery/020-books-view-state.md`

## Execution plan

Status: Draft

Implement discovery as one end-to-end capability with two owned results: the
Flask API's selectable, bounded collection and the Books view's URL-backed
discovery state. The API task owns selection and unfiltered compatibility;
the view task depends on that API behavior and owns controls, route state,
render consistency, CRUD refreshes, end-to-end evidence, and user guidance.
Keep POST/PUT/DELETE contracts unchanged. Do not settle the open behavior or
API questions above without user input.

The decisive connection check belongs to the Books view task: it must traverse
the mounted Books component and Vue Router through the real API client/HTTP
transport to the running Flask application. Mocked client tests and direct
Flask tests provide focused supporting evidence, not a substitute for this
path.

### Implementation decisions and open questions

- Decision — Use server-side selection and pagination so the discovery view does not require downloading the full collection.
- Decision — Use route query state to restore and navigate between discovery views while preserving the existing mutation endpoints.
- Open questions — Resolve all behavior, URL, and pagination contract questions in `Unresolved questions and decisions` before implementation.

### Documentation

- Update `README.md` only with behavior implemented and verified in this task.
- Do not add placeholder documentation or restructure the docs hierarchy. If a target specification is separately approved, mark it visibly as not implemented until the behavior ships.

### Task checklist

- [ ] Resolve the listed behavior and API-contract questions with the user and record the approved contract.
- [ ] Complete API selection and unfiltered-compatibility work in `tasks/20261029-books-discovery/010-api-discovery.md`.
- [ ] Complete URL-backed view state, CRUD refresh, integration verification, and documentation in `tasks/20261029-books-discovery/020-books-view-state.md`.

### Requirement verification

- R1–R2 — API tests verify combined criteria and bounded results; the real-path integration check verifies that the selected results reach the Books table.
- R3–R4 — The real-path integration check opens a discovery URL, checks controls/results/empty state, and exercises browser back/forward while confirming they remain synchronized.
- R5 — The real-path integration check performs CRUD under an active discovery view and verifies refreshed results and a valid page; existing CRUD API tests remain passing.
- R6 — Flask test-client coverage without discovery parameters verifies the complete unfiltered collection and existing response fields.

### Additional implementation verification

- Run the client test suite from `client/` and the Flask suite from the repository root; confirm integration coverage is collected and passes.
- Ensure test data does not leak through the module-level `BOOKS` list.