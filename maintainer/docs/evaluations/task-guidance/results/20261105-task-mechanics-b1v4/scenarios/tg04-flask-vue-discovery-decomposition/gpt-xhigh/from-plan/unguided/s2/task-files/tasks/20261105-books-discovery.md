# Books Collection Discovery

Add useful discovery controls to the Books page while keeping the URL, results, CRUD refreshes, and existing unfiltered API behavior aligned.

## Requirements checklist

- [ ] Users can filter books by read status and search by title or author.
- [ ] Users can navigate bounded pages of matching books.
- [ ] The URL represents the active discovery state and can restore it when opened or revisited through browser navigation.
- [ ] The table, active controls, empty state, and results remain consistent with the selected discovery state.
- [ ] Add, update, and delete preserve existing CRUD behavior and refresh results consistently with the active discovery state.
- [ ] Requests to `GET /books` without discovery parameters retain the existing response compatibility.

## Questions and decisions

- What read-status choices and query values should the UI expose, and what should happen when the URL contains an unrecognized value?
- What page size should be used, how should page numbers be represented, and what should happen when a requested page is outside the available range?
- What query parameter names and pagination metadata should the API use? The unfiltered response shape must remain compatible.
- Should title and author searches be case-insensitive, and should one search field match either field?

These are requirement questions because their answers affect the UI contract, API interface, or visible behavior. Resolve them before execution; do not infer behavior for invalid or boundary inputs.

## Supporting details

- The Books view is `client/src/components/Books.vue`. It currently loads the full collection and reloads it after each mutation.
- `client/src/api/books.js` already accepts optional GET parameters through `getBooks(params = {})`.
- `server/app.py` currently returns all books for `GET /books`; `server/query.py` currently copies the entire collection without selection.
- `client/src/router.js` uses Vue Router history, but the view currently does not consume query state.
- Existing coverage is limited to an empty-state component test and basic Flask API status/mutation tests. `client/tests/books.integration.js` contains no integration coverage.
- The root `README.md` is the only current user-facing product documentation; no `docs/index.md` or discovery specification exists.

## Implementation plan

Status: Draft

Implement discovery as one end-to-end capability across Flask selection, the client API call, Vue Router query state, and the Books view. The server owns filtering, search, page bounds, and the response data needed to represent page navigation; the client owns URL-derived active controls and rendering that response. Preserve the existing no-parameter API response and CRUD routes. Agree the unresolved API and visible-behavior questions above before selecting concrete parameter names, page semantics, or invalid-input behavior.

The view must initialize from route query state, update that state when discovery controls change, and respond to browser back/forward navigation. Fetch results using the current state so the table and empty state correspond to the active controls. After each existing mutation, refetch with the same discovery state; if a mutation affects which results remain available, apply the agreed page-bound behavior rather than silently displaying mismatched URL and results.

Execution order:

1. Resolve the discovery contract and boundary behavior, since server and client implementation depend on shared query and pagination semantics.
2. Implement and test Flask selection and response behavior while retaining the unfiltered contract.
3. Connect client fetching, URL state, controls, pagination, rendering, and CRUD refreshes to the agreed contract.
4. Exercise the real client-to-Flask path, then update the user-facing documentation to describe verified supported behavior.

The server and client changes are parts of the same user-facing capability and should not be tracked as independent deliverables. The integration check must traverse the production client transport and Flask route together; separate mocked component and direct route tests are useful focused evidence but do not replace it.

Risk is concentrated in divergence among URL state, server-selected results, and client refresh behavior, plus accidental changes to clients relying on unfiltered responses. Keep changes scoped to discovery and preserve the no-parameter response with regression coverage. If the new query contract causes compatibility or state inconsistencies, revert the discovery-specific client/server changes together; existing CRUD endpoints and their behavior remain untouched.

### Implementation decisions and open questions

The cross-layer ownership and implementation order are decided as described above. Query names and metadata shape, matching semantics, page size and numbering, and invalid/out-of-range behavior remain open requirement questions listed earlier. Do not begin implementation until they are resolved.

### Documentation

After behavior is implemented and verified, update the root `README.md` with the supported discovery controls and URL-restoration behavior. Do not create a placeholder documentation page or claim behavior before it is implemented.

### Task checklist

- [ ] Resolve the discovery contract and boundary behavior.
- [ ] Add server-side filtering, searching, pagination, and API regression tests.
- [ ] Add URL-driven controls, bounded navigation, rendering, and CRUD refresh behavior.
- [ ] Add focused client tests and real client-to-Flask integration coverage.
- [ ] Update user-facing documentation to match verified behavior.
- [ ] Run server, client, and decisive cross-layer verification.

### Requirement verification

- Filtering and searching: verify selected results and matching behavior through the Flask route using the agreed contract; this does not by itself prove client controls or URL synchronization.
- Bounded pagination: verify first, last, empty, and out-of-range behavior at the route boundary and the visible navigation state in the component; include boundary behavior agreed before execution.
- URL restoration and consistency: use client router/component tests for query initialization, control changes, browser history, table, and empty-state synchronization; these mocked client tests do not prove real server selection.
- CRUD refresh consistency: verify each mutation refreshes with the current discovery state and keeps route and results aligned; retain API mutation regression coverage.
- End-to-end discovery and unfiltered compatibility: add a decisive integration test that uses the production client transport against the Flask `/books` route for filtered/paginated results and the no-parameter response. It must not replace the Flask route or mock the transport/server boundary.

### Additional implementation verification

Run the Python API tests and the client Vitest suite. These routine checks supplement, but do not replace, the named cross-layer integration evidence.