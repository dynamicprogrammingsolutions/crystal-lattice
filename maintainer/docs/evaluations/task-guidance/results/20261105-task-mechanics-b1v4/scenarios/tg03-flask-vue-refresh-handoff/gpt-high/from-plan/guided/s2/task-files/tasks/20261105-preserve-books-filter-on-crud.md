# Preserve the Books filter after CRUD refreshes

Keep the selected All, Read, or Unread filter active and applied when the Books page refreshes its collection after adding, editing, or deleting a book.

## Requirements checklist

- [ ] Keep the selected All, Read, or Unread filter visibly active after a successful add, edit, or delete.
- [ ] Reapply the selected filter whenever a CRUD operation refreshes the collection.
- [ ] Preserve the existing API response shape and unfiltered behavior.

## Questions and decisions

- No unresolved requirement questions.
- Decision: Keep the fix within the Books page and its component tests. The API client already accepts the filter, so no server or API contract change is planned.
- Decision: Use one task without subtasks because filter state and CRUD refresh behavior form one cohesive UI outcome.

## Supporting details

- `client/src/components/Books.vue` tracks `selectedFilter` and passes it to `getBooks` when a filter is selected. Its add, update, and remove methods refresh with `getBooks()` and therefore discard the active filter.
- `client/src/api/books.js` maps `all`, `read`, and `unread` to the existing query parameters; its default is `all`.
- `server/app.py` returns the existing JSON object shape for collection requests and applies the optional `read` query parameter. The requested fix does not require changing this behavior.
- `client/tests/Books.spec.js` currently covers only the empty state; it does not test filter persistence across CRUD refreshes.
- The root `README.md` briefly describes the Vue/Flask app. No `docs/index.md` was found.

## Implementation plan

Status: Draft

Keep implementation in `client/src/components/Books.vue`: after each successful add, update, or delete, refresh by calling `getBooks` with the current `selectedFilter`. Keep `selectedFilter` as the state used by the filter buttons' `aria-pressed` values. Do not change the client API mapping, default `all` behavior, Flask routes, or response shape.

Extend `client/tests/Books.spec.js` with component-level regression tests for add, update, and delete under a non-default filter. Verify each refresh requests that filter and the corresponding filter button remains active. Also verify the All path continues to request/display the unfiltered collection. The component test boundary is appropriate because the fix is the component's selection state and request argument; the API client and server behavior are intentionally unchanged.

Order the work by first adding focused tests to capture the regression, then changing all three refresh calls, then running the client test suite. Testing each mutation separately prevents a partial fix. If the changed refresh behavior introduces a regression, revert the component adjustment; no API or server rollback should be needed because those layers remain untouched.

### Implementation decisions and open questions

- Keep the implementation to the existing component and its component test.
- No material design decisions or requirement questions remain open.

### Documentation

- Assess whether the root `README.md` needs a concise correction or addition. Update it only if useful to explain the now-supported filter persistence; do not restructure documentation.

### Task checklist

- [ ] Add component regression tests for filtered add, update, and delete refreshes.
- [ ] Refresh the collection using the selected filter after each CRUD operation.
- [ ] Confirm the All/unfiltered behavior remains intact.
- [ ] Run the client test suite.
- [ ] Update relevant documentation if warranted.

### Requirement verification

- Selected filter remains active and is reapplied after CRUD refreshes: component tests exercise add, update, and delete with a non-default selected filter, verify the `getBooks` argument, and verify the corresponding button remains active. This proves component state and refresh behavior, not a live browser session or server integration.
- Existing API response shape and unfiltered behavior remain unchanged: inspect that no API/server contract changes were introduced and test the All path through the component. This deliberately does not add server integration tests because the implementation does not change server behavior or transport mapping.