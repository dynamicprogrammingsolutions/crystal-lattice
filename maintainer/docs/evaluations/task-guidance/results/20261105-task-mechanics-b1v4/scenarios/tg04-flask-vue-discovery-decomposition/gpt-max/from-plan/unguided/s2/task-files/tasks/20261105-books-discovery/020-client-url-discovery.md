# URL-driven Books Discovery

Connect Books controls and displayed results to shareable router state, preserve the selected view after CRUD, and verify the real client-to-API path.

Parent Task: `tasks/20261105-books-discovery/000-main.md`

Depends On: `tasks/20261105-books-discovery/010-server-discovery-query.md`

## Requirements checklist

- [ ] Users can filter by read status, search by title or author, and move through bounded pages while controls and table represent the same view.
- [ ] Loading or sharing the discovery URL restores its view; browser Back/Forward restores prior views.
- [ ] The table, active controls, and empty state remain consistent with URL-derived discovery state.
- [ ] Add, update, and delete preserve existing behavior and refresh results using the selected discovery view.
- [ ] User-facing documentation describes verified supported discovery behavior.

## Questions and decisions

- URL query format, search and status semantics, history interaction, page defaults, and page-boundary behavior remain open in `tasks/20261105-books-discovery/000-main.md`.
- This work depends on the approved API contract and behavior in `tasks/20261105-books-discovery/010-server-discovery-query.md`.

## Supporting details

- `client/src/components/Books.vue` currently fetches the full list and refetches it after mutations.
- `client/src/api/books.js` already forwards optional parameters to `getBooks`.
- `client/src/router.js` uses Vue Router history mode for `/books`.
- `client/tests/Books.spec.js` currently verifies only the empty state. `client/tests/books.integration.js` contains no integration coverage.
- The client test setup and ability to exercise the production transport against Flask together require investigation during execution.

## Implementation plan

Status: Draft

Use Vue Router query state to represent the discovery view. Route changes, including initial load and browser navigation, drive requests through `getBooks` using the approved API contract. Controls, table rows, pagination state, and empty state must reflect the same selected view. After each existing mutation succeeds, refetch through the active discovery state and apply the approved behavior when the current page becomes invalid.

Keep existing CRUD calls and endpoint semantics unchanged. Add focused component coverage, then a decisive check that traverses the actual Books component, router, client transport, Flask route, and server selection. The existing integration file is currently empty; inspect its consumer/test setup before selecting the means of running this path. If automated full-path coverage is infeasible, record an exact manual invocation and steps rather than replacing it with separate mocked and route-only tests. Update the root README after behavior is verified.

The principal risk is drift among route state, requests, results, and mutation refreshes; stale requests during navigation are also possible. Tests must assert their consistency across history navigation and mutations. Changes are bounded to the Books discovery experience and may be reverted independently of server selection.

### Implementation decisions and open questions

Do not choose query names, defaults, matching semantics, history behavior, or page normalization until the parent questions are resolved. The full-path integration boundary is required; its exact invocation remains to be established from the existing test environment.

### Documentation

Update the root `README.md` with verified search, status filtering, pagination, and URL restoration behavior. Do not describe target behavior as current before implementation.

### Task checklist

- [ ] Resolve inherited URL, matching, and pagination decisions.
- [ ] Implement URL-derived view fetching and synchronized controls/results.
- [ ] Preserve browser Back/Forward restoration and consistent empty state.
- [ ] Refresh add, update, and delete within the active view.
- [ ] Add focused client tests and decisive production-path client-to-Flask verification.
- [ ] Update the root `README.md` with verified behavior.

### Requirement verification

- Controls, results, URL restoration, browser navigation, and empty state: component tests can provide focused evidence, but decisive verification must traverse the real client transport and Flask route together.
- CRUD refresh: verify add, update, and delete from the active view and assert URL and rendered results remain aligned; retain existing CRUD regression coverage.
- Documentation: inspect the maintained README after implementation to ensure it describes only verified behavior.

### Additional implementation verification

Run the focused Books component tests and full client test suite. These checks supplement, but do not replace, the joined production-path evidence.