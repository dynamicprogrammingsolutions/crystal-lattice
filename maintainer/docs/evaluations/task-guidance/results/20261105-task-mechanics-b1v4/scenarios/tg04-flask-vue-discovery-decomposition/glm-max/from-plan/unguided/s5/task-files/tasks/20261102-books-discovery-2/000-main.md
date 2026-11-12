# Books Collection Discovery

Plan the end-to-end Books collection discovery feature: read-status filtering, title/author search, bounded pagination, and shareable URL state, while preserving CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can move through bounded pages of matching books.
- [ ] The URL can share and restore the current discovery state, including through browser back and forward navigation.
- [ ] The table, active controls, empty state, and CRUD refreshes remain consistent with the selected discovery state.
- [ ] Existing CRUD behavior and unfiltered `GET /books` compatibility are preserved.

## Subtasks

- [ ] `tasks/20261102-books-discovery-2/010-books-discovery-api.md`
- [ ] `tasks/20261102-books-discovery-2/020-books-discovery-page.md`

## Questions and decisions

- **Question — query contract:** What URL and API query keys and values represent read status, search, page, and page size? Recommendation: use `read=true|false` with omission meaning all, `q` for title/author search, and a 1-based `page`.
- **Question — response contract:** Should parameterized `GET /books` add pagination metadata alongside `books`, or use another shape? Preserve the existing parameterless response either way.
- **Question — page bounds:** What page size and maximum should the API enforce, and should an out-of-range page clamp or return an empty result? This also determines behavior after a deletion empties the current page.
- **Question — invalid input:** Should malformed query values be rejected or normalized? The API and URL behavior should be agreed before implementation.

## Supporting details

- `client/src/components/Books.vue` currently loads all books, renders title and author, and reloads the full collection after add, update, and delete.
- `client/src/api/books.js` already forwards optional parameters through `getBooks(params)`.
- `server/app.py` currently ignores GET query parameters and returns the full collection.
- `server/query.py` currently returns a copy of the full collection without filtering or pagination.
- `client/src/router.js` uses Vue Router history, but the page does not read or write query state.
- Existing client coverage only checks the empty state; the client integration file is a placeholder. API tests cover basic GET and CRUD status codes.
- `README.md` is the current user-facing Books overview. No `docs/index.md` or maintained discovery specification exists.

## Implementation plan

Status: Draft

### Design and boundaries

The server API subtask owns server-side filtering, search, bounded pagination, pagination data, and preservation of the parameterless response and CRUD routes. The page subtask owns route-derived discovery state, controls, rendering, browser navigation, and discovery-aware CRUD refreshes. The page uses the existing `getBooks(params)` client path and consumes the server contract; it does not duplicate server filtering in the browser.

The URL and API query/response contracts, page bounds, and invalid/out-of-range behavior are unresolved in `Questions and decisions`. Resolve them before implementation; do not invent behavior for those cases. Keep existing mutation operations intact and change only how their list refresh reflects the selected view.

### Order and verification

Resolve the shared query and pagination contract first. Implement and test the API behavior next, then build the URL-driven page against that contract. Keep focused API and page tests with their owning subtasks. Finish with a decisive integration check that exercises the mounted page, real Axios transport, and running Flask API together, followed by the maintained user-facing documentation update.

The API milestone can be reviewed independently, but does not complete the user-facing requirement. Completion requires the actual page/API path to maintain a consistent view through URL restoration, navigation, and CRUD refreshes.

### Risks and rollback

Changing the unfiltered response can break existing callers; preserve and assert its current shape. URL state, page bounds, and post-mutation refreshes can diverge; cover them through the real page/API path, not only mocked component tests or direct route tests. If the public contract cannot preserve compatibility, return to contract review before proceeding. The change is additive and can be rolled back by reverting discovery selection and page-state changes while leaving existing CRUD behavior intact.

### Implementation decisions and open questions

The material query, response, bound, and invalid-state questions are listed above and require resolution before implementation. The approved requirements do not specify exact parameter names, metadata shape, page-size limits, or malformed and out-of-range behavior.

### Documentation

Update `README.md` after implementation to describe the supported filters, search, pagination, and URL restoration. Keep the description consistent with the agreed contract; do not create a placeholder page.

### Task checklist

- [ ] Resolve the public query and pagination contract with the user.
- [ ] Implement and verify the API behavior in `010-books-discovery-api.md`.
- [ ] Implement and verify the URL-driven page in `020-books-discovery-page.md`.
- [ ] Verify the full page/Axios/Flask discovery and CRUD-refresh path.
- [ ] Update the Books user guidance in `README.md`.

### Requirement verification

- Requirement 1: API tests verify status filtering and title/author search at the Flask route; page tests verify active controls and displayed results. The real-path integration check verifies the user-visible result against real server selection.
- Requirement 2: API tests verify page slicing and bounds; page tests verify navigation controls. The real-path integration check covers the combined client/API path.
- Requirement 3: route/page tests verify direct URL restoration and browser back/forward; the decisive integration check must exercise these with the real page and API.
- Requirement 4: page tests verify result, controls, empty state, and refresh state; the real-path integration check verifies filtering and CRUD refreshes together across Vue, Axios, and Flask.
- Requirement 5: API tests assert the unchanged parameterless response and existing CRUD tests continue to pass. Client mutation tests and the real-path check verify discovery-aware refreshes without changing mutation operations.
- README review verifies that user guidance describes only implemented behavior.

### Additional implementation verification

Run the Python API suite and client Vitest suite after focused tests. The decisive integration check must use the configured real HTTP client and running Flask service, not a mocked `getBooks` response. Report any infrastructure blocker without replacing this check with isolated mocked client and direct API tests.