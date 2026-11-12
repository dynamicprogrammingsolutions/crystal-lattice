# Books Collection Discovery

Plan a URL-shareable discovery experience for the Books page while preserving the existing CRUD behavior and unfiltered API contract.

## Requirements checklist

- [ ] Users can filter books by read status, search by title or author, and navigate bounded result pages.
- [ ] The URL can share and restore discovery state, with the table, active controls, empty state, and browser navigation reflecting that state consistently.
- [ ] CRUD refreshes stay within the selected discovery view, existing CRUD behavior is preserved, and an unfiltered `GET /books` remains compatible.

## Questions and decisions

- **Read/search behavior:** Should status choices be All/Read/Unread, and should search be a case-insensitive substring match against either title or author? Recommendation: yes to both.
- **API and paging contract:** Which query keys, fixed page size, page numbering, paginated response metadata, and invalid/out-of-range page behavior should the API use? Recommendation: `status`, `q`, and 1-based `page`, with a fixed page size and page normalization; only discovery requests change the response shape, while a request with no query parameters retains the existing response.
- **URL history:** Should typing in search replace the current history entry while explicit filter/page changes add entries, or should a different interaction model apply? Recommendation: avoid adding a history entry for every keystroke and make committed discovery changes navigable with Back/Forward.
- **CRUD at page boundaries:** If a mutation reduces the result set so the current page is no longer valid, should the view clamp to the last valid page or return to the first page? Recommendation: clamp while preserving the active filters and search; show the normal empty state when there are no matches.

## Supporting details

- `client/src/components/Books.vue` currently loads the full list and refetches it after add, update, and delete.
- `client/src/api/books.js` already accepts optional parameters for `getBooks`.
- `server/app.py` currently returns `status` and `books` from `GET /books` without interpreting query parameters. `server/query.py` currently returns the supplied collection unchanged.
- `client/tests/Books.spec.js` only verifies the empty state, and `client/tests/books.integration.js` has no production transport integration coverage.
- The root `README.md` is the only current user-facing product documentation; there is no `docs/index.md` or existing task/specification structure.

## Subtasks

- [ ] `tasks/20261105-books-discovery/010-api-discovery.md` — owns server-side discovery selection and unfiltered API compatibility.
- [ ] `tasks/20261105-books-discovery/020-url-driven-books-page.md` — owns the URL-driven page, CRUD refresh behavior, full-path integration evidence, and user documentation; depends on the API contract and behavior from 010.

Requirement ownership:
- Requirement 1: 010 owns server selection; 020 owns the user controls and displayed pages.
- Requirement 2: 020.
- Requirement 3: 010 owns unfiltered API compatibility; 020 owns CRUD refresh and the complete UI-to-API check.

## Implementation plan

Status: Draft

### Design

The Flask list route and `server/query.py` will own server-side status filtering, title/author search, and bounded page selection. Requests without discovery parameters must retain the existing unfiltered response contract. The discovery request parameters and paginated response shape are public API decisions and remain open until the questions above are answered.

The Books page will use Vue Router query state as the shareable source of truth. It will render controls from that state, fetch the matching results through the existing parameter-capable API wrapper, and react to route changes so direct URL loads and browser Back/Forward restore the same view. CRUD methods will refetch through the same discovery state and apply the approved page-boundary behavior.

The server work is first because the client needs a stable discovery contract. The page work then connects route state, controls, results, and mutations. The page work owns the decisive production-path check: run the real Vue component and router against the real Axios transport and a real Flask process, without mocking the API boundary. Its invocation will be `cd client && npm test -- tests/books.integration.js`; the integration test must manage or document startup and teardown of the Flask process. Existing test setup may need a minimal browser-history-capable environment for the router test.

### Risks and recovery

The main compatibility risk is changing the existing no-parameter list response or CRUD refresh semantics. Keep the legacy response path explicit and cover it with API regression coverage. If discovery behavior causes regressions, the server query handling and client route-driven fetch can be reverted independently while preserving the existing CRUD endpoints and unfiltered list path.

The current client has no real transport integration coverage and its package manifest does not show a browser test environment. Treat this as a verification gap to address within the page work; do not substitute mocked transport coverage for the decisive end-to-end path.

### Order logic

Resolve the API and URL behavior questions before implementation because they affect both public request/response contracts and visible navigation. Complete and test 010 before 020 consumes its response. The server work is an independently reviewable milestone, but the feature is not complete until 020 proves the joined UI-to-Flask path and documents the supported behavior.

### Implementation decisions and open questions

No material contract or edge behavior is approved yet. Resolve the questions under `## Questions and decisions` before changing this plan to Approved or beginning implementation. Keep local implementation details reversible and within the stated component ownership.

### Documentation

Update the root `README.md` with the implemented discovery controls, URL restoration behavior, and pagination behavior. Do not add a specification or documentation structure solely to host this feature.

### Task checklist

- [ ] Resolve the open discovery, URL-history, and page-boundary decisions with the user.
- [ ] Complete `tasks/20261105-books-discovery/010-api-discovery.md`.
- [ ] Complete `tasks/20261105-books-discovery/020-url-driven-books-page.md`.

### Requirement verification

- Requirement 1: API tests exercise read-status filtering, search across title and author, combined criteria, and bounded page selection; the production-path Books integration check proves the controls request and render those results. These checks do not cover unspecified matching or invalid-input behavior until those decisions are approved.
- Requirement 2: the production-path integration check restores a query URL, changes controls/pages, and traverses router Back/Forward while asserting URL, controls, table, and empty state. Component-only tests are supporting evidence and do not replace this check.
- Requirement 3: API regression coverage verifies the no-parameter response contract; the production-path integration check mutates data through existing CRUD operations and verifies refresh remains in the selected view. No unrelated CRUD redesign is included.

### Additional implementation verification

Run the focused server API tests and client component tests alongside the named integration check. These routine checks supplement, but do not replace, the evidence above.