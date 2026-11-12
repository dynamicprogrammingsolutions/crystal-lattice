# Books view: discovery controls, URL state, and CRUD refresh

Add filter, search, and page controls to the Books view, drive the view from
the route query so URLs are shareable and restorable, and keep mutations
refreshing within the selected view.

Parent Task: tasks/20261029-books-discovery/000-main.md

Depends On: tasks/20261029-books-discovery/010-discovery-specification.md
Depends On: tasks/20261029-books-discovery/020-api-discovery-selection.md

## Requirements checklist

- [ ] R3.1 — The Books page offers read-status and search controls that reflect and change the active view; the table always shows the selected view's results.
- [ ] R3.2 — Page navigation is bounded to the valid range for the current result set, shows the current position, and cannot leave the range.
- [ ] R3.3 — Loading `/books` with discovery query parameters restores exactly that view (status, search, page) in controls and results.
- [ ] R3.4 — Browser back/forward navigation restores prior views in controls, table, and results.
- [ ] R3.5 — The empty state is consistent with the selected view (no-match vs no-books copy per the specification).
- [ ] R3.6 — Create, update, and delete refresh using the active discovery parameters; a page emptied by a mutation clamps to a valid page; POST/PUT/DELETE call semantics are unchanged.
- [ ] R3.7 — User-initiated view changes push history entries; normalization updates replace rather than push (D5).

## Supporting details

- `client/src/components/Books.vue` currently holds only `books: []`, loads the
  full collection on mount, and re-fetches the full list after each mutation;
  empty state is the literal `No books found.`
- `client/src/api/books.js#getBooks(params)` already forwards query parameters —
  no transport change needed.
- `client/src/router.js` exposes the router (`createWebHistory`, route
  `/books` → Books); the component can use `useRoute`/`useRouter`.
- `client/tests/Books.spec.js` mocks `../src/api/books` and mounts without a
  router; the existing empty-state test must be updated to install a router
  once the component reads the route.
- Component tests with a mocked transport are supporting evidence only — the
  decisive production-path check for R3.x belongs to
  tasks/20261029-books-discovery/040-integration-and-documentation.md.
- Filter/search changes reset the page to 1 (spec); search-input debounce
  length is a local, reversible choice.

## Execution plan

Status: Draft

### Approach

Make the route query the single source of truth. `Books.vue` derives a
normalized view `{read, q, page}` from `route.query` (defaults: all statuses,
empty search, page 1; invalid or out-of-range values normalized to the nearest
valid view per the specification — page clamped by the response `total`).
A watcher on the normalized view triggers `getBooks({read, q, page})`.

Controls update state by navigating: status selection, search submit/debounce,
and page changes call `router.push({ query })` (R3.7 push); normalization that
does not originate from the user (e.g. clamping an out-of-range restored URL)
uses `replace`. Because the view derives from the route, back/forward (R3.4)
and direct loads (R3.3) require no separate code path.

Search input keeps a local ref for typing, debounced before pushing the route.
Filter/search changes push `page: 1` (reset per spec). Mutation handlers pass
the current parameters to `getBooks`; if the response `total` implies the
current page is now beyond the last page, replace the query with the clamped
page (which re-fetches). Table, controls, and empty state render from the same
view state, keeping them consistent by construction.

Component tests extend `client/tests/Books.spec.js`, mounting with a router
(`createMemoryHistory`) and the existing api mock: restore from query, control
changes push expected queries, page reset on filter/search change, back/forward
via `router.back()` updates the rendered view, empty and no-match states,
delete of the last item on the last page clamps, and mutation refreshes carry
discovery parameters.

### Implementation decisions and open questions

- Single-source-of-truth on the route (vs mirrored component state) is the core
  decision; it makes R3.3/R3.4 fall out of one path. Reversible if execution
  reveals a blocker, but changing it is material to R3.4 evidence.
- Debounce length and control markup are local choices.
- Empty-state copy for no-match vs no-books follows the specification.

### Documentation

- Keep `docs/development/book-discovery.md` synchronized with executed client
  behavior; leave the "Not implemented" marker until 040.

### Task checklist

- [ ] Derive the view from `route.query`; fetch on view change.
- [ ] Add status, search, and page controls that navigate with push/replace semantics.
- [ ] Refresh mutations with active parameters and clamp emptied pages.
- [ ] Update `client/tests/Books.spec.js` for router mounting and add the component cases above.
- [ ] Run `npm test` in `client/` and confirm all tests collect and pass.

### Requirement verification

- R3.1–R3.7: component tests with a memory-history router and mocked transport
  — supporting evidence at the component boundary (state derivation, control
  navigation, clamping, states). Decisive traversal evidence for the parent
  requirements is owned by 040.

### Additional implementation verification

- Existing empty-state test updated rather than deleted, preserving its intent
  under the new router-mounted setup.
