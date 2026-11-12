# Books Page Discovery

Plan the Books page discovery improvements: status filtering, title/author search, bounded pagination, and URL-backed state, while preserving CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can navigate bounded pages and share or restore the selected discovery state through the URL.
- [ ] The table, active controls, empty state, browser navigation, and CRUD refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior and the unfiltered Books API response remain compatible.

## Questions and decisions

- **Design decision — API contract:** The proposed contract uses optional `read`, `search`, `page`, and `page_size` query parameters and returns pagination metadata for parameterized requests, while retaining the current response shape for unfiltered requests. Confirm the exact parameter names and response metadata before implementation because they extend the API contract.
- **Design decision — search semantics:** Decide whether title and author matching is case-insensitive substring matching.
- **Design decision — pagination defaults:** Decide the default page size and how page size and out-of-range page values are bounded.
- **Recommendation:** Provide “all,” “read,” and “unread” status choices; keep default status, empty search, and default page state represented consistently in the URL.

## Supporting details

- The Books page currently loads all books and renders a basic table. Add, update, and delete each reload the unfiltered list (`client/src/components/Books.vue`).
- The client helper already accepts optional query parameters in `getBooks(params)` (`client/src/api/books.js`).
- Flask currently returns the full `BOOKS` list without filtering or pagination; the existing mutation endpoints are on the same route module (`server/app.py`).
- `server/query.py` currently provides only a list-copy helper.
- Existing Vue coverage only checks the empty state. Flask tests cover a basic list request and CRUD operations. No production transport integration coverage exists (`client/tests/Books.spec.js`, `tests/test_books_api.py`, `client/tests/books.integration.js`).
- Documentation currently consists of the root README and development guidance; there is no Books user guide or discovery specification. Consult `docs/development/documentation.md` when choosing or materially restructuring the documentation destination.

## Implementation plan

Status: Draft

Keep the capability end-to-end: the URL query is the durable discovery state; the page parses it on initial load and browser navigation, updates it when users change filters or pagination, and uses it to render active controls, results, pagination bounds, and the empty state. Flask applies status filtering, title/author search, and pagination before returning the selected results. Preserve the existing unfiltered `GET /books` response shape and existing CRUD endpoints and behavior.

For mutations, reload using the current URL-derived selection rather than resetting to the full collection. If a mutation makes the current page invalid, reconcile the page with the result metadata so the displayed page and URL remain valid. Keep URL changes coordinated with requests so browser back and forward restore the corresponding visible results and controls.

**Order logic:** Define and verify the parameterized API contract and server selection first; the UI depends on that behavior and its metadata. Then connect page state, URL synchronization, controls, and mutation refreshes. Finish with verification through the real page/API path and document the supported behavior. If the cross-process integration setup requires work, it belongs with this capability rather than as a separate subtask.

**Risks and way back:** URL/request races can show stale results, and mutations can invalidate a selected page. Use the URL as the source of truth and test transitions. If the discovery implementation must be rolled back, remove its UI and query behavior while retaining the established CRUD routes and unfiltered response contract.

### Implementation decisions and open questions

- Resolve the API parameter names, parameterized response metadata, search matching semantics, default page size, and out-of-range behavior before implementation; these affect public behavior or interface compatibility.
- Keep the unfiltered response contract unchanged. Use the proposed query-parameter contract for selected views only after the open API details are confirmed.
- No split into subtasks: filtering, pagination, URL state, and CRUD refresh consistency form one end-to-end user capability without an independently acceptable layer result.

### Documentation

Document the supported discovery controls and URL behavior for Books users in the maintained documentation location that best fits the application audience and ownership. Update existing guidance if suitable; do not create placeholder pages. Publish new behavior claims with the implementation and consult `docs/development/documentation.md` if the documentation structure needs material changes.

### Task checklist

- [ ] Confirm the parameterized API contract and unresolved search and pagination behavior.
- [ ] Implement and test server-side status filtering, title/author search, and bounded pagination.
- [ ] Synchronize page controls, API requests, and URL query state.
- [ ] Preserve selected state through browser navigation and CRUD refreshes.
- [ ] Add focused component, API, and real page/API integration coverage.
- [ ] Document implemented discovery behavior.

### Requirement verification

- **Filtering, search, and bounded pagination:** Test Flask selection behavior and assert rendered results and controls for representative combined filters, no-result matches, and page boundaries. This does not by itself prove browser URL behavior or the real client/server connection.
- **Shareable/restorable URL and browser navigation:** Use a real Vue Router in component integration coverage; verify query updates and back/forward restoration against rendered state. A mocked API may support focused component checks but is not decisive evidence for the production connection.
- **View consistency through CRUD:** Traverse the Books page and real HTTP/API path with a non-default selection active, mutate a book, and verify the refreshed results, controls, and URL remain coherent. This is the decisive check for the client/server connection and CRUD refresh behavior.
- **Compatibility:** Assert that bare `GET /books` retains its existing response shape and that existing create, update, and delete behavior still succeeds. These checks do not substitute for assertions against parameterized requests.

### Additional implementation verification

- Check that rapid URL changes cannot leave stale results displayed and that invalid page state after collection changes is reconciled. These are distinct risks beyond ordinary formatting or quality checks.