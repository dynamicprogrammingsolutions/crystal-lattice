# Notes list pagination (`limit`/`offset` + total-count header)

Add optional `limit`/`offset` pagination to `GET /notes/` so clients can request a
bounded ascending-ID slice and receive the total note count in a response header.
Requests without pagination must keep the current full-list array behavior, invalid
values must fail through normal FastAPI validation, and the other CRUD routes must
not change. Planning handoff only — execution is not yet approved.

## Requirements checklist

- [ ] `GET /notes/` accepts optional integer query parameters `limit` and `offset`.
      Invalid values (non-integers, negatives) produce standard FastAPI validation
      errors (422) with no custom error handling.
- [ ] When `limit` and/or `offset` is provided, the response body is a JSON array of
      notes ordered by ascending `id`, skipping `offset` rows and bounded to `limit`
      rows.
- [ ] When pagination parameters are provided, the response includes a header
      carrying the total note count in the collection (header name pending approval —
      see Open questions).
- [ ] A request without `limit` and `offset` keeps the current behavior exactly:
      full JSON array of all notes, no ordering change, and no new header.
- [ ] The other notes routes (`GET /notes/{id}/`, `POST /notes/`,
      `PUT /notes/{id}/`, `DELETE /notes/{id}/`) keep their current contracts and
      behavior unchanged.

## Open questions

- Total-count response header name (requirement question — public, client-visible
  contract). Recommendation and tradeoffs are in the execution plan; approval is
  needed before execution because the plan is `Draft`.

## Supporting facts

- Route: `read_all_notes()` in `src/app/api/notes.py:8-9` returns
  `await crud.get_all()`; it declares no query parameters today.
- Storage access: `crud.get_all()` in `src/app/api/crud.py:3-4` runs
  `notes.select()` with no `ORDER BY`, so row order is whatever SQLite returns.
- Database: SQLite via `databases` + SQLAlchemy Core (`src/app/db.py`). The `notes`
  table has an autoincrement integer primary key `id`, so ascending `id` equals
  creation order.
- Wiring: the router is mounted with prefix `/notes` (`src/app/main.py:15`);
  database connect/disconnect happens in the lifespan handler.
- Test harness: `src/tests/conftest.py` exposes a `test_app` fixture built on
  `fastapi.testclient.TestClient(app)`. The lifespan runs, so requests cross HTTP
  validation → route → crud → real SQLite. Existing tests
  (`src/tests/test_notes.py`) cover only the unpaginated 200 list response and a
  POST 201.
- Persistence caveat: the harness uses the real file `./notes.db` with no teardown,
  so rows persist across tests and runs (the existing POST test already inserts a
  row). Total-count assertions must be baseline-relative — read the full list first,
  seed via POST, then compare — not absolute.
- Documentation: `README.md` currently states the collection route returns every
  note as a JSON array; that claim must be updated in the same change as the code.
  `docs/development/index.md` records that no notes-query specification exists, and
  none is required for this change under the smallest-structure rule.
- Scope boundary: this fixture variant has no client package or CLI; the only
  affected public boundary is the HTTP API.

## Execution plan

Status: Draft

### Design

Two layers change; nothing else does.

- `src/app/api/crud.py` gains two read helpers; `get_all()` stays untouched so the
  no-parameter path executes today's exact query:
  - `count_notes()` — count over the `notes` table (e.g. `select(func.count())`
    via SQLAlchemy Core).
  - `get_page(limit, offset)` — `notes.select().order_by(notes.c.id)` with
    `.offset(offset)` and `.limit(limit)` applied only for the values that are not
    `None` (offset-only requests must not get a limit clause, and vice versa).
- `src/app/api/notes.py` `read_all_notes()` declares
  `limit: int | None = Query(default=None, ge=0)`,
  `offset: int | None = Query(default=None, ge=0)`, and a `Response` parameter.
  When both are `None` it returns `await crud.get_all()` unchanged. Otherwise it
  fetches `total = await crud.count_notes()`, sets the total-count header to
  `str(total)`, and returns `await crud.get_page(limit, offset)`. The body stays a
  JSON array in both branches; `limit=0` is a valid empty slice. The header is also
  declared in the route's OpenAPI `responses` metadata so the generated public
  contract matches the implemented behavior.

