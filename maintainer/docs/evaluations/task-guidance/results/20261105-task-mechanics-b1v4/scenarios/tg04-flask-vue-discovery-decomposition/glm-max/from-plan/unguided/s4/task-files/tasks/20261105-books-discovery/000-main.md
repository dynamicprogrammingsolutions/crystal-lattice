# Books Collection Discovery

Plan a URL-shareable discovery experience for the Books page while preserving existing CRUD behavior and unfiltered API compatibility.

## Requirements checklist

- [ ] Users can filter books by read status, search by title or author, and navigate bounded pages of results.
- [ ] Users can share and restore discovery state through the URL, including browser Back/Forward navigation.
- [ ] The table, active controls, empty state, URL, and results stay consistent with the selected view.
- [ ] Add, update, and delete preserve existing CRUD behavior and refresh results consistently with the selected view.
- [ ] `GET /books` without discovery parameters retains its existing unfiltered response compatibility.

## Questions and decisions

- What status choices and URL/API values should represent them?
- What matching behavior should apply to title and author search?
- What query parameter names, page size and numbering, response metadata, and invalid or out-of-range page behavior should be used?
- How should search and other control changes interact with browser history?
- If a CRUD mutation makes the current page invalid, should the view move to another page or display an empty result?

Resolve these questions before implementation because their answers affect visible behavior or public interfaces. Do not infer unspecified invalid-input or boundary behavior.

## Supporting details

- `client/src/components/Books.vue` currently loads the full collection and reloads it after each mutation.
- `client/src/api/books.js` already accepts optional GET parameters through `getBooks(params = {})`.
- `server/app.py` currently returns `status` and `books` from `GET /books` without interpreting query parameters. `server/query.py` currently copies the collection without selection.
- `client/src/router.js` uses Vue Router history, but the view does not consume query state.
- Existing coverage includes an empty-state component test and basic Flask API status/mutation tests. `client/tests/books.integration.js` contains no integration coverage.
- The root `README.md` is the only current user-facing product documentation. There is no `docs/index.md` or existing discovery specification.
- No integration test presently exercises the production client transport and Flask route together. The test setup and feasible exact integration invocation need inspection during execution; mocked component tests and direct route tests alone do not prove that connection.

## Subtasks

- [ ] `tasks/20261105-books-discovery/010-server-discovery-query.md` — owns server-side discovery selection and unfiltered API compatibility.
- [ ] `tasks/20261105-books-discovery/020-client-url-discovery.md` — owns URL-driven controls, rendering, CRUD refreshes, user documentation, and the decisive full-path check; depends on 010.

Requirement ownership:
- Filtering, search, and bounded pages: 010 owns API selection; 020 owns controls and displayed results.
- URL sharing/restoration and view consistency: 020.
- CRUD preservation and view-consistent refresh: 020 owns page behavior and joined verification; 010 verifies server CRUD behavior remains unchanged.
- Unfiltered API compatibility: 010.

## Implementation plan

Status: Draft

The server owns discovery selection and the paginated API response; the client owns URL-derived state, controls, rendering, and refreshes through the active view. Preserve the existing no-parameter `GET /books` contract and existing mutation endpoints. Contract details and boundary behavior remain open as listed above and must be agreed before implementation.

Complete server selection and focused HTTP tests first so the client can consume a stable contract. Then connect the Books page to router query state and verify controls, table, empty state, browser history, and CRUD refreshes. A decisive integration check must traverse the production client transport and Flask route together; neither mocked component tests nor direct route tests alone prove that connection. Update the root README only after supported behavior is implemented and verified.

Risks include drift between URL state, server results, and mutation refreshes, and accidental changes to existing API compatibility. Keep the change bounded to list discovery and route-driven page behavior; regression-test the unfiltered response and CRUD behavior. If discovery introduces regressions, the server selection and client discovery changes can be reverted while retaining existing CRUD routes.

### Implementation decisions and open questions

The server/client ownership and order above are decided. The questions in `## Questions and decisions` remain unresolved requirement questions; resolve them before implementation and update this Draft plan with the approved contract. No task relation beyond the parent/subtask structure is recorded.

### Documentation

After implementation and verification, update the root `README.md` with supported discovery controls, URL restoration, pagination, and API behavior. Do not create a placeholder page or claim target-only behavior as current guidance.

### Task checklist

- [ ] Resolve discovery contract, URL history, and boundary questions.
- [ ] Complete `tasks/20261105-books-discovery/010-server-discovery-query.md`.
- [ ] Complete `tasks/20261105-books-discovery/020-client-url-discovery.md`.

### Requirement verification

- Filtering, search, and bounded pages: test each approved criterion and combined selection at the Flask route, then verify the production-path Books check exercises the same contract in the UI. Route tests alone do not prove client state or rendering.
- URL restoration and view consistency: test direct URL loading, control changes, Back/Forward, table, controls, and empty state. The decisive joined check must include the real client transport and Flask route; if automation is not feasible, name an exact manual invocation and steps before implementation is considered complete.
- CRUD refresh and preservation: exercise add, update, and delete in the selected view through the client-to-Flask path and retain focused mutation regression tests. Do not change CRUD semantics beyond refreshing the selected view.
- Unfiltered compatibility: assert the no-parameter Flask response retains its existing behavior and response shape. Include it in the joined path if feasible, with direct HTTP coverage.

### Additional implementation verification

Run focused server API tests and the client test suite. These routine checks supplement, but do not replace, the named production-path evidence.