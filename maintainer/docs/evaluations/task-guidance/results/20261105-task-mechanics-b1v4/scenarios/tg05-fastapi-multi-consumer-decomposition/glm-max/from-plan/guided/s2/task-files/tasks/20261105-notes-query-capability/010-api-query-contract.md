# 010 — API query contract and implementation

Implement the approved notes-query contract on `GET /notes/`: bounded
pagination, stable sorting, and optional text filtering, while preserving
today's unparameterized collection behavior. This subtask stabilizes the
public contract at its authority before any consumer adopts it.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: none.

## Requirements checklist

- [ ] `GET /notes/` accepts optional `limit`, `offset`, `sort`, `order`, and
  `q` with the contract restated below: bounded pagination (`limit` 1–100,
  default 50; `offset` >= 0, default 0), stable sorting (`sort` `id`|`title`,
  default `id`; `order` `asc`|`desc`, default `asc`; `id` ascending
  tie-breaker), and optional case-insensitive substring `q` over `title` and
  `description`.
- [ ] Out-of-contract parameter values are rejected by request validation
  (422) before any query executes.
- [ ] Requests with no query parameters keep today's behavior: every note as
  a JSON array via the existing unparameterized code path, with unchanged
  response shape and ordering semantics.
- [ ] The response remains a bare JSON array in all cases.
- [ ] The root `README.md` documents the supported query capability in the
  same change as the behavior.

## Questions and decisions

- No subtask-local questions. The contract was decided and approved in the
  parent plan and is restated above so this file is self-sufficient.

## Supporting details

- Current route: `read_all_notes()` in `src/app/api/notes.py` returns
  `crud.get_all()` (`src/app/api/crud.py`), an unparameterized
  `notes.select()` fetch. `crud.get_all()` must stay available and unchanged
  for the zero-parameter path.
- Table columns: `id` (Integer PK), `title` (String 50), `description`
  (String 50) — no timestamps, hence the `id`/`title` sort-key limit.
- Service tests run the real app in-process via FastAPI `TestClient`
  (`src/tests/conftest.py`); the SQLite file is created relative to the
  process cwd at import time (`src/app/db.py`).
- SQLite `LIKE` is case-insensitive for ASCII by default; SQLAlchemy
  `ilike` compiles to an explicit `lower()` comparison, which is the
  behavior the contract promises and what tests should assert.

## Implementation plan

Status: Draft

Steps:

1. Declare the five optional parameters on the collection route in
   `src/app/api/notes.py` using `fastapi.Query` constraints:
   `limit: Query(default=50, ge=1, le=100)`, `offset: Query(default=0,
   ge=0)`, `sort` and `order` as constrained enums, `q: str | None`.
2. Add a crud query builder (for example `crud.list_notes(...)`) applying
   `q` as `ilike('%<q>%')` on `title` OR `description` with `%` and `_`
   escaped, then `ORDER BY <sort> <order>` plus `id` ascending appended as
   tie-breaker whenever the primary sort key is not already `id`, then
   `OFFSET`/`LIMIT`. Leave `crud.get_all()` untouched.
3. Route to the new builder only when at least one query parameter is
   supplied; otherwise call `crud.get_all()` exactly as today.
4. Route tests through `test_app`: unchanged no-parameter response; each
   parameter alone; combined parameters; duplicate `title` values proving
   the tie-break and multi-page stability (seed more rows than the maximum
   `limit`); 422 rejections (`limit=0`, `limit=101`, `offset=-1`,
   `sort=body`, `order=up`); `q` matching `title`, matching `description`,
   matching nothing, and literal `%`/`_` handling.
5. Update the root `README.md` with the supported parameters, defaults,
   bounds, and matching semantics.

### Implementation decisions and open questions

- Decision: activation rule is "any supplied parameter switches to the
  query path"; zero parameters keep `crud.get_all()` behavior unchanged.
- Decision: escape `%` and `_` in `q` so filtering matches user text
  literally rather than as SQL wildcards.
- Decision: append the `id` tie-breaker only when the primary sort key is
  not `id`.
- Open questions: none.

### Documentation

- Root `README.md` only; in-place update, same change as the code. No new
  pages or specification structure.

### Task checklist

- [ ] Add validated query parameters to the collection route.
- [ ] Add the crud filter/order/paginate builder; keep `crud.get_all()`
  unchanged and wire the activation rule.
- [ ] Route tests for contract behavior, bounds rejection, tie-break
  stability, and the zero-parameter regression.
- [ ] Update root `README.md`.

### Requirement verification

- Contract behavior and bounds: the route tests in step 4, executed through
  `TestClient` against the real app (public HTTP boundary).
- Zero-parameter preservation: the regression route test asserting the full
  array, plus inspection that `crud.get_all()` is unchanged.
- README: review that documented parameters, defaults, and bounds match the
  implemented validation in the same change.
- Deliberately not covered here: a real network server and the client/CLI
  boundaries — the client adopts the contract in 020 and the decisive
  production-path check lives in 030.
