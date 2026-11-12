# API: notes query contract

Define and implement the notes-query contract on the public HTTP API in
`src/app`: bounded pagination, stable sorting, and optional text filtering,
while preserving today's unparameterized collection behavior exactly. This
subtask owns the public contract; no consumer work starts before it completes.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

## Requirements checklist

- [ ] R1 — `GET /notes/` supports bounded pagination according to the
      contract settled in this subtask.
- [ ] R2 — `GET /notes/` supports stable sorting according to the settled
      contract, including deterministic ordering across page windows.
- [ ] R3 — `GET /notes/` supports optional text filtering according to the
      settled contract, combinable with pagination and sorting.
- [ ] R4 — A request with no query parameters returns 200 with every note as
      a JSON array through the existing unparameterized path
      (`crud.get_all()` unchanged).
- [ ] R9 (service piece) — Service `README.md` documents the approved
      contract and the preserved no-parameter behavior, in the same change
      as the code.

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
- Contract status (parent's Questions and decisions): the presented-plan
  subset is approved — `limit`/`offset` pagination with an enforced maximum,
  a documented sort key and direction, `q` substring filtering across title
  and description, `id` ascending tie-breaker, JSON array response
  preserved. The pending subset — `limit` default 50 on parameterized
  requests, the `title`/`-title` grammar, 422 rejection of out-of-bounds
  values — must be confirmed in the parent before implementation, and the
  confirmed values are recorded here.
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

Approach: parameter validation belongs on the route and query construction
belongs in `crud.py`, added alongside — not inside — `get_all()`, so the
unparameterized path remains untouched. Data flow: route parses and validates
the approved parameters → crud builds the query → route returns the agreed
parameterized response shape.

1. Resolve the contract decisions in the parent task before coding.
2. Add route parameters and validation for the approved public contract.
3. Extend `src/app/api/crud.py` with parameterized query construction for
   pagination, stable sorting, and text filtering; leave `get_all()` as the
   no-parameter path.
4. Wire `read_all_notes()` to choose the parameterized read when any query
   parameter is supplied, otherwise today's path.
5. Tests in `src/tests/test_notes.py` (route level, real app + real sqlite):
   - pagination slicing and the approved bounds/defaults;
   - approved sort directions and determinism across consecutive page
     windows, including tied values;
   - filtering across the approved text scope, including no-match and
     combined pagination/sorting cases;
   - regression: no-parameter request returns 200 with every note as a JSON
     array.
6. Update service `README.md` with the approved contract and preserved
   no-parameter behavior.

### Implementation decisions and open questions

Contract decisions are owned by the parent: the presented-plan subset is
approved there; the pending subset (`limit` default 50, the `title`/`-title`
grammar, 422 rejection) needs user confirmation before this subtask starts.
If execution reveals a sqlite/`databases` limitation that affects the agreed
semantics, raise it rather than changing visible behavior silently.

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
preserved unparameterized response all cross the public HTTP surface).
Deliberately not covered here: real network transport and the full
client/CLI connection — that decisive evidence is owned by subtask 030.
R9's service piece is verified by inspection of the updated README in the
same change.

### Additional implementation verification

Confirm the existing tests (`test_read_all_notes`, `test_crud_routes_exist`)
still pass unchanged, proving the unparameterized contract regressed nowhere.
