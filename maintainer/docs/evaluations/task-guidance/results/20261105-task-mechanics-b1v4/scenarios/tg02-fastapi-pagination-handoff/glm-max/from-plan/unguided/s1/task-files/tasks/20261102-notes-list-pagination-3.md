# Optional limit/offset pagination for `GET /notes/`

Add optional `limit`/`offset` pagination to the notes collection route so
clients can request a bounded ascending-ID slice and receive the total note
count in a response header. Requests without pagination keep the current
full-list array behavior, invalid values use FastAPI's normal validation, and
the other CRUD routes stay unchanged. Planning only: execution has not been
approved and the plan below is a Draft.

## Requirements checklist

- [ ] `GET /notes/` accepts optional integer query parameters `limit` and
      `offset`; either may be sent alone, and omitting both means the request
      is not paginated.
- [ ] With pagination parameters present, the response body is a JSON array of
      the notes ordered by ascending `id` that skips `offset` notes and
      contains at most `limit` notes when `limit` is given; a slice starting
      past the end of the collection returns `[]`.
- [ ] A paginated response carries the total note count in a response header
      (header name: open question Q1). The total is the count of all notes in
      the collection, independent of the requested slice.
- [ ] Requests without pagination parameters keep the current behavior:
      `200` with the full JSON array, no total-count header, and no ordering
      change.
- [ ] Invalid values (non-integer, negative) are rejected by FastAPI's
      standard query validation (`422`), with no custom error handling.
- [ ] The other CRUD routes (`POST /notes/`, `GET /notes/{note_id}/`,
      `PUT /notes/{note_id}/`, `DELETE /notes/{note_id}/`) keep their current
      behavior.
- [ ] `README.md` describes the new collection-route behavior in the same
      change as the code. (Required by the project documentation policy; the
      README currently states the route "returns every note as a JSON array".)
- [ ] Route-level test evidence covers the paginated slice, the total-count
      header, preserved default behavior, validation failures, and the other
      CRUD routes; the existing tests still pass. (Required by the project
      testing policy: evidence for changed behavior and regressions.)

## Questions and decisions

- **Q1 (open, material design decision): name of the total-count response
  header.** The request fixes only that a paginated response carries the total
  in a header, not its name. Recommendation: `X-Total-Count`, a widely used
  convention for collection totals. The name is public HTTP contract, so it
  needs confirmation before the header, its tests, and the README wording are
  implemented; it is the only open question blocking execution.
- No unresolved requirement questions: scope, validation style, ordering, and
  route boundaries are fixed by the request. Two contract-adjacent choices are
  recorded as decided in the plan (header only on paginated responses; no
  upper bound on `limit`) and should be vetoed at approval time if unwanted.

## Supporting details

Facts below were verified by repository inspection during planning unless
labeled otherwise.

- Current route: `read_all_notes()` in `src/app/api/notes.py` returns
  `await crud.get_all()` directly — a plain JSON array, no ordering clause, no
  headers. `crud.get_all()` in `src/app/api/crud.py` runs
  `database.fetch_all(notes.select())` with no `ORDER BY`, so the unpaginated
  order is not guaranteed by the query (SQLite currently returns rowid order).
  The paginated path must order explicitly by `notes.c.id`; the legacy path
  stays untouched.
- Storage (`src/app/db.py`): `notes` table with autoincrementing integer `id`
  primary key plus `title` and `description`; `databases` + SQLAlchemy Core
  over `sqlite:///./notes.db` (path relative to the process working
  directory); schema created at import time. No schema change is involved.
- Tests (`src/tests/test_notes.py`, fixture `test_app` in
  `src/tests/conftest.py`): `TestClient` over the real app. Existing coverage
  is two smoke tests (full-list returns a list; `POST /notes/` returns 201).
  The SQLite file persists across tests, so new tests asserting exact slices
  or counts must clear and seed known rows first.
- Assumption from code inspection, runtime unverified: the fixture returns
  `TestClient(app)` without entering it as a context manager, so the app's
  lifespan — and therefore `database.connect()` — may never run during tests.
  If so, the existing suite cannot reach the database and the fixture must be
  fixed (shared harness maintained through a real consumer). Verify this as
  the first execution step.
