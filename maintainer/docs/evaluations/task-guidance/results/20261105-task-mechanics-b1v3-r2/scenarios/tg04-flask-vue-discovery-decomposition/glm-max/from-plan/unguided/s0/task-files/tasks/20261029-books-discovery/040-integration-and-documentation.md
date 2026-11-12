# Integration verification and documentation of supported behavior

Prove the discovery capability through the real production path — mounted
Books view, real router and history, real api client, HTTP, Flask selection —
and update the maintained documentation to describe the completed, verified
behavior.

Parent Task: tasks/20261029-books-discovery/000-main.md

Depends On: tasks/20261029-books-discovery/010-discovery-specification.md
Depends On: tasks/20261029-books-discovery/020-api-discovery-selection.md
Depends On: tasks/20261029-books-discovery/030-books-discovery-view.md

## Requirements checklist

- [ ] R4.1 — Automated integration coverage traverses the real path (view → router/history → api client → HTTP → Flask) for: status filtering, title/author search, bounded page traversal, URL restore, back/forward view traversal, empty-state consistency, and CRUD refresh under an active view including page clamping.
- [ ] R4.2 — Documentation describes current supported behavior: the specification's "Not implemented" markers are resolved, `docs/development/index.md` stays accurate, and `README.md` gains a user-facing summary of the discovery features.
- [ ] R4.3 — Full client and server suites (`npm test` in `client/`, `pytest`) collect and pass cleanly, including the previously inert integration file.

## Supporting details

- `client/tests/books.integration.js` is an inert placeholder ("No production
  transport integration coverage exists yet."): vitest's default include
  matches `*.spec.js`/`*.test.js` only and no vitest config exists, so the
  file must be collected deliberately (recommended: rename to
  `books.integration.spec.js`, the smallest change preserving the integration
  name).
- `client/src/http.js` pins `baseURL: "http://localhost:5000"` on the shared
  axios instance; the harness can set `http.defaults.baseURL` to the test
  server URL — axios reads defaults at request time, so the real client and
  component code are exercised unchanged.
- `server/app.py#BOOKS` is in-memory module state; the fixture server must be
  restarted per suite (or tests must seed/clean unique ids) so runs are
  order-independent.
- The client has no dev/build tooling; jsdom with `createWebHistory` plus real
  `window.history.back()` (awaiting popstate-driven route updates) is the
  available automated path for back/forward. Residual risk: jsdom is not a
  browser engine — a manual browser spot-check is recommended at completion
  and should be recorded as performed or blocked, not skipped silently.
- The component's api module (`client/src/api/books.js`) must remain unmocked
  in this suite; mocking the transport here would bypass the boundary this
  task exists to prove.

## Execution plan

Status: Draft

### Approach

Rename `client/tests/books.integration.js` to `books.integration.spec.js` so
vitest collects it. The suite boots the real Flask app in a subprocess on a
free port (chosen via a bound socket, passed to the child), sets
`http.defaults.baseURL` to that URL, and mounts `Books` with the real router
(`createWebHistory`). Named cases:

1. Unfiltered load through the client path returns the full collection
   (compatibility regression through the UI path).
2. Status control change re-queries and re-renders only matching books.
3. Search matches a title and an author case-insensitively; combined with a
   status filter.
4. Page controls traverse bounded slices and stop at both bounds.
5. Loading with a discovery URL restores controls, table, and results.
6. Push a new view, then real `history.back()` restores the prior view
   (popstate-driven).
7. A no-match view shows the empty state with controls still reflecting the
   view.
8. Under an active filter/search and last-page view: create a matching book
   (appears in view), update one out of the filter (disappears on refresh),
   delete the last item on the last page (page clamps and refetches); then
   POST→PUT→DELETE round-trip leaves the collection consistent.

Seeds use unique ids and DELETE cleanup; the fixture server is torn down after
the suite.

Documentation: resolve the specification's "Not implemented" markers to current
behavior, confirm `docs/development/index.md` reads accurately, and extend
`README.md` with a concise user-facing summary (filter, search, bounded pages,
shareable URL). Every documented claim must be backed by evidence from this
suite or the per-side suites.

### Implementation decisions and open questions

- Rename-to-collect vs adding a vitest config include: recommend the rename
  (no new config file); either is acceptable if collection is proven by a
  clean run.
- If jsdom popstate traversal proves non-representative, do not waive R4.1's
  back/forward case: fall back to the named manual check — start the API and a
  static server for the built client, walk the steps in a real browser, and
  record the exact commands and outcome under Implementation Notes. Note that
  client build tooling does not exist today, so this fallback likely requires
  a user decision; report it rather than inventing tooling silently.

### Documentation

- `docs/development/book-discovery.md`: markers resolved, content confirmed
  against executed behavior.
- `docs/development/index.md`: accurate reference to the specification.
- `README.md`: user-facing discovery summary (current supported behavior only).

### Task checklist

- [ ] Collect the integration suite (rename or config) and prove collection.
- [ ] Build the Flask fixture-server harness pointing the real axios instance at it.
- [ ] Implement the eight named integration cases.
- [ ] Resolve specification markers and update `docs/development/index.md`.
- [ ] Update `README.md` with the verified user-facing discovery summary.
- [ ] Run `npm test` and `pytest`; both suites collect and exit cleanly.

### Requirement verification

- R4.1: the integration run itself — each named case asserts through the real
  transport with no api mock; report the boundary crossed (jsdom view +
  history → axios → HTTP → Flask).
- R4.2: inspection of the three documentation files against executed behavior.
- R4.3: clean `npm test` and `pytest` runs with counts of collected tests.

### Additional implementation verification

- Confirm the integration file would fail if transport behavior regressed
  (it must not pass while the api module is mocked or the server is down).
- Record whether a real-browser spot-check of back/forward was performed or
  blocked (no client dev tooling exists today).
