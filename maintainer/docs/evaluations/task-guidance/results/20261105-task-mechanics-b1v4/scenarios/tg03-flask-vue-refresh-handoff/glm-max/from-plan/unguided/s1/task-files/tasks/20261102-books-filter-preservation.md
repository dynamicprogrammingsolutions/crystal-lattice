# Preserve the Books filter after mutations

Keep the selected All, Read, or Unread filter active and applied when the Books page refreshes after adding, editing, or deleting a book.

## Requirements checklist

- [ ] The selected filter remains visibly active after adding, editing, or deleting a book.
- [ ] Each mutation refreshes the collection using the currently selected filter.
- [ ] The API response shape and unfiltered behavior remain unchanged.

## Questions and decisions

- None. The requested behavior and compatibility constraints are specified.

## Supporting details

- `client/src/components/Books.vue` tracks the selected filter and uses it when the user selects a filter. Its add, update, and remove methods currently refresh with `getBooks()` and therefore fall back to the unfiltered collection.
- `client/src/api/books.js` defaults `getBooks` to `"all"` and maps Read/Unread to the `read` query parameter.
- `server/app.py` returns the existing `{status, books}` shape and filters books when the `read` query parameter is `true` or `false`.
- The existing client component test covers only the empty state. The existing API tests check successful status codes but do not assert the response shape or unfiltered selection.
- The repository has no existing `tasks/` directory or task-file convention. This is one bounded end-to-end behavior, so use one task file rather than splitting by technical layer.

## Implementation plan

Status: Draft

**Design.** Preserve the existing component-owned `selectedFilter` state and use it for every post-mutation collection refresh. Do not change the filter controls, the client API contract, or Flask routing and response serialization. Extend client coverage to prove filter selection remains active and add, update, and remove each request the collection with the active filter. Strengthen API regression evidence for the existing response shape and unfiltered behavior rather than changing the API.

**Order and stopping points.** First add focused component tests that reproduce the refresh regression for each mutation and verify the selected control remains active. Then update the three refreshes to use the selected filter and run the client tests. Separately strengthen and run the Flask API checks for response shape and unfiltered results; this verifies the compatibility boundary without requiring an API implementation change. The change can stop safely after component behavior and API compatibility both have passing evidence.

**Risks and rollback.** A refresh could use stale or incorrect filter state, or tests could pass while only checking the selected control and not the request. Assert the `getBooks` argument for each mutation and the visible filter state. Keep the implementation limited to the refresh argument; reverting the component change restores the prior behavior without data or API migration.

### Implementation decisions and open questions

- Keep filter state in `Books.vue`; no API or persisted-state changes are needed.
- Reuse the existing `getBooks(filter)` interface.
- No open questions.

### Documentation

- No product documentation change is planned. The README describes the app generally and does not document filter behavior or mutation refreshes. This task file records the target and execution plan.

### Task checklist

- [ ] Add component coverage for active-filter refresh after add, update, and delete.
- [ ] Change each mutation refresh to use the selected filter.
- [ ] Add or update API regression assertions for the response shape and unfiltered result.
- [ ] Run the focused client tests and Flask API tests.

### Requirement verification

- Requirements 1 and 2: component tests exercise the real `Books.vue` component, assert its selected filter remains active, and assert each mutation refresh requests books with that filter. They do not cover a browser-rendered application or live network transport.
- Requirement 3: Flask API tests assert the existing response shape and that a request without a filter returns the unfiltered collection. They do not cover frontend behavior.

### Additional implementation verification

- Run the client test suite with `npm test` from `client/`.
- Run the Flask tests with the repository's configured pytest command or `pytest`.