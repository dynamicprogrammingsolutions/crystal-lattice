# Optional `limit`/`offset` pagination for `GET /notes/`

Add optional pagination to the notes collection route: clients can request a
bounded ascending-`id` slice and receive the total note count in a response
header. Requests without pagination keep the current full-list array
behavior, invalid values fall out to FastAPI's standard validation, and every
other CRUD route stays unchanged. Planning handoff only — execution of the
plan below is not yet authorized.

## Requirements checklist

- [ ] `GET /notes/` accepts optional integer `limit` and `offset` query
  parameters.
- [ ] A request without pagination parameters returns the current behavior:
  HTTP 200 with a JSON array of all notes and no new response headers.
- [ ] A paginated request returns notes ordered by ascending `id`, skipping
  `offset` notes and returning at most `limit` notes, still as a JSON array
  body.
- [ ] A paginated response includes the total number of notes in the database
  (independent of the slice) in a response header. Header name unresolved —
  see Questions and decisions.
- [ ] Invalid pagination values are rejected by FastAPI's standard request
  validation (HTTP 422); no custom validation or error handling is added.
- [ ] `GET /notes/{note_id}/`, `POST /notes/`, `PUT /notes/{note_id}/`, and
  `DELETE /notes/{note_id}/` keep their current paths, status codes,
  request/response shapes, and error behavior.
- [ ] `README.md` documents the pagination behavior and the total-count
  header as current supported behavior, in the same reviewed change as the
  code, and no longer claims the collection route always returns every note.

## Questions and decisions

- Requirement question (open): **response header name for the total count.**
  The name is part of the public HTTP contract, so it needs user approval
  before execution. Recommendation: `X-Total-Count` — a common
  collection-total convention. Alternatives: `Total-Count`, `X-Total-Notes`.
  The header requirement's verification cannot be finalized until this is
  answered; the rest of the plan is executable as written.

## Supporting details

Repository facts (inspected 2026-11-05):

- Route: `src/app/api/notes.py` — `read_all_notes()` takes no parameters and
  returns `await crud.get_all()`.
- Storage: `src/app/api/crud.py` uses SQLAlchemy Core through `databases`;
  `get_all()` is `database.fetch_all(notes.select())` with no `ORDER BY`, so
  today's unpaginated response has no declared ordering. An explicit
  ascending-`id` ordering is therefore a paginated-path-only addition.
- Schema: `notes` table in `src/app/db.py` — integer primary key `id`, plus
  `title` and `description` strings; SQLite at `sqlite:///./notes.db`;
  `metadata.create_all(engine)` runs at import, so any test run creates
  `notes.db` in the current working directory. `.gitignore` does not cover
  `notes.db` or `.venv` — run tests from a scratch directory or clean up.
- Models: `src/app/api/models.py` — pagination needs no model changes.
- Tests: `src/tests/test_notes.py` has two tests (list returns a list; create
  returns 201) using the `test_app` fixture in `src/tests/conftest.py`
  (`TestClient(app)`, not used as a context manager).
- Test environment: pytest is not declared in `pyproject.toml`; imports such
  as `from app.main import app` rely on `src` being on the path (no
  `__init__.py` files — namespace packages). Verified diagnostic: both
  existing tests pass via
  `PYTHONPATH=src uv run --no-project --with pytest --with fastapi --with 'databases[sqlite]' --with sqlalchemy --with httpx python -m pytest src/tests -q`
  from a scratch working directory (uv 0.8.15, Python 3.11). First use
  downloads packages.
- Documentation: root `README.md` documents the full-list array behavior and
  must change with the code. `docs/development/index.md` states no
  notes-query specification exists; per the approved plan no specification is
  created for this change, so that line stays true.
- No `tasks/` directory or task template existed before this file.

## Implementation plan

Status: Draft

Design:

- The route layer owns the public contract; the CRUD layer owns queries.
  `src/app/api/crud.py` gains two functions, e.g. `count_all()` (total rows)
  and `get_page(offset, limit)` =
  `notes.select().order_by(notes.c.id.asc()).offset(offset).limit(limit)`.
  SQLAlchemy omits the OFFSET/LIMIT clause for `None`, so each parameter can
  be supplied independently.
- `read_all_notes` declares `offset: int | None = Query(default=None, ge=0)`
  and `limit: int | None = Query(default=None, ge=0)`. With both absent it
  keeps the existing `crud.get_all()` call and return, so the unpaginated
  path is today's behavior unchanged.
- With either parameter present, the route returns a `JSONResponse` whose
  body is the page array and whose headers carry the total count from
  `count_all()`; the count is independent of the slice, per the requirement.