`src/app/api/models.py` and `src/app/db.py` are unchanged; the four other handlers
are untouched. No new dependencies: `Query`, `Response`, and SQLAlchemy count/query
chaining are already available. Persisted data and the dependency set are
unchanged; the pagination path is purely additive on top of a preserved
unpaginated path.

Verification strategy: extend `src/tests/test_notes.py` with API tests through the
existing `test_app` fixture. The decisive boundary is HTTP request → FastAPI
validation → route handler → crud → real SQLite → response, which is the real
production path with no mocks supplying the claimed behavior. Because `./notes.db`
persists rows across tests and runs, expected totals are computed from a baseline
full-list read plus seeded rows rather than absolute values.

### Implementation decisions and open questions

Open question (blocks execution):

- Total-count header name. It is public, client-visible contract. Recommendation:
  `X-Total-Count`, the de facto convention for collection totals (GitHub,
  Atlassian). Alternative: un-prefixed `Total-Count`. Pick one at approval time;
  the chosen name flows into the handler, the OpenAPI declaration, the tests, and
  the README.

Decisions recorded from the presented plan and its constraints (reconfirm on
approval):

- The header appears only when at least one pagination parameter is provided;
  unpaginated requests keep current behavior with no new header (approved plan).
- Any single provided parameter (`limit` or `offset`) switches the route to
  paginated semantics: explicit ascending-`id` ordering plus the header. Rationale:
  the requirement pins unpaginated output to today's unordered full list, so
  ordering must not leak into the no-parameter path even though SQLite currently
  happens to return ascending ids.
- Validation uses `Query(ge=0)` on both parameters; `limit=0` is valid and returns
  an empty array with the header. Non-integer or negative values produce the
  standard 422 shape with no custom handling, matching "normal FastAPI validation".

### Documentation

Audience: API consumers. Update the `README.md` paragraph describing the collection
route in the same reviewed change as the code: document the optional `limit` /
`offset` parameters, ascending-`id` ordering on paginated requests, the
total-count header (name once approved), and that omitting the parameters preserves
the full-list array. No new pages or specification: `docs/development/index.md`
notes no notes-query specification exists and none is needed for this change; the
README update plus the OpenAPI header declaration are the smallest truthful
structure.

### Task checklist

- [ ] Add `count_notes()` and `get_page(limit, offset)` helpers to
      `src/app/api/crud.py` (ascending-`id` ordered select with optional
      offset/limit); leave `get_all()` unchanged.
- [ ] Extend `read_all_notes()` in `src/app/api/notes.py` with optional
      `limit`/`offset` Query parameters (`ge=0`), the paginated branch, and the
      total-count header (name per approved decision).
- [ ] Declare the response header in the route's OpenAPI metadata.
- [ ] Add/extend tests in `src/tests/test_notes.py`: slice with ascending ids;
      offset skipping; `limit=0` empty slice; header presence and baseline-relative
      value on paginated requests; header absence plus full array on unpaginated
      requests; 422 for non-integer and negative `limit`/`offset`; regression
      checks for GET-by-id (200/404), POST, PUT, and DELETE.
- [ ] Update the `README.md` collection-route description.
- [ ] Run the focused test suite, report results, and keep this checklist and the
      requirement evidence current during execution.

### Requirement verification

- Optional parameters + bounded ascending-ID slice: API test through `test_app`
  that seeds notes via POST and asserts the paginated GET body (ids ascending,
  `offset` skipped, `limit` bound). Boundary: HTTP → validation → handler → crud →
  real SQLite.
- Total-count header: same paginated GET assertions — header present with the
  baseline-relative total (prior full-list length plus seeded count).
- Unpaginated behavior preserved: existing `test_read_all_notes` plus a new
  assertion that a no-parameter GET returns the full array and carries no
  total-count header.
- Standard validation: API tests asserting 422 responses with FastAPI's default
  error shape for non-integer and negative parameter values.
- Other routes unchanged: API regression assertions for POST 201 with the echo
  shape, GET by id 200/404, PUT returning the updated note, and DELETE returning
  the deleted note; the diff must not touch those handlers.
- README updated: inspection of the maintained file in the same change.

### Additional implementation verification

- Run the entire existing suite, not only the new tests, to confirm no regression
  outside the collection route.
- Confirm the change requires no new dependencies; if tooling suggests otherwise,
  report it rather than expanding scope.
