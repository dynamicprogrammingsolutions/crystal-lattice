# Add optional limit/offset pagination to `GET /notes/`

Add optional `limit`/`offset` query parameters to the notes collection endpoint
so clients can request a bounded, ascending-ID slice and receive the total note
count in a response header. Unpaginated requests keep the current full-list
JSON array behavior, invalid values use normal FastAPI validation, and the
other CRUD routes do not change.

## Requirements checklist

- [ ] `GET /notes/` with pagination parameters returns the requested bounded
      slice of notes ordered by ascending `id`, with the total note count
      delivered in a response header.
- [ ] `GET /notes/` without pagination parameters keeps the current behavior:
      the full list returned as a JSON array.
- [ ] Invalid pagination values produce normal FastAPI validation responses
      (no custom validation or error handling introduced).
- [ ] The other CRUD routes (`GET /notes/{id}/`, `POST /notes/`,
      `PUT /notes/{id}/`, `DELETE /notes/{id}/`) behave unchanged.
- [ ] The root `README.md` documents the new pagination behavior in the same
      change that makes it true (per `AGENTS.md` documentation policy).

## Questions and decisions

- **Open (requirement question): response header name for the total count.**
  The requester specified "a response header" but not its name. `X-Total-Count`
  is proposed as a conventional choice. This is a public HTTP contract, so it
  must be confirmed before implementation; it blocks the header work and the
  README text that names it.

## Supporting details

- **Fact:** `src/app/api/notes.py` — `read_all_notes()` currently returns
  `await crud.get_all()` directly with no query parameters.
- **Fact:** `src/app/api/crud.py` — `get_all()` runs
  `database.fetch_all(notes.select())`: no `ORDER BY`, no limit/offset, no
  count query.
- **Fact:** `src/app/db.py` — SQLite via `databases` + SQLAlchemy; table
  `notes` has integer primary key `id` plus `title` and `description`.
  `metadata.create_all` runs at import.
- **Fact:** `src/app/main.py` mounts the router at prefix `/notes`; the
  database connection is managed by the app lifespan.
- **Fact:** `pyproject.toml` dependencies are `databases[sqlite]`, `fastapi`,
  `httpx`, `sqlalchemy`. No pagination library is present; the plan uses
  native query parameters and adds no dependency.
- **Fact:** Route tests live in `src/tests/test_notes.py` using a
  `TestClient` fixture from `src/tests/conftest.py`; existing coverage only
  asserts the list route returns a list and that `POST /notes/` returns 201.
- **Fact:** `README.md` is the maintained user-facing API documentation and
  currently states the collection route returns every note as a JSON array.
  There is no `docs/index.md`.
- **Assumption:** the existing tests pass as-is in this environment. Not
  verified during planning (running them would create `notes.db` via import);
  verify on execution start before building on the harness.
- **Fact (planning constraint):** the requester asked for planning and task
  files only; implementation is not authorized by this file.

## Implementation plan

Status: Draft

### Design

Add optional `limit` and `offset` query parameters to `read_all_notes` in
`src/app/api/notes.py`, keeping the JSON array response shape in both modes:

- **Unpaginated path (no parameters):** delegate to `crud.get_all()` exactly
  as today, returning the full list with no added response headers.
- **Paginated path (either parameter present):** run a new CRUD query that
  orders by `notes.c.id` ascending, applies the offset/limit slice, and runs a
  total-count query (`SELECT COUNT(*)` on `notes`). Return the slice as the
  body and set the confirmed header on the response. Because the handler must
  attach a header, take the usual FastAPI route-level `response: Response`
  parameter (or return an explicit JSON response) — an implementation detail
  left to execution.

Parameter contract, declared with FastAPI `Query` so invalid values fail with
the framework's standard 422 validation — no custom handlers:

- `offset: Optional[int] = Query(None, ge=0)` — slice start; default absent.
- `limit: Optional[int] = Query(None, ge=1)` — slice size; default absent.
- No defaults activate pagination, no maximum cap is imposed, and
  non-integer, negative-offset, and zero/negative-limit values are rejected by
  normal validation. (If `limit=0` should mean "empty slice" rather than an
  error, say so; that is the one adjustable point in this contract.)

Scope boundary: changes stay in the collection route and its supporting query
functions. `crud.get_all()` is left untouched (the paginated query is a new
function or an extension that preserves it), so read-by-ID, create, update,
and delete paths are not touched.

### Risks and the way back

- Blast radius is one route plus CRUD query support. The main regression risk
  is accidentally altering unpaginated ordering or another CRUD route; focused
  route tests cover the unpaginated compatibility case and each other route.
- The change is additive; rollback is reverting the route and CRUD query
  changes with no data or compatibility migration involved.
- If the header contract changes after README text is drafted, the fix is a
  one-line header rename plus README wording.

### Order logic

Confirm the header name first — it blocks both the header implementation and
the README text that names it. Then implement the query and route, add route
tests, and update the README in the same change. Tests and docs depend on the
confirmed contract; the work can stop safely after implementation and focused
tests if broader checks are unavailable, with the README update completing the
change.

### Implementation decisions and open questions

- The response remains a JSON array in both modes (no envelope object).
- The total-count header is attached only to paginated responses;
  unpaginated responses keep today's body and headers.
- Open: the header name (proposed `X-Total-Count`) — see Questions and
  decisions. One minor adjustable point: whether `limit=0` is a validation
  error (as planned) or an empty slice.

### Documentation

Update the root `README.md` in the same change: describe the optional
`limit`/`offset` parameters, ascending-ID ordering, the slice-and-total
behavior, and the confirmed header name. No new documentation structure for
this focused update. The README's existing claim that the collection route
returns every note as a JSON array must be corrected to reflect the optional
pagination.

### Task checklist

- [ ] Confirm the total-count header name (and the `limit=0` interpretation if
      the requester cares).
- [ ] Implement the ascending-ID paginated count query support in the CRUD
      layer, preserving `get_all()`.
- [ ] Add the optional `limit`/`offset` parameters to the collection route and
      attach the confirmed header on paginated responses.
- [ ] Add route tests: unpaginated full-array compatibility, paginated
      slice/ordering/count-header, invalid-value 422 validation, and
      unchanged-behavior coverage for the four other CRUD routes.
- [ ] Update `README.md` for the confirmed API behavior.

### Requirement verification

- Paginated slice + total count: a `TestClient` request with `limit`/`offset`
  against seeded notes asserts ascending IDs, correct slice boundaries, and
  the header value equal to the total note count. This does not cover a real
  deployed server, concurrency, or notes created after the count query runs.
- Unpaginated compatibility: a `TestClient` request without parameters returns
  200 with the full list as a JSON array (strengthening the existing list
  assertion with full-content and no-extra-header checks).
- Validation: `TestClient` requests with non-integer and out-of-range values
  return FastAPI's standard 422 validation responses. This does not cover
  custom error formats — none are intended.
- CRUD isolation: route-level round-trip checks for create/read/update/delete
  (the existing coverage is too thin to prove unchanged behavior on its own).
  This does not cover SQLite file persistence outside the test app or
  deployment concerns.
- Documentation: review of the updated `README.md` against the implemented
  behavior — the published page is the evidence, not a test.

### Additional implementation verification

Run the focused notes API tests, then the full test suite if the harness
collects cleanly. No tests have been run for this plan (see the assumption in
Supporting details about the test harness).