- Unchanged: `db.py`, `models.py`, `main.py`, all item routes, no new
  dependencies, no schema or persisted-data changes. The response body stays
  an array in both modes; the only additive contract surface is the two query
  parameters and the paginated-response header.

Order and safe stopping points:

1. CRUD functions first — inert until wired; safe stop after review.
2. Route wiring and header — the contract change lands as one unit.
3. Tests — pin the new contract and the untouched surfaces.
4. README update in the same reviewed change, then run the suite. The change
   is atomic; there is no deployable intermediate state.

Risks and the way back:

- `None` clause omission: the offset-only and limit-only tests prove SQLAlchemy
  omits OFFSET/LIMIT for `None` rather than assuming it.
- The `test_app` fixture does not run the lifespan (no context manager). The
  verified diagnostic shows current tests pass as-is; if pagination queries
  expose an unconnected database during execution, the minimal in-scope fix
  is to use the client as a context manager in the fixture, reported as an
  implementation note.
- Test runs create `./notes.db` in the working directory; run from a scratch
  directory (command in Supporting details) or remove the file afterwards.
- Way back: the change is one commit confined to `src/app/api/notes.py`,
  `src/app/api/crud.py`, `src/tests/test_notes.py`, and `README.md`; reverting
  it restores exact current behavior. No schema or data migrations exist to
  undo.

### Implementation decisions and open questions

- Decided (from the approved plan): the total-count header appears only on
  paginated responses; unpaginated responses gain nothing.
- Decided: `limit` and `offset` are independently optional — one may be
  supplied without the other (offset alone skips, limit alone bounds from the
  start); "without pagination" means neither is supplied.
- Decided: non-negativity is enforced with FastAPI's `Query(ge=0)`, so
  negative values produce the standard 422 response rather than being clamped
  or hitting SQLite's negative LIMIT/OFFSET semantics.
- Decided: no pagination library and no new dependency; two small query
  functions in the existing CRUD layer.
- Open: the response header name (requirement question above). Resolve with
  the user before execution.

### Documentation

- `README.md` (root): rewrite the collection-route paragraph to describe the
  optional parameters, the ascending-`id` bounded slice, and the total-count
  header as current supported behavior. No new pages and no specification;
  `docs/development/index.md` remains accurate. Audience: consumers of this
  HTTP API.

### Task checklist

- [ ] Add `count_all()` and `get_page(offset, limit)` to `src/app/api/crud.py`
  (ascending `id`; count independent of paging).
- [ ] Wire optional `limit`/`offset` (`Query(ge=0)`) into `read_all_notes`;
  keep the unpaginated path on `crud.get_all()`; paginated path returns the
  slice with the total-count header.
- [ ] Add route tests through `test_app`: slice order/bound/offset;
  offset-only; limit-only; empty page past the end; header value equals total
  notes; header absent when unpaginated; 422 for non-integer and negative
  values; unpaginated full-list regression; one status/shape check each for
  GET-by-id (200 and 404), POST (201), PUT, DELETE.
- [ ] Update `README.md` in the same change.
- [ ] Run the suite from a scratch working directory (command in Supporting
  details) and confirm clean collection and exit; leave no `notes.db` in the
  worktree.
- [ ] Keep this task file current while executing: tick checklist items,
  record discoveries and deviations in an `## Implementation notes` section
  as they happen, and append a completion entry at the end.

### Requirement verification

- Pagination contract (parameters, ascending slice, offset/limit semantics,
  total-count header, 422 validation): new tests in `src/tests/test_notes.py`
  driving `GET /notes/` through the real app (`TestClient`) against real
  SQLite — the HTTP boundary, no mocks. Deterministic seeding relies on a
  fresh `notes.db` per scratch run.
- Unpaginated behavior unchanged: existing `test_read_all_notes` plus explicit
  assertions (200, array, no total-count header) on the untouched
  `crud.get_all()` path.
- Other routes unchanged: existing `test_crud_routes_exist` plus the
  per-route status/shape checks in the task list, all through the same real
  app.
- README: inspection of the published text against the implemented behavior
  in the same change (documentation change, not test evidence).
- Deliberately not covered: a real network server (TestClient is in-process),
  concurrency, non-SQLite backends, large-dataset performance. Header-name
  evidence is finalized once the open question is resolved.

### Additional implementation verification

- Fetch `/openapi.json` through the test client before and after the change:
  the two new query parameters appear on `GET /notes/` and every other path's
  schema is unchanged. Cheap guard against accidental contract leakage into
  the untouched routes.
