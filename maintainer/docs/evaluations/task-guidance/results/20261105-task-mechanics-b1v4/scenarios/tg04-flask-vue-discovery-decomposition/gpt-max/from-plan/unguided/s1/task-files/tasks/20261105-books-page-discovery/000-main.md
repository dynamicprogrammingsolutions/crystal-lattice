# Books page discovery

Plan and deliver read-status filtering, title/author search, bounded pagination, and URL-backed discovery state for the Books page. Keep the displayed view consistent through navigation and CRUD, and preserve existing CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status.
- [ ] Users can search by title or author while using the status filter.
- [ ] Users can move through bounded pages of matching books.
- [ ] The URL shares and restores the current discovery state, including browser back/forward navigation.
- [ ] The table, active controls, empty state, and CRUD refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior and the unfiltered `GET /books` contract remain compatible.

## Questions and decisions

- Requirement question: Which read-status choices and URL/API values are required, and how is the default represented?
- Requirement question: What search matching behavior is expected, including case and partial matches?
- Requirement question: What page size and page bounds should apply, and how should an invalid or newly out-of-range page behave?
- Requirement question: What response metadata is needed for paginated requests while preserving the unfiltered API contract?
- Design decision: Agree URL query keys/defaults and whether control changes push or replace browser history before implementing the URL behavior. Candidate keys such as `status`, `q`, and `page` are suggestions, not approved contract.

## Supporting details

- `client/src/components/Books.vue` currently loads the full collection on mount and after each mutation, renders title and author, and shows “No books found.” for an empty result.
- `client/src/api/books.js` already forwards optional query parameters through `getBooks(params)`.
- `server/app.py` currently ignores GET query parameters and returns `{status, books}`; `server/query.py` currently returns a copy of the full collection.
- `client/src/router.js` configures Vue Router history for `/books`, but the component does not currently use route state.
- Existing tests cover a basic component empty state and basic API/CRUD status behavior. `client/tests/books.integration.js` is a placeholder.
- `README.md` is the current product overview. `docs/development/index.md` does not establish a separate product specification; no new documentation structure is needed for this feature.

## Implementation plan

Status: Draft

### Design

Keep filtering, searching, and pagination in the Flask selection path so the API returns the requested bounded view. Extend the query helper and `GET /books` route, while preserving the existing response and full-list behavior when discovery parameters are absent. Keep the CRUD endpoints and operations unchanged.

Use the URL query as the client’s shareable discovery state. The Books page derives active controls and fetch parameters from that state, renders the table and empty state from the returned view, and reloads when router navigation restores a prior URL. After a successful mutation, refetch with the active discovery criteria and apply the agreed behavior if the page is no longer valid.

The server API contract is independently testable and blocks client integration, so the server task comes first. The client task owns UI behavior, production-path integration evidence, and the README update. The decisive integration check must exercise the client and Flask selection together over real HTTP; mocked component tests are supporting evidence only.

### Order logic and milestones

Resolve the open contract and behavior questions before choosing query parameters, response metadata, or page-boundary behavior. Implement and test the server API next, preserving its unfiltered path as a safe milestone. Then connect the client to the stable contract, verify URL/history and CRUD consistency through the real HTTP integration check, and document only behavior supported by that implementation. The client task depends on the server task; the full feature is not complete until the integration check passes.

### Risks and the way back

- Changing the unfiltered response or CRUD behavior could break existing consumers. Keep the no-discovery path compatible and verify it directly; leave mutation routes unchanged.
- Route, controls, and fetched rows can diverge during history navigation or after mutations. Derive the view from route state and verify the complete connection through integration coverage.
- Page size, URL encoding, and out-of-range behavior affect both the public API and user-visible state. Keep them unresolved until agreed rather than inventing semantics.
- Discovery is non-persistent, so rollback is a revert of the query, route, and UI changes; no data migration is needed.

### Implementation decisions and open questions

The planned boundary is server-side selection followed by a URL-driven client, with the client task owning the real-transport integration check. The query contract, search semantics, pagination behavior, and history update policy remain open as listed above; implementation waits for those decisions and explicit approval of the Draft plan.

### Documentation

Update the top-level `README.md` in the client-owned delivery to describe the supported Books discovery controls, URL behavior, and API compatibility. Do not create a new page or document unapproved behavior.

### Task checklist

- [ ] Resolve the open behavior and contract questions before implementation.
- [ ] Complete server selection and API compatibility in `tasks/20261105-books-page-discovery/010-server-discovery-api.md`.
- [ ] Complete URL-driven UI, full-path integration coverage, and maintained documentation in `tasks/20261105-books-page-discovery/020-client-url-discovery-ui.md`.

### Requirement verification

- Requirements 1–3: focused Flask API tests exercise status filtering, title/author search, and bounded pagination through the public route. They do not prove client controls or URL behavior.
- Requirements 4–6: client tests and the decisive real-transport integration check exercise route restoration, browser history, displayed state, and CRUD refreshes against the Flask selection path. Mocked component tests alone do not prove this connection.
- Requirement 6: API tests verify the unchanged unfiltered response and existing mutation behavior; the client integration check verifies a mutation refresh in the selected view.
- Documentation: review the maintained README against implemented and verified behavior.

### Additional implementation verification

Run `pytest tests/test_books_api.py` and `cd client && npm test`. Run the named real-transport integration test independently and confirm it collects and exits cleanly; routine suite success does not replace that requirement evidence.

## Subtasks

- [ ] `tasks/20261105-books-page-discovery/010-server-discovery-api.md` — owns server-side discovery selection and unfiltered API compatibility.
- [ ] `tasks/20261105-books-page-discovery/020-client-url-discovery-ui.md` — owns the URL-driven page, CRUD view consistency, full-path integration check, and user-facing documentation.