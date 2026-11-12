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

- [ ] A1 (main R1) — `GET /notes/` accepts optional bounded pagination: a
      page-size parameter with an enforced maximum and a start-offset
      parameter with an enforced minimum; out-of-bounds values are rejected
      as errors, not silently clamped or ignored.
- [ ] A2 (main R2) — The collection query supports stable sorting over the
      approved set of note fields, with the approved direction syntax and a
      deterministic tie-breaker for equal sort keys.
- [ ] A3 (main R3) — The collection query supports optional text filtering
      with the approved matching semantics.
- [ ] A4 (main R4) — A call with no query parameters returns exactly today's
      response: the full, unfiltered JSON array.
- [ ] A5 (main R8, service part) — The repository README documents the query
      parameters as supported behavior in the same change as the code.

## Implementation plan

Status: Draft

Design. The capability is added to the existing collection route; no new
route or module is introduced.

- Route (`src/app/api/notes.py`): `read_all_notes` gains the approved
  optional query parameters. Numeric parameters are declared through
  `fastapi.Query` with type and range constraints so bound violations produce
  the framework's 422 responses; the `sort` value is validated in the handler
  against the approved field list and rejected with HTTP 422 as well, giving
  one uniform rejection behavior for every out-of-contract value.
- Data layer (`src/app/api/crud.py`): `get_all()` gains optional arguments
  and composes the existing `notes.select()` — `.where()` for the filter,
  `.order_by()` with the requested key plus an always-present ascending `id`
  tie-breaker, `.limit()` and `.offset()` — appending each clause only when
  its parameter is present. The zero-parameter select compiles to exactly
  today's query, which is what preserves A4.
- Response: the JSON array is returned unchanged even when parameters are
  supplied (pending main-file Q2 approval); no envelope and no count field.
- Compatibility rule: every parameter is optional and independently applied.
  Omitting all of them produces today's request and response, so existing
  consumers are unaffected regardless of how many parameters they later
  adopt.
- Filter literal handling: `%` and `_` in `q` are escaped so user input is
  treated as literal text, not wildcards (pending Q4 approval).

Order logic. Resolve main-file Q1–Q4 first — they change the public contract,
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

- Open before implementation: main-file Q1 (parameter names and bounds), Q2
  (response shape), Q3 (sortable fields and direction syntax), Q4 (filter
  semantics). The design above assumes the recommendations; if any answer
  differs, this plan is updated before work begins.
- Local decisions, reversible: the maximum page size lives as a named
  constant beside the route; `sort` membership validation raises
  `HTTPException(422)` in the handler for a uniform error shape; the LIKE
  escaping helper lives in `crud.py` next to the query it serves.
- No fallback or error behavior beyond the approved contract is invented for
  unspecified inputs.

### Documentation

The repository `README.md` currently says the collection route returns every
note as a JSON array. It gains one short paragraph stating the supported
query parameters, their bounds, sort syntax, and filter semantics, aimed at
API consumers, in the same reviewed change as the code. No new pages or
directories.

### Task checklist

- [ ] Resolve main-file Q1–Q4 with the user; record answers as decisions in
      Implementation notes
- [ ] Add query parameters and validation to `read_all_notes`
      (`src/app/api/notes.py`)
- [ ] Compose filter, ordering with `id` tie-breaker, limit, and offset in
      `crud.get_all` (`src/app/api/crud.py`)
- [ ] API tests in `src/tests/test_notes.py`: pagination windows and bounds
      rejection, sort directions with duplicate-title tie-break
      determinism, unknown sort field rejection, filter matches on title and
      description including case-insensitivity and `%`/`_` literals,
      combined parameters, and the no-parameter regression
- [ ] Update the repository `README.md`
- [ ] Run `python -m pytest src/tests` and confirm the intended tests
      collect and exit cleanly

### Requirement verification

- A1 — API tests assert: `limit` above the maximum → 422, `limit` 0 → 422,
  negative `offset` → 422, and valid windows return exactly the requested
  slice. Boundary: the HTTP API through `TestClient(app)` against the real
  app and its SQLite storage.
- A2 — Seed duplicate `title` rows; assert both sort directions return equal
  keys in a deterministic `id` tie-break order, stable across repeated calls.
- A3 — Assert matches against `title` and `description`, case-insensitivity,
  `%`/`_` treated as literals, and a non-match returning an empty list.
- A4 — Assert a no-parameter GET returns all seeded rows in the pre-change
  shape, and the two existing tests in `src/tests/test_notes.py` pass
  unchanged.
- A5 — The README paragraph exists in the same change set as the code.
- Deliberately not covered here: the real network transport, the client
  package's parameter encoding (owned by 020), and the CLI path (owned by
  030's decisive production-path check).
