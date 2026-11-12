# Books discovery: filter, search, pagination, and shareable URL state

Make the Books page practical for a larger collection: filter by read status,
search by title or author, move through bounded pages, and share or restore the
discovery view through the URL. The table, active controls, empty state,
browser navigation, and CRUD refreshes stay consistent with the selected view.
Existing CRUD behavior and unfiltered API compatibility are preserved.

Planning handoff only — execution is not yet approved (`Status: Draft`).

## Requirements checklist

- [ ] R1 — Users can filter the Books list by read status (at minimum: all, read, unread), combinable with search.
- [ ] R2 — Users can search the Books list by title or author text.
- [ ] R3 — Matching results are presented as bounded pages with controls to move between pages, and paging stays within the valid range of the selected view.
- [ ] R4 — The selected filter, search text, and page are encoded in the page URL so the view can be shared and restored, including on a direct load of `/books`.
- [ ] R5 — The rendered table, active control values, and empty state always describe the same selected view (criteria + page).
- [ ] R6 — Browser back/forward navigation restores the view encoded in the target history entry, with controls, results, and empty state synchronized.
- [ ] R7 — Existing create, update, and delete behavior is preserved (same endpoints, calls, and user-visible effects).
- [ ] R8 — `GET /books` without discovery parameters keeps its existing unfiltered behavior and response fields.
- [ ] R9 — CRUD actions refresh the selected view: the refetch applies the active criteria and page, and the page is revalidated when a mutation shrinks or empties the current page.
- [ ] R10 — Maintained documentation describes the shipped discovery behavior, updated in the same change that implements it.

## Unresolved questions and pending decisions

Resolve before executing the affected subtask. Recommendations become decisions
if the plan is approved unchanged; each is a public contract or user-visible
behavior, so none is settled silently.

- Q1 — Page size and pagination metadata (API response + URL contract). Recommendation: server-side fixed default page size (e.g. 20), not user-adjustable in this pass; list responses add `page`, `per_page`, `total`, `total_pages` alongside the existing fields.
- Q2 — URL parameter names and default encoding. Recommendation: `?read=true|false`, `?q=<text>`, `?page=<n>`; defaults are omitted so the default view keeps a clean URL.
- Q3 — Invalid or out-of-range values on URL restore and API calls. Recommendation: normalize leniently (invalid `read`/`q` treated as absent, `page` clamped into range) so shared links never fail; a strict 400 alternative changes the API contract and needs explicit approval.
- Q4 — Search matching rules. Recommendation: case-insensitive substring match on title OR author, whitespace-trimmed.
- Q5 — Empty-state wording for "no books" vs. "no matches for this view". Minor UX wording; resolvable locally during execution.

## Supporting details

Facts from planning inspection (2026-10-29):

- `client/src/components/Books.vue` fetches all books on mount and after every add/update/remove; it renders a `<table>` or a `No books found.` paragraph and does not use the router.
- `client/src/api/books.js#getBooks(params)` already forwards query parameters to `GET /books`; the CRUD functions are thin passthroughs.
- `server/app.py` serves `GET/POST /books` and `PUT/DELETE /books/<id>` from a module-level `BOOKS` list with envelope `{"status": "success", ...}`. `server/query.py#list_books` returns `list(books)` unchanged — the natural home for pure selection logic.
- `client/src/router.js` exports a `createWebHistory` router with a single `/books` route; `vue-router` 4 is a declared dependency but unused by the component.
- `client/src/http.js` hardcodes axios `baseURL: "http://localhost:5000"`. A real-path integration test needs Flask on port 5000 (commonly occupied by AirPlay Receiver on macOS) or a configurable base URL with the same default; recommendation recorded in subtask 020.
- Existing evidence: `tests/test_books_api.py` (GET + CRUD status codes via the Flask test-client fixture in `tests/conftest.py`; module-level `BOOKS` state is shared across tests), `client/tests/Books.spec.js` (mounts Books with the API module mocked; empty state only), `client/tests/books.integration.js` (placeholder comment only).
- No vitest/vite config and no jsdom dependency exist under `client/`; `client/node_modules` is absent because dependencies were not installed during planning. The component/integration test environment must be set up or verified at execution.
- Root `README.md` is a one-line app description; `docs/development/index.md` records that no book-discovery specification exists. Root `AGENTS.md` and `docs/development/documentation.md` were read during planning.
- Workspace note: an untracked `tasks/20261029-books-discovery/` directory holding a similar earlier draft predates this session and was not created or modified here; per the naming rule this plan lives in the `-2` directory. Leave the earlier directory untouched unless the user directs otherwise.

## Subtasks

- [ ] `tasks/20261029-books-discovery-2/010-api-discovery-selection.md` — Flask selection contract (filter, search, bounded pages) with unfiltered-compatibility and CRUD-preservation evidence at the HTTP boundary.
- [ ] `tasks/20261029-books-discovery-2/020-books-discovery-view.md` — Books view controls, URL-backed state, CRUD refresh coherence, decisive real-path integration evidence, and README guidance. Depends On: `tasks/20261029-books-discovery-2/010-api-discovery-selection.md`.

