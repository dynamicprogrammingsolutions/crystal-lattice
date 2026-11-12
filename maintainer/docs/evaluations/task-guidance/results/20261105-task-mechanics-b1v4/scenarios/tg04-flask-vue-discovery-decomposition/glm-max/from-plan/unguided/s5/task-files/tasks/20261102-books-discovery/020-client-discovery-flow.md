# Client Discovery Flow

Connect the Books page to server-side discovery and keep controls, URL state, rendered results, browser history, and CRUD refreshes consistent.

Parent Task: tasks/20261102-books-discovery/000-main.md
Depends On: tasks/20261102-books-discovery/010-server-discovery-api.md

## Requirements checklist

- [ ] Users can set read-status and title/author search criteria.
- [ ] Users can move between bounded pages of results.
- [ ] Discovery state is shareable and restorable from the URL, including browser back/forward navigation.
- [ ] The table, active controls, and empty state reflect the current URL-selected view.
- [ ] Add, update, and delete preserve existing behavior and refresh the selected view consistently.

## Questions and decisions

- Requirement question: What query keys, default values, invalid-value handling, page size, and out-of-range behavior should the URL represent?
- Design decision: How should a successful mutation adjust the page if the current page becomes invalid or no longer contains matching results?

## Supporting details

- `client/src/components/Books.vue` currently loads on mount and reloads the full list after each mutation.
- `client/src/api/books.js` accepts optional params in `getBooks`.
- `client/src/router.js` uses Vue Router history and defines `/books`, but the component does not synchronize route query state.
- `client/tests/Books.spec.js` covers only the empty state. `client/tests/books.integration.js` explicitly notes that production transport integration coverage does not exist.

## Implementation plan
Status: Draft

Use Vue Router query state as the restorable source of discovery criteria. The page should initialize from the route, request the corresponding server page, and keep active controls, table rows, pagination controls, and empty state aligned with the route. User interactions update route state; browser history navigation reloads the view from the restored route. Fetch through the existing API wrapper using the contract established by `010-server-discovery-api.md`.

Keep CRUD operations and their public behavior intact, but refresh using the currently selected discovery criteria after mutations. Resolve the route/page adjustment behavior when a mutation makes the current page invalid. Component/router tests should cover route parsing and restoration, state transitions, rendering, bounded navigation, and mutations. The overall acceptance check must use the actual Vue page and Flask API over the real HTTP path; component tests with a mocked API do not establish that end-to-end connection.

The primary risks are route/control drift, race-prone stale results, and refreshing a different view after a mutation. Focused rollback can revert the page/router changes while retaining the separately useful server capability.

### Implementation decisions and open questions

Resolve URL defaults and invalid values, pagination size/boundaries, and mutation-driven page adjustment before implementation. Follow existing client patterns for local details once those externally visible behaviors are agreed.

### Documentation

Update the maintained user-facing documentation with the supported filters, search, pagination, and URL sharing/restoration behavior after implementation.

### Task checklist

- [ ] Confirm URL and pagination behavior with the resolved server contract.
- [ ] Implement route-driven controls, results, and empty state.
- [ ] Preserve the selected view across CRUD refreshes.
- [ ] Add client tests for URL state, navigation, rendering, and mutations.
- [ ] Verify the Vue page against the Flask API through the real HTTP path.

### Requirement verification

- Requirements 1–5: Vue component/router tests verify user controls, query-state restoration, browser history, bounded navigation, rendering, and CRUD refresh behavior; mocked API responses do not prove API integration.
- Requirements 1–5: the parent plan’s decisive real-path check verifies the actual Vue page and Flask API together, including discovery and mutation refresh. It does not replace focused tests for individual route-state transitions.

### Additional implementation verification

Run the client test suite as supporting evidence.