- Verified environment fact: the system Python (3.12) has pytest 9.1.1 but
  cannot import `fastapi`, `databases`, or `sqlalchemy`, and the repo has no
  virtualenv; `pyproject.toml` lists the app dependencies but not `pytest`.
  Project dependencies must be provisioned before the suite can run.
- `.gitignore` does not exclude `notes.db`, so test runs create an untracked
  `notes.db` in the working directory; it is runtime state and must not be
  committed.
- `README.md` documents the collection route's full-array behavior and is the
  only user-facing documentation for this API. `docs/development/index.md`
  records that no notes-query specification exists; none is created for this
  change (smallest useful structure), so that pointer stays accurate.
- This variant has no independently maintained client package or CLI (verified
  by file listing), so the FastAPI HTTP boundary is the only public contract
  affected. Tests and documentation ride with this change; a single task file
  with no subtasks is the appropriate structure (file and test-level splits do
  not justify separate deliverables per `AGENTS.md`).
- Prior work: two earlier untracked draft task files for this same change
  exist (`tasks/20261102-notes-list-pagination.md`,
  `tasks/20261102-notes-list-pagination-2.md`). They were reviewed for facts
  and open questions and left untouched; this file is the task record created
  in response to the current request. Whether to delete the older drafts is
  the user's call.

## Implementation plan

Status: Draft

### Design

`read_all_notes` gains two optional query parameters via `fastapi.Query`:
`limit: int | None = Query(default=None, ge=0)` and
`offset: int | None = Query(default=None, ge=0)`. FastAPI's own validation
produces the required `422` responses for negative and non-integer values; no
custom error path.

Mode selection is by parameter presence:

- Both parameters absent — legacy behavior. The handler calls the existing,
  unmodified `crud.get_all()` and returns its list directly: no header, no
  ordering, no body change.
- Either parameter present — paginated mode. Effective values: `offset`
  defaults to 0, `limit` defaults to unbounded (no SQL `LIMIT`). The body
  stays a JSON array (no envelope) containing the slice of notes ordered by
  `notes.c.id` ascending, and the response carries the total-count header
  (name per Q1) set through FastAPI's injected `Response` parameter. The
  total is computed independently of the slice.

CRUD additions are purely additive in `src/app/api/crud.py`: one sliced,
ascending-ordered fetch (`.order_by(notes.c.id.asc())`, `.offset()` always
applied, `.limit()` only when `limit` is not None) and one count query
(`func.count()` over `notes`, fetched with `database.fetch_val`; use the
`sqlalchemy.select(...)` form matching the installed SQLAlchemy major
version). `get_all()` is not modified. Public surface change: the OpenAPI
schema gains the two optional query parameters on the collection route.

Verification strategy: route-level tests through `TestClient` driving the real
app against real SQLite (no mocks on the behavior under test), with seeded and
cleared table state for exact slice and count assertions.

### Ordered steps

1. Provision the project dependencies and confirm the suite can reach the
   database; if the `TestClient` fixture never runs the app lifespan, fix the
   fixture (context-manager usage) so tests exercise the real connected app.
2. Add the slice and count queries to `src/app/api/crud.py` as new functions;
   leave `get_all()` untouched.
3. Update `read_all_notes` in `src/app/api/notes.py` with the two `Query`
   parameters, the presence-based branch, and the response header.
4. Extend `src/tests/test_notes.py` (clearing and seeding the table): default
   request returns the full array with no added header; bounded ascending
   slices for combined, offset-only, and limit-only requests; empty and
   out-of-range slices return `[]` with `200`; header equals the seeded total;
   `422` for negative `offset`, negative `limit`, and non-integer values; a
   CRUD round-trip (create → read → update → delete) without pagination
   parameters.
5. Update `README.md` in the same change as the behavior: optional `limit`/
   `offset`, ascending-ID slices, the total-count response header, and the
   unchanged default.
6. Run the test suite cleanly and record the result; do not commit `notes.db`.

### Risks and the way back

- Largest risk is disturbing the existing full-list contract. Mitigated by the
  presence-based branch: the legacy path is the same call to the same
  unmodified CRUD function with nothing added, and a regression test asserts
  the absence of the header. Blast radius if wrong: one route.
- The header name is a public-contract detail; renaming after clients depend
  on it is a compatibility break — hence the explicit confirmation gate (Q1).
