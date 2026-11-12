# Optional limit/offset pagination for `GET /notes/`

Add optional query pagination to the notes collection route so clients can
request a bounded ascending-ID slice and receive the total note count in a
response header, while requests without pagination keep today's full-list
array behavior and the other CRUD routes stay unchanged.

## Requirements checklist

- [ ] `GET /notes/` accepts optional `limit` and `offset` query parameters and,
      when pagination is requested, returns a bounded slice of notes in
      ascending `id` order with a 200 response.
- [ ] A paginated response reports the total number of notes in the collection
      (not the page size) in a response header. Header name is unresolved — see
      Questions and decisions.
- [ ] A request without any pagination parameters returns the current
      full-list JSON array unchanged, with no added response headers and no
      body-shape change.
- [ ] Invalid `limit`/`offset` values are rejected by FastAPI's standard query
      validation (422 error responses), with no custom error handling.
- [ ] The other CRUD routes (`POST /notes/`, `GET /notes/{note_id}/`,
      `PUT /notes/{note_id}/`, `DELETE /notes/{note_id}/`) keep their current
      request and response behavior.
- [ ] Route-level tests cover: default full-list behavior, slice ordering and
      bounds, offset-only and limit-only requests, empty/out-of-range slices,
      the total-count header, validation failures, and unchanged CRUD routes.
      (Required by the project testing policy: evidence for changed behavior
      and regressions.)
