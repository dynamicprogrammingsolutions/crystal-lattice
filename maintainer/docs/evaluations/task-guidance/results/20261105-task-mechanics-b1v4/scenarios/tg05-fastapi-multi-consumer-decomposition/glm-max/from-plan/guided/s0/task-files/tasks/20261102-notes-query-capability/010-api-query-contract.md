# 010 — API: notes query contract

Define and implement the public HTTP notes-query contract on `GET /notes/`:
bounded pagination, stable sorting, and optional text filtering, preserving
current unparameterized behavior. This subtask owns the contract that 020 and
030 consume, so it completes first.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

## Requirements checklist

- [ ] `GET /notes/` accepts optional `limit` (int, 1–100 inclusive; absent =
      unbounded), `offset` (int >= 0, default 0), `sort` (`id` | `title` |
      `description`, default `id`), `order` (`asc` | `desc`, default `asc`),
      and `q` (text) query parameters.
- [ ] Contract-violating values return 422: `limit` below 1 or above 100,
      negative `offset`, `sort` or `order` outside the allowed sets.
- [ ] `q` matches case-insensitively as a literal substring of `title` or
      `description`; `%` and `_` inside `q` match literally, not as wildcards.
- [ ] Parameterized results are ordered by the chosen key and direction with
      `id ASC` as the final tie-break, so pages at successive offsets are
      stable (no gaps or overlaps).
- [ ] Requests supplying none of the new parameters are served by the existing
      unparameterized path and return every note as a JSON array, preserving
      current behavior.
- [ ] The response body remains a bare JSON array of `{id, title, description}`
      objects for both request forms.
- [ ] Root `README.md` documents the full query contract in the same change.

## Questions and decisions

None open. The contract values were approved at planning; changing them is a
scope change requiring user approval.

## Supporting details

- Current route: `read_all_notes()` in `src/app/api/notes.py` returns
  `await crud.get_all()`; `crud.get_all()` (`src/app/api/crud.py`) runs
  `notes.select()` with no ordering or filtering. This path is preserved
  verbatim for parameter-free requests.
- Storage: `databases` + SQLAlchemy Core over SQLite (`src/app/db.py`);
  columns `id`, `title`, `description` only, so the allowed sort keys are
  exactly these three. `database.fetch_all` rows serialize as the current
  array.
- Validation: declaring the parameters with FastAPI `Query` constraints and
  literal types yields 422 responses automatically; no custom error handling
  is needed.
- Tests use `TestClient(app)` (`src/tests/conftest.py`), which runs the
  lifespan that connects the database. `app/db.py` opens `./notes.db` relative
  to the working directory at import time; the suite already runs that way.
- The service test suite is run from the repository root with the app package
  importable (e.g. `PYTHONPATH=src python -m pytest src/tests` in the prepared
  venv).

## Implementation plan

Status: Draft

Design: the route owns the public contract; `crud` owns query construction.
Add `crud.query_notes(limit, offset, sort, order, q)` building on
`notes.select()` with optional clauses: a `WHERE` of
`lower(title) LIKE :pattern OR lower(description) LIKE :pattern` (pattern
`%<lowered q>%`, with `%`/`_` escaped and an `ESCAPE` character declared), and
`ORDER BY <sort> <order>, id ASC`; `.offset()` and `.limit()` are applied only
when the corresponding value is provided. The route declares the five
parameters with FastAPI validation and branches: if every parameter is absent
it calls the existing `crud.get_all()`; otherwise `crud.query_notes(...)`.

Order of work: regression test first (unparameterized response over seeded
notes), then the crud/route implementation, then capability tests, then the
README. Preservation is demonstrated before new behavior lands.

Risks: adding ordering to a shared select could silently change the
unparameterized path — avoided by the explicit branch and pinned by the
regression test; unescaped LIKE wildcards would distort `q` matching; a
missing tie-break would make pagination unstable. Rollback: revert the
route/crud additions and the README section; no persisted data or existing
signature changes.

### Implementation decisions and open questions

- `limit` absent means unbounded — no default page size, so the
  unparameterized response is unchanged; 1–100 is the documented bound.
- `sort` and `order` are separate parameters rather than a `title` /
  `-title` syntax, for simpler validation and CLI mapping.
- Case-insensitivity is implemented with SQL `lower()` on both sides (ASCII
  semantics on SQLite) and documented as case-insensitive matching.
- No envelope fields (total, next offset) are added; consumers page by offset
  arithmetic.
- Open question: none.

### Documentation

Update the root `README.md`: extend the collection-endpoint description with
the supported query contract (parameters, ranges, defaults, ordering
guarantee, 422 on violations) while keeping the statement that a
parameter-free request returns every note. One short section in the existing
README; no new pages.

### Task checklist

- [ ] Add a regression test: with seeded notes, `GET /notes/` without
      parameters returns the full array.
- [ ] Implement `crud.query_notes(...)` in `src/app/api/crud.py` and the query
      parameters in `src/app/api/notes.py`.
- [ ] Add capability tests at the HTTP boundary: limit/offset slicing;
      boundary values (1 and 100 accepted, 0 and 101 → 422); negative offset →
      422; invalid sort/order → 422; each sort key in both directions;
      duplicate-title tie-break stability across offsets; `q` matching on
      title and on description; case-insensitivity; literal `%` and `_`;
      combined filter + sort + page.
- [ ] Update the root `README.md` with the contract.
- [ ] Run the service suite (`PYTHONPATH=src python -m pytest src/tests`) and
      record results.

### Requirement verification

- Preservation: the regression test at the HTTP boundary (parameter-free
  request returns the full seeded set).
- Contract: the route tests above, all through `TestClient` — the public
  HTTP request/response boundary. They do not cross a real socket; the real
  client-to-service path is proven once, end to end, in 030.
- Documentation: the README documents exactly the parameters the route tests
  exercise.
- Not covered: concurrency, non-SQLite backends, large datasets,
  authentication.
