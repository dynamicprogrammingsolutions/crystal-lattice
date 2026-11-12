# Preserve the Books Filter After CRUD

Keep the selected All, Read, or Unread filter active when the Books page refreshes its collection after a create, update, or delete operation.

## Requirements checklist

- [ ] Keep the selected All, Read, or Unread filter visibly active after adding, editing, or deleting a book.
- [ ] Reapply the selected filter whenever a CRUD operation refreshes the collection.
- [ ] Preserve the existing API response shape and unfiltered behavior.

## Questions and decisions

- No unresolved requirement questions or material design decisions identified.
- Decision: keep this as one end-to-end task. The filter selection and mutation refresh behavior are owned by the Books page; the API already supports filtered reads.

## Supporting details

- `client/src/components/Books.vue` stores `selectedFilter` and uses it when a filter button is selected, but all three CRUD methods refresh with `getBooks()` and consequently show the unfiltered collection.
- `client/src/api/books.js` maps `all`, `read`, and `unread` to the existing API query behavior. The Flask API response shape and default unfiltered behavior need no change.
- `client/tests/Books.spec.js` currently covers only the empty state and does not verify filter persistence across CRUD refreshes.
- The root `README.md` briefly describes the Vue Books page and Flask JSON API. Review it for a warranted factual update; do not restructure documentation.

## Implementation plan

Status: Draft

### Design and boundaries

Keep the fix in the Books page component. Treat `selectedFilter` as the source of truth for both the active filter button and the query used after each successful create, update, or delete. Leave the API client’s existing `all` default, Flask routes, and response contract unchanged.

Add component regression coverage for each CRUD path with a non-default filter selected. Verify that each refresh requests the selected filter and that the selected filter remains visibly active. Also cover the All/unfiltered behavior. The decisive checks are component tests because the regression is in component state and its choice of API-client arguments; no server integration change is intended.

### Order and risks

First add or extend component tests to reproduce the regression and cover the preserved All behavior. Then update the three CRUD refresh paths to use the current selection, and run the client test suite. This order establishes regression evidence before changing implementation and keeps the fix localized.

The main risk is missing one mutation path; separate add, update, and delete cases address it. If the localized refresh change causes unexpected behavior, revert that component adjustment without changing the API client or server.

### Implementation decisions and open questions

- Keep all implementation and tests within the Books-page behavior unless investigation uncovers a concrete need to cross that boundary.
- No unresolved questions block execution.

### Documentation

- Review the root `README.md` and update it only if a concise, current-behavior clarification is warranted.
- Do not add documentation structure or make claims unsupported by the implementation.

### Task checklist

- [ ] Add component regression tests for filtered refresh after add, update, and delete.
- [ ] Verify the All filter continues to use unfiltered behavior.
- [ ] Reapply the current selected filter after each CRUD operation.
- [ ] Run the client test suite and update relevant documentation if warranted.

### Requirement verification

- Filter remains visibly active and is reapplied after each mutation: component tests select a non-default filter, invoke each CRUD method, and check both the refresh argument and active filter state. These tests do not exercise the Flask server.
- Existing API response shape and unfiltered behavior remain unchanged: inspect the API/server diff for contract changes and cover the All behavior in component tests. No API or server changes are planned.