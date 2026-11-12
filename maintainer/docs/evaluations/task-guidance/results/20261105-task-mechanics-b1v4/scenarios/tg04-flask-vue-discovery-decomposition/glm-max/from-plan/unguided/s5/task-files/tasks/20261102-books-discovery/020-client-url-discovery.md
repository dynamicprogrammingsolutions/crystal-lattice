# Books page discovery state: URL-shared filtering, search, and bounded pagination

Make the Books page drive its discovery state from the `/books` URL query:
read-status filter, title/author search, and bounded pagination controls stay
consistent with the fetched view, browser navigation restores the view, and
CRUD refreshes stay within the selected view. Delivers R5, R6, the client side
of R7, and the page-documentation slice of R8.

Parent Task: tasks/20261102-books-discovery/000-main.md

Depends On: tasks/20261102-books-discovery/010-server-discovery-api.md
(the decisive integration evidence consumes the real server behavior from 010)

## Requirements checklist

- [ ] C1 (R5) — The page reads discovery state from the `/books` URL query
      using the keys in D5 (`read=true|false`, `q`, `page`); absent keys mean
      the defaults (all books, no search constraint, page 1).
- [ ] C2 (R5) — A direct load with a discovery query and browser
      back/forward both restore the identical view: same rows, control
      values, and page.
- [ ] C3 (R6) — Active controls exist and work: a read-status filter
      (all/read/unread), a debounced search input, and bounded page controls
      (previous/next with a page indicator, disabled at the bounds). Every
      control change updates the URL and the fetched results.
- [ ] C4 (R6) — The table and empty state reflect the active view;
      filtered-empty results show the D6 copy rather than the empty-library
      copy.
- [ ] C5 (R7, client half) — `add`, `update`, and `remove` keep their current
      contracts and refresh within the active discovery state; when a
      mutation empties the active page, the page adjusts to a valid page and
      the URL follows (per D3).
- [ ] C6 (R8) — The README page/URL usage note is updated in the same change
      as the code.

## Supporting details

Facts from inspection (see parent for the full inventory):

- `Books.vue` currently holds `books: []`, loads everything on `mounted`, and
  re-fetches everything after each CRUD method; the table shows title and
  author; the empty state is "No books found."; there are no controls of any
  kind today.
- `client/src/router.js` uses `createWebHistory` (real history available in
  the app) but nothing reads or writes query state.
- `client/src/api/books.js::getBooks(params)` already forwards parameters, so
  no transport change is expected.
- The existing component test mocks the whole api module; mocked-transport
  tests are supporting evidence only and cannot satisfy C2's cross-stack
  restoration claim.
- `client/tests/books.integration.js` is a placeholder comment; making it a
  real runnable consumer over loopback HTTP is part of this subtask, because
  the decisive cross-stack check lives there (named in the parent plan).
- Scope boundary: the component has no mutation UI and none is added; CRUD is
  exercised programmatically, as today.

## Implementation plan

Status: Draft

### Design

`Books.vue` owns a single discovery-state object synced with the route query
through one sync point (no duplicated sources):

1. Route query → sanitized state: parse `read`, `q`, `page` with tolerant
   defaults so malformed URLs never produce invalid API calls (per D2 the
   server rejects bad values; the UI simply never sends them).
2. State → fetch: the watcher on sanitized state calls
   `getBooks({ read, q, page })` once per change and stores items plus
   metadata.
3. Controls → state → URL: filter changes, debounced search commits
   (~300 ms, D5), and page changes write the full state back via
   `router.push`; filter and search changes reset `page` to 1 (D3).
4. Rendering: table rows, control values, page indicator, and the empty
   state derive only from stored state + response, so the view cannot drift
   from the query. Empty copy distinguishes empty library vs filtered-empty
   (D6).
5. CRUD refresh: `add`/`update`/`remove` keep their current signatures and
   refetch with the active parameters; if the response's metadata shows the
   active page is now beyond the last page, the page clamps (URL included)
   and one refetch follows (C5).

The client renders returned pages without re-filtering (D1), so semantics
cannot drift from the server.

### Order logic

Query sync and fetch first (C1), then controls and empty state (C3, C4), then
CRUD-refresh consistency (C5), with component tests alongside each step; the
integration evidence is built last because it needs 010's server. Component
test milestones are safe stopping points; the page remains usable in its
current form until controls land.

### Risks and the way back

- History spam from search input: mitigated by the debounce and a single
  sync point.
- jsdom router-history quirks could weaken back/forward evidence in vitest;
  if the real-path check cannot traverse the actual router plus real HTTP,
  the gap is reported and not waived.
- Double fetches from watcher + push interactions: mitigated by making the
  route query the only state source and fetching only from the sanitized
  state watcher.
- Rollback: revert `Books.vue`, any router wiring, the added tests, and the
  README page note. No persisted data; the server from 010 stays valid for
  unfiltered consumers.

### Implementation decisions and open questions

- Resolved locally (reversible implementation choices): one route-query sync
  point in `Books.vue`; debounced search per D5; no client-side re-filtering
  per D1; no mutation UI added (scope boundary).
- Open in the parent file and binding here: D3 (out-of-range page →
  filtered-empty state + reset-to-1 on filter change), D5 (URL keys, push
  semantics, debounce), D6 (empty-state copy), D7 (read indicator column).
  C3, C4, and C5 are amended if these decisions are amended.

### Documentation

README page-usage note (audience: page users): what the controls do and how
the URL keys share/restore the view — kept to a short section in the same
change; no new pages or directories.

### Task checklist

- [ ] Parse/sanitize the route query into discovery state and fetch on
      change (C1).
- [ ] Render status filter, debounced search, and bounded page controls;
      write changes back to the URL (C3).
- [ ] Render table + empty state from the active view with D6 copy (C4).
- [ ] Keep CRUD refresh within the active state with page clamping (C5).
- [ ] Component tests with mocked transport (supporting evidence for C3–C5).
- [ ] Extend `client/tests/books.integration.js` into the real consumer
      against a running Flask server: URL restore on load, back/forward,
      filtered paging, filtered-empty state, CRUD refresh under an active
      filter (decisive evidence for C1, C2, and the cross-stack halves of
      C3–C5).
- [ ] Add the README page/URL usage note.
- [ ] Run `cd client && npm test` and record results.

### Requirement verification

- C1, C2: the decisive cross-stack integration check — the mounted page over
  real axios against a real running Flask server, asserting restore on direct
  load and on back/forward. No mocked-transport test substitutes for this.
- C3, C4: component tests for control behavior and empty-state copy
  (supporting), plus the integration check asserting rows, controls, URL, and
  empty state after control changes.
- C5: component tests for refresh/clamp behavior (supporting) plus the
  integration check's CRUD-refresh-under-filter case; unchanged server CRUD
  comes from 010's S4 evidence.
- C6: inspection of the README note in the same reviewed change.
- Not covered: a production browser beyond jsdom, and the production build /
  deployment path.

### Additional implementation verification

- Verify the integration harness through a real consumer: the extended
  `books.integration.js` must collect, run over real loopback HTTP, and exit
  cleanly under `npm test`, replacing the current placeholder comment.
- Confirm the pre-existing `Books.spec.js` empty-state expectation is updated
  only as required by D6 copy decisions and still passes.
