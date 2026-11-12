# Books Collection Discovery

Plan the Books page improvements that make larger collections practical through read-status filtering, title/author search, bounded pagination, and shareable URL state, while preserving CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can move through bounded pages of matching books.
- [ ] The current discovery state can be shared and restored through the URL, including browser navigation.
- [ ] The table, active controls, empty state, and CRUD refreshes remain consistent with the selected discovery view.
- [ ] Existing CRUD behavior and unfiltered API compatibility are preserved.

## Questions and decisions

- Requirement question: What exact URL query keys, defaults, and invalid-value behavior should be supported?
- Requirement question: What page-size policy and out-of-range-page behavior should users receive?
- Design decision: What query parameter and conditional response shape should the filtered API use while retaining the current unfiltered response?

## Supporting details

- The Vue page currently loads all books and has no discovery controls or router-query synchronization.
- The client GET wrapper accepts params, but Flask currently ignores them; `server/query.py` is a pass-through selector.
- The existing API returns a `books` array with a success status. Keep the unfiltered request behavior compatible.
- Existing client tests cover only the empty state; API tests cover basic CRUD status codes. No production transport integration test currently exists.
- No task/specification directory exists yet. Documentation guidance is in `docs/development/documentation.md`; there is no `docs/index.md`.

## Subtasks

- [ ] `tasks/20261102-books-discovery/010-server-discovery-api.md`
- [ ] `tasks/20261102-books-discovery/020-client-discovery-flow.md`

## Implementation plan
Status: Draft

The server subtask owns the discovery query contract and data selection at the Flask API boundary: optional filtering, search, pagination, response metadata needed by the page, and API-level regression evidence. The unfiltered request remains compatible with the current response and behavior. The client subtask owns the URL-driven page state and user experience: controls, bounded navigation, result/empty rendering, browser history restoration, and CRUD refreshes using the active view. It depends on the server contract so the client does not encode an independent interpretation of discovery parameters or pagination metadata.

The work is ordered server contract and selection first, then client integration. The server milestone can be reviewed independently with API tests; client work can then rely on the settled response contract. The decisive integration evidence must exercise the actual Vue page and Flask API together through the production HTTP path. If the existing harness cannot do this, add a real-process integration check rather than relying only on mocked component tests and direct route tests.

Risks include breaking existing clients with an altered unfiltered response, stale or inconsistent URL and UI state, and CRUD refreshes leaving the user on a page that no longer exists or no longer matches. Keep the unfiltered response shape intact, make URL state the source of restorable discovery state, and test mutation refreshes against active criteria and pagination. Rollback is limited to reverting the focused discovery changes; existing CRUD routes and methods should remain intact.

### Implementation decisions and open questions

Resolve the listed requirement questions before fixing the externally visible query and pagination contract. Local implementation details may follow existing Vue, Flask, and test conventions. Do not invent invalid-input or boundary behavior without resolving the questions.

### Documentation

Update the maintained user-facing documentation with the supported discovery controls and URL-restoration behavior in the same implementation change. The repository currently has only a minimal root README and no docs index; choose the smallest useful owned location rather than adding placeholder documentation structure.

### Task checklist

- [ ] Resolve discovery URL, page-size, boundary, and API response questions.
- [ ] Implement and verify server filtering, search, and pagination in `010-server-discovery-api.md`.
- [ ] Implement and verify URL-driven client discovery and CRUD refresh in `020-client-discovery-flow.md`.
- [ ] Verify the Vue page and Flask API together through the real HTTP path.
- [ ] Update maintained user-facing documentation.

### Requirement verification

- Requirements 1, 2, and 5: API tests exercise filters, search, pagination boundaries, and the unchanged unfiltered request/response; they do not prove client rendering or URL behavior.
- Requirements 1–4: client component and router tests exercise active controls, table and empty-state rendering, URL restoration, back/forward navigation, and CRUD refresh using selected criteria; mocks alone do not prove Flask integration.
- Requirements 1–5: a real-path integration check runs the Vue page against the Flask API and verifies discovery state through the transport boundary, including a mutation refresh; this is the decisive cross-layer evidence.

### Additional implementation verification

Run the focused client and Python test suites after the targeted tests. These are routine supporting checks and do not replace the real-path integration evidence.