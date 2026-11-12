# Preserve Books Filter After CRUD

Keep the selected All, Read, or Unread filter applied and visibly active when the Books collection refreshes after adding, editing, or deleting a book.

## Requirements checklist

- [ ] After adding, editing, or deleting a book, the refreshed collection continues to use the selected filter, and the selected filter remains visibly active.
- [ ] Preserve the existing API response shape and the unfiltered All-books behavior.

## Open Questions

- None.

## Supporting Details

- `client/src/components/Books.vue` stores the selected filter in `selectedFilter` and uses it for `aria-pressed` state; each CRUD method currently refreshes with `getBooks()` and therefore defaults to All.
- `client/src/api/books.js` accepts a filter argument and converts Read and Unread to query parameters. The Flask API already supports those parameters and returns the existing JSON shape.
- `client/tests/Books.spec.js` contains the relevant component test suite. The repository has no book-discovery specification or established `tasks/` structure.

## Execution plan

Status: Draft

Keep the fix in the Books component: its `selectedFilter` state already owns the active selection, and the API client already translates that selection into the supported request parameters. Route the post-mutation collection refreshes through a shared component method that calls `getBooks(this.selectedFilter)` and assigns the returned `data.books`. Use the same refresh path after selecting a filter so loading behavior stays consistent. Do not change the Flask endpoint, API response shape, or the API client's default of All.

Extend the Books component tests to cover add, update, and delete while Read or Unread is selected. Verify that the refresh requests the selected filter, displays the corresponding returned collection, and keeps the selected control visibly active. Also verify that the default All selection continues to request unfiltered results. Run the client Vitest suite.

### Implementation decisions and open questions

- Keep filter state and refresh ownership in `Books.vue`; no API or server changes are needed.
- Share the collection-refresh method across filter selection and CRUD operations to avoid divergent refresh behavior.
- No unresolved requirement questions or material design decisions.

### Documentation

- No documentation update is planned: this is a correction to existing Books page behavior, and the repository has no maintained user guide for this interaction.

### Task checklist

- [ ] Add a shared refresh method that requests the currently selected filter.
- [ ] Use the shared refresh method after filter selection and each CRUD operation.
- [ ] Add component coverage for filtered CRUD refreshes, visible selection, and default All behavior.
- [ ] Run the client Vitest suite.

### Requirement verification

- [ ] Selected filter survives add, edit, and delete refreshes and remains visibly active: component tests exercise the Books component with mocked API calls, asserting selected-filter requests, resulting displayed books, and the active control after each CRUD operation.
- [ ] API response shape and unfiltered All behavior are preserved: retain the existing `{ data: { books } }` client response contract and verify the default All refresh invokes `getBooks("all")` or the equivalent unfiltered request.

### Additional implementation verification

- [ ] Run `npm test` from `client/` and confirm Vitest collects and exits successfully.