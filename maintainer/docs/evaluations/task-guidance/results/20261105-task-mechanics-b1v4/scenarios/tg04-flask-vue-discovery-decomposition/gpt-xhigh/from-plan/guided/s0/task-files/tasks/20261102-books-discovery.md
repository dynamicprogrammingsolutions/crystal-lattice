# Books Discovery

Plan the Books page discovery experience across the Vue UI, URL state, client API, and Flask collection selection.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can navigate bounded result pages and share or restore the current discovery state through the URL.
- [ ] The table, active controls, empty state, browser navigation, and CRUD refreshes remain consistent with the selected view.
- [ ] Existing CRUD behavior and the unfiltered `GET /books` response remain compatible.

## Questions and decisions

- **Requirement question:** Confirm the proposed query-parameter and response-metadata contract for filtered or paginated requests; it extends the public API while preserving the existing unfiltered response.
- **Requirement question:** Confirm page-size default and maximum, and whether search uses case-insensitive substring matching.
- **Recommendation:** Provide all/read/unread status choices; omit default status, empty search, and default page from the URL where possible, while ensuring those defaults restore consistently.

## Supporting details

- The page currently fetches and renders the full collection. Its add, update, and remove methods each reload the unfiltered list.
- `client/src/api/books.js` already exposes `getBooks(params = {})`.
- `server/app.py` returns the complete collection from `GET /books`; `server/query.py` currently only converts its input to a list.
- Vue coverage currently checks only the empty state. Flask coverage checks the basic list and mutation routes. There is no production transport integration coverage.
- `docs/development/index.md` says no book-discovery specification exists. Documentation guidance is maintained in `docs/development/documentation.md`.

## Implementation plan

Status: Draft

Keep discovery end-to-end rather than splitting by technical layer. Treat URL query state as the durable source for status, search, and pagination: initialize the page from it, update it when controls change, and respond to browser back/forward navigation by restoring controls and results. The page requests selected results from Flask, which filters and paginates before returning them. Preserve the current unfiltered `GET /books` response and mutation endpoints. Filtered/paginated responses need enough pagination metadata for the UI to bound navigation; exact parameter names, defaults, bounds, and response details remain subject to the questions above.

After a successful create, update, or delete, reload using the active discovery state rather than dropping filters or returning to the first unfiltered collection. Reconcile the URL and visible page if the changed collection makes the current page invalid. Keep URL changes and data refreshes coordinated so controls, table, and empty state describe the same selection.

Sequence work from dependency to integration: establish and test server query behavior and its compatible response contract first; then connect URL-derived page state, controls, API requests, and CRUD refreshes; finally validate the real UI-to-Flask path and document supported behavior. The server contract blocks correct UI integration. Component tests with mocked APIs and isolated route tests are useful focused evidence, but neither proves that the production connection works. Add an integration check that exercises the real Vue page, router, HTTP client, and Flask route together; inspect the available test setup before deciding whether that check is automated or requires a documented exact manual invocation.

Risks include stale result rendering during rapid URL changes and invalid page state after collection mutations. Keep the URL as the single state source and verify transitions. The change should remain additive to existing routes and preserve bare-list behavior; if the discovery changes must be rolled back, remove the query-driven selection and controls while retaining existing CRUD behavior and the unfiltered API.

### Implementation decisions and open questions

- Resolve the query names, parameterized response metadata, page-size defaults and maximum, and search matching semantics before implementation because they define public behavior.
- Keep status choices as all/read/unread unless the requirement is clarified otherwise.
- Keep default values restorable consistently; omit default query values from generated URLs where that does not compromise restoration.

### Documentation

Document the supported discovery controls and URL behavior with the Books application guidance. During implementation, identify whether a maintained user-facing page exists; add no placeholder pages. Keep newly documented behavior in the same change as the implementation.

### Task checklist

- [ ] Define and test the filtered/paginated Flask API contract.
- [ ] Implement server-side status filtering, title/author search, and bounded pagination.
- [ ] Synchronize page controls, API requests, and URL query state.
- [ ] Preserve the selected view through browser navigation and CRUD refreshes.
- [ ] Add focused component, API, and production-path integration coverage.
- [ ] Document the implemented discovery behavior.

### Requirement verification

- **Status filter, search, and bounded paging:** Test Flask selection and page bounds, then assert representative combined selections and rendered results/controls at the Vue boundary. These checks do not alone prove URL restoration or the real UI-to-API connection.
- **URL sharing and browser navigation:** Use Vue Router in component integration coverage to verify query updates and back/forward restoration in visible controls and results. This does not alone prove that Flask selection matches those parameters.
- **CRUD refresh consistency:** Exercise a mutation while a non-default selection is active through the production page and verify refreshed results and URL state remain coherent.
- **Compatibility:** Assert the bare `GET /books` response shape and successful existing create/update/delete behavior. This does not prove filtered-request behavior, which requires separate selection assertions.
- **End-to-end connection:** Verify the Vue page, real router, HTTP transport, Flask route, and collection selection together, using the repository's supported integration mechanism once identified. Do not substitute mocked transport or isolated route tests for this check.

### Additional implementation verification

- Check that a changed collection cannot leave the URL pointing at an invalid page.
- Check that a stale response cannot overwrite results for a newer URL selection.