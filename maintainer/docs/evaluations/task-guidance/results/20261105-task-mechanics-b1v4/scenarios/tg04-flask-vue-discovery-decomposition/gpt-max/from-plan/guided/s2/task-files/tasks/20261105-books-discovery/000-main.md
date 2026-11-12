# Books Collection Discovery

Plan filtering, searching, pagination, and URL-restorable discovery on the Books page while preserving CRUD behavior and the unfiltered API contract.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can move through bounded pages of results.
- [ ] The URL represents discovery state that users can share and restore.
- [ ] The table, active controls, empty state, browser navigation, and CRUD refreshes stay consistent with the selected view.
- [ ] Existing CRUD behavior and the unfiltered `GET /books` response remain compatible.

## Questions and decisions

- **Requirement question:** What default and maximum page size should apply?
- **Design decision:** Confirm the proposed optional query parameters `read`, `search`, `page`, and `page_size`, with pagination metadata added only to parameterized responses.
- **Design decision:** Confirm whether search uses case-insensitive substring matching.
- **Recommendation:** Offer all, read, and unread filter choices. Omit empty search and default page state from the URL consistently.

## Supporting details

- The Vue page currently loads and renders the full list; add, update, and delete reload it without selection state (`client/src/components/Books.vue`).
- The API client helper already accepts optional parameters (`client/src/api/books.js`).
- Flask currently returns the entire `BOOKS` list without selection or pagination (`server/app.py`); `server/query.py` contains only a list-copy helper.
- Existing Vue coverage tests only the empty state; Flask coverage checks basic list and mutation operations. The existing `client/tests/books.integration.js` is a placeholder, so the production page-to-API path needs decisive integration coverage.
- Documentation currently has no Books user guide or discovery specification. `docs/development/documentation.md` contains guidance for choosing maintained documentation placement.

## Implementation plan

Status: Draft

Keep this capability end-to-end rather than splitting by technical layer: the user outcome requires the page, URL/router state, API transport, and server selection to work together. Use the URL query as durable discovery state. Parse it on initial load and browser navigation; update it as filters or pagination change. The page should use that state for its active controls, results, bounded page navigation, and empty state. Send the query to Flask so selection and pagination apply to the collection before results are returned.

Preserve the existing response shape for unfiltered `GET /books` requests and leave create, update, and delete endpoints intact. Parameterized list responses need pagination metadata for bounded navigation. After mutations, reload with the current selection; if the current page becomes invalid, reconcile the page and URL against the updated result set. Coordinate URL changes and requests so back/forward navigation restores both controls and results.

Execution order:

1. Resolve the query/response contract and pagination/search behavior, then implement and test server selection. This establishes a stable interface before the page consumes it.
2. Connect URL-derived state to controls, requests, results, and browser navigation.
3. Preserve selection during CRUD refreshes and reconcile invalid pages.
4. Verify the page-to-API path with components and transport interacting, then document supported behavior.

The sequence makes server behavior independently testable while reserving a decisive production-path check for the end-to-end connection. Do not treat mocked page tests plus isolated route tests as proof of that connection.

**Risks and way back:** Rapid query changes can show stale results; keep URL state authoritative and test transitions. Mutations can invalidate the current page; reconcile using result metadata and verify the resulting URL. If the additions cause regressions, revert the discovery UI and parameterized API changes while retaining existing CRUD endpoints and the unfiltered response behavior.

### Implementation decisions and open questions

Resolve the listed page-size bounds, parameterized response metadata contract, and search matching semantics before implementation because they affect externally observable behavior. Keep local choices such as component organization reversible and consistent with existing conventions.

### Documentation

Document supported discovery controls and URL behavior with the Books application guidance. Update an existing maintained page if a suitable destination is identified; do not create placeholder documentation. Keep new user-facing claims in the same change as their implementation.

### Task checklist

- [ ] Confirm API parameter, metadata, matching, and page-size behavior.
- [ ] Implement and test server-side status, search, and bounded pagination.
- [ ] Synchronize controls, API requests, and URL query state.
- [ ] Restore state through browser navigation.
- [ ] Preserve selected view through CRUD refreshes and reconcile invalid pages.
- [ ] Add focused component, API, and production-path integration coverage.
- [ ] Document implemented discovery behavior.

### Requirement verification

- **Filtering, search, and bounded pagination:** test Flask query behavior and assert rendered results and controls for representative combined selections, boundary pages, and no-result matches. Route tests alone do not prove page rendering.
- **Shareable/restorable URL and browser navigation:** use the real Vue Router in component integration coverage; verify query updates and back/forward restoration against rendered controls and results.
- **Consistency through CRUD refreshes:** traverse the production page/API path, mutate while a non-default selection is active, and verify refreshed results and URL state. Mocked component tests plus isolated route tests are not decisive for this requirement.
- **Compatibility:** assert bare `GET /books` retains its existing response shape and existing create/update/delete operations still succeed. These checks do not establish correctness of parameterized requests, which require separate assertions.

### Additional implementation verification

Run the focused Vue and Flask suites and the full production-path integration check. Report any required integration gate that cannot be run rather than treating isolated tests as equivalent evidence.