- [ ] `README.md` describes the new supported list behavior. (Required by the
      project documentation policy: maintained docs must stay true when public
      behavior changes; the README currently states the route "returns every
      note as a JSON array".)

## Questions and decisions

- **Unresolved (design decision, public API): response header name for the
  total note count.** The requirement fixes only that a paginated response
  carries the total in a header, not its name. Recommendation:
  `X-Total-Count`, a widely used convention for collection totals. This must
  be confirmed with the user before the header and its tests are implemented;
  it is the only open question blocking execution.

## Supporting details

- `src/app/api/notes.py` — `read_all_notes()` currently returns
  `await crud.get_all()` directly: a plain JSON array, no ordering clause, no
  headers.
- `src/app/api/crud.py` — `get_all()` runs `database.fetch_all(notes.select())`
  with no `ORDER BY`. The storage layer is `databases` + SQLAlchemy Core
  (`src/app/db.py`); the `notes` table has an autoincrementing integer `id`
  primary key, so ascending-ID order is available via `ORDER BY id`.
- `src/app/main.py` mounts the notes router at `/notes`; the app uses a
  lifespan that connects to `sqlite:///./notes.db` (file-backed, shared state).
- Tests: `src/tests/test_notes.py` uses the shared `test_app` fixture
  (`fastapi.testclient.TestClient` over the real app, `src/tests/conftest.py`).
  Existing coverage: full-list response is a list; `POST /notes/` returns 201.
  Because the SQLite file persists across tests, new tests that assert exact
  slices or counts must first clear the table and seed known rows.
- `pyproject.toml` declares `databases[sqlite]`, `fastapi`, `httpx`,
  `sqlalchemy` but not `pytest`; the environment is assumed to provide pytest —
  verify availability when running the suite.
- `README.md` documents the collection route's current full-array behavior and
  is the only user-facing documentation for this API.
- `docs/development/index.md` notes "No notes-query specification exists."
  No specification is created for this change (smallest useful structure); the
  pointer remains accurate unless the team later adds one.
- This variant has no Python client package or CLI; the FastAPI HTTP boundary
  is the only public deliverable, so a single task file with no subtasks is
  the appropriate structure.

## Implementation plan

Status: Draft

### Design

The route handler `read_all_notes` gains two optional query parameters via
`fastapi.Query`: `limit: int | None = Query(default=None, ge=1)` and
`offset: int | None = Query(default=None, ge=0)`. FastAPI's own validation
produces the required 422 responses for negatives, zero `limit`, and
non-integer values; no custom error path.

Mode selection is by parameter presence:

- Both parameters absent → legacy behavior. The handler calls the existing
  `crud.get_all()` unchanged and returns its list directly. No header is set,
  no ordering is added, no body change. This keeps the unpaginated contract
  byte-for-byte.
- Either parameter present → paginated mode. Effective values:
  `offset` defaults to 0, `limit` defaults to unbounded (no SQL `LIMIT`).
  The body remains a JSON array (no envelope) containing the slice of notes
  ordered by `notes.c.id` ascending, and the response carries the
  total-count header (name pending the open question) set through FastAPI's
  injected `Response` parameter. The total is the count of all notes in the
  collection, computed independently of the slice.

CRUD additions are purely additive in `src/app/api/crud.py`: a sliced,
ascending-ordered fetch (SQLAlchemy `.order_by(notes.c.id.asc())` with
`.offset()` / `.limit()`, tolerating `limit=None`) and a count query
(`func.count()` over `notes`, executed with `database.fetch_val`; adapt the
`select()` style to the installed SQLAlchemy major version). `get_all()` is
not modified. The database schema is untouched.

### Ordered steps

1. Add the slice and count queries to `src/app/api/crud.py` as new functions;
   leave `get_all()` untouched.
2. Update `read_all_notes` in `src/app/api/notes.py` with the two `Query`
   parameters, the presence-based branch, and the response header.
3. Extend `src/tests/test_notes.py` (seeding/clearing the table first):
   default request returns the full array with no added header; bounded
   ascending slices for combined, offset-only, and limit-only requests; empty
   and out-of-range slices return `[]` with 200; header equals the seeded
   total; 422 for negative `offset`, `limit` below 1, and non-integer values;
   a CRUD round-trip (create → read → update → delete) without pagination
   parameters.
4. Update `README.md` in the same change as the behavior: optional `limit`/
   `offset`, ascending-ID slices, and the total-count header.
5. Run the test suite (`pytest src/tests`) and record results.

### Risks and the way back

- Largest risk is disturbing the existing full-list contract. Mitigated by the
  presence-based branch: the legacy path is the same call to the same unmodified
  CRUD function with nothing added. Blast radius if wrong: one route.
- The header name is a public-contract detail chosen before release; renaming
  later is trivial pre-release but a compatibility break after clients depend
  on it — hence the explicit confirmation gate.
- Tests share the persistent `./notes.db`; unclean state could flake exact-count
  assertions. Mitigated by clearing and seeding in each affected test.
- No schema, dependency, or persisted-data changes are involved: rollback is a
  plain revert of the change.

### Order logic

CRUD queries come first because the route depends on them; the route second
completes the capability; tests third gate completion against the requirements
through the real HTTP boundary (TestClient over the real app and SQLite); the
README last, in the same reviewed change, so no public claim precedes the code
that makes it true. Steps 1–2 are the only code the capability needs; if work
stops after step 3 the change is complete and verified, and step 4 is the only
remaining deliverable.

### Implementation decisions and open questions

- Open: header name (see Questions and decisions). Blocks only the header
  assertion in tests and the README wording; the rest of the plan is
  executable once resolved.
- Decided: either parameter alone triggers paginated mode. Rationale:
  "optional limit/offset pagination" reads as independent optionality, and a
  lone `offset` (everything after the offset, still ascending) is a coherent
  request. Reversible local choice.
- Decided: paginated responses carry the header; the legacy path does not.
  Follows from the requirement that unpaginated requests keep current behavior.
- Decided: `limit` is constrained `ge=1` and `offset` `ge=0`; `limit=0` is
  therefore a 422 client error rather than an empty page. Reversible; if the
  user prefers empty-page semantics, change the constraint to `ge=0` and the
  matching test.
- Decided: no `ORDER BY` is added to the legacy path; current behavior is
  preserved as observed, not "improved".

### Documentation

- `README.md` (owner of user-facing API description): replace the
  "returns every note as a JSON array" statement with the current supported
  behavior — optional `limit`/`offset`, ascending-ID slices, total-count
  response header, unchanged default. Audience: API users.
- No new pages, directories, or specifications; `docs/development/` is
  untouched.

### Task checklist

- [ ] Add ascending-ID slice query and total-count query to
      `src/app/api/crud.py`; `get_all()` unchanged.
- [ ] Add `limit`/`offset` `Query` parameters, presence-based branch, and
      total-count header to `read_all_notes` in `src/app/api/notes.py`.
- [ ] Extend `src/tests/test_notes.py` with the coverage listed in the
      requirements checklist, with table cleanup/seeding for exact assertions.
- [ ] Update `README.md`.
- [ ] Run `pytest src/tests` cleanly and record the result.

### Requirement verification

Evidence crosses the real HTTP boundary (TestClient driving the real app
against real SQLite); no mocks supply or bypass the behavior under test.

- Bounded ascending slice + parameters → seeded notes; `GET /notes/?limit=..&offset=..`
  returns exactly the expected ascending slice for combined, offset-only, and
  limit-only requests.
- Total-count header → same tests assert the header equals the total number of
  seeded notes on paginated requests (name per resolved decision).
- Default behavior unchanged → `GET /notes/` with no parameters returns all
  seeded notes as an array and no added header (extends the existing
  `test_read_all_notes`).
- Normal FastAPI validation → 422 asserted for negative `offset`, `limit < 1`,
  and non-integer values, matching the decided constraints.
- Other CRUD routes unchanged → existing create test plus a create → read →
  update → delete round-trip asserting current status codes and response
  shapes, without pagination parameters.
- Documentation → the updated `README.md` text, reviewed in the same change.

Deliberately not covered: COUNT performance at scale, concurrent writes,
behavior under a production ASGI server (TestClient only), and generated
OpenAPI clients.

### Additional implementation verification

- One-line check that `/openapi.json` lists `limit` and `offset` with their
  constraints on the collection route — the schema is part of the public
  contract and the cheapest way to see the parameters published as intended.