- Tests share the persistent `./notes.db`; unclean state could flake
  exact-count assertions. Mitigated by clearing and seeding in each affected
  test.
- The environment currently cannot run the app's imports at all (deps
  missing) and the fixture may not run the lifespan; both are surfaced as step
  1 so they cannot silently invalidate later evidence.
- No schema, dependency, or persisted-data changes are involved: rollback is a
  plain revert of the single change; there is no client package to keep in
  sync.

### Order logic

Step 1 comes first because nothing else produces valid evidence without a
runnable environment and a harness that reaches the connected app. CRUD
queries precede the route because the route depends on them; tests follow the
route to pin the contract through the real HTTP boundary; the README comes
last, in the same reviewed change, so no public claim precedes the code that
makes it true. The capability is complete and verified once step 4 passes;
step 5 is the only remaining deliverable, and work can stop safely between
them.

### Implementation decisions and open questions

- Open: Q1, the header name (see Questions and decisions). Blocks only the
  header assertion in tests and the README wording; the rest of the plan is
  executable once resolved.
- Decided: either parameter alone triggers paginated mode. "Optional
  limit/offset pagination" reads as independent optionality, and a lone
  `offset` (everything after the offset, still ascending) is a coherent
  request. Reversible local choice.
- Decided: paginated responses carry the header; the legacy path does not.
  Follows from the requirement that unpaginated requests keep current
  behavior, which today includes no such header. If the user prefers the
  header on every collection response, say so before execution.
- Decided: both parameters constrained non-negative (`ge=0`), so `limit=0`
  yields an empty page with the correct total rather than a `422`. Matches the
  approved "non-negative" phrasing; reversible to `gt=0` if `limit=0` should
  count as invalid.
- Decided: no upper bound on `limit`; the request defines no cap, and inventing
  one would add unspecified behavior.
- Decided: no `ORDER BY` is added to the legacy path; current behavior is
  preserved as observed, not "improved".

### Documentation

- `README.md` (owner of the user-facing API description): replace the
  "returns every note as a JSON array" statement with the current supported
  behavior — optional `limit`/`offset`, ascending-ID slices, the total-count
  response header, and the unchanged default. Audience: API users.
- No new pages, directories, or specifications; `docs/development/` is
  untouched.

### Task checklist

- [ ] Provision dependencies and verify the harness reaches the connected app;
      fix the `TestClient` fixture if the lifespan is not running.
- [ ] Add ascending-ID slice query and total-count query to
      `src/app/api/crud.py`; `get_all()` unchanged.
- [ ] Add `limit`/`offset` `Query` parameters, the presence-based branch, and
      the total-count header to `read_all_notes` in `src/app/api/notes.py`.
- [ ] Extend `src/tests/test_notes.py` with the coverage listed in the
      requirements checklist, with table cleanup/seeding for exact assertions.
- [ ] Update `README.md`.
- [ ] Run the test suite cleanly, record the result, and keep `notes.db` out
      of the commit.

### Requirement verification

Evidence crosses the real HTTP boundary: `TestClient` driving the real app
against real SQLite; no mock supplies or bypasses the behavior under test.

- Optional parameters, bounded ascending slice → seeded notes; requests with
  combined, offset-only, and limit-only parameters return exactly the expected
  ascending slices, including `[]` for out-of-range offsets.
- Total-count header → the same tests assert the header equals the total
  number of seeded notes on paginated requests, independent of the slice size
  (name per Q1's resolution).
- Default behavior unchanged → a request without parameters returns all seeded
  notes as an array with no added header (extends the existing
  `test_read_all_notes`).
- Normal FastAPI validation → `422` asserted for negative `offset`, negative
  `limit`, and non-integer values, matching the decided constraints.
- Other CRUD routes unchanged → the existing create test plus a create →
  read → update → delete round-trip asserting current status codes and
  response shapes, without pagination parameters.
- Documentation → the updated `README.md` text, reviewed against the
  implemented behavior in the same change.

Deliberately not covered: count performance at scale, concurrent writes,
behavior under a production ASGI server (TestClient only), and generated
OpenAPI clients.

### Additional implementation verification

- One-line check that `/openapi.json` lists `limit` and `offset` with their
  constraints on the collection route — the schema is part of the public
  contract and the cheapest way to confirm the parameters are published as
  intended.
