# 010 — Service: notes collection query contract

Implement the approved notes-query contract — bounded pagination, stable
sorting, and optional text filtering — on `GET /notes/` in the FastAPI
service, preserving the unparameterized response, with focused API tests and
the repository README updated in the same change.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: none. Blocks
`tasks/20261105-notes-query-capability/020-client-query-support.md` and
`tasks/20261105-notes-query-capability/030-cli-query-support.md`: per
main-file R6, the contract (main-file Q1–Q4) must be approved and implemented
here before either consumer boundary starts.

## Requirements checklist

- [ ] A1 (main R1) — `GET /notes/` accepts optional bounded pagination with
      the maximum page size, offset behavior, and invalid-input handling
      defined by the approved contract.
- [ ] A2 (main R2) — The collection query supports stable sorting over the
      approved set of note fields, with the approved direction syntax and a
      deterministic tie-breaker for equal sort keys.
- [ ] A3 (main R3) — The collection query supports optional text filtering
      with the approved matching semantics.
- [ ] A4 (main R4) — A call with no query parameters returns exactly today's
      response: the full, unfiltered JSON array.
- [ ] A5 (main R8, service part) — The repository README documents the query
      parameters as supported behavior in the same change as the code.
- [ ] A6 (main R6) — The complete public query contract is recorded and
      approved before client or CLI implementation starts.

## Questions and decisions

- Main-task Q1–Q5 in
  `tasks/20261105-notes-query-capability/000-main.md` are unresolved
  contract decisions. Resolve them with the user before implementation;
  recommendations in the parent are not approved behavior.

## Supporting details

- `GET /notes/` currently calls `crud.get_all()` without query parameters;
  `get_all()` executes an unordered `notes.select()` and returns all rows.
- The existing table columns are `id`, `title`, and `description`
  (`src/app/db.py`). The current API tests exercise collection listing and
  route availability through `TestClient(app)`.
- The root README currently describes the collection route as returning
  every note as a JSON array.

## Implementation plan

Status: Draft

Design. The capability is added to the existing collection route; no new
route or module is introduced.

- Route (`src/app/api/notes.py`): `read_all_notes` gains the approved
  optional query parameters. Numeric parameters are declared through
  `fastapi.Query` with type and range constraints so bound violations produce
  the approved invalid-input response; the `sort` value is validated in the
  handler against the approved field list and follows the same contract.
- Data layer (`src/app/api/crud.py`): `get_all()` gains optional arguments
  and composes the existing `notes.select()` — `.where()` for the filter,
  `.order_by()` with the requested key plus an always-present ascending `id`
  tie-breaker, `.limit()` and `.offset()` — appending each clause only when
  its parameter is present. The zero-parameter select compiles to exactly
  today's query, which is what preserves A4.
- Response: the JSON array is returned unchanged even when parameters are
  supplied (pending main-file Q2 approval); no envelope and no count field
  unless the approved contract requires a different shape.
- Compatibility rule: every parameter is optional and independently applied.
  Omitting all of them produces today's request and response, so existing
  consumers are unaffected regardless of how many parameters they later
  adopt.
- Filter literal handling: `%` and `_` in `q` are escaped so user input is
  treated as literal text, not wildcards (pending Q4 approval).

Order logic. Resolve main-file Q1–Q5 first — they define the public contract,
and building against unresolved values would waste the tests that follow.
Then implement route and data layer together (the handler's validation and
the crud composition are one contract), then tests, then the README in the
same change per the documentation rules. The task can stop safely after any
step; only the README step makes the capability publicly claimable.

Risks and the way back. The main hazard is accidentally changing the
unparameterized response; the always-optional clause composition and the A4
regression evidence address it directly. The filter escaping is the most
likely source of subtle mismatch bugs and gets explicit test cases. Blast
radius is one route handler and one crud function; rollback is reverting the
single change set (route, crud, tests, README).

### Implementation decisions and open questions

- Open before implementation: main-file Q1 (parameter names, bounds, and
  invalid-input handling), Q2 (response shape), Q3 (sortable fields and
  direction syntax), Q4 (filter semantics), and Q5 (consumer-facing
  parameter names). The design above assumes the recommendations; if any
  answer differs, this plan is updated before work begins.
- Local decisions, reversible: keep the approved maximum as a named constant
  beside the route, and keep the filter escaping helper in `crud.py` next to
  the query it serves. Invalid pagination and sort values follow the approved
  public contract rather than an implementation-local choice.
- No fallback or error behavior beyond the approved contract is invented for
  unspecified inputs.

### Documentation

The repository `README.md` currently says the collection route returns every
note as a JSON array. It gains one short paragraph stating the supported
query parameters, their bounds, sort syntax, and filter semantics, aimed at
API consumers, in the same reviewed change as the code. No new pages or
directories.

### Task checklist

- [ ] Resolve main-file Q1–Q5 with the user; record the approved contract
      before either consumer subtask starts
- [ ] Add query parameters and validation to `read_all_notes`
      (`src/app/api/notes.py`)
- [ ] Compose filter, ordering with `id` tie-breaker, limit, and offset in
      `crud.get_all` (`src/app/api/crud.py`)
- [ ] API tests in `src/tests/test_notes.py`: pagination windows and invalid
      bounds per approved Q1, sort directions with duplicate-title tie-break
      determinism and invalid sorts per approved Q3, filtering per approved
      Q4, combined parameters, and the no-parameter regression
- [ ] Update the repository `README.md`
- [ ] Run `python -m pytest src/tests` and confirm the intended tests
      collect and exit cleanly

### Requirement verification

- A1 — API tests assert valid page windows and exercise invalid bounds using
  the exact policy in approved Q1. Boundary: the HTTP API through
  `TestClient(app)` against the real app and its SQLite storage.
- A2 — Seed duplicate `title` rows; assert both sort directions return equal
  keys in a deterministic `id` tie-break order, stable across repeated calls.
- A3 — Assert matches and non-matches using the exact text matching semantics
  approved in Q4.
- A4 — Assert a no-parameter GET returns all seeded rows in the pre-change
  shape, and the two existing tests in `src/tests/test_notes.py` pass
  unchanged.
- A5 — The README paragraph exists in the same change set as the code.
- A6 — The final parameter names, bounds and invalid-input behavior, sort
  syntax, filter semantics, and response shape are recorded and approved
  before any client or CLI implementation begins.
- Deliberately not covered here: the real network transport, the client
  package's parameter encoding (owned by 020), and the CLI path (owned by
  030's decisive production-path check).