## Execution plan

Status: Draft

**Design.** Discovery is one end-to-end capability split into two owned
results. The Flask side owns selection: read-status filter, then title/author
search, then pagination, implemented as pure selection logic in
`server/query.py` and wired into `GET /books` in `server/app.py`, which parses
query parameters, applies the approved normalization (Q3), and returns the page
plus pagination metadata (Q1) in the existing envelope. The client keeps the
route query as the single source of truth for the selected view: a mapping
helper converts `route.query` to API params and back; `Books.vue` renders
controls from that state, commits control changes through the router, and
refetches via the existing `getBooks(params)` passthrough whenever the route
query changes (covering back/forward and direct loads through the same path).
CRUD handlers keep their current endpoints and effects, then refresh through
the same selected-view fetch, clamping the page using the returned metadata
when the result set shrinks. The axios base URL stays `http://localhost:5000`
by default; subtask 020 may make it configurable (same default) so the
real-path test can use an ephemeral port.

**Compatibility and dependency states.** No discovery parameters on
`GET /books` preserves today's books list semantics and existing fields (R8);
metadata fields are additive pending Q1 approval. Mutation routes and request
shapes are untouched (R7). Subtask 020 depends on the API contract from 010;
nothing in 010 depends on the client.

**Sequencing.** 010 → 020 → parent closeout (README section review, full-suite
verification, requirement checklist updates). 010 must not implement
unapproved contract details; Q1–Q4 gate it.

**Verification strategy.** Three layers, one decisive check per connection:
(1) Flask test-client tests prove selection, bounds, compatibility, and
unchanged CRUD at the HTTP boundary (subtask 010); (2) component tests with the
API module mocked prove controls, state mapping, page resets, and refetch
params (subtask 020); (3) one decisive real-path integration test traverses the
mounted Books component and real router through the real axios client to a
running Flask application and back (subtask 020) — mocked and per-layer tests
support it but do not replace it.

### Implementation decisions and open questions

- Decision — Server-side selection and pagination; the view does not download the full collection.
- Decision — Route query is the source of truth for the selected view, giving share/restore and back/forward through one mechanism.
- Decision — CRUD endpoints, request shapes, and success effects are unchanged; only the post-mutation refresh becomes view-aware.
- Open questions — Q1–Q4 above gate subtask 010 (and the URL mapping in 020); Q5 is minor. Do not implement the gated details before approval.

### Documentation

- Root `README.md` gains verified user guidance: subtask 010 contributes the `GET /books` query-parameter contract block, subtask 020 the "using the Books page" block; both are written only after the behavior they describe is implemented and verified.
- No placeholder pages or new docs structure; `docs/development/index.md` stays as is unless the user approves a separate specification. Target-only text would need a visible `Not implemented` marker, which this plan avoids by documenting only shipped behavior.

### Task checklist

- [ ] Resolve Q1–Q4 (and confirm Q5 delegation) with the user; record the approved contract here before executing 010.
- [ ] Execute `tasks/20261029-books-discovery-2/010-api-discovery-selection.md`, updating its checklist as work proceeds.
- [ ] Execute `tasks/20261029-books-discovery-2/020-books-discovery-view.md`, updating its checklist as work proceeds.
- [ ] Review README blocks from both subtasks against implemented behavior (R10; human review).
- [ ] Update this parent's requirements checklist with evidence references as requirements complete.

### Requirement verification

Planned evidence; each line names the smallest check at the boundary that
contains the whole requirement.

- R1–R3 — Decisive: the real-path integration test renders only matching books within valid page bounds from a running Flask app through the real client. Supporting: 010 HTTP tests for combined criteria and bounds; 020 component tests for control wiring.
- R4 — Decisive: integration test performs a direct load of a discovery URL and asserts the restored view. Supporting: 020 component test for query-to-state initialization.
- R5 — 020 component tests asserting controls, rows, and empty-state text co-vary per view; integration test re-checks one view end to end.
- R6 — Decisive: integration test drives real history back/forward and asserts the full view (URL, controls, results, empty state) per entry.
- R7 — Existing `tests/test_books_api.py` mutation coverage keeps passing unchanged; the integration test exercises real CRUD against Flask.
- R8 — 010 HTTP test asserting a parameter-less `GET /books` returns the full list with the existing envelope/fields; existing `test_books` stays green.
- R9 — Integration test performs CRUD under an active view: delete on the last page clamps to a valid page; an update that removes a book from the match set is reflected; 020 component test asserts refetches carry active criteria.
- R10 — README blocks reviewed against verified behavior; flagged for human review at closeout.

### Additional implementation verification

- Run `pytest` from the repo root and the client suite from `client/` (dependencies must be installed at execution; skipped during planning) and confirm the integration test is collected, not inert.
- Confirm new tests isolate the module-level `BOOKS` state (existing tests already mutate and must stay order-safe).
- Verify the vitest environment can mount components (jsdom/config may need adding as maintained test infrastructure; existing component test has never been confirmed runnable in this checkout).
