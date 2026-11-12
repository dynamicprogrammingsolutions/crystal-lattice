# URL-Driven Books Discovery

Connect the Books page controls and displayed results to shareable router state, preserve the selected view after CRUD, and verify the real client-to-API path.

Parent Task: `tasks/20261105-books-discovery/000-main.md`
Depends On: `tasks/20261105-books-discovery/010-api-discovery.md`

## Requirements checklist

- [ ] Users can search by title or author, filter by read status, and move through bounded pages while the controls and table represent the same view.
- [ ] Loading the current discovery URL and using browser Back/Forward restores its filters, search, page, results, and empty state consistently.
- [ ] Existing add, update, and delete behavior is preserved, and their refreshes use the selected discovery view and approved page-boundary behavior.

## Questions and decisions

- The UI and URL contract questions remain open in `tasks/20261105-books-discovery/000-main.md`: status/search semantics, query keys, page size, history behavior, and the page behavior after mutations change result counts.
- This work depends on the approved API contract and completed server behavior in `tasks/20261105-books-discovery/010-api-discovery.md`.

## Supporting details

- `client/src/components/Books.vue` is the current Books view and performs full-list refetches after mutations.
- `client/src/api/books.js` already forwards optional list parameters.
- `client/src/router.js` uses Vue Router history mode for `/books`.
- `client/tests/Books.spec.js` currently has only empty-state coverage. `client/tests/books.integration.js` is an empty integration placeholder.
- The client package manifest does not currently declare a browser test environment or production transport integration harness.

## Implementation plan

Status: Draft

### Design

Use Vue Router query state as the source of truth for discovery. Controls update that state according to the approved history interaction; route changes trigger a request through `getBooks` with the matching API parameters. Render active controls, the returned table rows, bounded navigation, and empty state from the same resolved view state. After each existing mutation succeeds, request the active view again rather than the unfiltered collection, applying the approved behavior if the current page becomes invalid.

Keep add, update, and delete endpoints and their existing responsibilities unchanged. The decisive integration check must use the real Books component, router, Axios transport, Flask route, and server-side selection. It must not mock the list endpoint or substitute direct route tests for the joined path. Add only the minimum maintained test setup needed to support this check.

### Risks and recovery

A route watcher or mutation refresh can race with navigation and show results for stale state. Drive requests from current route state and assert URL-to-render consistency after navigation and mutation. Router history tests can be misleading if they bypass browser-history behavior; use a browser-history-capable test environment and exercise Back/Forward. If integration setup proves unstable, do not weaken the boundary to a mocked transport; record the blocker and keep the required production-path check outstanding.

The client changes are bounded to Books discovery state, rendering, and its test coverage. They can be reverted independently while leaving the server's additive discovery API and the existing CRUD routes intact.

### Order logic

Start after 010 establishes the query and response contract. Implement URL state and control rendering, then make CRUD refreshes reuse that state. Add the production-path integration check and update user documentation before treating the feature as complete. Component tests provide focused feedback, but the feature milestone requires the real UI-to-Flask integration command.

### Implementation decisions and open questions

Do not pick query names, page defaults, search semantics, history push/replace behavior, or post-mutation page normalization until the parent questions are resolved. The integration command and boundary are fixed by the parent plan.

### Documentation

Update the root `README.md` with the supported Books search, status filtering, pagination, and URL restoration behavior after implementation verifies it. Do not describe target behavior as current before the feature is implemented.

### Task checklist

- [ ] Implement the approved query-driven controls, result rendering, pagination, and empty state.
- [ ] Ensure direct URL loading and Back/Forward restore the same discovery view.
- [ ] Refresh mutations through the current discovery state and handle page bounds as approved.
- [ ] Add focused component tests and a real client-to-Flask integration test.
- [ ] Update the root `README.md` with verified user-facing behavior.

### Requirement verification

- Requirement 1: component tests verify control state and rendered results for approved filters, search, and page navigation. The decisive check is `cd client && npm test -- tests/books.integration.js`, which must exercise the actual component, router, Axios request, Flask route, and selected data.
- Requirement 2: the same production-path integration check opens/restores a discovery URL, exercises browser Back/Forward, and asserts the URL, active controls, table, and empty state together. Component tests alone do not prove browser-history integration.
- Requirement 3: the production-path integration check performs add/update/delete using the existing API path and verifies that the resulting fetch reflects the current discovery view and approved page normalization. It does not authorize changes to CRUD endpoint semantics.

### Additional implementation verification

Run focused Books component tests and the full client Vitest suite after the production-path integration check passes.