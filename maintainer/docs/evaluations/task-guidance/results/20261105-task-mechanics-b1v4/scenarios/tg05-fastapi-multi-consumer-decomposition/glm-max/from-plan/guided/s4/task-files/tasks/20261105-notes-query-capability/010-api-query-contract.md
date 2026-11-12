# API: notes query contract

Implement the approved notes-query contract on the public HTTP API in
`src/app`: bounded pagination (`limit`/`offset` with an enforced maximum),
stable sorting with a deterministic total order, and optional `q` text
filtering — while preserving today's unparameterized collection behavior
exactly. This subtask owns the public contract; no consumer work starts
before it completes.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

## Requirements checklist

- [ ] R1 — `GET /notes/` accepts `limit` (positive integer, maximum 100
      enforced) and `offset` (non-negative integer); values outside the
      bounds are rejected with 422.
- [ ] R2 — `GET /notes/` accepts `sort` (`title` or `-title`); every
      parameterized request returns a deterministic total order — requested
      sort key first, `id` ascending as final tie-breaker, `id` ascending
      alone when no sort is supplied.
- [ ] R3 — `GET /notes/` accepts `q`, a case-insensitive substring filter
      matching title or description, combinable with `limit`, `offset`, and
      `sort`.
- [ ] R4 — A request with no query parameters returns 200 with every note as
      a JSON array through the existing unparameterized path
      (`crud.get_all()` unchanged).
- [ ] R9 (service piece) — Service `README.md` documents the new parameters,
      the bounds and defaults, and the preserved no-parameter behavior, in
      the same change as the code.

Gate for R7 (parent): this subtask's route evidence is green before
`020-client-query-parameters.md` starts.

## Supporting details

- Route: `read_all_notes()` in `src/app/api/notes.py` returns
  `crud.get_all()` (unordered `notes.select()` in `src/app/api/crud.py`).
  Models live in `src/app/api/models.py` (`NoteCreate`, `Note`); pydantic
  v2 is in use (`payload.model_dump()`).
- Storage is `databases` + SQLAlchemy Core over sqlite (`src/app/db.py`);
  `where`/`or_`/`order_by`/`limit`/`offset` are supported on the select, so
  the query builder extends `crud.py` without schema change (no migration,
  no persisted-data change).
- Decision (from parent plan, effective on approval): `limit` default 50,
  maximum 100; out-of-bounds `limit`/`offset` rejected with 422 via FastAPI
  `Query` validation rather than clamped; `sort` accepts `title`/`-title`;
  `q` is case-insensitive substring on title or description; any
  parameterized request is deterministically ordered (explicit sort, then
  `id` ascending; `id` ascending when no sort), because stable pagination
  needs a total order. The no-parameter path keeps today's unordered query.
- Existing service tests use a `TestClient` fixture over the real app
  (`src/tests/conftest.py`); the app's engine is the hardcoded
  `sqlite:///./notes.db`, so tests run against a real file DB in the working
  directory. Run the suite from an isolated working directory or accept the
  existing side effect — do not "fix" isolation beyond what this task needs.
- Assumption: the suite is run from `src/` today (conftest does
  `from app.main import app` with no path configuration in the manifests);
  confirm the exact invocation used by the repo during execution and reuse
  it.

## Implementation plan

Status: Draft

Approach: parameter validation belongs on the route (FastAPI `Query`
constraints produce the 422 responses and OpenAPI documentation for free);
query construction belongs in `crud.py`, added alongside — not inside —
`get_all()`, so the unparameterized path is untouched. Data flow:
route parses/validates parameters → crud builds a filtered, ordered,
limited select → route returns the rows as a JSON array (response shape
unchanged).

1. Confirm the recorded decisions still hold (or surface user changes to the
   parent plan) before coding.
2. Add route parameters with FastAPI `Query` validation: `limit` (default
   50, `gt=0`, `le=100`), `offset` (`ge=0`, default 0), `sort` (pattern
   allowing `title`/`-title`, default `None`), `q` (optional string).
3. Extend `src/app/api/crud.py` with a parameterized read (filter
   `title LIKE %q% OR description LIKE %q%` case-insensitively, `order_by`
   requested key plus `id`, `limit`/`offset`) applied only when parameters
   are present; leave `get_all()` as the no-parameter path.
4. Wire `read_all_notes()` to choose the parameterized read when any query
   parameter is supplied, otherwise today's path.
5. Tests in `src/tests/test_notes.py` (route level, real app + real sqlite):
   - pagination slicing and default limit; `limit`/`offset` bounds rejected
     with 422;
   - `sort=title` and `-title`, determinism across consecutive page windows
     (no duplicates, no gaps) with equal titles forcing the `id`
     tie-breaker;
   - `q` matching title, description, no match, case-insensitivity, and
     combined with pagination and sorting;
   - regression: no-parameter request returns 200 with every note as a JSON
     array.
6. Update service `README.md` with the parameters, bounds/defaults, and the
   preserved no-parameter behavior.

### Implementation decisions and open questions

All contract decisions are recorded in the parent plan and restated in
Supporting details; none remain open for this subtask. If execution reveals
a sqlite/`databases` limitation (e.g., case-insensitive `LIKE` semantics
differing from ASCII expectations), stop and raise it as a material contract
question rather than changing visible semantics silently.

### Documentation

Service `README.md` gains the supported query behavior in the same change;
no new pages or specification files.

### Task checklist

- [ ] Route parameters with `Query` validation (step 2)
- [ ] Parameterized read in `crud.py`, no-parameter path untouched (steps 3–4)
- [ ] Route-level tests: pagination/bounds, sorting/stability, filtering,
      no-parameter regression (step 5)
- [ ] Service `README.md` updated (step 6)
- [ ] Service suite run green, including existing tests

### Requirement verification

R1–R4 map to the route tests in step 5, executed through `TestClient` over
the real app and its real sqlite engine — the smallest reliable boundary
containing the approved conditions (validation, ordering, filtering, and the
preserved unparameterized response all cross the public HTTP surface). R9's
service piece is verified by inspection of the updated README in the same
change. Deliberately not covered here: real network transport and the full
client/CLI connection — that decisive evidence is owned by subtask 030.

### Additional implementation verification

Confirm the existing tests (`test_read_all_notes`, `test_crud_routes_exist`)
still pass unchanged, proving the unparameterized contract regressed nowhere.
