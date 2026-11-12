# Public API query contract and implementation

Implement the approved notes-query contract — bounded pagination, stable
sorting, optional text filtering — on `GET /notes/`, preserving the current
unparameterized collection behavior, with route-level test evidence and the
service README updated in the same change.

Parent Task: tasks/20261102-notes-query-capability-4/000-main.md

Depends On: none

## Requirements checklist

- [ ] `GET /notes/` accepts `limit` (integer 1–100) and `offset`
      (integer ≥ 0); out-of-range values return HTTP 422.
- [ ] `GET /notes/` accepts `sort` (`id` | `title` | `description`) and
      `order` (`asc` default, `desc`); results are deterministically ordered
      with `id` ascending as the final tie-breaker.
- [ ] `GET /notes/` accepts `q`, matched as a case-insensitive substring of
      `title` or `description`.
- [ ] Combined parameters compose as filter → sort (with `id` tie-break) →
      `offset` → `limit`; the response remains a bare JSON array of note
      objects.
- [ ] With all parameters omitted, the route issues the same
      unparameterized `notes.select()` fetch as today and returns every note
      as a JSON array with no added ordering, filtering, or truncation;
      `crud.get_all()` remains untouched.
- [ ] Route tests through the service's public HTTP boundary cover: each
      parameter alone, combined composition, tie-break determinism with
      duplicate sort keys, `q` case-insensitivity across both columns,
      no-match filtering, pagination windows, out-of-range validation
      rejections, and no-parameter preservation.
- [ ] The root README describes the supported query behavior in the same
      reviewed change as the route.

## Questions and decisions

- None at this level. The contract details (names, ranges, case
  behavior, 422 rejection) were decided in the parent task; implement them
  as written. If a `databases`/SQLAlchemy limitation prevents that, stop
  and ask — do not adjust the public contract unilaterally.
- Local implementation choice reserved here: the new data-access function
  is `crud.query(q, sort, order, offset, limit)`; `get_all()` is not
  modified and the unparameterized route keeps calling it.

## Supporting details

- Routes live in `src/app/api/notes.py` (`read_all_notes` currently takes
  no arguments and returns `await crud.get_all()`); the router is mounted
  with prefix `/notes` in `src/app/main.py`, so the collection URL is
  `/notes/`.
- `src/app/api/crud.py` `get_all()` runs `database.fetch_all(notes.select())`
  with no ordering — this exact behavior is the preserved no-parameter path.
- `src/app/db.py`: SQLite at `sqlite:///./notes.db` (cwd-relative);
  table `notes` has `id` (integer PK), `title`, `description`
  (varchar(50)); no timestamp columns, so `sort` choices are exactly those
  three.
- `src/tests/conftest.py` provides `test_app` wrapping the real app with
  `TestClient`; `src/tests/test_notes.py` already asserts the unparameterized
  collection returns a list — keep that test green as part of the
  preservation evidence.
- Case-insensitive matching: use SQLAlchemy `ilike("%<q>%")` with `OR`
  across `title` and `description` (compiles to `lower(...) LIKE lower(...)`
  on SQLite; ASCII case folding only — documented semantics say
  case-insensitive, non-ASCII edge behavior is out of scope).
- Deterministic windows refinement from the parent plan: when `offset` or
  `limit` is supplied without `sort`, apply `ORDER BY id ASC`; when nothing
  is supplied, apply no ordering.
- Environment: the ambient interpreter lacks `fastapi`; first establish an
  environment with the root `pyproject.toml` dependencies installed and a
  green `pytest src/tests` baseline before changing anything.

## Implementation plan

Status: Draft

Approach: add the parameterized path beside the legacy path rather than
modifying it. Route parameters are declared with FastAPI `Query`
constraints so range/enum violations produce 422 without custom handlers;
query composition happens in a new `crud.query()` using SQLAlchemy
`where` / `order_by` / `offset` / `limit` executed via
`database.fetch_all`.

Ordered steps:

1. Prepare the environment (install root dependencies) and run
   `pytest src/tests` to record the pre-change baseline.
2. Add `crud.query(...)` composing filter → sort (+ `id` tie-break) →
   offset → limit, including the deterministic-window rule.
3. Extend `read_all_notes` with the five `Query`-constrained parameters and
   dispatch: all omitted → `crud.get_all()` (unchanged), otherwise
   `crud.query(...)`.
4. Add the route tests listed in the requirements checklist, including a
   regression test that an unparameterized request returns the full result
   set in insertion order.
5. Update the root README collection paragraph to describe the supported
   query behavior.

Risks and rollback: the change touches only the new parameterized branch,
README text, and tests; a revert restores current behavior exactly. No
schema or data changes. The main execution risk is accidental ordering or
limiting on the no-parameter path; the dedicated regression test guards it.

Order logic: this subtask is first because the parent requirement makes the
public contract stable before consumers rely on it; its route tests are the
evidence 020 and 030 build on. It can stop safely at any step — the
capability is simply not yet parameterized until step 3 lands.

### Implementation decisions and open questions

- `crud.query(...)` as a separate function; `get_all()` untouched (rollback
  safety and explicit preservation of the legacy path).
- Validation via FastAPI `Query` constraints (`ge`/`le`, enum choices), so
  422 responses are framework-standard.
- `id` tie-breaker always ascending, regardless of `order` direction;
  deterministic either way, and simplest to reason about across pages.
- Open questions: none.

### Documentation

- Root README paragraph that currently reads "The collection route
  currently returns every note as a JSON array." is replaced by a
  description of the supported parameters, their ranges, and the preserved
  no-parameter behavior. Audience: API consumers. Updated in the same
  change as the route; no new documentation structure.

### Task checklist

- [ ] Record green `pytest src/tests` baseline after environment setup.
- [ ] Add `crud.query(...)` with filter/sort/tie-break/offset/limit
      composition.
- [ ] Add the five `Query`-constrained parameters to `read_all_notes` with
      unchanged dispatch for the no-parameter case.
- [ ] Add route tests: per-parameter, composition, tie-break determinism,
      case-insensitive `q` on both columns, no-match, windows, 422
      rejections, no-parameter preservation regression.
- [ ] Update the root README.
- [ ] Run `pytest src/tests` and confirm collection and clean exit.

### Requirement verification

- Parameter behavior, composition, tie-break, validation: route tests via
  `TestClient` — the service's public HTTP boundary. This boundary is the
  smallest one containing every approved API condition.
- No-parameter preservation: existing `test_read_all_notes` plus the new
  insertion-order/full-set regression test.
- Deliberately not covered here: a real server process (covered by the
  decisive e2e check in subtask 030), non-SQLite engines, non-ASCII case
  folding, and client/CLI behavior (owned by 020/030).
- Documentation: the updated root README section reviewed in the same
  change.
